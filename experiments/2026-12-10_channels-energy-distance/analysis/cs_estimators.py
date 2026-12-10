"""Distance estimators used by this experiment, copied verbatim from projet_thomas/xiao_analyse/xiao_cs.py
(outside this repository) so that the analysis is self-contained.

- nordic(): exact Python port of Nordic cs_de (IFFT 512 points, phase slope), validated against the
  firmware output for 36, 54 and 72 channels;
- channel_response(), est_slope(), est_fft(): estimators of the paper reproduction (Wieme et al. 2025).
"""
import numpy as np

C0, F0_MHZ, N_CH = 299_792_458.0, 2402, 80
CS_DE_NUM_CH, CH_OFFSET = 75, 2           # channels 2..76 (cs_de.h, app_config.h)


def nordic_tones(steps):
    """cs_processing.c : seules les tonalités HIGH (qualité 0) des deux côtés ; moyenne arithmétique
    des I/Q par canal, puis H = IQ_local * IQ_remote (cs_de_combined_iq_calculate)."""
    s = steps[(steps[:, 0] == 0) & (steps[:, 1] == 0)]
    idx = s[:, 2] - CH_OFFSET
    n = np.bincount(idx, minlength=CS_DE_NUM_CH)[:CS_DE_NUM_CH]
    il, ql, ir, qr = (np.bincount(idx, weights=s[:, c], minlength=CS_DE_NUM_CH)[:CS_DE_NUM_CH] / np.maximum(n, 1)
                      for c in (4, 5, 6, 7))
    h = (il * ir - ql * qr) + 1j * (il * qr + ir * ql)
    return np.where(n > 0, h, 0), n


def nordic_phase_slope(h):
    """cs_de_phase_slope : angle de la somme des produits de canaux voisins (pondérée par l'amplitude)."""
    s = np.sum(h[1:] * np.conj(h[:-1]))
    d = -C0 * np.angle(s) / (4 * np.pi * 1e6)
    return d if d >= 0 else np.nan


def nordic_ifft(h, nfft=512):
    """cs_de_ifft : |IFFT| sur nfft points, recherche d'un pic plus proche (> max/2,5), compensation
    par le zéro de gauche, interpolation parabolique. Portage ligne à ligne."""
    N = nfft
    x = np.zeros(N, complex); x[:CS_DE_NUM_CH] = h
    mag = np.abs(np.fft.fft(np.conj(x))) / N
    mi = int(np.argmax(mag)); mx = mag[mi]
    nw, nn, first, found, pk = N - 2, N - 1, False, False, mi
    while nw != mi and not found:
        if mag[nn] < mag[nw]:
            if 2.5 * mag[nw] > mx and first:
                pk, found = nw, True
        else:
            first = True
        nw, nn = nn, (nn + 1) % N
    npn = (N + CS_DE_NUM_CH - 1) // CS_DE_NUM_CH
    if pk < N - 2:
        ln = pk
        while True:
            nx = N - 1 if ln == 0 else ln - 1
            if (mag[ln] * 2 > mag[pk] or mag[ln] > 1.10 * mag[nx]) and mag[ln] * 10 > mag[pk] and nx != pk:
                ln = nx
            else:
                break
        if ((N + pk - ln) if ln > pk else (pk - ln)) > npn:
            if ln > pk:
                pk = (ln + npn - N) if (ln + npn - N) > 0 else pk
            else:
                pk = ln + npn
    pr = mag[pk]; e = mag[pk - 1] if pk else mag[N - 1]; l = mag[pk + 1] if pk != N - 1 else mag[0]
    t = (l - e) / (4 * pr - 2 * (e + l)) if (pr >= e and pr >= l) else 0.0
    d = (pk + t) * C0 / (2 * N * 1e6)
    return np.nan if (pk >= N - 2 or d < 0) else d


def nordic(steps, nfft=512):
    """(ifft, phase_slope, tone_quality_ok) comme le firmware (CONFIG_BT_CS_DE_512_NFFT)."""
    h, n = nordic_tones(steps)
    if (n >= 1).sum() < 15:                  # TONE_QI_OK_TONE_COUNT_THRESHOLD
        return np.nan, np.nan, False
    return nordic_ifft(h, nfft), nordic_phase_slope(h), True


# ============================================================== estimateurs du papier
def channel_response(steps):
    ch = steps[:, 2]
    h = (steps[:, 4] + 1j * steps[:, 5]) * (steps[:, 6] + 1j * steps[:, 7])
    h = h / (np.abs(h) + 1e-12)
    n = np.bincount(ch, minlength=N_CH)
    g = np.bincount(ch, weights=h.real, minlength=N_CH) + 1j * np.bincount(ch, weights=h.imag, minlength=N_CH)
    return np.where(n > 0, g / np.maximum(n, 1), 0), n > 0


def channel_step(mask):
    ks = np.where(mask)[0]
    return int(np.gcd.reduce(np.diff(ks))) if len(ks) > 1 else 1


def unwrapped_phase(g, mask):
    ks = np.where(mask)[0]
    step = channel_step(mask)
    pairs = ks[np.isin(ks + step, ks)]
    if len(pairs) == 0:
        # aucun couple de canaux à l'écart `step` (ex. un canal sur deux de part et d'autre du trou 23-25 :
        # pgcd = 1 mais aucun canal adjacent) : on prend l'écart le plus fréquent pour la pente initiale
        step = int(np.bincount(np.diff(ks)).argmax())
        pairs = ks[np.isin(ks + step, ks)]
    s0 = np.angle(np.sum(g[pairs + step] * np.conj(g[pairs]))) / step
    return ks, s0 * ks + np.unwrap(np.angle(g[ks] * np.exp(-1j * s0 * ks)))


def est_slope(g, mask):
    if mask.sum() < 3: return np.nan
    ks, ph = unwrapped_phase(g, mask)
    return -np.polyfit((F0_MHZ + ks) * 1e6, ph, 1)[0] * C0 / (4 * np.pi)


NFFT = 4096
D_FFT = np.arange(NFFT) / (NFFT * 1e6) * C0 / 2


def est_fft(g, mask):
    if mask.sum() < 3: return np.nan
    p = np.abs(np.fft.ifft(g, NFFT))
    keep = D_FFT < C0 / (2 * channel_step(mask) * 1e6) * 0.98
    return D_FFT[keep][int(np.argmax(p[keep]))]


