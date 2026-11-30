from nb import NB

nb = NB('3_csv_et_comparaison_belges.ipynb', 'interp3.py')
md, code, T = nb.md, nb.code, nb.T

md(r"""
# 3. Export au format du jeu belge et comparaison aux mêmes distances

**Export** : une procédure complète par ligne, steps `qi;qr;canal;antenne;I_init;Q_init;I_refl;Q_refl` séparés par
des virgules, comme dans `data/outdoor/*.csv` du jeu Wieme *et al.* Un dossier par configuration :

```
ext_analyse/csv/72ch/outdoor/<d>_meter.csv   (72 tonalités par ligne : 3 + 72 = 75 steps)
ext_analyse/csv/64ch/outdoor/<d>_meter.csv   (64 tonalités : 3 + 64 = 67 steps)
ext_analyse/csv/36ch/outdoor/<d>_meter.csv   (36 tonalités : 3 + 36 = 39 steps)
ext_analyse/csv/<config>/outdoor_mapping.csv (filename, distance(mm))
```

Les **3 steps de mode 0** de chaque procédure ne sont pas dans les lignes : ils ne portent pas de tonalité de phase
(PCT) et le firmware ne les imprime pas. Le jeu belge ne les contient pas non plus (ses 159 « steps » par ligne sont
159 tonalités de mode 2). Le nombre de steps par procédure est donc bien 75 / 67 / 39, dont 72 / 64 / 36 exportés.

**Comparaison** : le jeu belge extérieur existe aux mêmes distances (1, 2, 5, 10, 15, 20 m, 25 procédures chacune, cartes
nRF54L15 DK). Pour comparer à configuration égale, chaque procédure belge est réduite à **la première tonalité de
chaque canal** (une par canal, comme nos mesures), puis aux canaux de la configuration comparée.
""")

code(r"""
import os
for _v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_v, '1')
import warnings; warnings.filterwarnings('ignore')
import numpy as np, pandas as pd, matplotlib.pyplot as plt
from IPython.display import display, Markdown
import ext_cs as e, xiao_cs as xc
e.style(); pd.set_option('display.width', 220, 'display.max_colwidth', 80)
C = e.CFG_COL

BIL, P, E, M = e.load_all()
EXP = e.export_csv(P, e.raw_files())
display(EXP)
""")

md("## 3.1 Vérification du format")

code(r"""
rows = []
for cfg in e.CONFIGS:
    for f in e.our_files(cfg):
        ps = xc.read_procedures(os.path.join(e.CSV_DIR, cfg, f))
        a = np.vstack(ps)
        rows.append(dict(config=cfg, fichier=f, procedures=len(ps), tonalites_par_ligne=sorted({len(p) for p in ps}),
                         champs=a.shape[1], canaux_distincts=len(np.unique(a[:, 2])), antenne=sorted(set(a[:, 3])),
                         qualites=sorted(set(a[:, 0]) | set(a[:, 1])),
                         amplitude_iq_mediane=float(np.median(np.abs(a[:, 4] + 1j * a[:, 5])))))
for d in e.WIEME_OUT_D:
    ps = xc.read_procedures(os.path.join(e.WIEME_DATA, 'outdoor', f'{d}_meter.csv')); a = np.vstack(ps)
    rows.append(dict(config='Wieme', fichier=f'outdoor/{d}_meter.csv', procedures=len(ps),
                     tonalites_par_ligne=sorted({len(p) for p in ps}), champs=a.shape[1],
                     canaux_distincts=len(np.unique(a[:, 2])), antenne=sorted(set(a[:, 3])),
                     qualites=sorted(set(a[:, 0]) | set(a[:, 1])),
                     amplitude_iq_mediane=float(np.median(np.abs(a[:, 4] + 1j * a[:, 5])))))
display(pd.DataFrame(rows))
""")
T('format')

md(r"""
## 3.2 Erreur par distance : nos mesures contre le jeu belge, à configuration égale

En traits pleins nos mesures, en pointillés le jeu belge réduit aux mêmes canaux. Erreur signée brute (sans
calibration).
""")

code(r"""
OURS = {c: e.ours(c) for c in e.CONFIGS}
WIE = {c: e.wieme_outdoor(c) for c in e.CONFIGS}
METH = ['Nordic IFFT', 'FFT', 'Slope V1', 'Nordic phase slope']
fig, axs = plt.subplots(1, 4, figsize=(16, 4), sharex=True)
rows = []
for ax, m in zip(axs, METH):
    for cfg in e.CONFIGS:
        if m == 'Nordic phase slope' and cfg == '36ch':
            continue
        for src, df, ls, mk in [('nous', OURS[cfg], '-', 'o'), ('Wieme', WIE[cfg], '--', 's')]:
            s = df.groupby('verite')[f'e_{m}'].median()
            ax.plot(s.index, s.values, ls=ls, marker=mk, ms=5, color=C[cfg], lw=1.6 if ls == '-' else 1.2,
                    label=f'{cfg} {src}')
            rows.append(pd.Series(s.values, index=[f'{x:g}' for x in s.index], name=(m, cfg, src)))
    ax.axhline(0, color='#999999', lw=1); ax.set_title(m + (' (sans 36ch)' if 'phase' in m else ''))
    ax.set_xlabel('distance réelle (m)')
axs[0].set_ylabel('erreur signée médiane (m)'); axs[0].legend(ncol=2, fontsize=7)
axs[3].set_ylim(-1, 9)
plt.tight_layout(); plt.show()
CMP = pd.DataFrame(rows); CMP.index.names = ['méthode', 'config', 'jeu']
display(CMP.round(2))
""")
T('erreur')

md("## 3.3 Décalage, gain et dispersion")

code(r"""
def fit(df, m):
    g = df.groupby('verite')[m].median().dropna()
    b, a = np.polyfit(g.index, g.values, 1)
    return a, b
rows = []
for cfg in e.CONFIGS:
    for src, df in [('nous', OURS[cfg]), ('Wieme', WIE[cfg])]:
        for m in ['Nordic IFFT', 'FFT', 'Slope V1', 'Nordic phase slope']:
            if m == 'Nordic phase slope' and cfg == '36ch':
                continue
            a, b = fit(df, m)
            rows.append(dict(config=cfg, jeu=src, methode=m, decalage=a, gain=b,
                             ecart_type=df.groupby('verite')[m].std().median()))
FIT = pd.DataFrame(rows)
display(FIT.pivot_table(index=['methode'], columns=['config', 'jeu'], values=['decalage', 'gain', 'ecart_type'], sort=False).round(3))
""")
T('fit')

md(r"""
## 3.4 Le canal radio : multitrajet, qualité des tonalités, niveau de signal

- **CV de |H|** : variation relative de l'amplitude du canal d'une fréquence à l'autre. Un canal sans multitrajet
  est presque plat (CV faible) ; des trajets réfléchis créent des ondulations (CV élevé).
- **Tonalités non HIGH** : part des tonalités de qualité 1 ou 2.
- **Amplitude I/Q** : médiane de |IQ_init · IQ_refl|^(1/2), en unités PCT.
""")

code(r"""
fig, axs = plt.subplots(1, 3, figsize=(15, 3.8))
rows = []
for cfg in e.CONFIGS:
    for src, df, ls, mk in [('nous', OURS[cfg], '-', 'o'), ('Wieme', WIE[cfg], '--', 's')]:
        g = df.groupby('verite')
        for ax, col in zip(axs, ['cv_amplitude', 'part_non_high', 'amplitude_iq']):
            s = g[col].median() if col != 'part_non_high' else g[col].mean() * 100
            ax.plot(s.index, s.values, ls=ls, marker=mk, ms=5, color=C[cfg], label=f'{cfg} {src}')
        rows.append(dict(config=cfg, jeu=src, cv=g.cv_amplitude.median().median(),
                         non_high_pct=df.part_non_high.mean() * 100, amplitude=df.amplitude_iq.median()))
for ax, t in zip(axs, ['CV de |H| (multitrajet)', 'tonalités non HIGH (%)', 'amplitude I/Q médiane']):
    ax.set_title(t); ax.set_xlabel('distance réelle (m)')
axs[0].legend(ncol=2, fontsize=7)
plt.tight_layout(); plt.show()
display(pd.DataFrame(rows).round(3))
""")

code(r"""
# forme du canal à 10 et 20 m : |H| normalisé et phase moins une droite (72 canaux)
fig, axs = plt.subplots(2, 2, figsize=(13, 6), sharex=True)
for j, dist in enumerate([10, 20]):
    for src, base, f, col in [('nous 72ch', os.path.join(e.CSV_DIR, '72ch'), f'outdoor/{dist}_meter.csv', C['72ch']),
                              ('Wieme', e.WIEME_DATA, f'outdoor/{dist}_meter.csv', C['Wieme'])]:
        for i, s in enumerate(xc.read_procedures(os.path.join(base, f))[:3]):
            s = xc.first_per_channel(s)
            h, n = xc.nordic_tones(s); k = np.where(n > 0)[0]
            a = np.abs(h[k]); a = a / a.mean()
            ph = np.unwrap(np.angle(h[k])); ph = ph - np.polyval(np.polyfit(k, ph, 1), k)
            axs[0, j].plot(k + 2, a, color=col, lw=1.2, alpha=.8, label=src if i == 0 else None)
            axs[1, j].plot(k + 2, ph, color=col, lw=1.2, alpha=.8, label=src if i == 0 else None)
    axs[0, j].set_title(f'{dist} m : |H| / moyenne (3 procédures)'); axs[1, j].set_title(f'{dist} m : phase − droite (rad)')
    axs[1, j].set_xlabel('canal')
axs[0, 0].legend()
plt.tight_layout(); plt.show()
""")
T('canal')

T('conclusion')
nb.save()
