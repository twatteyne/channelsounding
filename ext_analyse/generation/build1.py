from nb import NB

nb = NB('1_erreurs_nordic_72_64_36.ipynb', 'interp1.py')
md, code, T = nb.md, nb.code, nb.T

md(r"""
# 1. Erreurs des distances estimées par Nordic (`cs_de`) en extérieur : 72, 64 et 36 canaux

**Données** : `data_wieme25performance/our_raw_data_exterior/`, cartes nRF54L15 DK, mesures du 30/11/2026 en espace
dégagé à 1, 2, 5, 10, 15 et 20 m (distance réelle dans le nom du fichier). Firmware :
`channelsounding/ras_initiator` (exemple Nordic `ras_initiator`, NCS v3.4.1, `CONFIG_BT_CS_DE_512_NFFT`).

**Ce que contiennent les logs** :

- une ligne `qi;qr;canal;antenne;I_init;Q_init;I_refl;Q_refl` par tonalité de mode 2 (les 3 steps de mode 0 ne
  sont pas imprimés) ;
- `Latest distance estimates ... ifft, phase_slope[, rtt]` : c'est la **médiane glissante sur 9 procédures**
  (`DE_SLIDING_WINDOW_SIZE = 9`) et non l'estimation d'une procédure. Deux valeurs successives partagent 8
  procédures sur 9, elles ne sont donc pas indépendantes.

**Méthode** : pour juger la stabilité procédure par procédure, nous recalculons les estimations `cs_de` de
**chaque procédure** à partir des tonalités, avec le portage Python validé sur les données XIAO
(`xiao_analyse/xiao_cs.py`). La section 1.2 vérifie que ce portage redonne bien les valeurs du firmware.

**Limites à garder en tête** : les fichiers `.log` sont coupés à environ 1 000 lignes, soit **12 à 14 procédures en 72
et 64 canaux, 26 en 36 canaux**, enregistrées sur 1 à 3 s. La stabilité étudiée ici est donc une stabilité à court
terme, à une seule position par distance.
""")

code(r"""
import os
for _v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_v, '1')
import warnings; warnings.filterwarnings('ignore', category=RuntimeWarning)
import numpy as np, pandas as pd, matplotlib.pyplot as plt
from IPython.display import display, Markdown
import ext_cs as e, xiao_cs as xc
e.style(); pd.set_option('display.width', 220, 'display.max_colwidth', 70)
C = e.CFG_COL

BIL, P, E, M = e.load_all()
E['err_ifft'] = E.ifft - E.distance_m
E['err_ps'] = E.phase_slope - E.distance_m
EX = E[np.isfinite(E.distance_m)].copy()          # le 36ch « with_time_ref » n'a pas de distance
show = BIL.rename(columns={'tonalites': 'tonalités', 'tonalites_recollees': 'tonalités recollées',
                           'lignes_rejetees': 'morceaux rejetés', 'procedures_completes': 'procédures complètes',
                           'blocs_incomplets': 'blocs incomplets'})
display(show.drop(columns=['lignes']).sort_values(['config', 'distance_m']))
""")

md(r"""
## 1.1 Configurations réellement mesurées

Les trois séries n'ont pas été faites avec exactement le même firmware. Le tableau ci-dessous est reconstitué à
partir des logs (canaux présents, champ `rtt`, en-têtes des fichiers « with_time_ref ») et de l'historique git de
`channelsounding` (commit `c4218d2`, 30/11 à 16:45 : « disable RTT sub-mode, use main mode 2 only »).

| Série | Heure des logs | Mode CS | Canaux | Steps par procédure |
|---|---|---|---|---|
| 72ch | 15:14-15:20 | mode 2 + sous-mode 1 (RTT) | les 72 canaux autorisés | 3 (mode 0) + 72 (mode 2) + ≈ 20 (mode 1) |
| 64ch | 15:55-16:01 | mode 2 + sous-mode 1 (RTT) | 72 moins 9, 17, 33, 41, 49, 57, 65, 73 (un sur huit) | 3 + 64 + ≈ 18 |
| 36ch | 17:11-17:15 | mode 2 seul | un canal valide sur deux : 2, 4, …, 22 puis 27, 29, …, 75 | 3 + 36 = 39 (« Nb steps reported 39 ») |

Le nombre de steps de sous-mode 1 est une estimation : avec `min_main_mode_steps = 2` et `max_main_mode_steps = 5`,
un step RTT est inséré en moyenne tous les 3,5 steps de mode 2. Ces steps RTT ne contiennent pas de tonalité et
n'interviennent pas dans l'IFFT ni dans le phase slope, mais ils allongent la procédure (notebook 2).
""")

code(r"""
rows = []
for cfg in e.CONFIGS:
    f = BIL[(BIL.config == cfg)].fichier.iloc[0]
    chs = sorted(set(P[f][0]['tones'][:, 2]))
    rows.append(dict(config=cfg, n_canaux=len(chs), premier=chs[0], dernier=chs[-1],
                     canaux_absents=', '.join(map(str, [c for c in e.VALID if c not in chs][:12])) + (' …' if len(chs) < 60 else ''),
                     rtt_imprime=bool(M[M.config == cfg].rtt.notna().any())))
display(pd.DataFrame(rows))
""")

md(r"""
## 1.2 Validation : le portage Python redonne-t-il les estimations du firmware ?

Pour chaque fichier, nous calculons la médiane glissante sur 9 des estimations du portage, procédure par procédure,
puis nous cherchons pour chaque valeur imprimée par le firmware la valeur recalculée la plus proche. Les 8 premières
valeurs imprimées de chaque fichier sont écartées : leur fenêtre contient des procédures antérieures au début du log.
""")

code(r"""
M8 = M.groupby('fichier', group_keys=False).apply(lambda g: g.iloc[8:])
V = e.validate_port(E, M8)
display(V.groupby(['config', 'grandeur']).agg(valeurs_firmware=('n_firmware', 'sum'),
                                              ecart_median_m=('ecart_median_m', 'median'),
                                              part_a_moins_de_1cm=('part_ecart_inf_1cm', 'mean')).round(4))
""")
T('valid')

md("## 1.3 Estimations par procédure en fonction de la distance réelle")

code(r"""
fig, axs = plt.subplots(1, 3, figsize=(13, 4.2), sharex=True, sharey=True)
for ax, cfg in zip(axs, e.CONFIGS):
    d = EX[EX.config == cfg]
    ax.plot([0, 21], [0, 21], color='#999999', lw=1, ls='--', label='y = x')
    ax.plot(d.distance_m - 0.15, d.ifft, 'o', ms=5, color=e.METH_COL['Nordic IFFT'], alpha=.6, label='IFFT (par procédure)')
    ax.plot(d.distance_m + 0.15, d.phase_slope, 's', ms=5, color=e.METH_COL['Nordic phase slope'], alpha=.6,
            label='phase slope (par procédure)')
    r = M[(M.config == cfg) & M.rtt.notna()]
    if len(r):
        ax.plot(r.distance_m + 0.45, r.rtt, '^', ms=5, color=e.METH_COL['Nordic RTT'], alpha=.6,
                label='RTT (médiane sur 9, firmware)')
    ax.set_title(cfg); ax.set_xlabel('distance réelle (m)')
axs[0].set_ylabel('distance estimée (m)'); axs[0].legend(loc='upper left')
plt.suptitle('Estimations Nordic par procédure', y=1.01); plt.tight_layout(); plt.show()

tab = EX.groupby(['config', 'distance_m']).agg(n=('ifft', 'size'), ifft_med=('ifft', 'median'),
                                               err_ifft=('err_ifft', 'median'), std_ifft=('ifft', 'std'),
                                               ps_med=('phase_slope', 'median'), err_ps=('err_ps', 'median'),
                                               std_ps=('phase_slope', 'std'))
rtt = M.groupby(['config', 'distance_m']).rtt.median().rename('rtt_med9')
tab = tab.join(rtt)
tab['err_rtt'] = tab.rtt_med9 - tab.index.get_level_values('distance_m')
TAB = tab.reindex(e.CONFIGS, level=0)
display(TAB.round(3))
""")
T('fig1')

md("## 1.4 Erreur signée par distance : y a-t-il des biais ?")

code(r"""
fig, axs = plt.subplots(1, 2, figsize=(13, 4.2))
D = sorted(EX.distance_m.unique())
for ax, col, title in [(axs[0], 'err_ifft', 'IFFT'), (axs[1], 'err_ps', 'phase slope')]:
    for k, cfg in enumerate(e.CONFIGS):
        if col == 'err_ps' and cfg == '36ch':
            continue                      # phase slope toujours nul en 36 canaux (section 1.8)
        d = EX[EX.config == cfg]
        data = [d.loc[d.distance_m == x, col].dropna().to_numpy() for x in D]
        pos = np.arange(len(D)) + (k - 1) * 0.26
        keep = [i for i, v in enumerate(data) if len(v)]
        bp = ax.boxplot([data[i] for i in keep], positions=pos[keep], widths=0.22, patch_artist=True,
                        showfliers=True, flierprops=dict(ms=3))
        for b in bp['boxes']:
            b.set_facecolor(C[cfg]); b.set_alpha(.75); b.set_edgecolor('white')
        for m_ in bp['medians']:
            m_.set_color('black')
        ax.plot([], [], 's', color=C[cfg], label=cfg)
    ax.axhline(0, color='#999999', lw=1)
    ax.set_xticks(range(len(D)), [f'{x:g}' for x in D]); ax.set_xlabel('distance réelle (m)')
    ax.set_ylabel('estimation − distance réelle (m)'); ax.set_title(f'Nordic {title}' + (' (36ch exclu : toujours 0, § 1.8)' if col == 'err_ps' else '')); ax.legend()
plt.tight_layout(); plt.show()
""")
T('fig2')

md("## 1.5 Stabilité dans le temps")

code(r"""
fig, axs = plt.subplots(1, 3, figsize=(13, 3.8), sharey=True)
for ax, cfg in zip(axs, e.CONFIGS):
    d = EX[EX.config == cfg]
    for k, (dist, g) in enumerate(d.groupby('distance_m')):
        y = g.ifft.to_numpy() - np.median(g.ifft)
        ax.plot(np.arange(len(y)), y, '-o', ms=3, lw=1.2, color=e.PAL[k], label=f'{dist:g} m')
    ax.axhspan(-0.1, 0.1, color='#eeeeee', zorder=0)
    ax.set_title(f'{cfg} : IFFT − médiane du fichier'); ax.set_xlabel('procédure exploitable n° (ordre du log)')
axs[0].set_ylabel('écart (m)'); axs[0].legend(ncol=2)
plt.tight_layout(); plt.show()

def stab(g):
    out = {}
    for col in ('ifft', 'phase_slope'):
        x = g[col].to_numpy(); med9 = g[f'{col}_med9'].to_numpy()[8:]
        out[f'std_{col}'] = np.std(x, ddof=1)
        out[f'ecart_max_{col}'] = np.max(np.abs(x - np.median(x)))
        out[f'std_med9_{col}'] = np.std(med9, ddof=1) if len(med9) > 2 else np.nan
    h = len(x) // 2
    out['derive_ifft'] = np.median(g.ifft.to_numpy()[h:]) - np.median(g.ifft.to_numpy()[:h])
    return pd.Series(out)
ST = EX.groupby(['config', 'distance_m']).apply(stab).reindex(e.CONFIGS, level=0)
display(ST.round(3))
display(ST.groupby(level=0).median().round(3).rename_axis('médiane sur les distances'))
""")
T('fig3')

md(r"""
## 1.6 Modèle de biais : décalage et gain

Ajustement `estimation = a + b × distance` sur les médianes par distance (1 à 20 m). Un biais purement constant donne
b ≈ 1 ; une erreur d'échelle donne b ≠ 1.
""")

code(r"""
def fit(x, y):
    ok = np.isfinite(y)
    b, a = np.polyfit(x[ok], y[ok], 1)
    return a, b, np.sqrt(np.mean((y[ok] - (a + b * x[ok])) ** 2))
rows = []
for cfg in e.CONFIGS:
    t = TAB.loc[cfg]; x = t.index.to_numpy(float)
    for name, col in [('IFFT', 'ifft_med'), ('phase slope', 'ps_med'), ('RTT (médiane 9)', 'rtt_med9')]:
        y = t[col].to_numpy(float)
        if np.isfinite(y).sum() < 3 or np.nanmax(np.abs(y)) < 0.01:
            rows.append(dict(config=cfg, methode=name, decalage_a=np.nan, gain_b=np.nan, residu_rms=np.nan)); continue
        a, b, r = fit(x, y)
        rows.append(dict(config=cfg, methode=name, decalage_a=a, gain_b=b, residu_rms=r))
FIT = pd.DataFrame(rows)
display(FIT.pivot(index='methode', columns='config').round(2))
""")
T('fit')

md(r"""
## 1.7 Effet du nombre de canaux ou effet de la session ?

Les trois séries ont été mesurées à des heures différentes, avec des cartes reposées à chaque distance. Pour séparer
l'effet du nombre de canaux de l'effet de la session, nous **réduisons les procédures 72 canaux** aux canaux des
configurations 64 et 36 (mêmes procédures, même canal radio), et nous comparons aux séries réellement mesurées.
""")

code(r"""
R = {'72ch mesuré': e.ours('72ch'), '64ch mesuré': e.ours('64ch'), '36ch mesuré': e.ours('36ch'),
     '72ch réduit à 64': e.ours_emulated('64ch'), '72ch réduit à 36': e.ours_emulated('36ch')}
sty = {'72ch mesuré': (C['72ch'], '-', 'o'), '64ch mesuré': (C['64ch'], '-', 's'), '36ch mesuré': (C['36ch'], '-', '^'),
       '72ch réduit à 64': (C['64ch'], '--', 's'), '72ch réduit à 36': (C['36ch'], '--', '^')}
fig, axs = plt.subplots(1, 2, figsize=(13, 4.2))
rows = []
for k, df in R.items():
    for ax, m in zip(axs, ['Nordic IFFT', 'Nordic phase slope']):
        s = df.groupby('verite')[f'e_{m}'].median()
        if m == 'Nordic phase slope' and '36' in k:
            continue
        col, ls, mk = sty[k]
        ax.plot(s.index, s.values, ls=ls, marker=mk, color=col, label=k, lw=1.8 if ls == '-' else 1.4)
    rows.append(pd.Series(df.groupby('verite')['e_Nordic IFFT'].median(), name=k))
for ax, t in zip(axs, ['Nordic IFFT', 'Nordic phase slope (36 canaux : toujours 0, non tracé)']):
    ax.axhline(0, color='#999999', lw=1); ax.set_xlabel('distance réelle (m)'); ax.set_ylabel('erreur signée médiane (m)')
    ax.set_title(t)
axs[0].legend()
plt.tight_layout(); plt.show()
display(pd.DataFrame(rows).round(2).rename_axis('erreur IFFT médiane (m)'))
""")
T('emul')

md(r"""
## 1.8 Le phase slope Nordic en 36 canaux vaut toujours 0

`cs_de_phase_slope` calcule l'angle de $\sum_n H_n H_{n-1}^*$, c'est-à-dire qu'il **multiplie chaque canal par son
voisin immédiat** (1 MHz plus bas). Avec un canal sur deux, chaque produit contient un canal absent (H = 0) : la somme
est nulle, son angle vaut 0, et la distance imprimée vaut « -0.00 ». Ce n'est pas un bruit de mesure mais une
limite de l'algorithme : il suppose des canaux adjacents.

**Correction possible** : utiliser l'écart réel entre canaux, $\angle\sum_n H_n H_{n-2}^* / 2$ (fonction
`phase_slope_k`, k = 2). Le tableau compare la version d'origine et la version k = 2.
""")

code(r"""
rows = []
for cfg in e.CONFIGS:
    x = e.extended(cfg)
    o = e.ours(cfg)
    s = pd.DataFrame({'phase slope cs_de (k = 1)': o.groupby('verite')['Nordic phase slope'].median(),
                      'phase slope k = 2': x.groupby('verite')['Nordic phase slope k=2'].median(),
                      'IFFT': o.groupby('verite')['Nordic IFFT'].median()})
    s.insert(0, 'config', cfg); rows.append(s)
display(pd.concat(rows).round(2))
""")
T('ps36')

md(r"""
## 1.9 Que reste-t-il après une calibration du décalage à 1 m ?

On retire à chaque estimation le décalage médian mesuré à 1 m **dans la même série** (une constante par configuration
et par méthode), comme le ferait une calibration en usine ou à l'installation.
""")

code(r"""
OFF = {}
rows = []
for cfg in e.CONFIGS:
    d = EX[EX.config == cfg]
    for col, name in [('ifft', 'IFFT'), ('phase_slope', 'phase slope')]:
        if cfg == '36ch' and col == 'phase_slope':
            continue
        off = d.loc[d.distance_m == 1, col].median() - 1
        OFF[(cfg, name)] = off
        r = (d[col] - off - d.distance_m)
        g = r.groupby(d.distance_m)
        rows.append(pd.Series({**{f'{k:g} m': v for k, v in g.median().items()},
                               'médiane |err|': r.abs().median(), 'P90 |err|': r.abs().quantile(.9),
                               'max |err|': r.abs().max()}, name=(cfg, name, round(off, 2))))
CAL = pd.DataFrame(rows); CAL.index.names = ['config', 'méthode', 'décalage à 1 m']
display(CAL.round(2))

fig, ax = plt.subplots(figsize=(7.5, 4))
for cfg in e.CONFIGS:
    d = EX[EX.config == cfg]
    r = d.ifft - OFF[(cfg, 'IFFT')] - d.distance_m
    s = r.groupby(d.distance_m)
    ax.errorbar(s.median().index, s.median().values, yerr=[s.median() - s.quantile(.1), s.quantile(.9) - s.median()],
                fmt='-o', capsize=3, color=C[cfg], label=cfg)
ax.axhspan(-0.25, 0.25, color='#eeeeee', zorder=0, label='± 0,25 m')
ax.axhline(0, color='#999999', lw=1)
ax.set_xlabel('distance réelle (m)'); ax.set_ylabel('erreur après calibration (m)')
ax.set_title('Nordic IFFT, décalage mesuré à 1 m retiré (barres : P10-P90)'); ax.legend()
plt.tight_layout(); plt.show()
""")
T('cal')

T('conclusion')
nb.save()
