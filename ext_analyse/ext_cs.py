"""Outils communs aux notebooks d'analyse des mesures extérieures nRF54L15 DK (72 / 64 / 36 canaux).

Firmware : ``channelsounding/ras_initiator`` (exemple Nordic ras_initiator, NCS v3.4.1, sortie CSV des I/Q).
Chaque log contient :

- une ligne ``qi;qr;canal;antenne;I_init;Q_init;I_refl;Q_refl`` par tonalité de mode 2 (pas de mode 0) ;
- ``I: Latest distance estimates on antenna path 0: ifft: .., phase_slope: .. [, rtt: ..] meters`` :
  médiane glissante sur 9 procédures (``DE_SLIDING_WINDOW_SIZE``) des estimations ``cs_de`` ;
- pour les fichiers « with_time_ref », un horodatage PC ``HH:MM:SS:mmm -> `` en tête de ligne.

Les logs mélangent ``printk`` (tonalités) et ``LOG_INF`` (estimations, différé) : des lignes sont coupées.
Seules les lignes intactes sont gardées, et une procédure n'est retenue que si elle contient exactement
une tonalité pour chacun des canaux de la configuration.

Le portage Python de ``cs_de`` et les estimateurs du papier viennent de ``xiao_analyse/xiao_cs.py``.
"""
import os
import re
import sys
import glob

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)                                                   # projet_thomas/
sys.path.insert(0, os.path.join(ROOT, 'xiao_analyse'))
import xiao_cs as xc                                                           # noqa: E402

RAW_DIR = os.path.join(ROOT, 'data_wieme25performance', 'our_raw_data_exterior')
CSV_DIR = os.path.join(HERE, 'csv')
CACHE_DIR = os.path.join(HERE, 'cache')
RES_DIR = os.path.join(HERE, 'resultats')
WIEME_DIR, WIEME_DATA = xc.WIEME_DIR, xc.WIEME_DATA

CONFIGS = ['72ch', '64ch', '36ch']
N_CH_CFG = {'72ch': 72, '64ch': 64, '36ch': 36}
STEPS_CFG = {'72ch': 75, '64ch': 67, '36ch': 39}          # 3 steps de mode 0 + 1 step de mode 2 par canal
CFG_COL = {'72ch': 'tab:blue', '64ch': 'tab:green', '36ch': 'tab:red'}
VALID = [c for c in range(2, 77) if c not in (23, 24, 25)]   # 72 canaux CS autorisés

_TS = re.compile(r'^(\d\d):(\d\d):(\d\d):(\d{3}) -> ')
_TONE = re.compile(r'^([0-3]);([0-3]);(\d{1,2});(\d);(-?\d{1,4});(-?\d{1,4});(-?\d{1,4});(-?\d{1,4})$')
_TONE_TAIL = re.compile(r'([0-3]);([0-3]);(\d{1,2});(\d);(-?\d{1,4});(-?\d{1,4});(-?\d{1,4});(-?\d{1,4})$')
_EST = re.compile(r'Latest distance estimates on antenna path (\d): ifft: (-?[\d.]+|nan), '
                  r'phase_slope: (-?[\d.]+|nan)(?:, rtt: (-?[\d.]+|nan))? meters')
_NAME = re.compile(r'(?:(\d+(?:\.\d+)?)m )?(\d+)ch')


# ============================================================== inventaire
def raw_files():
    """Liste des logs : DataFrame (fichier, config, distance_m, time_ref)."""
    rows = []
    for p in sorted(glob.glob(os.path.join(RAW_DIR, '*'))):
        b = os.path.basename(p)
        m = _NAME.search(b)
        if not m:
            continue
        rows.append(dict(fichier=b, chemin=p, config=f'{m[2]}ch',
                         distance_m=float(m[1]) if m[1] else np.nan, time_ref='with_time_ref' in b))
    return pd.DataFrame(rows)


# ============================================================== lecture
def parse_log(path, n_ch, gap_ms=40):
    """Retourne (procs, ests, stats).

    procs : liste de dict(t_ms, tones (n, 8)) — procédures complètes (une tonalité par canal) ;
            t_ms = horodatage PC de la première tonalité (NaN sans horodatage) ;
    ests  : DataFrame des estimations « Latest distance estimates » intactes (médiane sur 9) ;
    stats : compteurs.
    """
    tones, text = [], []
    st = dict(lignes=0, tonalites=0, tonalites_recollees=0, lignes_rejetees=0, estimations=0)
    with open(path, errors='replace') as fh:
        for line in fh:
            st['lignes'] += 1
            line = line.rstrip('\r\n')
            t = np.nan
            m = _TS.match(line)
            if m:
                t = ((int(m[1]) * 60 + int(m[2])) * 60 + int(m[3])) * 1000 + int(m[4])
                line = line[m.end():]
            body = line.strip()
            mt = _TONE.match(body)
            if mt:
                v = [int(x) for x in mt.groups()]
                if v[2] in VALID and v[3] == 0:
                    tones.append((t, v)); st['tonalites'] += 1
                    continue
            # tonalité collée derrière un morceau de LOG_INF (« ...ifft: 2.930;0;35;0;-44;179;-118;-102 »)
            mt = _TONE_TAIL.search(body)
            if mt and re.search(r'[A-Za-z:]', body[:mt.start()]):
                v = [int(x) for x in mt.groups()]
                if v[2] in VALID and v[3] == 0:
                    tones.append((t, v)); st['tonalites_recollees'] += 1
                    text.append((t, body[:mt.start()]))
                    continue
            if body:
                if not re.search(r'[A-Za-z]', body):
                    st['lignes_rejetees'] += 1             # morceau de tonalité coupée
                text.append((t, body))
    # estimations : on recolle les morceaux de texte (les LOG_INF sont coupés par les printk)
    stream = ''.join(b for _, b in text)
    stream = re.sub(r'Nb steps reported \d+ ?', '', stream)
    ests = [dict(ifft=float(me[2]), phase_slope=float(me[3]), rtt=float(me[4]) if me[4] else np.nan)
            for me in _EST.finditer(stream)]
    st['estimations'] = len(ests)
    # découpage en procédures : nouveau bloc si un canal se répète ou si le flux s'interrompt longtemps
    procs, cur, chs, t0, tl = [], [], set(), np.nan, np.nan
    incompletes = 0

    def close():
        nonlocal incompletes
        if cur:
            if len(cur) == n_ch:
                procs.append(dict(t_ms=t0, tones=np.array(cur, dtype=np.int64)))
            else:
                incompletes += 1

    for t, v in tones:
        if v is None:
            continue
        if v[2] in chs or (np.isfinite(t) and np.isfinite(tl) and t - tl > gap_ms):
            close(); cur, chs, t0 = [], set(), t
        if not cur:
            t0 = t
        cur.append(v); chs.add(v[2]); tl = t
    close()
    st.update(procedures_completes=len(procs), blocs_incomplets=incompletes)
    return procs, pd.DataFrame(ests), st


def fname(d):
    return f'{d:g}_meter.csv'


# ============================================================== portage cs_de et médiane glissante
def nordic_per_procedure(procs):
    rows = []
    for i, p in enumerate(procs):
        ni, ns, ok = xc.nordic(p['tones'])
        rows.append(dict(procedure=i, t_ms=p['t_ms'], ifft=ni, phase_slope=ns, tone_ok=ok))
    return pd.DataFrame(rows)


def median9(x):
    """Médiane glissante sur 9 valeurs finies (get_distance du firmware, fenêtre qui se remplit au début)."""
    x = np.asarray(x, float)
    out = np.full(len(x), np.nan)
    for i in range(len(x)):
        w = x[max(0, i - 8):i + 1]
        w = w[np.isfinite(w)]
        if len(w):
            out[i] = np.median(w)
    return out


# ============================================================== chargement global
def load_all():
    """Parse tous les logs. Retourne (inventaire, procédures par fichier, estimations Nordic par procédure,
    estimations firmware médiane-9)."""
    inv = raw_files()
    P, E, M, bil = {}, [], [], []
    for _, r in inv.iterrows():
        procs, ests, st = parse_log(r.chemin, N_CH_CFG[r.config])
        P[r.fichier] = procs
        e = nordic_per_procedure(procs).assign(fichier=r.fichier, config=r.config, distance_m=r.distance_m)
        e['ifft_med9'] = median9(e['ifft']); e['phase_slope_med9'] = median9(e['phase_slope'])
        E.append(e)
        M.append(ests.assign(fichier=r.fichier, config=r.config, distance_m=r.distance_m))
        bil.append(dict(fichier=r.fichier, config=r.config, distance_m=r.distance_m, **st))
    return pd.DataFrame(bil), P, pd.concat(E, ignore_index=True), pd.concat(M, ignore_index=True)


# ============================================================== export au format Wieme
def export_csv(P, inv):
    """Écrit csv/<config>/outdoor/<d>_meter.csv : une procédure complète par ligne, steps
    « qi;qr;canal;ap;I_init;Q_init;I_refl;Q_refl » séparés par des virgules (format du jeu belge, dossier outdoor),
    et csv/<config>/outdoor_mapping.csv (filename, distance(mm)).
    Le fichier 36ch « with_time_ref » (distance non indiquée) n'est pas exporté ; le 64ch « with_time_ref » est
    la seule source à 2 m en 64 canaux."""
    rows = []
    for (cfg, d), g in inv[np.isfinite(inv.distance_m)].groupby(['config', 'distance_m']):
        rel = f'outdoor/{fname(d)}'
        out = os.path.join(CSV_DIR, cfg, rel)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        n = 0
        with open(out, 'w') as fh:
            for f in sorted(g.fichier):
                for p in P[f]:
                    fh.write(','.join(';'.join(map(str, s)) for s in p['tones']) + '\n'); n += 1
        rows.append(dict(config=cfg, filename=rel, **{'distance(mm)': int(round(d * 1000))},
                         procedures=n, sources=' + '.join(sorted(g.fichier))))
    df = pd.DataFrame(rows)
    for cfg, g in df.groupby('config'):
        g[['filename', 'distance(mm)']].to_csv(os.path.join(CSV_DIR, cfg, 'outdoor_mapping.csv'), index=False)
    return df


def our_truth(cfg):
    t = pd.read_csv(os.path.join(CSV_DIR, cfg, 'outdoor_mapping.csv'))
    return dict(zip(t['filename'], t['distance(mm)'] / 1000))


def our_files(cfg):
    return sorted(our_truth(cfg), key=lambda f: float(f.split('/')[1].split('_')[0]))


# ============================================================== estimations (Nordic + papier) avec cache
def _job_sub(args):
    """Procédures Wieme : 1re tonalité de chaque canal, puis restriction à un jeu de canaux (ou tout garder)."""
    base, rel, chans, first = args
    rows = []
    for i, s in enumerate(xc.read_procedures(os.path.join(base, rel))):
        if first:
            s = xc.first_per_channel(s)
        if chans is not None:
            s = xc.keep_channels(s, chans)
        rows.append(dict(fichier=rel, procedure=i, **xc._estimate(s)))
    return rows


def estimate(base, files, name, chans=None, first=False, truth=None):
    from multiprocessing import Pool
    os.makedirs(CACHE_DIR, exist_ok=True)
    cache = os.path.join(CACHE_DIR, f'{name}.csv')
    if os.path.exists(cache):
        df = pd.read_csv(cache)
    else:
        with Pool(os.cpu_count()) as pool:
            parts = pool.map(_job_sub, [(base, f, chans, first) for f in files])
        df = pd.DataFrame([r for p in parts for r in p])
        df.to_csv(cache, index=False)
    if truth is not None:
        df['verite'] = df['fichier'].map(truth)
        for m in xc.METHODS + xc.NORDIC:
            df[f'e_{m}'] = df[m] - df['verite']          # erreur signée
    return df


CH64 = [c for c in VALID if c not in (9, 17, 33, 41, 49, 57, 65, 73)]   # configuration 64 canaux des mesures
CH36 = VALID[::2]                                                      # un canal valide sur deux (firmware)
CHANS = {'72ch': VALID, '64ch': CH64, '36ch': CH36}
WIEME_OUT_D = [1, 2, 5, 10, 15, 20]


def wieme_outdoor(cfg=None, first=True):
    """Jeu belge extérieur aux mêmes distances. cfg=None et first=False : les 159 tonalités brutes."""
    files = [f'outdoor/{d}_meter.csv' for d in WIEME_OUT_D]
    name = f'wieme_out_{cfg or "all"}_{"first" if first else "full"}'
    return estimate(WIEME_DATA, files, name, CHANS.get(cfg), first, truth=xc.wieme_truth())


def ours(cfg):
    return estimate(os.path.join(CSV_DIR, cfg), our_files(cfg), f'ext_{cfg}', truth=our_truth(cfg))


def ours_emulated(cfg):
    """Données 72 canaux réduites aux canaux de la configuration `cfg` (même session, même canal radio)."""
    return estimate(os.path.join(CSV_DIR, '72ch'), our_files('72ch'), f'ext_72ch_as_{cfg}',
                    CHANS[cfg], truth=our_truth('72ch'))


# ============================================================== analyse temporelle (fichiers with_time_ref)
_LOCAL = re.compile(r'local: ?(\d+)\)')
_ABORT = re.compile(r'ranging counter (\d+) were aborted')


def timing(path, gap_ms=40):
    """Événements horodatés d'un fichier « with_time_ref ».

    blocs   : un bloc = une rafale de tonalités imprimées pour une procédure (complète ou non) :
              t_debut, t_fin (ms, horloge PC), n_tonalites ;
    nb_steps: horodatages des lignes « Nb steps reported » (fin locale d'un sous-événement) ;
    compteurs: (t_ms, compteur local) lus dans les messages « ... (peer: x, local: y) » ;
    messages: comptage des messages de perte (Dropped subevent / Ranging data dropped / aborted).
    """
    blocs, nb, cnt = [], [], []
    msg = dict(dropped_subevent=0, ranging_data_dropped=0, aborted=0)
    cur = None
    with open(path, errors='replace') as fh:
        for line in fh:
            m = _TS.match(line)
            if not m:
                continue
            t = ((int(m[1]) * 60 + int(m[2])) * 60 + int(m[3])) * 1000 + int(m[4])
            body = line[m.end():].strip()
            if 'Nb steps reported' in body:
                nb.append(t)
            if 'Dropped subevent' in body:
                msg['dropped_subevent'] += 1
            if 'Ranging data dropped' in body:
                msg['ranging_data_dropped'] += 1
                mm = _LOCAL.search(body)
                if mm:
                    cnt.append((t, int(mm[1])))
            if 'were aborted' in body:
                msg['aborted'] += 1
            mt = _TONE.match(body) or _TONE_TAIL.search(body)
            if mt and int(mt[3]) in VALID:
                ch = int(mt[3])
                if cur is None or ch in cur['chs'] or t - cur['t_fin'] > gap_ms:
                    if cur is not None:
                        blocs.append(cur)
                    cur = dict(t_debut=t, t_fin=t, chs=set())
                cur['chs'].add(ch); cur['t_fin'] = t
    if cur is not None:
        blocs.append(cur)
    b = pd.DataFrame([dict(t_debut=x['t_debut'], t_fin=x['t_fin'], n_tonalites=len(x['chs'])) for x in blocs])
    return b, np.array(nb), pd.DataFrame(cnt, columns=['t_ms', 'compteur']), msg


# ============================================================== sous-ensembles de canaux (émulation sur les 72 canaux)
def subsets():
    """{clé: (libellé, canaux)} : décimation (on garde toute la bande) et blocs centraux du papier (Tab. 1)."""
    V = VALID
    s = {'d72': ('72 canaux (tous)', V),
         'd64': ('64 canaux (−1 sur 8, config. mesurée)', CH64),
         'd48': ('48 canaux (2 sur 3)', [c for i, c in enumerate(V) if i % 3 != 2]),
         'd36': ('36 canaux (1 sur 2, config. mesurée)', CH36),
         'd24': ('24 canaux (1 sur 3)', V[::3]),
         'd18': ('18 canaux (1 sur 4)', V[::4]),
         'd12': ('12 canaux (1 sur 6)', V[::6])}
    for n in (50, 40, 30, 20):
        s[f'c{n}'] = (f'{n} canaux contigus au centre (Tab. 1)', xc.wieme_channels(f'{n}_center'))
    return s


def ours_subset(key):
    return estimate(os.path.join(CSV_DIR, '72ch'), our_files('72ch'), f'sub_ours_{key}', subsets()[key][1],
                    truth=our_truth('72ch'))


def wieme_subset(key):
    files = [f'outdoor/{d}_meter.csv' for d in WIEME_OUT_D]
    return estimate(WIEME_DATA, files, f'sub_wieme_{key}', subsets()[key][1], first=True, truth=xc.wieme_truth())


def wieme_indoor_subset(key):
    """Jeu belge intérieur (distance/LOS, multitrajet) réduit à un sous-ensemble de canaux (1re tonalité par canal)."""
    gt = xc.wieme_truth()
    files = sorted(f for f in gt if f.startswith('distance/LOS/'))
    return estimate(WIEME_DATA, files, f'sub_wieme_in_{key}', subsets()[key][1], first=True, truth=gt)


# ============================================================== 160 steps contre 75 (question 5)
def nordic_h_average(steps, nfft=512):
    """Variante de cs_de : H = IQ_init·IQ_refl calculé tonalité par tonalité, PUIS moyenné par canal.
    (Le firmware moyenne séparément les I/Q locaux et distants avant le produit.)"""
    s = steps[(steps[:, 0] == 0) & (steps[:, 1] == 0)]
    idx = s[:, 2] - xc.CH_OFFSET
    h = (s[:, 4] + 1j * s[:, 5]) * (s[:, 6] + 1j * s[:, 7])
    n = np.bincount(idx, minlength=xc.CS_DE_NUM_CH)[:xc.CS_DE_NUM_CH]
    H = (np.bincount(idx, weights=h.real, minlength=xc.CS_DE_NUM_CH)[:xc.CS_DE_NUM_CH]
         + 1j * np.bincount(idx, weights=h.imag, minlength=xc.CS_DE_NUM_CH)[:xc.CS_DE_NUM_CH]) / np.maximum(n, 1)
    if (n >= 1).sum() < 15:
        return np.nan, np.nan
    return xc.nordic_ifft(H, nfft), xc.nordic_phase_slope(H)


def _job_rep(args):
    base, rel, variant = args
    rows = []
    procs = xc.read_procedures(os.path.join(base, rel))
    if variant == 'paires':                      # deux procédures successives fusionnées (2 × 72 tonalités)
        procs = [np.vstack([procs[i], procs[i + 1]]) for i in range(0, len(procs) - 1, 2)]
    for i, s in enumerate(procs):
        if variant == 'first72':
            s = xc.first_per_channel(s)
        hi, hs = nordic_h_average(s)
        rows.append(dict(fichier=rel, procedure=i, **xc._estimate(s),
                         **{'Nordic IFFT (moy. H)': hi, 'Nordic phase slope (moy. H)': hs}))
    return rows


def repetitions(dataset, variant):
    """dataset ∈ {'wieme_out', 'wieme_in', 'ours72'} ; variant ∈ {'full', 'first72', 'single', 'paires'}."""
    from multiprocessing import Pool
    gt = xc.wieme_truth()
    if dataset == 'wieme_out':
        base, files = WIEME_DATA, [f'outdoor/{d}_meter.csv' for d in WIEME_OUT_D]
    elif dataset == 'wieme_in':
        base, files = WIEME_DATA, sorted(f for f in gt if f.startswith('distance/LOS/'))
    else:
        base, files, gt = os.path.join(CSV_DIR, '72ch'), our_files('72ch'), our_truth('72ch')
    os.makedirs(CACHE_DIR, exist_ok=True)
    cache = os.path.join(CACHE_DIR, f'rep_{dataset}_{variant}.csv')
    if os.path.exists(cache):
        df = pd.read_csv(cache)
    else:
        with Pool(os.cpu_count()) as pool:
            parts = pool.map(_job_rep, [(base, f, variant) for f in files])
        df = pd.DataFrame([r for p in parts for r in p])
        df.to_csv(cache, index=False)
    df['verite'] = df['fichier'].map(gt)
    for m in xc.METHODS + xc.NORDIC + ['Nordic IFFT (moy. H)', 'Nordic phase slope (moy. H)']:
        df[f'e_{m}'] = df[m] - df['verite']
    return df


# ============================================================== durées théoriques (Core 6.0, Vol 6, Part H)
# Valeurs de la configuration des mesures (log « CS config creation complete ») et constantes de la spécification.
T_IP1, T_IP2, T_FCS, T_PM = 30, 20, 60, 10          # µs, imprimés par le firmware
T_SY_1M, T_RD, T_GD, T_FM = 44, 5, 10, 80           # µs : CS_SYNC 1M sans séquence (8 + 32 + 4 bits), rampe, garde, mesure f.


def step_us(mode, n_ap=1, t_sw=0):
    """Durée d'un step (µs), formules de la spécification Core (à vérifier sur la version utilisée)."""
    if mode == 0:
        return T_FCS + 2 * (T_SY_1M + T_RD) + T_IP1 + T_GD + T_FM
    if mode == 1:
        return T_FCS + 2 * (T_SY_1M + T_RD) + T_IP1
    if mode == 2:
        return T_FCS + 2 * (n_ap + 1) * (T_PM + t_sw) + 2 * T_RD + T_IP2
    if mode == 3:
        return T_FCS + 2 * (T_SY_1M + T_GD + T_RD) + T_IP2 + 2 * (n_ap + 1) * (T_PM + t_sw)
    raise ValueError(mode)


def procedure_us(n_mode2, n_mode0=3, n_mode1=0):
    return n_mode0 * step_us(0) + n_mode1 * step_us(1) + n_mode2 * step_us(2)


# ============================================================== divers
xc.CACHE_DIR = CACHE_DIR            # les calculs xc.compute (ex. « n premières tonalités ») vont dans ext_analyse/cache


def validate_port(E, M):
    """Pour chaque fichier : écart entre chaque estimation imprimée par le firmware (médiane sur 9) et la
    valeur la plus proche de la médiane glissante sur 9 recalculée avec le portage Python."""
    rows = []
    for f, m in M.groupby('fichier'):
        e = E[E.fichier == f]
        for col in ('ifft', 'phase_slope'):
            port = e[f'{col}_med9'].dropna().to_numpy()
            fw = m[col].dropna().to_numpy()
            if len(port) == 0 or len(fw) == 0:
                continue
            gap = np.array([np.min(np.abs(port - v)) for v in fw])
            rows.append(dict(fichier=f, config=m.config.iloc[0], grandeur=col, n_firmware=len(fw),
                             ecart_median_m=np.median(gap), part_ecart_inf_1cm=np.mean(gap < 0.01)))
    return pd.DataFrame(rows)


def phase_slope_k(steps, k=2):
    """Phase slope de cs_de généralisé à des canaux espacés de k MHz : angle(Σ H[n]·H*[n−k]) / k.
    Pour la configuration « un canal sur deux », k = 2 (la version d'origine, k = 1, renvoie 0)."""
    h, n = xc.nordic_tones(steps)
    s = np.sum(h[k:] * np.conj(h[:-k]))
    d = -xc.C0 * np.angle(s) / (4 * np.pi * k * 1e6)
    return d if d >= 0 else np.nan


MUSIC_30 = dict(xc.MUSIC_CFG, dmax=30.0)
OWCR_30 = dict(xc.MUSIC_OWCR_CFG, dmax=30.0)


def _job_ext(args):
    base, rel = args
    rows = []
    for i, s in enumerate(xc.read_procedures(os.path.join(base, rel))):
        g, m = xc.channel_response(s)
        rows.append(dict(fichier=rel, procedure=i, **{'MUSIC (30 m)': xc.est_music(g, m, **MUSIC_30),
                                                      'MUSIC + OWCR (30 m)': xc.est_music(g, m, **OWCR_30),
                                                      'Nordic phase slope k=2': phase_slope_k(s, 2)}))
    return rows


def extended(dataset):
    """MUSIC avec une plage de recherche étendue à 30 m (le papier : 12 m, OWCR : 8 m) et phase slope k = 2.
    dataset ∈ {'72ch', '64ch', '36ch', 'wieme'}."""
    from multiprocessing import Pool
    if dataset == 'wieme':
        base, files, gt = WIEME_DATA, [f'outdoor/{d}_meter.csv' for d in WIEME_OUT_D], xc.wieme_truth()
    else:
        base, files, gt = os.path.join(CSV_DIR, dataset), our_files(dataset), our_truth(dataset)
    cache = os.path.join(CACHE_DIR, f'ext_{dataset}_etendu.csv')
    if os.path.exists(cache):
        df = pd.read_csv(cache)
    else:
        with Pool(os.cpu_count()) as pool:
            parts = pool.map(_job_ext, [(base, f) for f in files])
        df = pd.DataFrame([r for p in parts for r in p]); df.to_csv(cache, index=False)
    df['verite'] = df['fichier'].map(gt)
    return df


def uart_line_stats(path):
    """Longueur moyenne (octets, retour à la ligne compris) des lignes de tonalités telles qu'émises par la carte."""
    L = []
    with open(path, errors='replace') as fh:
        for line in fh:
            m = _TS.match(line)
            body = line[m.end():] if m else line
            if _TONE.match(body.strip()):
                L.append(len(body.strip()) + 2)          # \r\n
    return np.mean(L), len(L)


# ============================================================== style des figures
# Palette catégorielle validée (ordre fixe) ; contraste < 3:1 pour l'orange et l'aqua → chaque figure a un tableau.
PAL = ['#257de0', '#f47230', '#00b894', '#f2a600', '#ee7fac', '#008a17', '#6a4ce2', '#ec4647']
CFG_COL = {'72ch': PAL[0], '64ch': PAL[1], '36ch': PAL[2], 'Wieme': PAL[6]}
METH_COL = {'Slope V1': PAL[0], 'FFT': PAL[1], 'MUSIC': PAL[2], 'MUSIC + OWCR': PAL[3], 'MVDR': PAL[4],
            'Nordic IFFT': PAL[5], 'Nordic phase slope': PAL[6], 'Nordic RTT': PAL[7]}


def style():
    import matplotlib.pyplot as plt
    plt.rcParams.update({'figure.dpi': 100, 'axes.grid': True, 'grid.color': '#e6e6e6', 'grid.linewidth': 0.6,
                         'axes.edgecolor': '#999999', 'axes.titlesize': 10, 'axes.labelsize': 9,
                         'legend.fontsize': 8, 'xtick.labelsize': 8, 'ytick.labelsize': 8, 'lines.linewidth': 2,
                         'lines.markersize': 6, 'axes.spines.top': False, 'axes.spines.right': False,
                         'legend.frameon': False})
