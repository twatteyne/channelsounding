# Nettoyage, découpe et analyse des données du 10/12 et du 11/12/2026

**Deux sessions, même montage** (confirmé par l'équipe) : le 10/12 couvre les 12 distances
prévues ; le 11/12 (16:40–17:56) reprend 5,0 et 5,2 m et ajoute 4,9 et 5,1 m. Les runs du 10/12 à
5,0 et 5,2 m sont remplacés par ceux du 11/12 (décision de l'équipe) et rangés dans
`acquisition/raw/autres/`. La grille compte donc **14 distances**.

Ce dossier applique le [plan d'intervention](../PLAN_intervention.md), étapes 0 à 5 (l'étape 3 est
le [formulaire](../FORMULAIRE_session_20261210.md) ; l'étape 5, analyses et figures, est décrite à la
fin de ce document). Toutes les
opérations sont faites par des scripts rejouables et idempotents. Pour tout régénérer :

```bash
analysis/run_all.sh      # Python : ~/.pyenv/versions/3.13.9/bin/python (variable PY)
```

| Étape | Script | Entrée → sortie |
|---|---|---|
| 0 | `scripts/00_backup.sh` | `acquisition/raw/` → `raw_original_20261210/` et `raw_original_20261211/` + `SHA256SUMS` (copies en lecture seule, hors git) |
| 1a, 1b | `scripts/01_relabel.py` | renomme les runs mal étiquetés (canaux lus dans le log ; distances déclarées par l'équipe), aligne les `meta.json` ; journal `acquisition/raw/relabel_log.csv` |
| 1d | `scripts/01b_exclude.py` | range les runs écartés dans `acquisition/raw/autres/`, avec la raison ; journal `acquisition/raw/exclusion_log.csv` |
| 1c | `scripts/02_manifest.py` | `acquisition/raw/manifest.csv` régénéré (manifestes d'`acq.py` : `manifest_acq_original.csv`, `manifest_acq_20261211.csv`) |
| 2 | `scripts/03_completeness.py` | `results/completeness.csv`, `results/completeness.md` |
| 4a | `scripts/04_list_premode.py` | `results/premode_procedures.csv` |
| 4b | `scripts/05_count_valid.py` | `results/valid_procedures.csv`, `results/N_choice.txt` |
| 4c–4e | `scripts/06_trim.py` | `acquisition/trimmed/<stem>_init.txt`, `<stem>_lpm.csv`, `manifest.csv` (hors git sauf le manifeste) |
| 5a | `scripts/07_procedures.py` | `results/procedures.csv` (hors git, 3,5 Mo) : distance par procédure, 3 estimateurs, sous-ensembles émulés |
| 5b | `scripts/08_run_metrics.py` | `results/run_metrics.csv`, `cell_metrics.csv`, `paired_emulation.csv`, `calibration.csv` |
| 5c | `scripts/09_energy_profile.py` | `results/energy_runs.csv`, `energy_profile_mean.csv`, `energy_fit.csv`, `energy_phases.csv`, `energy_phases_summary.csv` |
| 5e | `scripts/11_robustness.py` | `results/robustness*.{csv,md}` : étalonnage, session du 11/12, modèle T(N) |
| 5d | `scripts/fig_main_*.py`, `fig_s*.py` | `results/figures/*.pdf`, `*.png` (figures du papier) |
| annexe | `scripts/10_sim_comparison.py`, `fig_sim_comparison.py` | `results/simulation/` : comparaison avec la simulation, **hors papier** ([SIMULATION.md](SIMULATION.md)) |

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

**Session du 11/12** (`relabel_log.csv`) :

| Run | Avant | Après | Raison |
|---|---|---|---|
| `20261211-175305_c72`, `175429_c36`, `175530_c36`, `175628_c36` | d0510cm | d0520cm | enregistrés à 5,2 m (déclaration de l'équipe, 11/12) |
| `20261211-173215_d0510cm` | c54 | c72 | 72 tons par procédure dans le log |
| `20261211-163923_d2000cm` | c36 | c72 | idem (run d'essai, voir ci-dessous) |

**Runs rangés dans `raw/autres/`** (`exclusion_log.csv`, 25 runs, rien n'est supprimé) :

| Runs | Raison |
|---|---|
| 21 runs du 10/12 à 5,0 et 5,2 m | remplacés par la session du 11/12 (décision de l'équipe) |
| 3 runs du 11/12 à 5,2 m, 36 canaux, 17:45–17:48 | incident pendant l'enregistrement, écartés par l'équipe (**détail à documenter**) |
| `20261211-163923` | essai de 4,6 s (44 procédures) ; étiqueté 20 m, mais `cs_de` estime environ 6 m |

Le nombre de canaux d'un run est celui du log : taille des blocs I/Q (après la dernière ligne
`MODE`) qui correspondent à une des cartes de canaux 72/54/36. Après correction, l'étiquette est égale
au log pour les **129 runs lisibles**. Les 5 runs illisibles n'ont aucun bloc exploitable
(statut `rejected:garbled_log`) : `090146`, `090738`, `092901` (1,0 m, c72), `093348` (1,0 m, c54),
`104542` (2,0 m, c36).

Le `manifest.csv` a une ligne par fichier présent dans `raw/` (134 runs × 4 = 536 lignes), avec le
sha256 complet. Les manifestes d'`acq.py` listent 35 runs supprimés par l'équipe le 10/12 ; aucun
le 11/12.

## Étape 2 — Complétude

Grille : 14 distances × 3 configurations × 3 runs visés. Nombre de runs **exploitables** par case
(entre parenthèses : runs illisibles présents) — généré par `03_completeness.py` :

| d (m) | 72 | 54 | 36 |
|---|---|---|---|
| 0,8 | 3 | 3 | 3 |
| 1,0 | 3 (+3 illisibles) | 3 (+1 illisible) | 3 |
| 1,2 | 3 | 3 | 3 |
| 2,0 | 3 | 3 | 3 (+1 illisible) |
| 4,8 | 3 | 3 | 3 |
| 4,9 (11/12) | 3 | 3 | 3 |
| 5,0 (11/12) | 3 | 4 | 3 |
| 5,1 (11/12) | 4 | **2, incomplet** | 3 |
| 5,2 (11/12) | 4 (dont 1 sous N, voir 4b) | 3 | 3 |
| 10 | 3 | 3 | 3 |
| 15 | 3 | 3 | 3 |
| 19,8 | 3 | 3 | 3 |
| 20,0 | 4 | 3 | 3 |
| 20,2 | 3 | 3 | 3 |

**41 cases sur 42 complètes**, 129 runs exploitables. À 5,1 m en 54 canaux, le troisième run
contenait en fait 72 canaux (`173215`, renommé c72).

## Étape 4 — Découpe en N procédures et fenêtre d'énergie

### Procédures avant le changement de canaux (4a)

28 runs exploitables commencent par une ligne `MODE` (choix des canaux par bouton). Les 623
procédures qui la précèdent (jusqu'à 73 par run, surtout à 72 tons) sont exclues. Le plan annonçait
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

386 lignes I/Q sont récupérées sur les 129 runs. Sans cette récupération, le plus long bloc de
procédures valides consécutives tombait à 19 dans un run qui en a 300 (run `125450`, 44 procédures
à 71 tons réparties dans tout le run), ce qui rendait impossible N ≥ 100. Il reste 79 procédures
invalides après `MODE` ; il leur manque toutes un ton.

**L'équipe a fixé N = 150** (décision du 11/12/2026, `N_TARGET` dans `05_count_valid.py`). Un run
qui n'a pas 150 procédures valides consécutives est écarté par cette règle, qui ne dépend que du log :
c'est le cas d'**un seul run**, `20261211-173849_d0520cm_c72` (plus long bloc : 122 ; 3 procédures à
qui il manque un ton). La case 5,2 m / 72 canaux garde 3 runs. Parmi les **128 runs gardés**, le
plus court bloc est celui de `130631_d2000cm_c72` (171 procédures).

### Découpe (4c–4e)

- **Procédures gardées** : le premier bloc de 150 procédures valides consécutives dont la procédure
  précédente est postérieure à la dernière ligne `MODE`. Ce choix permet de toujours définir `t0`
  par une ligne `PWR` (128 runs sur 128 ; la règle de secours « 1ʳᵉ I/Q − 50 ms » n'est pas utilisée).
- **`trimmed/<stem>_init.txt`** : les lignes d'origine, copiées octet pour octet, de la 1ʳᵉ ligne
  I/Q de la 1ʳᵉ procédure gardée jusqu'à la dernière ligne avant la procédure suivante (`Latest`
  et `Nb steps` compris). Les lignes récupérées y restent telles quelles : il faut les relire avec
  `common.read_log`. Après découpe, chaque fichier est relu : il contient 150 procédures, toutes
  valides, avec les mêmes compteurs.
- **Fenêtre d'énergie** : `t0` est l'heure de la ligne `PWR` de la procédure qui précède la
  première gardée, `t1` celle de la ligne `PWR` de la dernière gardée, et `t_s = heure − start_wall`.
  On a `E = V · Σ I · Δt` (1,8 V, 10 kHz).
- **Énergie par procédure** : E divisé par le nombre de procédures **émises** dans la fenêtre
  (écart des compteurs). Dans 6 runs, l'hôte a perdu quelques procédures (trous de compteur) que la
  radio a quand même faites. `energy_per_kept_procedure_mj` (E / 150) est aussi donné.

Vérifications (`06_trim.py`) :

| Contrôle | Résultat |
|---|---|
| procédures par run | 150, toutes valides à la relecture, 128 runs |
| durée de la fenêtre / (procédures émises × 100 ms) | 0,996 à 1,004 (aucun run hors ±5 % ; fenêtres de 14,94 à 15,41 s) |
| fichiers de `raw/` | sha256 identiques au manifeste (536 fichiers) |
| runs du 10/12 gardés | lignes de `trimmed/manifest.csv` identiques à la version précédente |
| idempotence | deux passages donnent le même `trimmed/manifest.csv` |

Énergie de l'initiateur par procédure (médiane sur les runs, `trimmed/manifest.csv`) :

| Canaux | Runs | Énergie / procédure | σ entre runs | Courant moyen |
|---|---|---|---|---|
| 36 | 42 | 0,375 mJ | 0,012 mJ | 2,08 mA |
| 54 | 42 | 0,520 mJ | 0,017 mJ | 2,89 mA |
| 72 | 44 | 0,618 mJ | 0,021 mJ | 3,43 mA |

Ces valeurs sont cohérentes avec l'analyse du 10/12 (0,38 ; 0,53 ; 0,63 mJ). Les fichiers découpés
des runs qui ne sont plus analysés sont rangés dans `trimmed/autres/`.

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
- **Étalonnage** : décalage constant estimé sur les runs C72 à 10–20,2 m = **0,53 m** pour
  l'IFFT ; il est **évalué sur les mêmes données** à 10–20,2 m (optimiste à ces distances).
- **Dispersion** : σ robuste (1,4826 × MAD) dans un run, car l'IFFT de `cs_de` rend des valeurs
  posées sur des cases de 0,293 m (c / 2·512 MHz) et des valeurs aberrantes.

#### Découpage de l'énergie par phase (S2)

Le but est de séparer, dans l'énergie consommée par l'**initiateur** pendant une procédure, ce qui
sert à l'échange avec le réflecteur de ce qui sert à la journalisation (console) ou à l'attente.
Le réflecteur n'est pas mesuré. Code : `scripts/09_energy_profile.py`, fonction `phases()`.

**1. Profil moyen d'une procédure.**

- Pour chaque run, le courant du LPM01A (10 kHz, 15 s = 150 procédures) est replié sur la période
  de procédure : les 150 périodes de 100 ms sont superposées et moyennées, en 1000 cases de 0,1 ms.
- La période exacte est cherchée entre 99,8 et 100,2 ms ; on garde celle qui donne le profil le plus
  net.
- Le profil est ensuite décalé pour que le burst CS commence à 5 ms (figure S2a).

**2. Repérage des phases**, par des seuils de courant et par leur position dans le temps :

| Phase | Repérage | Ce que c'est |
|---|---|---|
| repos (plancher) | médiane du courant entre 1 ms après le burst CS et 19,5 ms | CPU endormi, radio coupée (~0,4 mA) |
| burst CS | plus long bloc > 4 mA à partir de 5 ms (trous < 1 ms fusionnés) | échange des tons avec le réflecteur, canal par canal |
| transfert RAS | du premier pic après 20,5 ms à la fin du bloc > 4 mA qui suit | réception par l'initiateur des résultats du réflecteur ; durée qui croît avec N |
| événements de connexion | 4 pics tous les 20 ms (~1,6 / 41,6 / 61,6 / 81,6 ms), fenêtre −2,0 à +0,7 ms | maintien du lien BLE, réveil du CPU compris |
| console | plateau continu > plancher + 1,5 mA après le RAS, jusqu'au burst suivant | impression des lignes I/Q sur l'UART à 250000 bauds (~3 mA) |
| reste | tout le reste | petits réveils, traitements |

**3. Énergie.**

- Énergie d'une portion = 1,8 V × courant × durée.
- Repos = plancher × 100 ms : la consommation minimale, présente sur toute la période.
- Chaque autre phase ne compte que le courant **au-dessus du plancher**, pour ne pas compter le
  repos deux fois.
- Le pic d'un événement de connexion est mesuré au-dessus du courant juste avant et juste après. Si
  l'événement tombe pendant la console, le plateau sous le pic reste compté dans la console.
- Contrôle : la somme des phases redonne l'énergie totale du run (écart ≤ 0,02 µJ, dû à l'arrondi
  du CSV).

**4. Deux cas particuliers.**

- **La console déborde à 72 canaux** : le plateau ne finit pas avant le burst suivant.
  - Sa durée réelle est estimée à partir des octets imprimés par procédure : texte des lignes + CRLF,
    10 bits par octet à 250000 bauds. Par exemple, 2003 octets donnent 80 ms.
  - Ce calcul est vérifié à 36 et 54 canaux : 43,0 ms calculées contre 43,4 ms visibles, et
    61,6 ms contre 62,5 ms.
  - À 72 canaux, la différence (~1,7 ms) est du temps de console superposé au burst CS. Elle est
    retirée du burst et ajoutée à la console (`console_overlap_ms`).
- **Console en retard** : dans 6 runs C72 sur 40, la console n'a pas fini avant la procédure
  suivante.
  - Le creux de repos n'existe plus (plancher > 0,8 mA), donc les phases ne sont pas séparables.
  - Ces runs sont marqués (`console_backlog`), exclus du découpage et gardés dans l'énergie totale.

**5. Lecture.**

- **Part de l'initiateur dans l'échange** = burst CS + transfert RAS + événements de connexion.
  C'est ce que coûte le ranging à l'initiateur.
- Console et repos sont des coûts du banc de mesure et de l'attente : on les isole pour qu'ils ne
  faussent pas la comparaison entre 72, 54 et 36 canaux.

**Limites.**

- Les frontières des phases viennent de seuils (4 mA, plancher + 1,5 mA) appliqués à un profil
  moyen : elles sont approximatives, à quelques dizaines de µs près.
- L'attribution du second burst au transfert RAS est une déduction (il suit la procédure et
  s'allonge avec N), sans trace radio pour la confirmer.

### Figures proposées (2 principales, 5 secondaires)

| | Figure | Question | Produite |
|---|---|---|---|
| **P-A** | Erreur vs distance, 72/54/36 canaux, un point par run | Q1 et Q2 : la réduction des canaux dégrade-t-elle la précision, à quelle distance ? | **oui** (principale) |
| P-B | Compromis précision–énergie–durée : P90 de l'erreur vs énergie par procédure, un point par N | coût et bénéfice de la réduction | non (les éléments sont dans S1 et S2) |
| **S1** | Réduction appariée : CDF de e(C) − e(72) et rapport σ(C)/σ(72) vs √(72/N) | « pas de dégradation » ? H1 et H3 | **oui** |
| **S2** | Profil de courant d'une procédure et énergie par phase (échange, console, repos) vs N | gain d'énergie et de durée radio, part de l'échange (H4) | **oui** |
| **S3** | RSSI et dispersion vs distance | d'où vient la dispersion dans un run ; anomalie de 5,2 m | **oui** |
| S4 | Sensibilité des triplets (Δd estimé vs +0,20 m) | résolution en déplacement | non (chiffres dans `results/simulation/sim_comparison.md`) |
| S5 | Comparaison des estimateurs (IFFT, LS slope, phase slope), biais et σ par distance | quel estimateur rapporter | non (chiffres ci-dessous) |

Sélection pour le papier (1 principale + 3 secondaires) : **P-A, S1, S2, S3**. Chaque figure répond à
une question différente : précision vs distance (P-A), effet propre du nombre de canaux (S1), coût
(S2), limites de la mesure (S3).

La comparaison avec la simulation **n'entre pas dans le papier** : c'est une analyse à part,
décrite dans [SIMULATION.md](SIMULATION.md). Aucune figure du papier ne montre la simulation.

### Résultats

**Figure principale** — `results/figures/fig_main_error_distance.pdf`

![Erreur vs distance](results/figures/fig_main_error_distance.png)

- Hors de la session du 11/12 (4,9–5,2 m), après étalonnage, les médianes de run restent entre
  −0,19 et +0,42 m pour les trois configurations, sauf une reprise à 2,0 m (14:05, +0,66 m).
  L'erreur moyenne est positive à courte distance (+0,09 à +0,37 m de 0,8 à 4,8 m) et proche de 0
  au-delà de 10 m (étalonnage fait là).
- 72, 54 et 36 canaux suivent la même courbe : les écarts entre configurations à une distance sont
  de l'ordre des écarts entre runs.
- **4,9 à 5,1 m (11/12)** : erreur moyenne +0,73 / +0,26 / +0,49 m (médianes de run de +0,02 à
  +0,85 m). Les estimations restent sur les cases de l'IFFT (0,29 m) : un pas de 10 cm est sous la
  résolution, l'estimation à 4,9 m et à 5,1 m tombe dans la même case.
- **5,2 m (11/12) : l'anomalie se reproduit.** Les runs de 17:37–17:44 (72 et 54 canaux) se
  trompent de −0,46 à −1,40 m, avec une forte dispersion et un RSSI de **−66 à −68 dBm**. Les
  reprises de 17:53–17:56 (72 et 36 canaux, après l'incident) donnent +0,40 à +0,44 m avec
  **−57 à −58 dBm**. À distance déclarée égale, l'erreur va donc avec une chute d'environ 9 dB du
  niveau reçu, comme le 10/12 au matin. La cause (placement, obstacle, évanouissement) n'est pas
  identifiée. Sur la figure, la ligne des moyennes s'interrompt à 5,2 m.

Synthèse par configuration (runs du firmware, cs_de IFFT, étalonné ; médiane sur les runs,
`robustness_accuracy.csv`) :

| | 72 ch | 54 ch | 36 ch |
|---|---|---|---|
| runs, 14 distances / hors 4,9–5,2 m | 44 / 31 | 42 / 30 | 42 / 30 |
| MAE, 14 distances | 0,22 m | 0,30 m | 0,33 m |
| P90 de \|e\|, 14 distances | 0,39 m | 0,50 m | 0,52 m |
| MAE, hors 4,9–5,2 m | 0,18 m | 0,21 m | 0,21 m |
| P90 de \|e\|, hors 4,9–5,2 m | 0,34 m | 0,38 m | 0,36 m |
| \|biais\| moyen des runs, hors 4,9–5,2 m | 0,12 m | 0,13 m | 0,18 m |
| σ robuste dans un run, hors 4,9–5,2 m | 0,14 m | 0,15 m | 0,14 m |

Ces runs ne sont **pas appariés** : les différences entre colonnes incluent l'effet de l'heure et,
sur 14 distances, la **composition de la case 5,2 m** (72 et 54 canaux : surtout des runs à
−67 dBm ; 36 canaux : uniquement des reprises à −58 dBm). L'effet propre du nombre de canaux est en S1.

**S1** — `results/figures/fig_s1_channel_reduction.pdf`

![Réduction appariée](results/figures/fig_s1_channel_reduction.png)

- Sur les mêmes procédures (44 runs C72, dont 5,2 m), garder 54 ou 36 canaux **sur toute la
  bande** déplace la médiane de run de **1,6 cm au plus** (médiane 0,0 cm) et ne change pas la
  dispersion : σ(36)/σ(72) = **1,00** (IFFT et LS slope), loin de √2 = 1,41. La dispersion n'est
  donc pas limitée par le bruit de chaque ton (H1 rejetée à 0 dBm).
- Le test d'équivalence formel (TOST, marge 5 cm) n'a pas été fait ; les 44 runs sont tous à moins
  de 2 cm.
- **Sous-bande de 36 canaux (38 MHz)** : l'IFFT de `cs_de` est décalée de **−1,46 m** (médiane) :
  artefact de l'estimateur. Avec la LS slope, le décalage est nul (0,00 m) mais σ augmente de 32 %.
  La bande compte, pas le nombre de canaux.

**S2** — `results/figures/fig_s2_energy_time.pdf`

![Énergie et durée](results/figures/fig_s2_energy_time.png)

Toutes les énergies et tous les courants de S2 sont ceux de **l'initiateur** : le LPM01A n'alimentait
que lui. La consommation du réflecteur n'est pas mesurée ; elle ne peut pas être déduite de ces
données (le réflecteur émet aussi ses tons et envoie ses résultats, son profil est différent).

- Burst CS de l'initiateur : **6,3 / 8,8 / 11,3 ms** (36/54/72), soit 0,139 ms par canal.
- Énergie totale par procédure (initiateur, toute la période de 100 ms) : **0,375 / 0,520 /
  0,618 mJ**, E = 139 µJ + 6,7 µJ × N. Économie par rapport à 72 canaux : **16 %** (54) et **39 %**
  (36).
- **Découpage par phase de l'énergie de l'initiateur** (`energy_phases_summary.csv`, médiane des
  runs ; énergie au-dessus du plancher de repos, sauf la ligne « repos ») :

  | µJ par procédure, initiateur | 36 ch | 54 ch | 72 ch | par canal |
  |---|---|---|---|---|
  | burst CS (échange de tons) | 54 | 76 | 98 | 1,3 µJ |
  | transfert RAS (réception des données du réflecteur) | 24 | 36 | 47 | 0,6 µJ |
  | événements de connexion (4 par période) | 13 | 11 | 9 | — |
  | **part de l'initiateur dans l'échange** (somme) | **91** | **122** | **153** | 1,8 µJ |
  | console série (250000 bauds) | 210 | 304 | 382 | 4,8 µJ |
  | repos (plancher 0,35–0,46 mA) + reste | 75 | 94 | 77 | — |

  L'échange avec le réflecteur ne pèse que **23–25 %** de l'énergie de l'initiateur ; la console en
  pèse **56–62 %**. Sans la console ni le repos, l'économie par rapport à 72 canaux est de **20 %**
  (54) et **41 %** (36) pour l'échange, et de **23 %** et **45 %** pour le burst CS seul.
- **Contrôle de la console** : la durée du plateau console calculée à partir des octets imprimés par
  procédure (1074 / 1541 / 2005 octets, 10 bits par octet à 250000 bauds) vaut 43,0 / 61,6 / 80,2 ms ;
  le plateau mesuré vaut 43,4 / 62,4 ms (36/54). À 72 canaux, la console déborde sur le burst CS
  suivant (~1,7 ms) : ce débordement est retiré du burst CS et compté dans la console.
- **Runs exclus du découpage** : 3 runs C72 sur 44 (`125450`, `125540`, `131411`) ont une console
  en retard (elle ne finit pas avant la procédure suivante, plancher > 0,8 mA). Leurs phases ne sont
  pas séparables ; ils restent dans l'énergie totale. Ce sont aussi des runs avec beaucoup de lignes
  I/Q récupérées à l'étape 4b : la console saturée entrelace ses lignes.

**S3** — `results/figures/fig_s3_rssi_dispersion.pdf`

![RSSI et dispersion](results/figures/fig_s3_rssi_dispersion.png)

- RSSI de l'initiateur : −47 dBm à 1 m, −55 à −61 dBm de 4,9 à 5,1 m, puis −66 à −71 dBm de 10
  à 20,2 m. À **5,2 m**, deux niveaux : −66 à −68 dBm (17:37–17:44) et −57 à −58 dBm (reprises).
- σ robuste dans un run : 0 à 0,43 m hors 4,9–5,2 m (médiane 0,14 m), souvent proche d'une
  demi-case IFFT (0,146 m) ; jusqu'à 2,1 m pour les runs de 5,2 m à −67 dBm. Un σ robuste nul
  signifie que l'IFFT reste sur la même case pour plus de la moitié des procédures.

### Robustesse : étalonnage, session du 11/12, durée (`11_robustness.py`)

Ces contrôles répondent à la relecture du brouillon du papier (11/12). Sorties :
`results/robustness.md`, `robustness_accuracy.csv`, `robustness_offsets.csv`,
`robustness_duration.csv`.

**Étalonnage hors échantillon.** On compare quatre façons de retirer le décalage constant :

- `raw` : sans étalonnage ;
- `far_in` : runs C72 à 10–20,2 m, tous inclus (choix actuel, optimiste à ces distances) ;
- `far_lodo` : runs C72 à 10–20,2 m, en laissant de côté la distance du run évalué ;
- `one_m_loro` : runs C72 à 1 m, en laissant de côté le run évalué.

Médiane sur les runs de la MAE du run (cs_de IFFT, runs du firmware) :

| Distances | Étalonnage | 72 ch | 54 ch | 36 ch |
|---|---|---|---|---|
| 14 distances | aucun | 0,69 m | 0,66 m | 0,73 m |
| 14 distances | `far_in` | 0,22 m | 0,30 m | 0,33 m |
| 14 distances | `far_lodo` | 0,23 m | 0,31 m | 0,33 m |
| 14 distances | `one_m_loro` | 0,22 m | 0,28 m | 0,27 m |
| sans 4,9–5,2 m | aucun | 0,61 m | 0,61 m | 0,68 m |
| sans 4,9–5,2 m | `far_in` | 0,18 m | 0,21 m | 0,21 m |
| sans 4,9–5,2 m | `far_lodo` | 0,18 m | 0,22 m | 0,21 m |
| sans 4,9–5,2 m | `one_m_loro` | 0,20 m | 0,22 m | 0,22 m |
| 4,9–5,2 m (11/12) | `far_in` | 0,52 m | 0,63 m | 0,54 m |
| 10–20,2 m seulement | `far_in` | 0,17 m | 0,17 m | 0,16 m |
| 10–20,2 m seulement | `far_lodo` | 0,17 m | 0,18 m | 0,17 m |

- Le décalage hors échantillon (`far_lodo`) va de 0,52 à 0,56 m, contre 0,53 m dans
  l'échantillon. La MAE ne change pas de plus de 1 cm : l'optimisme de l'étalonnage à 10–20,2 m
  est négligeable.
- Un étalonnage à 1 m (décalage 0,71–0,75 m) est moins bon à 10–20,2 m (+4 à +6 cm), où il n'a
  pas été estimé ; il réduit en revanche l'erreur à 4,9–5,2 m, où le biais est positif.
- Sans étalonnage, la MAE est d'environ 0,6–0,7 m : le décalage constant domine l'erreur brute.
- **Étalonnage du 11/12** : la session n'a aucune mesure à 10–20,2 m (le run « 20 m » de 16:39
  était un essai). Le décalage du 10/12 lui est appliqué, sur la base du même montage (équipe).

**Session du 11/12 (4,9–5,2 m).** Elle augmente la MAE sur 14 distances (0,22 / 0,30 / 0,33 m
contre 0,18 / 0,21 / 0,21 m sans elle), pour deux raisons :

- un biais positif de +0,3 à +0,7 m de 4,9 à 5,1 m. Il est du même ordre qu'à 4,8 m le 10/12
  (+0,37 m), et les estimations sautent d'une case IFFT de 0,29 m à l'autre ;
- les runs de 5,2 m à −67 dBm (MAE 1,5–1,6 m), absents à 36 canaux (runs écartés après
  l'incident). Les reprises de 5,2 m donnent une MAE de 0,38 m (72 canaux) et 0,53 m (36 canaux).

Sur les mêmes procédures, garder 54 ou 36 canaux répartis sur toute la bande déplace la médiane du
run de **1,6 cm au plus, à 5,2 m compris** (`paired_emulation.csv`). L'anomalie touche toutes les
configurations de la même façon : elle ne vient pas du nombre de canaux.

**Durée.** Le modèle linéaire T(N) = 1,31 ms + 0,139 ms × N redonne les médianes mesurées
(6,3 / 8,8 / 11,3 ms) à 0,04 ms près.

- Énergie totale : E(N) = 139 µJ + 6,7 µJ × N donne 382 / 503 / 624 µJ. Les médianes mesurées
  valent 375 / 520 / 618 µJ, soit un écart de 17 µJ au plus (3 %). La droite est un ajustement
  sur les 128 runs ; les valeurs annoncées sont des médianes.
- **Disponibilité des données du réflecteur** : la réception RAS commence toujours 16,6 ms après le
  début du burst CS, au premier événement de connexion qui suit (intervalle de 20 ms). Elle finit
  19,2 / 20,4 / 21,6 ms après le début du burst (36/54/72).
  - Passer de 72 à 36 canaux raccourcit le burst de 5,0 ms (−44 %), mais ce délai de 2,4 ms
    seulement (−11 %).
  - Ce délai est une borne basse du temps avant le calcul de la distance. La latence de bout en
    bout n'est pas mesurée.

### Interprétation (à confirmer)

- **Dispersion** : la dispersion mesurée est dominée par l'IFFT de `cs_de`, qui saute entre cases de
  0,29 m, et par des procédures aberrantes (σ classique ≫ σ robuste). La LS slope n'est pas meilleure
  ici.
- **Énergie** : la console de journalisation est le premier poste (56–62 %) ; c'est un coût du
  banc de mesure, pas du ranging. Elle croît aussi avec N (une ligne I/Q par canal), ce qui gonfle
  la pente de l'énergie totale (6,7 µJ par canal contre 1,8 µJ pour l'échange). Le chiffre à
  retenir pour le papier est l'énergie d'échange **côté initiateur** : 91 / 122 / 153 µJ par
  procédure, avec une part fixe d'environ 26 µJ (connexion, mise en route) et 1,8 µJ par canal.
- **Second burst (~21–26 ms)** : il démarre sur l'événement de connexion qui suit la procédure et
  sa durée croît avec N (2,7 / 3,8 / 5,0 ms) : c'est compatible avec le transfert RAS des données
  du réflecteur, sans preuve directe (pas de trace radio).
- **Plancher de repos** : 0,35 mA à 36 canaux et 0,46 mA à 54 canaux, stable dans la journée ;
  la cause de cet écart n'est pas connue.
- **Anomalie de 5,2 m** : elle apparaît les deux jours, toujours avec un RSSI plus bas d'environ
  9 dB que les runs normaux à la même distance, et disparaît le 11/12 après l'incident de 17:45. Elle
  est donc liée à la propagation ou au placement (obstacle, orientation, évanouissement par le sol),
  pas au nombre de canaux. Le formulaire doit dire ce qui a changé entre 17:44 et 17:53.

### Limites

- Deux sessions avec le même montage, 3 runs consécutifs par case : la variabilité entre
  installations n'est pas mesurée.
- 4,9–5,2 m viennent du 11/12 et sont étalonnés avec le décalage du 10/12, sans mesure de
  référence ce jour-là.
- 5,1 m / 54 canaux n'a que 2 runs. Les 4 runs de 5,2 m de 17:53–17:56 ont le niveau reçu et les
  estimations des runs de 5,1 m ; leur distance est celle déclarée par l'équipe.
- Les 3 runs de 5,2 m / 36 canaux écartés après l'incident ne sont pas analysés : l'incident reste
  à documenter.
- Distances dans l'ordre croissant : distance et heure sont confondues ; à 5,2 m, le niveau reçu
  change de 9 dB au cours de la session du 11/12.
- Étalonnage évalué sur les mêmes données à 10–20,2 m (hors échantillon : moins de 1 cm d'écart).
- Énergie de l'initiateur seul, console active, synchronisation logicielle (fenêtres justes en durée).
- Découpage par phase fait par seuils sur le profil moyen (0,1 ms) : les frontières des phases et le
  débordement de la console à 72 canaux sont des estimations ; le réflecteur n'est pas mesuré.
- Vérité terrain, orientation et lieu non documentés (formulaire en attente).
