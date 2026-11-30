from nb import NB

nb = NB('2_precision_temps_energie.ipynb', 'interp2.py')
md, code, T = nb.md, nb.code, nb.T

md(r"""
# 2. Nombre de canaux : précision, temps et consommation d'énergie

**Principe à tester** : avec beaucoup de canaux, la précision serait élevée mais la procédure plus longue et plus
coûteuse en énergie ; en diminuant le nombre de canaux (donc de steps), on perdrait en précision mais on gagnerait en
temps et en énergie.

Trois parties :

1. **Précision** : séries mesurées (72, 64, 36 canaux), puis sous-ensembles de canaux émulés sur les mêmes procédures,
   pour isoler l'effet du nombre de canaux. Deux façons de réduire : **décimer** (garder un canal sur n, la bande
   reste de 74 MHz) ou garder un **bloc contigu** au centre (la bande rétrécit, comme dans le Tableau 1 du papier).
2. **Temps** : délai entre deux procédures successives dans les fichiers « with_time_ref » (36ch et 64ch), comme
   demandé, puis durée théorique d'une procédure à partir des durées des steps.
3. **Énergie** : ce qu'il faut pour la mesurer, un premier modèle à partir de la fiche technique, et des pistes.
""")

code(r"""
import os
for _v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_v, '1')
import warnings; warnings.filterwarnings('ignore')
import numpy as np, pandas as pd, matplotlib.pyplot as plt
from IPython.display import display, Markdown
import ext_cs as e, xiao_cs as xc
e.style(); pd.set_option('display.width', 220)
C = e.CFG_COL
C0 = 299_792_458.0
""")

md("## 2.1 Précision des séries mesurées")

code(r"""
def calibrated(df, m):
    off = df.loc[df.verite == 1, m].median() - 1
    return (df[m] - off - df.verite)
rows = []
for cfg in e.CONFIGS:
    df = e.ours(cfg)
    for m in ['Nordic IFFT', 'FFT', 'Slope V1']:
        c = calibrated(df, m).abs()
        rows.append(dict(config=cfg, methode=m, distances=df.verite.nunique(), procedures=len(df),
                         ecart_type_par_distance=df.groupby('verite')[m].std().median(),
                         err_med_calibree=c.median(), p90_calibree=c.quantile(.9)))
display(pd.DataFrame(rows).pivot(index='methode', columns='config',
        values=['ecart_type_par_distance', 'err_med_calibree', 'p90_calibree']).round(3))
""")
T('mesure')

md(r"""
## 2.2 Effet du nombre de canaux, à procédures identiques

Les sous-ensembles sont tirés des procédures 72 canaux : nos mesures extérieures (1-20 m), l'extérieur belge aux
mêmes distances (première tonalité de chaque canal), et l'**intérieur belge** (`distance/LOS`, 1-19 m, avec
multitrajet). En extérieur, l'erreur est calculée après calibration à 1 m. En intérieur, l'erreur est brute, car
la vérité MoCap ne contient pas de point à 1 m commun à toutes les positions.

La décimation réduit aussi la **portée sans ambiguïté** : avec un écart Δf entre canaux, la phase se répète tous les
c / (2 Δf), soit 150 m à 1 MHz, 75 m à 2 MHz, 37,5 m à 4 MHz et 25 m à 6 MHz.
""")

code(r"""
SUB = e.subsets()
rows = []
for k, (lab, ch) in SUB.items():
    sp = np.diff(ch); bw = ch[-1] - ch[0] + 1
    for src, f in [('nos mesures (ext.)', e.ours_subset), ('Wieme ext.', e.wieme_subset), ('Wieme int.', e.wieme_indoor_subset)]:
        df = f(k)
        for m in ['Nordic IFFT', 'FFT', 'MUSIC', 'Slope V1']:
            err = df[f'e_{m}'].abs() if src == 'Wieme int.' else calibrated(df, m).abs()
            rows.append(dict(cle=k, sous_ensemble=lab, n=len(ch), bande_MHz=bw,
                             portee_m=C0 / (2 * np.bincount(sp).argmax() * 1e6), jeu=src, methode=m,
                             err_med=err.median(), p90=err.quantile(.9), valides=df[m].notna().mean(),
                             ecart_type=df.groupby('verite')[m].std().median()))
S = pd.DataFrame(rows)
display(S.drop_duplicates('cle')[['sous_ensemble', 'n', 'bande_MHz', 'portee_m']].set_index('sous_ensemble').round(1))
for v, t in [('err_med', 'erreur médiane (m)'), ('p90', 'P90 (m)'), ('ecart_type', 'écart-type par distance (m)')]:
    display(Markdown(f'**{t}**'))
    display(S.pivot_table(index=['sous_ensemble'], columns=['jeu', 'methode'], values=v, sort=False).round(2))
""")

code(r"""
fig, axs = plt.subplots(1, 3, figsize=(14, 4.2))
dec = [k for k in SUB if k.startswith('d')]; cen = ['c20', 'c30', 'c40', 'c50', 'd72']
for ax, src in zip(axs, ['nos mesures (ext.)', 'Wieme ext.', 'Wieme int.']):
    for m, mk in [('Nordic IFFT', 'o'), ('FFT', '^'), ('Slope V1', 's')]:
        for keys, ls, lab in [(dec, '-', 'décimation'), (cen, '--', 'bloc central')]:
            s = S[(S.jeu == src) & (S.methode == m) & S.cle.isin(keys)].sort_values('n')
            ax.plot(s.n, s.p90, ls=ls, marker=mk, color=e.METH_COL[m], lw=1.6,
                    label=f'{m}, {lab}')
    ax.set_yscale('log'); ax.set_xlabel('nombre de canaux'); ax.set_ylabel('P90 de l\'erreur (m, échelle log)')
    ax.set_title(src + (' — erreur brute' if src == 'Wieme int.' else ' — après calibration à 1 m'))
axs[0].legend(fontsize=7)
plt.tight_layout(); plt.show()
""")
T('sous')

md(r"""
## 2.3 Temps : délai entre deux procédures successives (fichiers « with_time_ref »)

Comme demandé : on prend l'horodatage PC du **début de chaque procédure** (première tonalité imprimée) et on fait la
différence entre deux procédures successives. On regarde aussi :

- la **durée d'impression** d'une procédure (de la première à la dernière tonalité) ;
- pour le 64ch, les **compteurs de procédure** (`local: …`) imprimés avec les messages de perte, qui donnent le
  rythme réel de la radio ;
- pour le 36ch, les lignes « Nb steps reported 39 », imprimées à la fin locale de chaque procédure.
""")

code(r"""
INV = e.raw_files(); TR = INV[INV.time_ref]
TIM, rows = {}, []
for _, r in TR.iterrows():
    b, nbs, cnt, msg = e.timing(r.chemin)
    TIM[r.config] = (b, nbs, cnt)
    d = np.diff(b.t_debut.to_numpy())
    L, nl = e.uart_line_stats(r.chemin)
    row = dict(config=r.config, procedures_imprimees=len(b), duree_s=(b.t_debut.iloc[-1] - b.t_debut.iloc[0]) / 1000,
               delai_moyen_ms=d.mean(), delai_median_ms=np.median(d), impression_ms=(b.t_fin - b.t_debut).median(),
               octets_par_ligne=L, ms_par_ligne_115200=L * 10 / 115200 * 1000, **msg)
    if len(cnt) > 3:
        p = np.polyfit(cnt.compteur, cnt.t_ms, 1)
        row['periode_radio_ms (compteurs)'] = p[0]
        row['procedures_radio_sur_la_duree'] = (cnt.compteur.max() - cnt.compteur.min()) * (row['duree_s'] * 1000) / (cnt.t_ms.max() - cnt.t_ms.min())
    if len(nbs) > 3:
        row['periode_radio_ms (Nb steps)'] = np.median(np.diff(nbs))
    rows.append(row)
TT = pd.DataFrame(rows).set_index('config')
display(TT.T.round(2))

fig, axs = plt.subplots(1, 2, figsize=(13, 3.8))
for cfg in ['36ch', '64ch']:
    b = TIM[cfg][0]; d = np.diff(b.t_debut.to_numpy())
    axs[0].hist(d, bins=np.arange(0, 340, 10), color=C[cfg], alpha=.75, label=f'{cfg} : moyenne {d.mean():.0f} ms', edgecolor='white')
    axs[1].hist(b.t_fin - b.t_debut, bins=np.arange(0, 180, 5), color=C[cfg], alpha=.75, label=cfg, edgecolor='white')
axs[0].axvline(100, color='#555555', ls='--', lw=1, label='intervalle de procédure configuré (100 ms)')
axs[0].set_xlabel('délai entre deux débuts de procédure imprimés (ms)'); axs[0].set_ylabel('nombre')
axs[1].axvline(100, color='#555555', ls='--', lw=1)
axs[1].set_xlabel("durée d'impression des tonalités d'une procédure (ms)")
for ax in axs: ax.legend()
plt.tight_layout(); plt.show()
""")
T('temps')

md(r"""
## 2.4 Durée « radio » théorique d'une procédure

Le délai mesuré ci-dessus n'est pas la durée de la procédure CS elle-même : la radio n'est active que quelques
millisecondes, le reste de la période sert à transférer les données du réflecteur (service RAS), au calcul et à
l'impression. La durée radio se calcule à partir des durées des steps (spécification Core 6.0, Vol 6, Part H) et des
réglages imprimés par le firmware : T_FCS = 60 µs, T_IP1 = 30 µs, T_IP2 = 20 µs, T_PM = 10 µs, CS_SYNC en 1M
(T_SY = 44 µs), T_RD = 5 µs, T_GD = 10 µs, T_FM = 80 µs, une seule antenne.

| Step | Formule | Durée |
|---|---|---|
| mode 0 | T_FCS + 2 (T_SY + T_RD) + T_IP1 + T_GD + T_FM | 278 µs |
| mode 1 (RTT) | T_FCS + 2 (T_SY + T_RD) + T_IP1 | 188 µs |
| mode 2 (PBR) | T_FCS + 2 (N_AP + 1) T_PM + 2 T_RD + T_IP2 | 130 µs |

Ces formules sont celles de la spécification telles que nous les avons relevées ; elles sont **à vérifier sur la
version de la spécification utilisée** avant de citer les chiffres. Les rapports entre configurations ne dépendent
presque pas de ces détails.
""")

code(r"""
cases = [('36ch (mesuré, mode 2 seul)', 36, 0), ('64ch sans RTT', 64, 0), ('72ch sans RTT', 72, 0),
         ('64ch mesuré (+ ≈ 18 steps RTT)', 64, round(64 / 3.5)), ('72ch mesuré (+ ≈ 21 steps RTT)', 72, round(72 / 3.5)),
         ('160 steps (3 + 157 mode 2)', 157, 0)]
rows = []
for lab, n2, n1 in cases:
    t = e.procedure_us(n2, 3, n1) / 1000
    rows.append(dict(cas=lab, steps=3 + n2 + n1, duree_radio_ms=t, rapport_au_36ch=t / (e.procedure_us(36) / 1000),
                     part_de_100ms=t / 100))
DUR = pd.DataFrame(rows).set_index('cas')
display(DUR.round(2))

fig, ax = plt.subplots(figsize=(9, 3.4))
items = [('36ch', e.procedure_us(36) / 1000, TT.loc['36ch', 'impression_ms']),
         ('64ch (+RTT)', e.procedure_us(64, 3, 18) / 1000, TT.loc['64ch', 'impression_ms'])]
for i, (lab, radio, prt) in enumerate(items):
    ax.barh(i, radio, color=e.PAL[0], height=.5, label='radio CS (théorique)' if i == 0 else None)
    ax.barh(i, prt, left=radio + 1, color=e.PAL[3], height=.5, label='impression UART des tonalités (mesurée)' if i == 0 else None)
    ax.text(radio + prt + 4, i, f'{radio:.1f} + {prt:.0f} ms', va='center', fontsize=8)
ax.axvline(100, color='#555555', ls='--', lw=1, label='période des procédures (100 ms)')
ax.set_yticks([0, 1], [x[0] for x in items]); ax.set_xlabel('ms'); ax.set_xlim(0, 175); ax.legend(loc='lower right')
ax.set_title("Budget de temps d'une procédure")
plt.tight_layout(); plt.show()
""")
T('duree')

md(r"""
## 2.5 Énergie : de quoi a-t-on besoin ?

**Matériel**

- Un **analyseur de puissance** qui mesure le courant avec une résolution temporelle de l'ordre de 10 µs et une
  dynamique du µA aux dizaines de mA : par exemple Nordic **Power Profiler Kit II** (PPK2), Otii Arc ou Joulescope.
- La procédure de **mesure de courant du nRF54L15 DK** (guide utilisateur du DK) : isoler l'alimentation du nRF54L15
  du reste de la carte (débogueur, LED) pour ne mesurer que la puce. **Les deux cartes** sont à mesurer : l'initiateur
  calcule la distance, le réflecteur émet et transfère ses données.
- Une **broche GPIO** basculée au début et à la fin de chaque procédure (ou de chaque étape : radio, transfert RAS,
  calcul `cs_de`), enregistrée sur l'entrée logique du PPK2, pour découper la courbe de courant par procédure.

**Logiciel et protocole**

- **Désactiver l'impression des tonalités et les logs UART** pendant la mesure : la section 2.3 montre que l'impression
  occupe 80 à 140 ms par procédure, donc le processeur et l'UART restent actifs presque en permanence. Cette
  consommation masquerait celle de la radio. Les tonalités peuvent être relevées dans une autre série de mesures.
- Mêmes réglages pour toutes les configurations (puissance TX, intervalle de connexion, intervalle de procédure,
  sous-mode RTT activé ou non). Le mode 2 seul a été utilisé pour le 36ch mais pas pour les 72 et 64ch : à refaire à
  configuration égale.
- Mesurer à **intervalle de procédure fixe** (énergie par procédure) et, séparément, au **rythme maximal**
  atteignable (énergie par mesure de distance).
- Plusieurs minutes par configuration, et une mesure « connexion seule, sans CS » comme référence.

**Grandeurs à extraire** : charge par procédure Q = ∫ I dt (µC), énergie E = V · Q (µJ), courant moyen à 10 Hz, et
la décomposition radio / transfert RAS / calcul / repos.
""")

md(r"""
## 2.6 Premier ordre de grandeur, à partir de la fiche technique

Courants typiques de la fiche technique du nRF54L15 (v1.0, § 11.1.2, 3 V, DC/DC) : RX 1 Mbps = 3,4 mA, TX 0 dBm =
4,8 mA, CPU à 128 MHz = 2,6 mA. Hypothèses de ce modèle : pendant un step, la radio est en TX ou en RX environ la
moitié du temps chacune (≈ 4,1 mA en moyenne), et la radio reste active pendant T_FCS. Le transfert RAS, le calcul
`cs_de` et le démarrage de la radio ne sont pas comptés. Ce sont des **ordres de grandeur à confirmer par la mesure**.
""")

code(r"""
V, I_RADIO, I_CPU = 3.0, (3.4 + 4.8) / 2, 2.6        # V, mA, mA
rows = []
for lab, n2, n1 in cases:
    t_ms = e.procedure_us(n2, 3, n1) / 1000
    q = I_RADIO * t_ms                                       # µC (mA × ms)
    rows.append(dict(cas=lab, duree_radio_ms=t_ms, charge_radio_uC=q, energie_radio_uJ=V * q,
                     courant_moyen_a_10Hz_uA=q * 10))
for cfg in ['36ch', '64ch']:
    t = TT.loc[cfg, 'impression_ms']
    rows.append(dict(cas=f'impression UART {cfg} (CPU actif, mesurée {t:.0f} ms)', duree_radio_ms=np.nan,
                     charge_radio_uC=I_CPU * t, energie_radio_uJ=V * I_CPU * t, courant_moyen_a_10Hz_uA=I_CPU * t * 10))
EN = pd.DataFrame(rows).set_index('cas')
display(EN.round(1))
""")
T('energie')

T('pistes')
T('conclusion')
nb.save()
