/*
 * Copyright (c) 2024 Nordic Semiconductor ASA
 *
 * SPDX-License-Identifier: LicenseRef-Nordic-5-Clause
 */

/** @file
 *  @brief Channel Sounding Initiator with Ranging Requestor sample
 *
 *  Variant of ras_initiator that prints all the data of one ranging procedure
 *  (TX power, RSSI, per-procedure distance estimates and raw I/Q of every tone)
 *  on a single console line starting with "PROC;". See README.md.
 *
 *  The number of CS channels is selected at run time with the DK buttons:
 *  button 1 = 72 channels, button 2 = 54, button 3 = 36, button 4 = marker line.
 *  The controller supports a single CS configuration per connection: a button
 *  press disables the procedures, removes the configuration, creates it again
 *  with the channel map of the selected mode and enables the procedures.
 */

#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <zephyr/kernel.h>
#include <zephyr/types.h>
#include <zephyr/sys/byteorder.h>
#include <zephyr/sys/reboot.h>
#include <zephyr/bluetooth/cs.h>
#include <zephyr/bluetooth/gatt.h>
#include <zephyr/bluetooth/conn.h>
#include <bluetooth/scan.h>
#include <bluetooth/services/ras.h>
#include <bluetooth/gatt_dm.h>
#include <bluetooth/cs_de.h>

#include <dk_buttons_and_leds.h>

#include <zephyr/logging/log.h>
LOG_MODULE_REGISTER(app_main, LOG_LEVEL_INF);

#define CON_STATUS_LED DK_LED1

/* One channel map per mode. A channel of rank k among the 72 valid channels
 * (0..71, increasing frequency) is kept if (k % keep_of) < keep_n.
 */
struct channel_mode {
	uint8_t n_channels;
	uint8_t keep_n;
	uint8_t keep_of;
	uint32_t button_msk;
	uint8_t led;
};

static const struct channel_mode channel_modes[] = {
	{.n_channels = 72, .keep_n = 1, .keep_of = 1, .button_msk = DK_BTN1_MSK, .led = DK_LED2},
	{.n_channels = 54, .keep_n = 3, .keep_of = 4, .button_msk = DK_BTN2_MSK, .led = DK_LED3},
	{.n_channels = 36, .keep_n = 1, .keep_of = 2, .button_msk = DK_BTN3_MSK, .led = DK_LED4},
};

#define NUM_CHANNEL_MODES ARRAY_SIZE(channel_modes)
#define MARKER_BUTTON_MSK DK_BTN4_MSK
#define INITIAL_MODE      0
#define MODE_NONE         UINT8_MAX

/* The SoftDevice Controller does not support multiple CS configurations per ACL. */
#define CS_CONFIG_ID 0

#if defined(CONFIG_SAMPLE_RAS_INITIATOR_STEP_MODE_2_SUB_MODE_1)
#define CS_CONFIG_MODE BT_CONN_LE_CS_MAIN_MODE_2_SUB_MODE_1
#elif defined(CONFIG_SAMPLE_RAS_INITIATOR_STEP_MODE_2)
#define CS_CONFIG_MODE BT_CONN_LE_CS_MAIN_MODE_2_NO_SUB_MODE
#elif defined(CONFIG_SAMPLE_RAS_INITIATOR_STEP_MODE_1)
#define CS_CONFIG_MODE BT_CONN_LE_CS_MAIN_MODE_1_NO_SUB_MODE
#elif defined(CONFIG_SAMPLE_RAS_INITIATOR_STEP_MODE_3)
#define CS_CONFIG_MODE BT_CONN_LE_CS_MAIN_MODE_3_NO_SUB_MODE
#else
BUILD_ASSERT(false, "Invalid ranging mode");
#endif

#define NUM_MODE_0_STEPS       3
#define PROCEDURE_COUNTER_NONE (-1)
#define DE_SLIDING_WINDOW_SIZE (9)
#define MAX_AP		       (CONFIG_BT_RAS_MAX_ANTENNA_PATHS)

#define LOCAL_PROCEDURE_MEM                                                                        \
	((BT_RAS_MAX_STEPS_PER_PROCEDURE * sizeof(struct bt_le_cs_subevent_step)) +                \
	 (BT_RAS_MAX_STEPS_PER_PROCEDURE * BT_RAS_MAX_STEP_DATA_LEN))

#define CHANNEL_INDEX_OFFSET (2)
#define CS_STEP_MODE_0 (0x0)
#define TONE_QI_OK_TONE_COUNT_THRESHOLD (15)

static K_SEM_DEFINE(sem_remote_capabilities_obtained, 0, 1);
static K_SEM_DEFINE(sem_config_created, 0, 1);
static K_SEM_DEFINE(sem_config_removed, 0, 1);
static K_SEM_DEFINE(sem_cs_security_enabled, 0, 1);
static K_SEM_DEFINE(sem_connected, 0, 1);
static K_SEM_DEFINE(sem_discovery_done, 0, 1);
static K_SEM_DEFINE(sem_mtu_exchange_done, 0, 1);
static K_SEM_DEFINE(sem_security, 0, 1);
static K_SEM_DEFINE(sem_ras_features, 0, 1);
static K_SEM_DEFINE(sem_local_steps, 1, 1);
static K_SEM_DEFINE(sem_distance_estimate_updated, 0, 1);
static K_SEM_DEFINE(sem_procedures_enabled, 0, 1);
static K_SEM_DEFINE(sem_procedures_disabled, 0, 1);
static K_SEM_DEFINE(sem_mode_request, 0, 1); /* mode or marker request */

static K_MUTEX_DEFINE(distance_estimate_buffer_mutex);

/* Held while printing a console line, so that PROC, MODE and MARK lines printed
 * from different threads are never interleaved (LOG_MODE_MINIMAL prints directly).
 */
static K_MUTEX_DEFINE(console_mutex);

static struct bt_conn *connection;
NET_BUF_SIMPLE_DEFINE_STATIC(latest_local_steps, LOCAL_PROCEDURE_MEM);
NET_BUF_SIMPLE_DEFINE_STATIC(latest_peer_steps, BT_RAS_PROCEDURE_MEM);
static int32_t most_recent_local_ranging_counter = PROCEDURE_COUNTER_NONE;
static int32_t dropped_ranging_counter = PROCEDURE_COUNTER_NONE;
static uint32_t ras_feature_bits;

struct distance_estimate_buffer {
	cs_de_dist_estimates_t estimates[DE_SLIDING_WINDOW_SIZE];
	uint8_t num_valid;
	uint8_t index;
};

static struct distance_estimate_buffer distance_estimate_buffers[MAX_AP];

/* The CS configuration (ID CS_CONFIG_ID), the mode whose channel map it holds and
 * its number of channels, counted from the channel map returned by the controller.
 */
static struct bt_conn_le_cs_config cs_config;
static bool cs_config_present;
static uint8_t cs_config_status;
static volatile uint8_t cs_config_mode = MODE_NONE;
static uint8_t cs_config_n_channels;

/* Procedure parameters, set again each time the configuration is created. */
static struct bt_le_cs_set_procedure_parameters_param cs_procedure_params;

/* Mode whose procedures are enabled, and mode requested with the buttons. */
static uint8_t active_mode = MODE_NONE;
static atomic_t requested_mode = ATOMIC_INIT(INITIAL_MODE);
static atomic_t marker_requests = ATOMIC_INIT(0);
static uint32_t marker_count;

/* Mode of the procedure whose local steps are in latest_local_steps. */
static uint8_t local_proc_mode = MODE_NONE;

/* TX power selected by the controller for CS procedures (dBm), valid once enabled. */
#define CS_TX_POWER_UNKNOWN INT8_MAX
static int8_t cs_selected_tx_power = CS_TX_POWER_UNKNOWN;

/* Packet RSSI (dBm) of the mode 0 / mode 1 steps of one procedure.
 * local: measured by the initiator (signal from the reflector),
 * peer: measured by the reflector (signal from the initiator), received over RAS.
 */
struct rssi_acc {
	int32_t sum;
	uint16_t count;
};

static struct rssi_acc rssi_local;
static struct rssi_acc rssi_peer;

static void rssi_acc_reset(void)
{
	rssi_local = (struct rssi_acc){0};
	rssi_peer = (struct rssi_acc){0};
}

static void rssi_acc_add(struct rssi_acc *acc, uint8_t packet_rssi)
{
	if (packet_rssi == BT_HCI_LE_CS_PACKET_RSSI_NOT_AVAILABLE) {
		return;
	}
	/* Packet_RSSI is a signed 8-bit value in dBm. */
	acc->sum += (int8_t)packet_rssi;
	acc->count++;
}

static float rssi_acc_mean(const struct rssi_acc *acc)
{
	return acc->count ? (float)acc->sum / acc->count : NAN;
}

static uint16_t m_n_iqs[CONFIG_BT_RAS_MAX_ANTENNA_PATHS][CS_DE_NUM_CHANNELS];
static cs_de_report_t m_cs_de_report;

/* Raw data of every tone of the current procedure, in step order. */
#define PROC_MAX_TONES (CS_DE_NUM_CHANNELS * MAX_AP)

struct tone_record {
	uint8_t channel;
	uint8_t antenna_path;
	uint8_t qi_local;
	uint8_t qi_remote;
	int16_t i_local;
	int16_t q_local;
	int16_t i_remote;
	int16_t q_remote;
};

static struct tone_record proc_tones[PROC_MAX_TONES];
static uint16_t proc_n_tones;
static uint16_t proc_n_tones_lost;

/* Header: 17 fields of at most 11 characters. Tone: "ch,ap,qi,qi,I,Q,I,Q;" with
 * 12-bit I/Q values, at most 34 characters.
 */
#define PROC_LINE_HEADER_MAX (17 * 12)
#define PROC_LINE_TONE_MAX   (36)
static char proc_line[PROC_LINE_HEADER_MAX + PROC_MAX_TONES * PROC_LINE_TONE_MAX];

static void proc_tones_reset(void)
{
	proc_n_tones = 0;
	proc_n_tones_lost = 0;
}

static void proc_tone_add(uint8_t channel, uint8_t antenna_path,
			  const struct bt_hci_le_cs_step_data_tone_info *local,
			  const struct bt_hci_le_cs_step_data_tone_info *remote)
{
	if (proc_n_tones >= PROC_MAX_TONES) {
		proc_n_tones_lost++;
		return;
	}

	struct bt_le_cs_iq_sample l = bt_le_cs_parse_pct(local->phase_correction_term);
	struct bt_le_cs_iq_sample r = bt_le_cs_parse_pct(remote->phase_correction_term);

	proc_tones[proc_n_tones++] = (struct tone_record){
		.channel = channel,
		.antenna_path = antenna_path,
		.qi_local = local->quality_indicator,
		.qi_remote = remote->quality_indicator,
		.i_local = l.i,
		.q_local = l.q,
		.i_remote = r.i,
		.q_remote = r.q,
	};
}

/* PROC;counter;uptime_ms;tx_dbm;rssi_init_dbm;rssi_refl_dbm;n_rssi_init;n_rssi_refl;
 * ifft_m;phase_slope_m;rtt_m;de_quality;tone_quality;n_tones;n_tones_lost;
 * mode;n_channels;
 * then n_tones groups "channel,antenna,qi_init,qi_refl,I_init,Q_init,I_refl,Q_refl".
 */
static void print_procedure_line(uint16_t ranging_counter, cs_de_quality_t de_quality,
				 uint8_t mode)
{
	const cs_de_dist_estimates_t *est = &m_cs_de_report.distance_estimates[0];
	float tx_power = (cs_selected_tx_power == CS_TX_POWER_UNKNOWN) ?
				 NAN : (float)cs_selected_tx_power;
	size_t len;
	int ret;

	ret = snprintk(proc_line, sizeof(proc_line),
		       "PROC;%u;%u;%.0f;%.1f;%.1f;%u;%u;%.3f;%.3f;%.3f;%u;%u;%u;%u;%u;%u",
		       ranging_counter, k_uptime_get_32(), (double)tx_power,
		       (double)rssi_acc_mean(&rssi_local), (double)rssi_acc_mean(&rssi_peer),
		       rssi_local.count, rssi_peer.count, (double)est->ifft,
		       (double)est->phase_slope, (double)est->rtt, de_quality,
		       m_cs_de_report.tone_quality[0], proc_n_tones, proc_n_tones_lost, mode,
		       cs_config_n_channels);
	len = (ret > 0) ? MIN((size_t)ret, sizeof(proc_line) - 1) : 0;

	for (uint16_t i = 0; i < proc_n_tones && len < sizeof(proc_line) - 1; i++) {
		const struct tone_record *t = &proc_tones[i];

		ret = snprintk(&proc_line[len], sizeof(proc_line) - len,
			       ";%u,%u,%u,%u,%d,%d,%d,%d", t->channel, t->antenna_path,
			       t->qi_local, t->qi_remote, t->i_local, t->q_local, t->i_remote,
			       t->q_remote);
		if (ret < 0 || (size_t)ret >= sizeof(proc_line) - len) {
			LOG_WRN("Procedure line truncated at tone %u/%u", i, proc_n_tones);
			break;
		}
		len += ret;
	}

	k_mutex_lock(&console_mutex, K_FOREVER);
	printk("%s\n", proc_line);
	k_mutex_unlock(&console_mutex);
}

static void store_distance_estimates_in_buffer(cs_de_dist_estimates_t *p_estimates,
					       struct distance_estimate_buffer *buffer)
{
	int lock_state = k_mutex_lock(&distance_estimate_buffer_mutex, K_FOREVER);

	__ASSERT_NO_MSG(lock_state == 0);

	memcpy(&buffer->estimates[buffer->index], p_estimates, sizeof(cs_de_dist_estimates_t));

	buffer->index = (buffer->index + 1) % DE_SLIDING_WINDOW_SIZE;

	if (buffer->num_valid < DE_SLIDING_WINDOW_SIZE) {
		buffer->num_valid++;
	}

	k_mutex_unlock(&distance_estimate_buffer_mutex);
}

static bool m_is_tone_quality_ok(uint16_t num_iqs[CS_DE_NUM_CHANNELS], uint8_t channel_map[10])
{
	uint8_t ok_tones_count = 0;

	for (uint8_t i = 0; i < CS_DE_NUM_CHANNELS; ++i) {
		if (BT_LE_CS_CHANNEL_BIT_GET(channel_map, i + CHANNEL_INDEX_OFFSET) &&
		    num_iqs[i] >= 1) {
			ok_tones_count += 1;
		}
	}
	return (ok_tones_count >= TONE_QI_OK_TONE_COUNT_THRESHOLD);
}

static void cumulate_mean(float *avg, float new_value, uint16_t *N)
{
	float a = 1.0f / (*N);
	float b = 1.0f - a;
	*avg = a * new_value + b * (*avg);
}

static void extract_pcts(cs_de_report_t *p_report, uint8_t channel_index,
			 uint8_t antenna_permutation_index,
			 struct bt_hci_le_cs_step_data_tone_info *local_tone_info,
			 struct bt_hci_le_cs_step_data_tone_info *remote_tone_info)
{

	for (uint8_t tone_index = 0; tone_index < p_report->n_ap; tone_index++) {
		int antenna_path = bt_le_cs_get_antenna_path(p_report->n_ap,
							     antenna_permutation_index, tone_index);
		if (antenna_path < 0) {
			LOG_WRN("Invalid antenna path.");
			return;
		}

		if (IS_ENABLED(CONFIG_SAMPLE_RAS_INITIATOR_PROCEDURE_LINE)) {
			/* All tones are kept, before the quality filtering below. */
			proc_tone_add(channel_index + CHANNEL_INDEX_OFFSET, antenna_path,
				      &local_tone_info[tone_index], &remote_tone_info[tone_index]);
		}

		if (local_tone_info[tone_index].quality_indicator !=
			    BT_HCI_LE_CS_TONE_QUALITY_HIGH ||
		    remote_tone_info[tone_index].quality_indicator !=
			    BT_HCI_LE_CS_TONE_QUALITY_HIGH) {
			return;
		}

		struct bt_le_cs_iq_sample local_iq =
			bt_le_cs_parse_pct(local_tone_info[tone_index].phase_correction_term);
		struct bt_le_cs_iq_sample remote_iq =
			bt_le_cs_parse_pct(remote_tone_info[tone_index].phase_correction_term);

		m_n_iqs[antenna_path][channel_index]++;

		if (m_n_iqs[antenna_path][channel_index] == 1) {
			p_report->iq_tones[antenna_path].i_local[channel_index] = local_iq.i;
			p_report->iq_tones[antenna_path].q_local[channel_index] = local_iq.q;
			p_report->iq_tones[antenna_path].i_remote[channel_index] = remote_iq.i;
			p_report->iq_tones[antenna_path].q_remote[channel_index] = remote_iq.q;
		} else {
			cumulate_mean(&p_report->iq_tones[antenna_path].i_local[channel_index],
				      local_iq.i, &m_n_iqs[antenna_path][channel_index]);
			cumulate_mean(&p_report->iq_tones[antenna_path].q_local[channel_index],
				      local_iq.q, &m_n_iqs[antenna_path][channel_index]);
			cumulate_mean(&p_report->iq_tones[antenna_path].i_remote[channel_index],
				      remote_iq.i, &m_n_iqs[antenna_path][channel_index]);
			cumulate_mean(&p_report->iq_tones[antenna_path].q_remote[channel_index],
				      remote_iq.q, &m_n_iqs[antenna_path][channel_index]);
		}
	}
}

static void extract_rtt_timings(cs_de_report_t *p_report,
				struct bt_hci_le_cs_step_data_mode_1 *local_rtt_data,
				struct bt_hci_le_cs_step_data_mode_1 *peer_rtt_data)
{
	if (local_rtt_data->packet_quality_aa_check !=
		    BT_HCI_LE_CS_PACKET_QUALITY_AA_CHECK_SUCCESSFUL ||
	    local_rtt_data->packet_rssi == BT_HCI_LE_CS_PACKET_RSSI_NOT_AVAILABLE ||
	    local_rtt_data->tod_toa_reflector == BT_HCI_LE_CS_TIME_DIFFERENCE_NOT_AVAILABLE ||
	    peer_rtt_data->packet_quality_aa_check !=
		    BT_HCI_LE_CS_PACKET_QUALITY_AA_CHECK_SUCCESSFUL ||
	    peer_rtt_data->packet_rssi == BT_HCI_LE_CS_PACKET_RSSI_NOT_AVAILABLE ||
	    peer_rtt_data->tod_toa_reflector == BT_HCI_LE_CS_TIME_DIFFERENCE_NOT_AVAILABLE) {
		return;
	}

	if (p_report->role == BT_CONN_LE_CS_ROLE_INITIATOR) {
		p_report->rtt_accumulated_half_ns +=
			local_rtt_data->toa_tod_initiator - peer_rtt_data->tod_toa_reflector;
	} else {
		p_report->rtt_accumulated_half_ns +=
			peer_rtt_data->toa_tod_initiator - local_rtt_data->tod_toa_reflector;
	}

	p_report->rtt_count++;
}

static bool process_ranging_header(struct ras_ranging_header *ranging_header, void *user_data)
{
	cs_de_report_t *p_report = (cs_de_report_t *)user_data;

	p_report->n_ap = MAX(1, ((ranging_header->antenna_paths_mask & BIT(0)) +
				 ((ranging_header->antenna_paths_mask & BIT(1)) >> 1) +
				 ((ranging_header->antenna_paths_mask & BIT(2)) >> 2) +
				 ((ranging_header->antenna_paths_mask & BIT(3)) >> 3)));
	return true;
}

static bool process_step_data(struct bt_le_cs_subevent_step *local_step,
			      struct bt_le_cs_subevent_step *peer_step, void *user_data)
{
	cs_de_report_t *p_report = (cs_de_report_t *)user_data;

	if (local_step->mode == CS_STEP_MODE_0) {
		/* Initiator role: local data uses the mode 0 initiator format,
		 * peer data the mode 0 reflector format.
		 */
		const struct bt_hci_le_cs_step_data_mode_0_initiator *local_step_data =
			(const struct bt_hci_le_cs_step_data_mode_0_initiator *)local_step->data;
		const struct bt_hci_le_cs_step_data_mode_0_reflector *peer_step_data =
			(const struct bt_hci_le_cs_step_data_mode_0_reflector *)peer_step->data;

		rssi_acc_add(&rssi_local, local_step_data->packet_rssi);
		rssi_acc_add(&rssi_peer, peer_step_data->packet_rssi);
	} else if (local_step->mode == BT_HCI_OP_LE_CS_MAIN_MODE_2) {
		struct bt_hci_le_cs_step_data_mode_2 *local_step_data =
			(struct bt_hci_le_cs_step_data_mode_2 *)local_step->data;
		struct bt_hci_le_cs_step_data_mode_2 *peer_step_data =
			(struct bt_hci_le_cs_step_data_mode_2 *)peer_step->data;

		extract_pcts(p_report, local_step->channel - CHANNEL_INDEX_OFFSET,
			     local_step_data->antenna_permutation_index, local_step_data->tone_info,
			     peer_step_data->tone_info);
	} else if (local_step->mode == BT_HCI_OP_LE_CS_MAIN_MODE_1) {
		struct bt_hci_le_cs_step_data_mode_1 *local_step_data =
			(struct bt_hci_le_cs_step_data_mode_1 *)local_step->data;
		struct bt_hci_le_cs_step_data_mode_1 *peer_step_data =
			(struct bt_hci_le_cs_step_data_mode_1 *)peer_step->data;

		rssi_acc_add(&rssi_local, local_step_data->packet_rssi);
		rssi_acc_add(&rssi_peer, peer_step_data->packet_rssi);
		extract_rtt_timings(p_report, local_step_data, peer_step_data);
	} else if (local_step->mode == BT_HCI_OP_LE_CS_MAIN_MODE_3) {
		struct bt_hci_le_cs_step_data_mode_3 *local_step_data =
			(struct bt_hci_le_cs_step_data_mode_3 *)local_step->data;
		struct bt_hci_le_cs_step_data_mode_3 *peer_step_data =
			(struct bt_hci_le_cs_step_data_mode_3 *)peer_step->data;

		extract_pcts(p_report, local_step->channel - CHANNEL_INDEX_OFFSET,
			     local_step_data->antenna_permutation_index, local_step_data->tone_info,
			     peer_step_data->tone_info);

		rssi_acc_add(&rssi_local, local_step_data->packet_rssi);
		rssi_acc_add(&rssi_peer, peer_step_data->packet_rssi);
		extract_rtt_timings(p_report,
				    (struct bt_hci_le_cs_step_data_mode_1 *)local_step_data,
				    (struct bt_hci_le_cs_step_data_mode_1 *)peer_step_data);
	}

	return true;
}

static void ranging_data_cb(struct bt_conn *conn, uint16_t ranging_counter, int err)
{
	ARG_UNUSED(conn);

	if (err) {
		LOG_ERR("Error when receiving ranging data with ranging counter %d (err %d)",
			ranging_counter, err);
		return;
	}

	if (ranging_counter != most_recent_local_ranging_counter) {
		LOG_INF("Ranging data dropped as peer ranging counter doesn't match local ranging "
			"data counter. (peer: %u, local: %u)",
			ranging_counter, most_recent_local_ranging_counter);
		net_buf_simple_reset(&latest_local_steps);
		k_sem_give(&sem_local_steps);
		return;
	}

	LOG_DBG("Ranging data received for ranging counter %d", ranging_counter);

	if (latest_local_steps.len == 0) {
		LOG_WRN("All subevents in ranging counter %u were aborted",
			most_recent_local_ranging_counter);
		net_buf_simple_reset(&latest_local_steps);
		k_sem_give(&sem_local_steps);

		if (!(ras_feature_bits & RAS_FEAT_REALTIME_RD)) {
			net_buf_simple_reset(&latest_peer_steps);
		}
		return;
	}

	/* Steps measured with the channel map of a previous mode are not processed. */
	if (local_proc_mode != cs_config_mode) {
		LOG_INF("Ranging data of a previous mode dropped (counter %u)", ranging_counter);
		net_buf_simple_reset(&latest_local_steps);
		if (!(ras_feature_bits & RAS_FEAT_REALTIME_RD)) {
			net_buf_simple_reset(&latest_peer_steps);
		}
		k_sem_give(&sem_local_steps);
		return;
	}

	const uint8_t mode = local_proc_mode;

	memset(&m_cs_de_report, 0x0, sizeof(cs_de_report_t));
	memset(m_n_iqs, 0, sizeof(m_n_iqs));
	rssi_acc_reset();
	proc_tones_reset();

	bt_ras_rreq_rd_subevent_data_parse(&latest_peer_steps, &latest_local_steps, cs_config.role,
					   process_ranging_header, NULL, process_step_data,
					   &m_cs_de_report);

	for (uint8_t ap = 0; ap < m_cs_de_report.n_ap; ap++) {
		m_cs_de_report.distance_estimates[ap].ifft = NAN;
		m_cs_de_report.distance_estimates[ap].phase_slope = NAN;
		m_cs_de_report.distance_estimates[ap].rtt = NAN;
		m_cs_de_report.distance_estimates[ap].best = NAN;

		if (m_is_tone_quality_ok(m_n_iqs[ap], (uint8_t *)cs_config.channel_map)) {
			m_cs_de_report.tone_quality[ap] = CS_DE_TONE_QUALITY_OK;
		} else {
			m_cs_de_report.tone_quality[ap] = CS_DE_TONE_QUALITY_BAD;
		}
	}

	net_buf_simple_reset(&latest_local_steps);

	if (!(ras_feature_bits & RAS_FEAT_REALTIME_RD)) {
		net_buf_simple_reset(&latest_peer_steps);
	}

	k_sem_give(&sem_local_steps);

	cs_de_quality_t quality = cs_de_calc(&m_cs_de_report);

	if (IS_ENABLED(CONFIG_SAMPLE_RAS_INITIATOR_PROCEDURE_LINE)) {
		print_procedure_line(ranging_counter, quality, mode);
	}

	if (quality == CS_DE_QUALITY_OK) {
		for (uint8_t ap = 0; ap < m_cs_de_report.n_ap; ap++) {
			if (m_cs_de_report.tone_quality[ap] == CS_DE_TONE_QUALITY_OK ||
			    isfinite(m_cs_de_report.distance_estimates[ap].rtt)) {
				store_distance_estimates_in_buffer(
					&m_cs_de_report.distance_estimates[ap],
					&distance_estimate_buffers[ap]);
			}
		}
		k_sem_give(&sem_distance_estimate_updated);
	}
}

static void subevent_result_cb(struct bt_conn *conn, struct bt_conn_le_cs_subevent_result *result)
{
	if (dropped_ranging_counter == result->header.procedure_counter) {
		return;
	}

	if (most_recent_local_ranging_counter
		!= bt_ras_rreq_get_ranging_counter(result->header.procedure_counter)) {
		int sem_state = k_sem_take(&sem_local_steps, K_NO_WAIT);

		if (sem_state < 0) {
			dropped_ranging_counter = result->header.procedure_counter;
			LOG_INF("Dropped subevent results. Waiting for ranging data from peer.");
			return;
		}

		most_recent_local_ranging_counter =
			bt_ras_rreq_get_ranging_counter(result->header.procedure_counter);
		local_proc_mode = cs_config_mode;
	}

	if (result->header.subevent_done_status == BT_CONN_LE_CS_SUBEVENT_ABORTED) {
		/* The steps from this subevent will not be used. */
	} else if (result->step_data_buf) {
		if (result->step_data_buf->len <= net_buf_simple_tailroom(&latest_local_steps)) {
			uint16_t len = result->step_data_buf->len;
			uint8_t *step_data = net_buf_simple_pull_mem(result->step_data_buf, len);

			net_buf_simple_add_mem(&latest_local_steps, step_data, len);
		} else {
			LOG_ERR("Not enough memory to store step data. (%d > %d)",
				latest_local_steps.len + result->step_data_buf->len,
				latest_local_steps.size);
			net_buf_simple_reset(&latest_local_steps);
			dropped_ranging_counter = result->header.procedure_counter;
			return;
		}
	}

	dropped_ranging_counter = PROCEDURE_COUNTER_NONE;

	if (result->header.procedure_done_status == BT_CONN_LE_CS_PROCEDURE_COMPLETE) {
		most_recent_local_ranging_counter =
			bt_ras_rreq_get_ranging_counter(result->header.procedure_counter);
	} else if (result->header.procedure_done_status == BT_CONN_LE_CS_PROCEDURE_ABORTED) {
		LOG_WRN("Procedure %u aborted", result->header.procedure_counter);
		net_buf_simple_reset(&latest_local_steps);
		k_sem_give(&sem_local_steps);
	}
}

static void ranging_data_ready_cb(struct bt_conn *conn, uint16_t ranging_counter)
{
	LOG_DBG("Ranging data ready %i", ranging_counter);

	if (ranging_counter == most_recent_local_ranging_counter) {
		int err = bt_ras_rreq_cp_get_ranging_data(connection, &latest_peer_steps,
							  ranging_counter,
							  ranging_data_cb);
		if (err) {
			LOG_ERR("Get ranging data failed (err %d)", err);
			net_buf_simple_reset(&latest_local_steps);
			net_buf_simple_reset(&latest_peer_steps);
			k_sem_give(&sem_local_steps);
		}
	}
}

static void ranging_data_overwritten_cb(struct bt_conn *conn, uint16_t ranging_counter)
{
	LOG_INF("Ranging data overwritten %i", ranging_counter);
}

static void mtu_exchange_cb(struct bt_conn *conn, uint8_t err,
			    struct bt_gatt_exchange_params *params)
{
	if (err) {
		LOG_ERR("MTU exchange failed (err %d)", err);
		return;
	}

	LOG_INF("MTU exchange success (%u)", bt_gatt_get_mtu(conn));
	k_sem_give(&sem_mtu_exchange_done);
}

static void discovery_completed_cb(struct bt_gatt_dm *dm, void *context)
{
	int err;

	LOG_INF("The discovery procedure succeeded");

	struct bt_conn *conn = bt_gatt_dm_conn_get(dm);

	bt_gatt_dm_data_print(dm);

	err = bt_ras_rreq_alloc_and_assign_handles(dm, conn);
	if (err) {
		LOG_ERR("RAS RREQ alloc init failed (err %d)", err);
	}

	err = bt_gatt_dm_data_release(dm);
	if (err) {
		LOG_ERR("Could not release the discovery data (err %d)", err);
	}

	k_sem_give(&sem_discovery_done);
}

static void discovery_service_not_found_cb(struct bt_conn *conn, void *context)
{
	LOG_INF("The service could not be found during the discovery, disconnecting");
	bt_conn_disconnect(connection, BT_HCI_ERR_REMOTE_USER_TERM_CONN);
}

static void discovery_error_found_cb(struct bt_conn *conn, int err, void *context)
{
	LOG_INF("The discovery procedure failed (err %d)", err);
	bt_conn_disconnect(connection, BT_HCI_ERR_REMOTE_USER_TERM_CONN);
}

static struct bt_gatt_dm_cb discovery_cb = {
	.completed = discovery_completed_cb,
	.service_not_found = discovery_service_not_found_cb,
	.error_found = discovery_error_found_cb,
};

static void security_changed(struct bt_conn *conn, bt_security_t level, enum bt_security_err err)
{
	char addr[BT_ADDR_LE_STR_LEN];

	bt_addr_le_to_str(bt_conn_get_dst(conn), addr, sizeof(addr));

	if (err) {
		LOG_ERR("Security failed: %s level %u err %d %s", addr, level, err,
			bt_security_err_to_str(err));
		return;
	}

	LOG_INF("Security changed: %s level %u", addr, level);
	k_sem_give(&sem_security);
}

static bool le_param_req(struct bt_conn *conn, struct bt_le_conn_param *param)
{
	/* Ignore peer parameter preferences. */
	return false;
}

static void connected_cb(struct bt_conn *conn, uint8_t err)
{
	char addr[BT_ADDR_LE_STR_LEN];

	(void)bt_addr_le_to_str(bt_conn_get_dst(conn), addr, sizeof(addr));
	LOG_INF("Connected to %s (err 0x%02X)", addr, err);

	if (err) {
		bt_conn_unref(conn);
		connection = NULL;
	} else {
		connection = bt_conn_ref(conn);

		k_sem_give(&sem_connected);

		dk_set_led_on(CON_STATUS_LED);
	}
}

static void disconnected_cb(struct bt_conn *conn, uint8_t reason)
{
	LOG_INF("Disconnected (reason 0x%02X)", reason);

	bt_conn_unref(conn);
	connection = NULL;
	dk_set_led_off(CON_STATUS_LED);

	sys_reboot(SYS_REBOOT_COLD);
}

static void remote_capabilities_cb(struct bt_conn *conn,
				   uint8_t status,
				   struct bt_conn_le_cs_capabilities *params)
{
	ARG_UNUSED(conn);

	if (status == BT_HCI_ERR_SUCCESS) {
		LOG_INF("CS capability exchange completed (peer supports %u configurations).",
			params->num_config_supported);
		k_sem_give(&sem_remote_capabilities_obtained);
	} else {
		LOG_WRN("CS capability exchange failed. (HCI status 0x%02x)", status);
	}
}

static void config_create_cb(struct bt_conn *conn, uint8_t status,
			     struct bt_conn_le_cs_config *config)
{
	ARG_UNUSED(conn);

	cs_config_status = status;

	if (status == BT_HCI_ERR_SUCCESS) {
		uint8_t n_channels = 0;

		for (uint8_t ch = 0; ch < 80; ch++) {
			n_channels += BT_LE_CS_CHANNEL_BIT_GET(config->channel_map, ch) ? 1 : 0;
		}
		cs_config = *config;
		cs_config_n_channels = n_channels;
		cs_config_present = true;

		const char *mode_str[5] = {"Unused", "1 (RTT)", "2 (PBR)", "3 (RTT + PBR)",
					   "Invalid"};
		const char *role_str[3] = {"Initiator", "Reflector", "Invalid"};
		const char *rtt_type_str[8] = {
			"AA only",	 "32-bit sounding", "96-bit sounding", "32-bit random",
			"64-bit random", "96-bit random",   "128-bit random",  "Invalid"};
		const char *phy_str[4] = {"Invalid", "LE 1M PHY", "LE 2M PHY", "LE 2M 2BT PHY"};
		const char *chsel_type_str[3] = {"Algorithm #3b", "Algorithm #3c", "Invalid"};
		const char *ch3c_shape_str[3] = {"Hat shape", "X shape", "Invalid"};

		uint8_t mode_idx = config->mode > 0 && config->mode < 4 ? config->mode : 4;
		uint8_t role_idx = MIN(config->role, 2);
		uint8_t rtt_type_idx = MIN(config->rtt_type, 7);
		uint8_t phy_idx = config->cs_sync_phy > 0 && config->cs_sync_phy < 4
					  ? config->cs_sync_phy
					  : 0;
		uint8_t chsel_type_idx = MIN(config->channel_selection_type, 2);
		uint8_t ch3c_shape_idx = MIN(config->ch3c_shape, 2);

		LOG_INF("CS config creation complete.\n"
			" - id: %u\n"
			" - mode: %s\n"
			" - min_main_mode_steps: %u\n"
			" - max_main_mode_steps: %u\n"
			" - main_mode_repetition: %u\n"
			" - mode_0_steps: %u\n"
			" - role: %s\n"
			" - rtt_type: %s\n"
			" - cs_sync_phy: %s\n"
			" - channel_map_repetition: %u\n"
			" - channel_selection_type: %s\n"
			" - ch3c_shape: %s\n"
			" - ch3c_jump: %u\n"
			" - t_ip1_time_us: %u\n"
			" - t_ip2_time_us: %u\n"
			" - t_fcs_time_us: %u\n"
			" - t_pm_time_us: %u\n"
			" - channel_map: 0x%08X%08X%04X\n",
			config->id, mode_str[mode_idx],
			config->min_main_mode_steps, config->max_main_mode_steps,
			config->main_mode_repetition, config->mode_0_steps, role_str[role_idx],
			rtt_type_str[rtt_type_idx], phy_str[phy_idx],
			config->channel_map_repetition, chsel_type_str[chsel_type_idx],
			ch3c_shape_str[ch3c_shape_idx], config->ch3c_jump, config->t_ip1_time_us,
			config->t_ip2_time_us, config->t_fcs_time_us, config->t_pm_time_us,
			sys_get_le32(&config->channel_map[6]),
			sys_get_le32(&config->channel_map[2]),
			sys_get_le16(&config->channel_map[0]));

		k_sem_give(&sem_config_created);
	} else {
		LOG_WRN("CS config creation failed. (HCI status 0x%02x)", status);
		k_sem_give(&sem_config_created);
	}
}

static void config_removed_cb(struct bt_conn *conn, uint8_t config_id)
{
	ARG_UNUSED(conn);

	LOG_INF("CS config %u removed.", config_id);
	cs_config_present = false;
	k_sem_give(&sem_config_removed);
}

static void security_enable_cb(struct bt_conn *conn, uint8_t status)
{
	ARG_UNUSED(conn);

	if (status == BT_HCI_ERR_SUCCESS) {
		LOG_INF("CS security enabled.");
		k_sem_give(&sem_cs_security_enabled);
	} else {
		LOG_WRN("CS security enable failed. (HCI status 0x%02x)", status);
	}
}

static void procedure_enable_cb(struct bt_conn *conn,
				uint8_t status,
				struct bt_conn_le_cs_procedure_enable_complete *params)
{
	ARG_UNUSED(conn);

	if (status == BT_HCI_ERR_SUCCESS) {
		if (params->state == 1) {
			cs_selected_tx_power = params->selected_tx_power;
			LOG_INF("CS procedures enabled:\n"
				" - config ID: %u\n"
				" - antenna configuration index: %u\n"
				" - TX power: %d dbm\n"
				" - subevent length: %u us\n"
				" - subevents per event: %u\n"
				" - subevent interval: %u\n"
				" - event interval: %u\n"
				" - procedure interval: %u\n"
				" - procedure count: %u\n"
				" - maximum procedure length: %u",
				params->config_id, params->tone_antenna_config_selection,
				params->selected_tx_power, params->subevent_len,
				params->subevents_per_event, params->subevent_interval,
				params->event_interval, params->procedure_interval,
				params->procedure_count, params->max_procedure_len);
			k_sem_give(&sem_procedures_enabled);
		} else {
			LOG_INF("CS procedures disabled.");
			/* A procedure cut by the disable will never get its ranging data:
			 * release the local steps so that the next configuration starts clean.
			 * This callback runs in the same thread as subevent_result_cb.
			 */
			net_buf_simple_reset(&latest_local_steps);
			most_recent_local_ranging_counter = PROCEDURE_COUNTER_NONE;
			dropped_ranging_counter = PROCEDURE_COUNTER_NONE;
			k_sem_give(&sem_local_steps);
			k_sem_give(&sem_procedures_disabled);
		}
	} else {
		LOG_WRN("CS procedures enable/disable failed. (HCI status 0x%02x)", status);
	}
}

void ras_features_read_cb(struct bt_conn *conn, uint32_t feature_bits, int err)
{
	if (err) {
		LOG_WRN("Error while reading RAS feature bits (err %d)", err);
	} else {
		LOG_INF("Read RAS feature bits: 0x%x", feature_bits);
		ras_feature_bits = feature_bits;
	}

	k_sem_give(&sem_ras_features);
}

static void scan_filter_match(struct bt_scan_device_info *device_info,
			      struct bt_scan_filter_match *filter_match, bool connectable)
{
	char addr[BT_ADDR_LE_STR_LEN];

	bt_addr_le_to_str(device_info->recv_info->addr, addr, sizeof(addr));

	LOG_INF("Filters matched. Address: %s connectable: %d", addr, connectable);
}

static void scan_connecting_error(struct bt_scan_device_info *device_info)
{
	int err;

	LOG_INF("Connecting failed, restarting scanning");

	err = bt_scan_start(BT_SCAN_TYPE_SCAN_PASSIVE);
	if (err) {
		LOG_ERR("Failed to restart scanning (err %i)", err);
		return;
	}
}

static void scan_connecting(struct bt_scan_device_info *device_info, struct bt_conn *conn)
{
	LOG_INF("Connecting");
}

BT_SCAN_CB_INIT(scan_cb, scan_filter_match, NULL, scan_connecting_error, scan_connecting);

static int scan_init(struct bt_scan_init_param *p_param)
{
	int err;

	bt_scan_init(p_param);
	bt_scan_cb_register(&scan_cb);

	err = bt_scan_filter_add(BT_SCAN_FILTER_TYPE_UUID, BT_UUID_RANGING_SERVICE);
	if (err) {
		LOG_ERR("Scanning filters cannot be set (err %d)", err);
		return err;
	}

	err = bt_scan_filter_enable(BT_SCAN_UUID_FILTER, false);
	if (err) {
		LOG_ERR("Filters cannot be turned on (err %d)", err);
		return err;
	}

	return 0;
}

BT_CONN_CB_DEFINE(conn_cb) = {
	.connected = connected_cb,
	.disconnected = disconnected_cb,
	.le_param_req = le_param_req,
	.security_changed = security_changed,
	.le_cs_read_remote_capabilities_complete = remote_capabilities_cb,
	.le_cs_config_complete = config_create_cb,
	.le_cs_config_removed = config_removed_cb,
	.le_cs_security_enable_complete = security_enable_cb,
	.le_cs_procedure_enable_complete = procedure_enable_cb,
	.le_cs_subevent_data_available = subevent_result_cb,
};

static void cs_config_get(struct bt_le_cs_create_config_params *config_params, uint8_t mode)
{
	memset(config_params, 0, sizeof(struct bt_le_cs_create_config_params));
	config_params->id = CS_CONFIG_ID;
	config_params->mode = CS_CONFIG_MODE;
	config_params->min_main_mode_steps = 2;
	config_params->max_main_mode_steps = 5;
	config_params->main_mode_repetition = 0;
	config_params->mode_0_steps = NUM_MODE_0_STEPS;
	config_params->role = BT_CONN_LE_CS_ROLE_INITIATOR;
	config_params->rtt_type = BT_CONN_LE_CS_RTT_TYPE_AA_ONLY;
	config_params->cs_sync_phy = BT_CONN_LE_CS_SYNC_1M_PHY;
	config_params->channel_map_repetition = 1;
	config_params->channel_selection_type = BT_CONN_LE_CS_CHSEL_TYPE_3B;
	config_params->ch3c_shape = BT_CONN_LE_CS_CH3C_SHAPE_HAT;
	config_params->ch3c_jump = 2;

	/* Start from all valid channels, then keep keep_n out of every keep_of. */
	const struct channel_mode *m = &channel_modes[mode];
	uint8_t rank = 0;
	uint8_t kept = 0;

	bt_le_cs_set_valid_chmap_bits(config_params->channel_map);

	for (uint8_t ch = 0; ch < 80; ch++) {
		if (!BT_LE_CS_CHANNEL_BIT_GET(config_params->channel_map, ch)) {
			continue;
		}
		if ((rank % m->keep_of) < m->keep_n) {
			kept++;
		} else {
			BT_LE_CS_CHANNEL_BIT_SET_VAL(config_params->channel_map, ch, 0);
		}
		rank++;
	}

	if (kept != m->n_channels) {
		LOG_WRN("Mode %u: %u channels kept, %u expected", mode, kept, m->n_channels);
	}
}

/* Print a line that is never cut by a PROC line, nor cuts one. */
#define PRINT_LINE(...)                                                                            \
	do {                                                                                       \
		k_mutex_lock(&console_mutex, K_FOREVER);                                           \
		printk(__VA_ARGS__);                                                               \
		k_mutex_unlock(&console_mutex);                                                    \
	} while (0)

/* Light the LED of one mode (MODE_NONE: all off). */
static void mode_leds_show(uint8_t mode)
{
	for (uint8_t i = 0; i < NUM_CHANNEL_MODES; i++) {
		dk_set_led(channel_modes[i].led, i == mode);
	}
}

static void mode_leds_update(void)
{
	mode_leds_show(active_mode);
}

static int procedures_set(bool enable)
{
	struct bt_le_cs_procedure_enable_param params = {
		.config_id = CS_CONFIG_ID,
		.enable = enable ? BT_CONN_LE_CS_PROCEDURES_ENABLED
				 : BT_CONN_LE_CS_PROCEDURES_DISABLED,
	};
	struct k_sem *done = enable ? &sem_procedures_enabled : &sem_procedures_disabled;
	int err;

	k_sem_reset(done);

	err = bt_le_cs_procedure_enable(connection, &params);
	if (err) {
		return err;
	}

	return k_sem_take(done, K_SECONDS(5));
}

/* Create the CS configuration with the channel map of a mode, then set its
 * procedure parameters. Main thread only.
 */
static int cs_config_create(uint8_t mode)
{
	struct bt_le_cs_create_config_params config_params;
	int err;

	cs_config_get(&config_params, mode);

	k_sem_reset(&sem_config_created);
	cs_config_status = BT_HCI_ERR_UNSPECIFIED;

	err = bt_le_cs_create_config(connection, &config_params,
				     BT_LE_CS_CREATE_CONFIG_CONTEXT_LOCAL_AND_REMOTE);
	if (err) {
		return err;
	}

	err = k_sem_take(&sem_config_created, K_SECONDS(10));
	if (err) {
		return err;
	}

	if (cs_config_status != BT_HCI_ERR_SUCCESS) {
		return -EIO;
	}

	cs_config_mode = mode;

	cs_procedure_params.config_id = CS_CONFIG_ID;
	return bt_le_cs_set_procedure_parameters(connection, &cs_procedure_params);
}

static int cs_config_remove(void)
{
	int err;

	k_sem_reset(&sem_config_removed);
	cs_config_mode = MODE_NONE;

	err = bt_le_cs_remove_config(connection, CS_CONFIG_ID);
	if (err) {
		return err;
	}

	return k_sem_take(&sem_config_removed, K_SECONDS(10));
}

/* Switch the CS procedures to the requested mode, from the main thread. */
static void mode_apply(uint8_t mode)
{
	int err;

	if (mode == active_mode) {
		return;
	}

	if (mode >= NUM_CHANNEL_MODES) {
		LOG_WRN("Mode %u not available", mode);
		mode_leds_update();
		return;
	}

	if (active_mode != MODE_NONE) {
		err = procedures_set(false);
		if (err) {
			LOG_ERR("Failed to disable CS procedures (err %d)", err);
			mode_leds_update();
			return;
		}
		active_mode = MODE_NONE;
	}

	if (cs_config_present && cs_config_mode != mode) {
		err = cs_config_remove();
		if (err) {
			LOG_ERR("Failed to remove CS config (err %d)", err);
			goto failed;
		}
	}

	if (!cs_config_present) {
		err = cs_config_create(mode);
		if (err) {
			LOG_ERR("Failed to create CS config for mode %u (err %d)", mode, err);
			goto failed;
		}
	}

	err = procedures_set(true);
	if (err) {
		LOG_ERR("Failed to enable CS procedures of mode %u (err %d)", mode, err);
		goto failed;
	}

	active_mode = mode;
	mode_leds_update();
	PRINT_LINE("MODE;%u;%u;%u\n", k_uptime_get_32(), mode, cs_config_n_channels);
	return;

failed:
	/* All mode LEDs off: press a mode button again to retry. */
	mode_leds_update();
}

static void button_handler(uint32_t button_state, uint32_t has_changed)
{
	uint32_t pressed = button_state & has_changed;

	for (uint8_t i = 0; i < NUM_CHANNEL_MODES; i++) {
		if (pressed & channel_modes[i].button_msk) {
			atomic_set(&requested_mode, i);
			/* Show the selection at once, also before the CS setup is done:
			 * the main thread applies it when the procedures can be switched.
			 */
			mode_leds_show(i);
			k_sem_give(&sem_mode_request);
		}
	}

	if (pressed & MARKER_BUTTON_MSK) {
		/* Printed by the main thread: the system work queue must not wait for the
		 * console while a PROC line is being printed.
		 */
		atomic_inc(&marker_requests);
		k_sem_give(&sem_mode_request);
	}
}

int main(void)
{
	int err;

	LOG_INF("Starting Channel Sounding Initiator Sample");

	if (IS_ENABLED(CONFIG_SAMPLE_RAS_INITIATOR_PROCEDURE_LINE)) {
		printk("PROC;counter;uptime_ms;tx_dbm;rssi_init_dbm;rssi_refl_dbm;"
		       "n_rssi_init;n_rssi_refl;ifft_m;phase_slope_m;rtt_m;de_quality;"
		       "tone_quality;n_tones;n_tones_lost;mode;n_channels;"
		       "[channel,antenna,qi_init,qi_refl,I_init,Q_init,I_refl,Q_refl]*n_tones\n");
	}
	printk("MODE;uptime_ms;mode;n_channels\n");
	printk("MARK;uptime_ms;count\n");

	err = dk_leds_init();
	if (err) {
		LOG_ERR("LEDs init failed (err %d)", err);
	}
	mode_leds_show(INITIAL_MODE);

	err = dk_buttons_init(button_handler);
	if (err) {
		LOG_ERR("Buttons init failed (err %d)", err);
	}

	err = bt_enable(NULL);
	if (err) {
		LOG_ERR("Bluetooth init failed (err %d)", err);
		return 0;
	}

	struct bt_scan_init_param scan_params = {
		.scan_param = NULL,
		.conn_param = BT_LE_CONN_PARAM(0x10, 0x10, 0, BT_GAP_MS_TO_CONN_TIMEOUT(4000)),
		.connect_if_match = 1
	};

	err = scan_init(&scan_params);
	if (err) {
		LOG_ERR("Scan init failed (err %d)", err);
		return 0;
	}

	err = bt_scan_start(BT_SCAN_TYPE_SCAN_PASSIVE);
	if (err) {
		LOG_ERR("Scanning failed to start (err %i)", err);
		return 0;
	}

	LOG_INF("Scanning for the reflector");

	k_sem_take(&sem_connected, K_FOREVER);

	err = bt_conn_set_security(connection, BT_SECURITY_L2);
	if (err) {
		LOG_ERR("Failed to encrypt connection (err %d)", err);
		return 0;
	}

	k_sem_take(&sem_security, K_FOREVER);

	static struct bt_gatt_exchange_params mtu_exchange_params = {.func = mtu_exchange_cb};

	bt_gatt_exchange_mtu(connection, &mtu_exchange_params);

	k_sem_take(&sem_mtu_exchange_done, K_FOREVER);

	err = bt_gatt_dm_start(connection, BT_UUID_RANGING_SERVICE, &discovery_cb, NULL);
	if (err) {
		LOG_ERR("Discovery failed (err %d)", err);
		return 0;
	}

	k_sem_take(&sem_discovery_done, K_FOREVER);

	const struct bt_le_cs_set_default_settings_param default_settings = {
		.enable_initiator_role = true,
		.enable_reflector_role = false,
		.cs_sync_antenna_selection = BT_LE_CS_ANTENNA_SELECTION_OPT_REPETITIVE,
		.max_tx_power = BT_HCI_OP_LE_CS_MAX_MAX_TX_POWER,
	};

	err = bt_le_cs_set_default_settings(connection, &default_settings);
	if (err) {
		LOG_ERR("Failed to configure default CS settings (err %d)", err);
		return 0;
	}

	err = bt_ras_rreq_read_features(connection, ras_features_read_cb);
	if (err) {
		LOG_ERR("Could not get RAS features from peer (err %d)", err);
		return 0;
	}

	k_sem_take(&sem_ras_features, K_FOREVER);

	const bool realtime_rd = ras_feature_bits & RAS_FEAT_REALTIME_RD;

	if (realtime_rd) {
		err = bt_ras_rreq_realtime_rd_subscribe(connection,
							&latest_peer_steps,
							ranging_data_cb);
		if (err) {
			LOG_ERR("RAS RREQ Real-time ranging data subscribe failed (err %d)", err);
			return 0;
		}
	} else {
		err = bt_ras_rreq_rd_overwritten_subscribe(connection, ranging_data_overwritten_cb);
		if (err) {
			LOG_ERR("RAS RREQ ranging data overwritten subscribe failed (err %d)", err);
			return 0;
		}

		err = bt_ras_rreq_rd_ready_subscribe(connection, ranging_data_ready_cb);
		if (err) {
			LOG_ERR("RAS RREQ ranging data ready subscribe failed (err %d)", err);
			return 0;
		}

		err = bt_ras_rreq_on_demand_rd_subscribe(connection);
		if (err) {
			LOG_ERR("RAS RREQ On-demand ranging data subscribe failed (err %d)", err);
			return 0;
		}

		err = bt_ras_rreq_cp_subscribe(connection);
		if (err) {
			LOG_ERR("RAS RREQ CP subscribe failed (err %d)", err);
			return 0;
		}
	}

	err = bt_le_cs_read_remote_supported_capabilities(connection);
	if (err) {
		LOG_ERR("Failed to exchange CS capabilities (err %d)", err);
		return 0;
	}

	k_sem_take(&sem_remote_capabilities_obtained, K_FOREVER);

	/* scale factor of conn_interval units to proc_interval units is 1.25/0.625 = 2 */
	const uint16_t acl_interval_in_proc_interval_units =
		scan_params.conn_param->interval_max * 2;
	uint16_t desired_procedure_interval = realtime_rd ? 5 : 10;
	uint16_t desired_max_procedure_length =
		acl_interval_in_proc_interval_units * (desired_procedure_interval - 1);

	cs_procedure_params = (struct bt_le_cs_set_procedure_parameters_param){
		.config_id = CS_CONFIG_ID,
		.max_procedure_len = desired_max_procedure_length,
		.min_procedure_interval = desired_procedure_interval,
		.max_procedure_interval = desired_procedure_interval,
		.max_procedure_count = 0,
		.min_subevent_len = 16000,
		.max_subevent_len = 16000,
		.tone_antenna_config_selection = BT_LE_CS_TONE_ANTENNA_CONFIGURATION_A1_B1,
		.phy = BT_LE_CS_PROCEDURE_PHY_2M,
		.tx_power_delta = 0x80,
		.preferred_peer_antenna = BT_LE_CS_PROCEDURE_PREFERRED_PEER_ANTENNA_1,
		.snr_control_initiator = BT_LE_CS_SNR_CONTROL_NOT_USED,
		.snr_control_reflector = BT_LE_CS_SNR_CONTROL_NOT_USED,
	};

	/* Start with the mode chosen with the buttons during the setup, if any. */
	uint8_t first_mode = (uint8_t)atomic_get(&requested_mode);

	if (first_mode >= NUM_CHANNEL_MODES) {
		first_mode = INITIAL_MODE;
	}

	/* CS security needs a configuration: create the first one before enabling it. */
	struct bt_le_cs_create_config_params config_params;

	cs_config_get(&config_params, first_mode);

	err = bt_le_cs_create_config(connection, &config_params,
				     BT_LE_CS_CREATE_CONFIG_CONTEXT_LOCAL_AND_REMOTE);
	if (err) {
		LOG_ERR("Failed to create CS config (err %d)", err);
		return 0;
	}

	k_sem_take(&sem_config_created, K_FOREVER);

	if (!cs_config_present) {
		LOG_ERR("Initial CS configuration not created");
		return 0;
	}
	cs_config_mode = first_mode;

	err = bt_le_cs_security_enable(connection);
	if (err) {
		LOG_ERR("Failed to start CS Security (err %d)", err);
		return 0;
	}

	k_sem_take(&sem_cs_security_enabled, K_FOREVER);

	err = bt_le_cs_set_procedure_parameters(connection, &cs_procedure_params);
	if (err) {
		LOG_ERR("Failed to set procedure parameters (err %d)", err);
		return 0;
	}

	mode_apply(first_mode);
	if (active_mode == MODE_NONE) {
		return 0;
	}

	while (true) {
		k_sem_take(&sem_mode_request, K_FOREVER);

		while (atomic_get(&marker_requests) > 0) {
			atomic_dec(&marker_requests);
			marker_count++;
			PRINT_LINE("MARK;%u;%u\n", k_uptime_get_32(), marker_count);
		}

		mode_apply((uint8_t)atomic_get(&requested_mode));
	}

	return 0;
}
