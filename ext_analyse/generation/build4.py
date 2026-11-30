from nb import NB

nb = NB('4_analyses_papier.ipynb', 'interp4.py')
md, code, T = nb.md, nb.code, nb.T

md(r"""
# 4. Analyses du papier Wieme *et al.* (2025) appliquées à nos mesures extérieures

Les analyses de la section V du papier sont refaites sur les CSV du notebook 3, avec **les mêmes algorithmes et les
mêmes réglages** que `reproduction_papier.ipynb` (Slope V1, FFT, MUSIC, MUSIC + OWCR, MVDR), plus l'IFFT et le phase
slope Nordic. Convention du papier : erreur absolue |estimation − vérité|, **sans calibration**. Comme pour les XIAO,
nous ajoutons une version **calibrée** (décalage mesuré à 1 m retiré, une constante par méthode et par série).

**Ce qui est comparable** : nos mesures sont en extérieur dégagé de 1 à 20 m, en vue directe. La référence la plus
proche est donc la **Fig. 8** du papier (extérieur). Les Fig. 6, 7, 9 et 11 sont des mesures en intérieur : nous les
refaisons pour la forme, mais l'écart attendu est surtout un écart d'environnement. Le Tableau 1 (cartes de canaux
réduites) et la Fig. 20 (nombre de steps) sont refaits par sélection de canaux sur nos procédures 72 canaux.

**Réglage important** : dans notre reproduction, la recherche de MUSIC s'arrête à 12 m (8 m pour MUSIC + OWCR,
12 m pour MVDR). Nos mesures à 15 et 20 m sortent de cette plage. Nous montrons aussi MUSIC avec une recherche
étendue à 30 m, pour séparer la limite du réglage de celle de l'algorithme.

**Jeux comparés** : nos séries 72, 64 et 36 canaux ; l'extérieur belge **aux mêmes distances** (1, 2, 5, 10, 15,
20 m) avec ses 159 tonalités, comme dans le papier.
""")

code(r"""
import os
for _v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_v, '1')
import warnings; warnings.filterwarnings('ignore')
import numpy as np, pandas as pd, matplotlib.pyplot as plt
from IPython.display import display, Markdown
import ext_cs as e, xiao_cs as xc
e.style(); pd.set_option('display.width', 230, 'display.max_colwidth', 60)
MC = e.METH_COL; M = xc.METHODS + xc.NORDIC
MC['MUSIC (30 m)'] = '#0e3d7e'

D = {'72ch': e.ours('72ch'), '64ch': e.ours('64ch'), '36ch': e.ours('36ch'),
     'Wieme ext. (159)': e.wieme_outdoor(None, first=False)}
for k, df in D.items():
    x = e.extended(k if not k.startswith('Wieme') else 'wieme')
    df['MUSIC (30 m)'] = x['MUSIC (30 m)'].to_numpy()
    df['e_MUSIC (30 m)'] = df['MUSIC (30 m)'] - df.verite
MM = M + ['MUSIC (30 m)']
OFF = {k: {m: df.loc[df.verite == 1, m].median() - 1 for m in MM} for k, df in D.items()}
for k, df in D.items():
    for m in MM:
        df[f'a_{m}'] = df[f'e_{m}'].abs()                              # erreur brute (papier)
        df[f'c_{m}'] = (df[m] - OFF[k][m] - df.verite).abs()          # décalage à 1 m retiré
display(pd.DataFrame(OFF).T.round(2).rename_axis('décalage à 1 m (m)'))
""")

md("## 4.1 Fig. 6 / Fig. 8 : distribution des erreurs (CDF)")

code(r"""
def cdf(ax, v, **kw):
    v = np.sort(np.asarray(v)[np.isfinite(v)])
    ax.plot(v, np.arange(1, len(v) + 1) / len(v), **kw)
fig, axs = plt.subplots(1, 3, figsize=(15, 4), sharey=True)
for ax, (k, pre, t) in zip(axs, [('72ch', 'a_', 'nos mesures 72ch — brut'), ('72ch', 'c_', 'nos mesures 72ch — décalage retiré'),
                                 ('Wieme ext. (159)', 'a_', 'Wieme extérieur, 1-20 m — brut')]):
    for m in MM:
        cdf(ax, D[k][pre + m], color=MC[m], ls='--' if m in ('MVDR', 'MUSIC (30 m)') else '-', lw=1.6, label=m)
    ax.set_xlim(0, 4); ax.set_xlabel('erreur absolue (m)'); ax.set_title(t)
    for x in (0.5, 1, 2): ax.axvline(x, color='#cccccc', lw=.8)
axs[0].set_ylabel('CDF'); axs[0].legend(fontsize=7)
plt.tight_layout(); plt.show()

def indic(df, pre):
    rows = {}
    for m in MM:
        v = df[pre + m]
        rows[m] = {'% < 0,5 m': (v < .5).mean() * 100, '% < 1 m': (v < 1).mean() * 100, '% < 2 m': (v < 2).mean() * 100,
                   'médiane': v.median(), 'P80': v.quantile(.8), 'P90': v.quantile(.9), 'max': v.max()}
    return pd.DataFrame(rows).T
IND = {}
for k, df in D.items():
    for pre, lab in [('a_', 'brut'), ('c_', 'décalage retiré')]:
        IND[(k, lab)] = indic(df, pre)
display(pd.concat({k: v for k, v in IND.items() if k[0] == '72ch' or k[0].startswith('Wieme')}, names=['jeu', 'version', 'méthode']).round(2))
""")
T('cdf')

md("## 4.2 Fig. 7 : erreur en fonction de la distance")

code(r"""
fig, axs = plt.subplots(1, 2, figsize=(13, 4.2), sharey=True)
for ax, pre, t in [(axs[0], 'a_', 'nos mesures 72ch — brut'), (axs[1], 'c_', 'nos mesures 72ch — décalage retiré')]:
    for m in MM:
        s = D['72ch'].groupby('verite')[pre + m].median()
        ax.plot(s.index, s.values, marker='o', ms=4, color=MC[m], ls='--' if m in ('MVDR', 'MUSIC (30 m)') else '-', lw=1.5, label=m)
    ax.plot([1, 2, 5], [0.1, 0.6, 0.3], 'k*', ms=11, label='papier, MUSIC (intérieur)')
    ax.set_yscale('symlog', linthresh=1); ax.set_xlabel('distance réelle (m)'); ax.set_title(t)
axs[0].set_ylabel('erreur absolue médiane (m, échelle log au-delà de 1 m)'); axs[0].legend(fontsize=7)
plt.tight_layout(); plt.show()
F7 = pd.concat({pre: D['72ch'].groupby('verite')[[pre + m for m in MM]].median().rename(columns=lambda c: c[2:])
                for pre in ('a_', 'c_')}, names=['version', 'distance'])
display(F7.round(2))
""")
T('fig7')

md(r"""
## 4.3 Fig. 8 : extérieur

Le papier donne, pour l'extérieur : **Slope V1 92 % sous 2 m, FFT 86 %**, MUSIC médiane 10 m et P90 25 m (MUSIC est
pénalisé au-delà de sa plage de recherche). Le papier couvre l'extérieur jusqu'à 72 m ; notre comparaison se limite à
1-20 m.
""")

code(r"""
rows = []
for k, df in D.items():
    for pre, lab in [('a_', 'brut'), ('c_', 'décalage retiré')]:
        r = {'jeu': k, 'version': lab}
        for m in ['Slope V1', 'FFT', 'Nordic IFFT']:
            r[f'{m} % < 2 m'] = (df[pre + m] < 2).mean() * 100
        for m in ['MUSIC', 'MUSIC (30 m)']:
            r[f'{m} médiane'] = df[pre + m].median(); r[f'{m} P90'] = df[pre + m].quantile(.9)
        rows.append(r)
rows.insert(0, {'jeu': 'papier (ext., 1-72 m)', 'version': 'brut', 'Slope V1 % < 2 m': 92, 'FFT % < 2 m': 86,
                'MUSIC médiane': 10, 'MUSIC P90': 25})
F8 = pd.DataFrame(rows).set_index(['jeu', 'version'])
display(F8.round(2))

fig, ax = plt.subplots(figsize=(10, 3.8))
labels = [f'{a}\n{b}' for a, b in F8.index]
x = np.arange(len(F8)); w = 0.27
for j, m in enumerate(['Slope V1', 'FFT', 'Nordic IFFT']):
    ax.bar(x + (j - 1) * w, F8[f'{m} % < 2 m'].fillna(0), w - 0.03, color=MC[m], label=m)
ax.set_xticks(x, labels, fontsize=7); ax.set_ylabel('% des mesures sous 2 m'); ax.set_ylim(0, 105)
ax.legend(ncol=3); ax.set_title('Fig. 8 : part des mesures sous 2 m en extérieur')
plt.tight_layout(); plt.show()
""")
T('fig8')

md("## 4.4 Fig. 9 et 11 : parts sous 0,5 m (MUSIC) et sous 1 m (Slope), vue directe")

code(r"""
rows = [dict(jeu='papier (LOS intérieur)', version='brut', MUSIC=60, OWCR=55, Slope_1m=50)]
for k, df in D.items():
    for pre, lab in [('a_', 'brut'), ('c_', 'décalage retiré')]:
        rows.append(dict(jeu=k, version=lab, MUSIC=(df[pre + 'MUSIC'] < .5).mean() * 100,
                         MUSIC_30m=(df[pre + 'MUSIC (30 m)'] < .5).mean() * 100,
                         OWCR=(df[pre + 'MUSIC + OWCR'] < .5).mean() * 100,
                         Nordic_IFFT=(df[pre + 'Nordic IFFT'] < .5).mean() * 100,
                         Slope_1m=(df[pre + 'Slope V1'] < 1).mean() * 100))
F9 = pd.DataFrame(rows).set_index(['jeu', 'version']).rename(columns={
    'MUSIC': 'MUSIC % < 0,5 m', 'MUSIC_30m': 'MUSIC (30 m) % < 0,5 m', 'OWCR': 'MUSIC + OWCR % < 0,5 m',
    'Nordic_IFFT': 'Nordic IFFT % < 0,5 m', 'Slope_1m': 'Slope % < 1 m'})
display(F9.round(0))
""")
T('fig9')

md(r"""
## 4.5 Tableau 1 : cartes de canaux réduites (blocs contigus au centre)

Le papier mesure en intérieur à 2,5 m avec 20, 30, 40, 50 canaux contigus au centre de la bande, puis 72 canaux.
Erreur moyenne de MUSIC : 1,80 → 1,58 → 1,42 → 1,18 → 0,68 m. Nous appliquons les mêmes jeux de canaux
(`channel_map/LOS/<n>_center.csv` du jeu belge) à nos procédures 72 canaux, à toutes les distances et à 2 m.
""")

code(r"""
keys = ['c20', 'c30', 'c40', 'c50', 'd72']
paper = [1.80, 1.58, 1.42, 1.18, 0.68]
rows = []
for k, p in zip(keys, paper):
    df = e.ours_subset(k)
    r = {'canaux': len(e.subsets()[k][1]), 'papier MUSIC (int., 2,5 m)': p}
    for m in ['MUSIC', 'FFT', 'Slope V1', 'Nordic IFFT']:
        off = df.loc[df.verite == 1, m].median() - 1
        c = (df[m] - off - df.verite).abs()
        r[f'{m} brut, 1-10 m'] = df.loc[df.verite <= 10, f'e_{m}'].abs().mean()
        r[f'{m} calibré, 1-10 m'] = c[df.verite <= 10].mean()
        r[f'{m} calibré, 2 m'] = c[df.verite == 2].mean()
    rows.append(r)
T1 = pd.DataFrame(rows).set_index('canaux')
display(T1.round(2))
""")
T('tab1')

md(r"""
## 4.6 Fig. 20 : nombre de steps

Le papier réduit le nombre de steps d'une procédure de 159 à 140, 100, 75 et 50, et observe une dégradation. Nous
gardons les **n premières tonalités** de chaque procédure 72 canaux (n = 72, 60, 50, 40, 30, 20). Avec la sélection
de canaux CSA #3b, les n premiers steps tombent sur n canaux distincts répartis au hasard dans la bande : on retire
des canaux, pas des répétitions.
""")

code(r"""
GT = e.our_truth('72ch'); files = e.our_files('72ch')
rows = []
for n in [72, 60, 50, 40, 30, 20]:
    df = xc.compute(os.path.join(e.CSV_DIR, '72ch'), files, f'ext72_first{n}', mode='first_n', arg=n, truth=GT)
    for m in ['MUSIC', 'FFT', 'Slope V1', 'Nordic IFFT']:
        off = df.loc[df.verite == 1, m].median() - 1
        c = (df[m] - off - df.verite).abs()
        rows.append(dict(tonalites=n, methode=m, brut_pct_1m=(df[f'e_{m}'] < 1).mean() * 100,
                         brut_pct_2m=(df[f'e_{m}'] < 2).mean() * 100, calibre_mediane=c.median(),
                         calibre_p90=c.quantile(.9), calibre_max=c.max(), valides=df[m].notna().mean() * 100))
F20 = pd.DataFrame(rows)
display(F20.pivot(index='tonalites', columns='methode').round(2).sort_index(ascending=False))
fig, ax = plt.subplots(figsize=(7.5, 3.8))
for m in ['FFT', 'Slope V1', 'Nordic IFFT']:
    s = F20[F20.methode == m]
    ax.plot(s.tonalites, s.calibre_p90, marker='o', color=MC[m], label=m)
ax.set_xlabel('tonalités gardées par procédure (n premières)'); ax.set_ylabel('P90 calibré (m)')
ax.set_title('Fig. 20 : réduction du nombre de tonalités (nos mesures 72ch)'); ax.invert_xaxis(); ax.legend()
plt.tight_layout(); plt.show()
""")
T('fig20')

md("## 4.7 Synthèse et comparaison au papier")

code(r"""
i72b, i72c = IND[('72ch', 'brut')], IND[('72ch', 'décalage retiré')]
iwb = IND[('Wieme ext. (159)', 'brut')]
rows = [
    ('Fig. 8', 'Slope V1 : % < 2 m (ext.)', '92', iwb.loc['Slope V1', '% < 2 m'], i72b.loc['Slope V1', '% < 2 m'], i72c.loc['Slope V1', '% < 2 m']),
    ('Fig. 8', 'FFT : % < 2 m (ext.)', '86', iwb.loc['FFT', '% < 2 m'], i72b.loc['FFT', '% < 2 m'], i72c.loc['FFT', '% < 2 m']),
    ('Fig. 8', 'MUSIC : médiane (m)', '10', iwb.loc['MUSIC', 'médiane'], i72b.loc['MUSIC', 'médiane'], i72c.loc['MUSIC', 'médiane']),
    ('Fig. 8', 'MUSIC : P90 (m)', '25', iwb.loc['MUSIC', 'P90'], i72b.loc['MUSIC', 'P90'], i72c.loc['MUSIC', 'P90']),
    ('Fig. 8', 'MUSIC (30 m) : P90 (m)', '—', iwb.loc['MUSIC (30 m)', 'P90'], i72b.loc['MUSIC (30 m)', 'P90'], i72c.loc['MUSIC (30 m)', 'P90']),
    ('Fig. 6', 'Slope : % < 1 m (int.)', '50', iwb.loc['Slope V1', '% < 1 m'], i72b.loc['Slope V1', '% < 1 m'], i72c.loc['Slope V1', '% < 1 m']),
    ('Fig. 6', 'MUSIC + OWCR : P80 (m) (int.)', '1.00', iwb.loc['MUSIC + OWCR', 'P80'], i72b.loc['MUSIC + OWCR', 'P80'], i72c.loc['MUSIC + OWCR', 'P80']),
    ('Fig. 9', 'MUSIC : % < 0,5 m (LOS int.)', '60', F9.loc[('Wieme ext. (159)', 'brut'), 'MUSIC % < 0,5 m'], F9.loc[('72ch', 'brut'), 'MUSIC % < 0,5 m'], F9.loc[('72ch', 'décalage retiré'), 'MUSIC % < 0,5 m']),
    ('Fig. 7', 'MUSIC : médiane à 1 / 2 / 5 m (int.)', '0.1 / 0.6 / 0.3', '—',
     ' / '.join(f'{F7.loc[("a_", d), "MUSIC"]:.2f}' for d in (1, 2, 5)), ' / '.join(f'{F7.loc[("c_", d), "MUSIC"]:.2f}' for d in (1, 2, 5))),
    ('Tab. 1', 'MUSIC : 20 → 30 → 40 → 50 → 72 canaux (m)', '1.80 → 1.58 → 1.42 → 1.18 → 0.68', '—',
     ' → '.join(f'{v:.2f}' for v in T1['MUSIC brut, 1-10 m']), ' → '.join(f'{v:.2f}' for v in T1['MUSIC calibré, 1-10 m'])),
]
SY = pd.DataFrame(rows, columns=['Figure', 'Indicateur', 'Papier', 'Wieme ext. 1-20 m (159)', 'Nous 72ch brut', 'Nous 72ch − décalage'])
fmt = lambda v: f'{v:.2f}' if isinstance(v, (float, np.floating)) else v
SY = SY.map(fmt)
os.makedirs(e.RES_DIR, exist_ok=True)
SY.to_csv(os.path.join(e.RES_DIR, 'comparaison_papier_exterieur.csv'), index=False)
display(SY)
""")

T('conclusion')
nb.save()
