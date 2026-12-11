# Nettoyage et découpe des données du 10/12/2026

Ce dossier applique le [plan d'intervention](../PLAN_intervention.md), étapes 0 à 5 (l'étape 3 est
le [formulaire](../FORMULAIRE_session_20261210.md) ; l'étape 5, analyses et figures, est décrite à la
fin de ce document). Toutes les
opérations sont faites par des scripts rejouables et idempotents. Pour tout régénérer :

```bash
analysis/run_all.sh      # Python : ~/.pyenv/versions/3.13.9/bin/python (variable PY)
```

| Étape | Script | Entrée → sortie |
|---|---|---|
| 0 | `scripts/00_backup.sh` | `acquisition/raw/` → `acquisition/raw_original_20261210/` + `SHA256SUMS` (copie en lecture seule, hors git) |
| 1a, 1b | `scripts/01_relabel.py` | renomme les runs mal étiquetés, aligne les `meta.json` ; journal `acquisition/raw/relabel_log.csv` |
| 1c | `scripts/02_manifest.py` | `acquisition/raw/manifest.csv` régénéré (ancien : `manifest_acq_original.csv`) |
| 2 | `scripts/03_completeness.py` | `results/completeness.csv`, `results/completeness.md` |
| 4a | `scripts/04_list_premode.py` | `results/premode_procedures.csv` |
| 4b | `scripts/05_count_valid.py` | `results/valid_procedures.csv`, `results/N_choice.txt` |
| 4c–4e | `scripts/06_trim.py` | `acquisition/trimmed/<stem>_init.txt`, `<stem>_lpm.csv`, `manifest.csv` (hors git sauf le manifeste) |
| 5a | `scripts/07_procedures.py` | `results/procedures.csv` (hors git, 3,5 Mo) : distance par procédure, 3 estimateurs, sous-ensembles émulés |
| 5b | `scripts/08_run_metrics.py` | `results/run_metrics.csv`, `cell_metrics.csv`, `paired_emulation.csv`, `calibration.csv` |
| 5c | `scripts/09_energy_profile.py` | `results/energy_runs.csv`, `energy_profile_mean.csv`, `energy_fit.csv` |
| 5d | `scripts/10_sim_comparison.py` | `results/sim_comparison.csv`, `sim_comparison.md` (référence : `simulation_reference.csv`) |
| 5e | `scripts/fig_*.py` | `results/figures/*.pdf`, `*.png` |

`scripts/common.py` contient la lecture stricte des logs et la règle de validité d'une procédure.

## Étape 1 — Corrections d'identité (`acquisition/raw/`)

Seuls les noms et les `meta.json` changent. Le contenu des `_init.txt`, `_lpm.txt` et `_lpm.csv` est
identique à la sauvegarde (vérifié par `sha256sum -c`).

| Run | Avant | Après | Raison |
|---|---|---|---|
| `20261210-111538_d0500cm` | c54 | c72 | 72 tons par procédure dans le log |
| `20261210-121137_d0500cm` | c36 | c72 | idem |
| `20261210-122653_d0520cm` | c36 | c72 | idem |
| `20261210-131411_d2000cm` | c36 | c72 | idem |
| `20261210-102231_d0120cm_c36` | `meta.json` : c54 | c36 | renommé à la main après l'acquisition, `meta.json` non mis à jour |

Le nombre de canaux d'un run est celui du log : taille des blocs I/Q (après la dernière ligne
`MODE`) qui correspondent à une des cartes de canaux 72/54/36. Après correction, l'étiquette est égale
au log pour les **112 runs lisibles sur 112**. Les 5 runs illisibles n'ont aucun bloc exploitable
(statut `rejected:garbled_log`) : `090146`, `090738`, `092901` (1,0 m, c72), `093348` (1,0 m, c54),
`104542` (2,0 m, c36).

Le nouveau `manifest.csv` a une ligne par fichier présent (117 runs × 4 = 468 lignes), avec le
sha256 complet. L'ancien manifeste d'`acq.py` (152 runs) liste 35 runs supprimés depuis par l'équipe.

## Étape 2 — Complétude

Grille : 12 distances × 3 configurations × 3 runs visés. Nombre de runs **exploitables** par case
(entre parenthèses : runs illisibles présents) — généré par `03_completeness.py` :

| d (m) | 72 | 54 | 36 |
|---|---|---|---|
| 0,8 | 3 | 3 | 3 |
| 1,0 | 3 (+3 illisibles) | 3 (+1 illisible) | 3 |
| 1,2 | 3 | 3 | 3 |
| 2,0 | 3 | 3 | 3 (+1 illisible) |
| 4,8 | 3 | 3 | 3 |
| 5,0 | 5 | 3 | 3 |
| 5,2 | 4 | 3 | 3 |
| 10 | 3 | 3 | 3 |
| 15 | 3 | 3 | 3 |
| 19,8 | 3 | 3 | 3 |
| 20,0 | 4 | 3 | 3 |
| 20,2 | 3 | 3 | 3 |

**36 cases sur 36 complètes** (≥ 3 runs exploitables), 112 runs exploitables. Aucune nouvelle mesure
n'est nécessaire. Les runs supprimés connus (ancien manifeste) sont listés par case dans
`results/completeness.csv`.

## Étape 4 — Découpe en N procédures et fenêtre d'énergie

### Procédures avant le changement de canaux (4a)

29 runs exploitables commencent par une ligne `MODE` (choix des canaux par bouton). Les 639
procédures qui la précèdent (4 à 73 par run, surtout à 72 tons) sont exclues. Le plan annonçait
« jusqu'à 10 par run » : c'est en fait jusqu'à 73 (run `103022`, bouton appuyé 7 s après le départ).

### Procédure valide et lignes récupérées (4b)

Une procédure est valide si elle a exactement N_canaux lignes I/Q, de canaux distincts et
appartenant à la carte, après la dernière ligne `MODE` (protocole §7.2).

L'entrelacement `printk` / `LOG_INF` produit deux artefacts **de l'hôte**, où la ligne I/Q est
intacte. Ils sont reconnus par une règle stricte (`common.py`) :

| Artefact | Exemple | Règle |
|---|---|---|
| I/Q collée derrière un morceau du message de distance | `12:54:52:188 -> I: Latest distance es0;0;42;0;129;-204;114;170` | le préfixe est une sous-chaîne du message `I: Latest distance estimates on antenna path 0: ifft: X, phase_slope: Y meters` (nombres mis à part) et il est suivi de 8 champs I/Q complets |
| I/Q sans horodatage | ligne `0;0;22;0;166;217;184;149` après `… -> meters` | ligne I/Q complète ; elle prend l'heure de la ligne précédente |

413 lignes I/Q sont récupérées sur les 112 runs. Sans cette récupération, le plus long bloc de
procédures valides consécutives tombait à 19 dans un run qui en a 300 (run `125450`, 44 procédures
à 71 tons réparties dans tout le run), ce qui rendait impossible N ≥ 100. Il reste 68 procédures
invalides : 48 sont la première procédure du run ou la première après `MODE` (partielles), et 20
sont réellement incomplètes (il manque un ton, sans ligne récupérable).

Le plus long bloc consécutif le plus court est celui du run `130631_d2000cm_c72` (171 procédures),
ce qui donne la borne 5 · ⌊171 / 5⌋ = 170. **L'équipe a fixé N = 150** (décision du 11/12/2026,
`N_TARGET` dans `05_count_valid.py`) : multiple de 5, compris entre 100 et 170. Les 112 runs sont gardés.

### Découpe (4c–4e)

- **Procédures gardées** : le premier bloc de 150 procédures valides consécutives dont la procédure
  précédente est postérieure à la dernière ligne `MODE`. Ce choix permet de toujours définir `t0`
  par une ligne `PWR` (112 runs sur 112 ; la règle de secours « 1ʳᵉ I/Q − 50 ms » n'est pas utilisée).
- **`trimmed/<stem>_init.txt`** : les lignes d'origine, copiées octet pour octet, de la 1ʳᵉ ligne
  I/Q de la 1ʳᵉ procédure gardée jusqu'à la dernière ligne avant la procédure suivante (`Latest`
  et `Nb steps` compris). Les lignes récupérées y restent telles quelles : il faut les relire avec
  `common.read_log`. Après découpe, chaque fichier est relu : il contient 150 procédures, toutes
  valides, avec les mêmes compteurs.
- **Fenêtre d'énergie** : `t0` est l'heure de la ligne `PWR` de la procédure qui précède la
  première gardée, `t1` celle de la ligne `PWR` de la dernière gardée, et `t_s = heure − start_wall`.
  On a `E = V · Σ I · Δt` (1,8 V, 10 kHz).
- **Énergie par procédure** : E divisé par le nombre de procédures **émises** dans la fenêtre
  (écart des compteurs). Dans 4 runs, l'hôte a perdu 1 à 7 procédures (trous de compteur) que la
  radio a quand même faites. `energy_per_kept_procedure_mj` (E / 150) est aussi donné.

Vérifications (`06_trim.py`) :

| Contrôle | Résultat |
|---|---|
| procédures par run | 150, toutes valides à la relecture, 112 runs |
| durée de la fenêtre / (procédures émises × 100 ms) | 0,997 à 1,004 (aucun run hors ±5 % ; fenêtres de 14,95 à 15,69 s) |
| fichiers de `raw/` | sha256 identiques au manifeste (468 fichiers) |
| idempotence | deux passages donnent le même `trimmed/manifest.csv` |

Énergie de l'initiateur par procédure (médiane sur les runs, `trimmed/manifest.csv`) :

| Canaux | Runs | Énergie / procédure | σ entre runs | Courant moyen |
|---|---|---|---|---|
| 36 | 36 | 0,377 mJ | 0,008 mJ | 2,09 mA |
| 54 | 36 | 0,524 mJ | 0,011 mJ | 2,91 mA |
| 72 | 40 | 0,623 mJ | 0,015 mJ | 3,46 mA |

Ces valeurs sont cohérentes avec l'analyse du 10/12 (0,38 ; 0,53 ; 0,63 mJ).

### Limites

- **Heure des lignes** : c'est l'heure d'arrivée au PC (latence UART + USB). Ce décalage est presque
  constant, donc la **durée** de la fenêtre est juste (rapport à 0,4 % près), mais son **début** n'est
  connu qu'à quelques ms ou dizaines de ms près. La fenêtre n'est pas alignée procédure par procédure.
- **Console comprise** : l'énergie mesurée inclut la sortie console à 250 000 bauds, dont le volume
  est proportionnel au nombre de canaux. Ce n'est pas l'énergie du Channel Sounding seul.
- **Une seule carte** : le LPM01A mesurait l'initiateur seulement (raw/README.md §2), à 1,8 V.
- **Règle de récupération** : elle a été établie sur les artefacts observés dans ces fichiers. Un
  autre firmware ou une autre console peut produire d'autres découpes.

## Étape 5 — Analyse et figures

### Méthode

- **Erreur** : estimation − distance déclarée. Les points de référence de la vérité terrain ne sont
  pas encore documentés (formulaire) ; un décalage constant les absorbe.
- **Estimateurs** (`07_procedures.py`) : portage exact de `cs_de` (IFFT 512 points et phase slope),
  pente par moindres carrés (« LS slope »). Copie de `xiao_cs.py` :
  `../../2026-12-10_channels-energy-distance/analysis/cs_estimators.py`.
- **Sous-ensembles** : chaque run donne sa configuration réelle (firmware). Chaque run C72 donne en
  plus C54, C36 et C36-sb (36 canaux les plus bas, 38 MHz) **sur les mêmes procédures** : la
  comparaison appariée isole l'effet des canaux de celui de l'heure et du placement.
- **Unité statistique : le run** (150 procédures corrélées). Un point par run = sa médiane.
- **Étalonnage** : décalage constant estimé sur les runs C72 à 10–20,2 m (recommandé par la
  simulation : insensible à la hauteur) = **0,53 m** pour l'IFFT ; il est **évalué sur les mêmes
  données** à 10–20,2 m (optimiste à ces distances). Le décalage à 1 m (0,72 m) sert à comparer à
  la simulation.
- **Dispersion** : σ robuste (1,4826 × MAD) dans un run, car l'IFFT de `cs_de` rend des valeurs
  posées sur des cases de 0,293 m (c / 2·512 MHz) et des valeurs aberrantes.

### Figures proposées (2 principales, 5 secondaires)

| | Figure | Question | Produite |
|---|---|---|---|
| **P-A** | Erreur vs distance, 72/54/36 canaux, un point par run + simulation | Q1 et Q2 : la réduction des canaux dégrade-t-elle la précision, à quelle distance ? | **oui** (principale) |
| P-B | Compromis précision–énergie–durée : P90 de l'erreur vs énergie par procédure, un point par N | coût et bénéfice de la réduction | non (les éléments sont dans S1 et S2) |
| **S1** | Réduction appariée : CDF de e(C) − e(72) et rapport σ(C)/σ(72) vs √(72/N) | « pas de dégradation » ? H1 et H3 | **oui** |
| **S2** | Profil de courant d'une procédure et énergie par procédure vs N | gain d'énergie et de durée radio, part fixe (H4) | **oui** |
| **S3** | RSSI et dispersion vs distance, avec la simulation | pourquoi la dispersion dépasse la simulation ; anomalie de 5,0–5,2 m | **oui** |
| S4 | Sensibilité des triplets (Δd estimé vs +0,20 m) | résolution en déplacement | non (chiffres dans `sim_comparison.md`) |
| S5 | Comparaison des estimateurs (IFFT, LS slope, phase slope), biais et σ par distance | quel estimateur rapporter | non (chiffres ci-dessous) |

Sélection pour le papier (1 principale + 3 secondaires) : **P-A, S1, S2, S3**. Chaque figure répond à
une question différente : précision vs distance (P-A), effet propre du nombre de canaux (S1), coût
(S2), limites de la mesure et lien avec la simulation (S3).

### Résultats

**Figure principale** — `results/figures/fig_main_error_distance.pdf`

![Erreur vs distance](results/figures/fig_main_error_distance.png)

- Hors 5,0–5,2 m, après étalonnage, les médianes de run restent entre −0,19 et +0,42 m pour les trois
  configurations, sauf une reprise à 2,0 m (14:05, +0,66 m). L'erreur moyenne est positive à courte
  distance (+0,09 à +0,37 m de 0,8 à 4,8 m) et proche de 0 au-delà de 10 m (étalonnage fait là).
- 72, 54 et 36 canaux suivent la même courbe : les écarts entre configurations à une distance sont
  de l'ordre des écarts entre runs.
- **5,0 et 5,2 m, runs du matin** (11:04–12:27) : erreur de +0,03 à −1,93 m. Les reprises de 14:08
  à 5,0 m donnent +0,38 et +0,51 m, comme à 4,8 m (+0,37 m), avec un RSSI 5 dB plus haut (−57 contre
  −62 dBm) ; la reprise à 5,2 m donne −0,46 m (RSSI −65 contre −70 dBm). Un changement
  d'environnement ou de placement entre le matin et l'après-midi est probable (formulaire, §7).

Synthèse par configuration (runs du firmware, cs_de IFFT, étalonné ; médiane sur les runs) :

| | 72 ch | 54 ch | 36 ch |
|---|---|---|---|
| runs (hors 5,0–5,2 m) | 31 | 30 | 30 |
| \|biais\| moyen des runs, hors 5,0–5,2 m | 0,12 m | 0,13 m | 0,18 m |
| σ robuste dans un run | 0,14 m | 0,15 m | 0,14 m |
| MAE | 0,18 m | 0,21 m | 0,21 m |
| P90 de \|e\| | 0,34 m | 0,38 m | 0,37 m |

Ces runs ne sont **pas appariés** (enregistrés à quelques minutes d'écart) : les petites différences
entre colonnes incluent l'effet de l'heure. L'effet propre du nombre de canaux est en S1.

**S1** — `results/figures/fig_s1_channel_reduction.pdf`

![Réduction appariée](results/figures/fig_s1_channel_reduction.png)

- Sur les mêmes procédures (40 runs C72), garder 54 ou 36 canaux **sur toute la bande** déplace la
  médiane de run de moins de **3 cm** (médiane 0,0 cm) et ne change pas la dispersion :
  σ(36)/σ(72) = **1,02** (IFFT), 1,00 (LS slope), loin de √2 = 1,41. La dispersion n'est donc pas
  limitée par le bruit de chaque ton (H1 rejetée à 0 dBm, comme prévu par la simulation).
- Le test d'équivalence formel (TOST, marge 5 cm) n'a pas été fait ; les 40 runs sont tous à moins
  de 3 cm.
- **Sous-bande de 36 canaux (38 MHz)** : l'IFFT de `cs_de` est décalée de **−1,37 m** (médiane) :
  artefact de l'estimateur prévu par la simulation (−1,3 à −1,6 m). Avec la LS slope, le décalage est
  de +0,02 m mais σ augmente de 32 %. La bande compte, pas le nombre de canaux.

**S2** — `results/figures/fig_s2_energy_time.pdf`

![Énergie et durée](results/figures/fig_s2_energy_time.png)

- Burst CS de l'initiateur : **6,3 / 8,8 / 11,3 ms** (36/54/72), soit 0,139 ms par canal.
- Énergie par procédure (initiateur, console comprise) : **0,377 / 0,524 / 0,623 mJ**, ajustement
  E = 140 µJ + 6,9 µJ × N ; la part fixe vaut 22 % de C72. Économie par rapport à 72 canaux :
  **16 %** (54) et **39 %** (36). Burst CS seul : 1,6 µJ par canal, proportionnel à N.
- Le profil montre trois phases : burst CS (5–16 ms), un second burst ~21–26 ms dont la durée
  croît avec N (probablement le transfert RAS des résultats du réflecteur, à confirmer), puis le
  plateau ~3 mA de la console série, qui occupe presque toute la période à 72 canaux.

**S3** — `results/figures/fig_s3_rssi_dispersion.pdf`

![RSSI et dispersion](results/figures/fig_s3_rssi_dispersion.png)

- RSSI mesuré **~20 dB sous la simulation** à toutes les distances (−47 contre −26 dBm à 1 m) ; il
  est plat de 10 à 20 m (−66 à −71 dBm).
- σ robuste dans un run : 0 à 0,43 m hors 5,0–5,2 m (médiane 0,14 m), souvent proche d'une
  demi-case IFFT (0,146 m), contre **3 cm** en simulation. Un σ robuste nul signifie que l'IFFT
  reste sur la même case pour plus de la moitié des procédures.

### Comparaison avec la simulation

Tableau complet : [`results/sim_comparison.md`](results/sim_comparison.md) (30 éléments).

| Accord | Désaccord |
|---|---|
| biais inchangé par la réduction 72 → 54 → 36 (< 3 cm contre < 1 cm) | dispersion dans un run : 0,14 m contre 0,03 m |
| σ(36)/σ(72) ≈ 1,0 (1,02 contre 1,00–1,07) | RSSI 19 à 21 dB plus bas |
| phase slope nulle à 36 canaux (100 % contre 100 %) | décalage brut 0,72 m (1 m) et 0,56 m (20 m), contre 0,93 et 0,86 m |
| décalage C36-sb de l'IFFT : −1,37 m (−1,3 à −1,6 m) | anomalie à 5,0–5,2 m (le matin) que la simulation n'a pas |
| économie d'énergie : 39 % à 36 canaux (42 %) | durée radio 11,3 ms contre 13,1 ms (C72) ; 139 µs/canal contre 170 µs/step |
| triplet de 20 m : pas estimés 0,32 et 0,20 m (0,20 et 0,20 prévus) ; triplet de 5 m faussé par l’nomalie | phase slope de C54 1,6 fois plus bruitée (4 à 5 fois prévu) |
| | procédures reçues 99,9 % (93 % imposé dans la simulation) |

### Interprétation (à confirmer)

- **Orientation** : la simulation prévoit qu'une carte à plat face à une carte sur la tranche perd 20
  à 30 dB. Un RSSI 20 dB plus bas partout est compatible avec une orientation différente de celle
  simulée (ou avec des pertes d'antenne, de câble ou de support). Le formulaire (§4, orientation) doit
  trancher avant toute conclusion.
- **Dispersion** : la dispersion mesurée est dominée par l'IFFT de `cs_de`, qui saute entre cases de
  0,29 m, et par des procédures aberrantes (σ classique ≫ σ robuste). La LS slope n'est pas meilleure
  ici. La simulation (σ = 3 cm) ne reproduit pas ce comportement.
- **Durée radio** : 139 µs par canal est proche de la valeur sans créneau d'extension de tonalité
  (130 µs, simulation §1.7) : c'est le cas que la simulation demandait de signaler. Le seuil de 4 mA
  et la consommation propre de l'initiateur rendent cette mesure indicative.
- **Énergie** : l'économie relative est proche de la prédiction, mais la valeur absolue inclut la
  console (environ 70 % de l'énergie à 72 canaux d'après le découpage de l'analyse du 10/12, non
  refait ici) : sans console, l'économie serait plus forte.

### Limites

- Une session, 3 runs consécutifs par case : la variabilité entre installations n'est pas mesurée.
- Distances dans l'ordre croissant : distance et heure sont confondues ; 5,0–5,2 m change entre le
  matin et l'après-midi.
- Étalonnage évalué sur les mêmes données à 10–20,2 m.
- Énergie de l'initiateur seul, console active, synchronisation logicielle (fenêtres justes en durée).
- Vérité terrain, orientation et lieu non documentés (formulaire en attente).
- Comparaison avec une simulation dont le montage (cartes sur la tranche, béton à la place du bitume)
  n'est peut-être pas celui du 10/12.
