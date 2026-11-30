from nb import NB

nb = NB('5_160_vs_75_steps.ipynb', 'interp5.py')
md, code, T = nb.md, nb.code, nb.T

md(r"""
# 5. 160 steps (3 + 72 + 72 + 13) ou 75 steps (3 + 72) pour 72 canaux ?

Avec 72 canaux et `channel_map_repetition = 1`, une procédure fait 3 steps de mode 0 et 72 steps de mode 2 : **une
tonalité par canal**. Une procédure de 160 steps contient 157 steps de mode 2, donc chaque canal est visité deux fois,
et 13 canaux une troisième fois. C'est la structure du jeu belge (159 tonalités par procédure).

**Question** : ces répétitions apportent-elles quelque chose, et à quel prix ?

Nos mesures n'ont que des procédures de 75 steps. Nous utilisons donc :

1. le **jeu belge**, où l'on peut comparer, dans **les mêmes procédures**, les 159 tonalités et les 72 premières
   (une par canal), en extérieur (1-20 m) et en intérieur (`distance/LOS`, multitrajet) ;
2. **nos mesures**, en fusionnant deux procédures successives de 72 tonalités (144 tonalités, à 100 ms d'écart),
   pour approcher un « deux passages » ;
3. le **calcul Nordic tel quel** (`cs_de`, qui moyenne séparément les I/Q locaux et distants de chaque canal) et une
   variante qui moyenne le produit H = IQ_init · IQ_refl.
""")

code(r"""
import os
for _v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_v, '1')
import warnings; warnings.filterwarnings('ignore')
import numpy as np, pandas as pd, matplotlib.pyplot as plt
from IPython.display import display, Markdown
import ext_cs as e, xiao_cs as xc
e.style(); pd.set_option('display.width', 230)
NH = ['Nordic IFFT (moy. H)', 'Nordic phase slope (moy. H)']
METH = ['Slope V1', 'FFT', 'MUSIC', 'Nordic IFFT', 'Nordic phase slope'] + NH
""")

md("## 5.1 Que contiennent les steps 73 à 157 ?")

code(r"""
rows = []
for f in [f'outdoor/{d}_meter.csv' for d in e.WIEME_OUT_D]:
    for p in xc.read_procedures(os.path.join(e.WIEME_DATA, f)):
        ch = p[:, 2]
        rows.append(dict(tonalites=len(ch), canaux_distincts_72_premieres=len(set(ch[:72])),
                         canaux_distincts_total=len(set(ch)), canaux_vus_3_fois=int((np.bincount(ch) >= 3).sum())))
R = pd.DataFrame(rows)
display(R.describe().loc[['mean', 'min', 'max']].round(1))
""")
T('contenu')

md(r"""
## 5.2 Coût : temps radio, données, impression

Durées théoriques des steps (notebook 2, § 2.4) : mode 0 = 278 µs, mode 2 = 130 µs. La longueur de sous-événement
configurée dans le firmware est de 16 ms (`min/max_subevent_len = 16000`).
""")

code(r"""
L, _ = e.uart_line_stats(e.raw_files().query('time_ref and config == "36ch"').chemin.iloc[0])
rows = []
for lab, n2 in [('75 steps (3 + 72)', 72), ('160 steps (3 + 157)', 157)]:
    t = e.procedure_us(n2) / 1000
    rows.append({'cas': lab, 'durée radio (ms)': t, 'tient dans 16 ms ?': 'oui' if t <= 16 else 'non : 2 sous-événements',
                 'énergie radio (µJ, estimation)': 3 * 4.1 * t,
                 'données RAS du réflecteur (octets, ≈ 8 par step)': 8 * (3 + n2),
                 'impression UART des tonalités (ms)': n2 * L * 10 / 115200 * 1000})
COST = pd.DataFrame(rows).set_index('cas')
COST.loc['rapport 160 / 75'] = [COST.iloc[1, 0] / COST.iloc[0, 0], '', COST.iloc[1, 2] / COST.iloc[0, 2],
                                COST.iloc[1, 3] / COST.iloc[0, 3], COST.iloc[1, 4] / COST.iloc[0, 4]]
display(COST)
""")
T('cout')

md(r"""
## 5.3 Précision : 159 tonalités contre les 72 premières, mêmes procédures (jeu belge)

Erreur absolue médiane par distance (brute), moyennée sur les distances ; écart-type d'une procédure à l'autre (médiane sur les distances) ; P90 sur l'ensemble.
""")

code(r"""
REP = {('Wieme ext.', '72 (1er passage)'): e.repetitions('wieme_out', 'first72'),
       ('Wieme ext.', '159'): e.repetitions('wieme_out', 'full'),
       ('Wieme int.', '72 (1er passage)'): e.repetitions('wieme_in', 'first72'),
       ('Wieme int.', '159'): e.repetitions('wieme_in', 'full'),
       ('nous 72ch', '72 (1 procédure)'): e.repetitions('ours72', 'single'),
       ('nous 72ch', '144 (2 procédures fusionnées)'): e.repetitions('ours72', 'paires')}
rows = []
for (ds, v), df in REP.items():
    for m in METH:
        rows.append(dict(jeu=ds, tonalites=v, methode=m, err_med=df[f'e_{m}'].abs().groupby(df.verite).median().mean(),
                         p90=df[f'e_{m}'].abs().quantile(.9),
                         ecart_type=df.groupby('verite')[m].std().median() if ds != 'Wieme int.' else
                         df.groupby('fichier')[m].std().median()))
RR = pd.DataFrame(rows)
for v, t in [('err_med', 'erreur absolue médiane par distance, moyennée (m)'), ('ecart_type', "écart-type d'une procédure à l'autre (m)"), ('p90', 'P90 (m)')]:
    display(Markdown(f'**{t}**'))
    display(RR.pivot_table(index='methode', columns=['jeu', 'tonalites'], values=v, sort=False).round(3))
""")

code(r"""
fig, axs = plt.subplots(1, 3, figsize=(15, 4), sharey=False)
pairs = [('Wieme ext.', '72 (1er passage)', '159'), ('Wieme int.', '72 (1er passage)', '159'),
         ('nous 72ch', '72 (1 procédure)', '144 (2 procédures fusionnées)')]
show = ['Slope V1', 'FFT', 'MUSIC', 'Nordic IFFT', 'Nordic IFFT (moy. H)', 'Nordic phase slope', 'Nordic phase slope (moy. H)']
for ax, (ds, a, b) in zip(axs, pairs):
    x = np.arange(len(show)); w = .38
    va = [RR[(RR.jeu == ds) & (RR.tonalites == a) & (RR.methode == m)].ecart_type.iloc[0] for m in show]
    vb = [RR[(RR.jeu == ds) & (RR.tonalites == b) & (RR.methode == m)].ecart_type.iloc[0] for m in show]
    ax.bar(x - w / 2, va, w - .03, color=e.PAL[0], label=a)
    ax.bar(x + w / 2, vb, w - .03, color=e.PAL[1], label=b)
    ax.set_xticks(x, [s.replace('Nordic ', 'N. ').replace(' (moy. H)', '\n(moy. H)') for s in show], fontsize=7, rotation=30)
    ax.set_title(ds); ax.legend(fontsize=7)
axs[0].set_ylabel("écart-type d'une procédure à l'autre (m)")
plt.tight_layout(); plt.show()
""")
T('precision')

md(r"""
## 5.4 Pourquoi le calcul Nordic se dégrade avec des répétitions

`cs_processing.c` (exemple Nordic) moyenne **séparément** les I/Q locaux et distants de chaque canal, puis calcule
H = IQ_local · IQ_distant. La phase de chaque côté contient la phase de son oscillateur, qui change à chaque nouveau
passage sur le canal ; seul le produit des deux côtés l'annule. Moyenner avant le produit additionne donc des vecteurs
de phases différentes : la moyenne s'affaiblit et sa phase devient aléatoire. Avec une seule tonalité par canal
(`channel_map_repetition = 1`), le problème n'existe pas.

La figure montre, pour quelques procédures belges extérieures à 5 m, l'amplitude du H obtenu par les deux façons de
moyenner, rapportée à celle d'un seul passage.
""")

code(r"""
fig, ax = plt.subplots(figsize=(9, 3.6))
ps = xc.read_procedures(os.path.join(e.WIEME_DATA, 'outdoor/5_meter.csv'))[:5]
for i, s in enumerate(ps):
    h1, n1 = xc.nordic_tones(xc.first_per_channel(s))
    hs, ns = xc.nordic_tones(s)                                    # cs_de : moyenne I/Q séparée
    q = s[(s[:, 0] == 0) & (s[:, 1] == 0)]
    idx = q[:, 2] - 2; h = (q[:, 4] + 1j * q[:, 5]) * (q[:, 6] + 1j * q[:, 7])
    hh = np.bincount(idx, weights=h.real, minlength=75)[:75] + 1j * np.bincount(idx, weights=h.imag, minlength=75)[:75]
    hh = hh / np.maximum(np.bincount(idx, minlength=75)[:75], 1)
    k = np.where(n1 > 0)[0]
    ax.plot(k + 2, np.abs(hs[k]) / np.abs(h1[k]), color=e.PAL[1], lw=1, alpha=.8, label='moyenne I/Q séparée (cs_de)' if i == 0 else None)
    ax.plot(k + 2, np.abs(hh[k]) / np.abs(h1[k]), color=e.PAL[0], lw=1, alpha=.8, label='moyenne de H' if i == 0 else None)
ax.axhline(1, color='#999999', lw=1)
ax.set_xlabel('canal'); ax.set_ylabel('|H moyenné| / |H 1er passage|'); ax.set_ylim(0, 2)
ax.set_title('Jeu belge extérieur, 5 m, 5 procédures de 159 tonalités'); ax.legend()
plt.tight_layout(); plt.show()
""")
T('nordic')

T('conclusion')
nb.save()
