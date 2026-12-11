# Plan d'intervention — nettoyage, découpe et analyse des données du 10/12/2026

Document autonome : il décrit l'état des données, les décisions prises et les étapes à suivre, dans
l'ordre, avec pour chacune l'entrée, la sortie, les vérifications et les commits. Rédigé le 11/12/2026.

---

## 0. Contexte

- **Projet** : mesure de distance par Bluetooth Channel Sounding, mode PBR (phase), entre deux
  nRF54L15 DK. Papier IEEE visé (WoWMoM 2027).
- **Question des données du 10/12** : précision et énergie de l'initiateur en fonction de la
  **distance** et du **nombre de canaux** (72, 54, 36), TX 0 dBm.
- **Plan prévu** (protocole v2, campagne A) :
  - 12 distances : 0,8 · 1,0 · 1,2 · 2,0 · 4,8 · 5,0 · 5,2 · 10 · 15 · 19,8 · 20,0 · 20,2 m ;
  - 3 configurations de canaux, **3 runs** par case, soit **108 runs** visés ;
  - environ 300 procédures par run (30 s, 1 procédure / 100 ms).

| Élément | Chemin (depuis `channelsounding/`) |
|---|---|
| Données brutes (1,7 Go, **non versionnées**) | `experiments/2026-12-08_full_exp/acquisition/raw/` |
| README des données brutes (inventaire des 117 runs, formats, pièges) | `…/acquisition/raw/README.md` |
| Script d'acquisition | `…/acquisition/acq.py` |
| Protocole | `experiments/2026-12-08_full_exp/Protocole expérimental.md` |
| Analyse existante (130 runs, faite le 10/12 à 13:39) | `experiments/2026-12-10_channels-energy-distance/` |
| Firmware initiateur utilisé | `ras_initiator/`, commit `07a2c9d` |

### Fichiers d'un run

Le nom suit `AAAAMMJJ-HHMMSS_dXXXXcm_c<N>_tx0_s1_<rôle>.<ext>`, et chaque run a 4 fichiers :

| Fichier | Contenu |
|---|---|
| `_init.txt` | console de l'initiateur ; chaque ligne est préfixée de l'heure du PC `HH:MM:SS:mmm -> ` |
| `_lpm.txt` | flux brut du LPM01A |
| `_lpm.csv` | `t_s,current_a`, 10 kHz ; `t_s = 0` à l'acquittement `start` |
| `_meta.json` | ports, réglages, `start_wall`, `monotonic_ns`, copie des lignes du manifeste |

Un fichier `manifest.csv` est commun à tous les runs.

Une **procédure**, dans `_init.txt`, c'est N lignes I/Q
`qi_init;qi_refl;channel;antenna;I_init;Q_init;I_refl;Q_refl`, suivies d'une ligne
`PWR;counter;tx_dbm;rssi_init;rssi_refl;path_loss;n_init;n_refl`. Viennent ensuite une ligne
`I: Latest distance estimates…` (médiane glissante sur 9 procédures) et une ligne `Nb steps reported N+3`.

## 1. État constaté (relu dans les fichiers le 10/12)

| Constat | Détail |
|---|---|
| Runs présents | 117, dont 112 exploitables |
| **Étiquette de canaux fausse** | `111538_d0500cm_c54`, `121137_d0500cm_c36`, `122653_d0520cm_c36` et `131411_d2000cm_c36` contiennent **72** tons par procédure, avec un courant d'environ 3,45 mA, typique des 72 canaux |
| Renommage incomplet | `102231_d0120cm_c36` : le log est bien à 36 canaux, mais `meta.json` (`stem`, `variant`, `manifest_rows[].file/variant`) et `manifest.csv` disent encore `c54` |
| Début de run à 72 canaux | 30 runs (de 08:40:57 à 11:13:00) commencent par `CS procedures disabled`, la configuration puis `MODE;t;id;N` ; les procédures **avant la dernière ligne `MODE`** sont à 72 canaux (jusqu'à 10 par run) |
| Runs illisibles (lignes hachées) | `090146`, `090738` et `092901` (1,0 m, c72), `093348` (1,0 m, c54), `104542` (2,0 m, c36) |
| `manifest.csv` | 303 lignes, soit 152 runs, alors que 117 sont présents : 35 runs supprimés par l'équipe (essais, départs avortés, runs incomplets) |
| 5,2 m | RSSI médian ≈ −70 dBm contre −62 dBm à 5,0 m et −66 dBm à 10 m ; 2 à 10 % de tons non HIGH ; distance Nordic de 7 à 9 m ; 84 à 96 % de procédures reçues en 72 canaux |
| `phase_slope` Nordic | vaut `-0.00` à 36 canaux (pas de canaux adjacents) |
| Analyse existante | n'intègre pas les 11 runs de 13:58 à 14:13 |

## 2. Règles de travail

1. **Copie intégrale avant toute modification**, vérifiée par `sha256`. On ne supprime jamais
   l'original.
2. Toute opération sur les données est faite **par un script versionné, rejouable et idempotent** :
   un second passage ne change rien. Pas de modification à la main.
3. Le dossier `raw/` ne reçoit que des **corrections d'identité** (noms, `meta.json`, manifeste). Les
   coupes de procédures et d'énergie vont dans un **dossier dérivé** `trimmed/`.
4. **Petits commits réguliers** : un commit par changement distinct, en Conventional Commits et en
   anglais, avec le footer `Co-Authored-By`. Faire `git pull --ff-only` avant de modifier et avant de
   pousser. Ne pousser que sur demande.
5. Branche dédiée : `data/2026-12-10-cleanup`, créée depuis `feat/initiator-channel-buttons`.
6. Les données (1,7 Go) ne vont pas dans git. On versionne les scripts, les manifestes, les journaux
   d'opérations (CSV) et les README.
7. Ne rien inventer sur le protocole (vérité terrain, lieu, hauteur) : passer par le formulaire de
   l'étape 3.
8. Python : `~/.pyenv/versions/3.13.9/bin/python`. Ne jamais `source` l'environnement NCS dans ce
   shell.

## 3. Décisions déjà prises

| Sujet | Décision |
|---|---|
| Nombre N de procédures gardées | **un seul N pour tous les runs**, N ≤ min et N multiple de 5, soit `N = 5 · ⌊min / 5⌋`. `min` est le plus petit nombre de procédures valides disponibles après la dernière ligne `MODE`, sur l'ensemble des runs exploitables ; (N >= 100) |
| Procédures « successives » | **consécutives dans le fichier** (blocs I/Q + `PWR` qui se suivent), même s'il y a des trous dans `counter`. Le nombre de trous est noté par run |
| Énergie | coupée sur **la fenêtre des N procédures** gardées, pas procédure par procédure (la synchronisation logicielle est précise à quelques ms ou dizaines de ms) |
| Runs non exploitables | comptés dans le bilan de complétude (étape 2), exclus de la découpe et de l'analyse |

## 4. Étapes

### Étape 0 — Préparation et copie de sauvegarde

- **Espace disque** : 12 Go libres le 11/12. Il faut 1,7 Go pour la copie et ≤ 1,7 Go pour `trimmed/`.
- **Action** :
  - copier `acquisition/raw/` vers `acquisition/raw_original_20261210/` avec `cp -a`, hors git ;
  - écrire `raw_original_20261210/SHA256SUMS` (sha256 complet de chaque fichier) ;
  - vérifier la copie avec `sha256sum -c` ;
  - ajouter `raw_original_*/`, `raw/` et `trimmed/` au `.gitignore` de l'expérience, puisque seuls
    les manifestes et les README de ces dossiers sont versionnés.
- **Vérification** : 469 fichiers, tous `OK`.
- **Commits** :
  - `chore(experiments): ignore raw and trimmed data of 2026-12-10` ;
  - `feat(experiments): add backup script for 2026-12-10 raw data` (`scripts/00_backup.sh`).

### Étape 1 — Corriger les étiquettes et régénérer le manifeste (points 1, 2, 4)

| Sous-étape | Script | Effet |
|---|---|---|
| 1a | `scripts/01_relabel.py` | renomme les 4 fichiers de chaque run mal étiqueté (`c54`/`c36` → `c72`) et met à jour leur `meta.json` (`stem`, `variant`, `manifest_rows[].file`, `manifest_rows[].variant`) ; écrit `relabel_log.csv` (ancien nom, nouveau nom, raison, sha256 avant et après) |
| 1b | même script | met à jour le `meta.json` de `102231_d0120cm_c36` (`c54` → `c36` partout) |
| 1c | `scripts/02_manifest.py` | **régénère** `manifest.csv` à partir des fichiers présents, avec les colonnes d'origine, le sha256 complet, la taille, le nombre de canaux réel et le statut (`ok` / `rejected:<cause>`). Il n'y a plus de ligne pour les 35 runs supprimés ; l'ancien manifeste est gardé sous `manifest_acq_original.csv` |

- **Vérification** :
  - le nombre de canaux de l'étiquette est égal au nombre de tons dans le log, pour 117 runs sur 117 ;
  - le manifeste a 117 runs et chaque fichier présent est listé ;
  - relancer le script ne change rien.
- **Commits** (un par sous-étape) :
  - `fix(experiments): relabel 4 runs recorded with 72 channels` ;
  - `fix(experiments): align meta.json of run 102231 with its 36-channel label` ;
  - `fix(experiments): regenerate manifest from the files kept on 2026-12-10`.

### Étape 2 — Bilan de complétude (point 6)

- **Script** : `scripts/03_completeness.py`.
- **Grille** : 12 distances × 3 configurations de canaux (72, 54, 36) × **3 runs visés**.
- **Sortie** : `results/completeness.csv` et un tableau dans le README. Pour chaque case :
  - nombre de runs exploitables ;
  - runs non exploitables présents (illisibles) ;
  - runs supprimés connus d'après l'ancien manifeste ;
  - statut `complet` (≥ 3 exploitables) / `incomplet`.
- **Constat attendu** (à confirmer par le script) :
  - 3 runs exploitables ou plus dans toutes les cases : 5 à 5,0 m et 4 à 5,2 m et 20,0 m en 72 canaux ;
  - les runs non exploitables se trouvent à 1,0 m (c72 et c54) et à 2,0 m (c36), tous déjà remplacés.
- **Décision** : s'il y a une case incomplète, il faut retourner mesurer avant l'étape 5.
- **Commit** : `feat(experiments): completeness check of the 2026-12-10 campaign`.

### Étape 3 — Formulaire pour l'équipe (point 10), en parallèle des étapes 4 et 5

- **Fichier** : `experiments/2026-12-08_full_exp/FORMULAIRE_session_20261210.md`, à remplir par
  l'équipe.
- **Rubriques** :
  - date et heures, opérateurs ;
  - lieu (nom, plan, photo), type de sol, météo, température, véhicules et personnes, scan Wi-Fi ;
  - cartes : numéro de série et rôle de chacune, commit du réflecteur ;
  - montage : supports, hauteur de chaque antenne (deux lectures), orientation (pos1/pos2/pos3) ;
  - vérité terrain : outil et résolution, points de référence (« carte à carte » ?), deux lectures par
    distance ;
  - ordre réel des distances et des configurations, trépied déplacé dans chaque triplet ;
  - incidents par run, et en particulier : ce qui a changé à 5,2 m (obstacle, personne, position du
    PC, câbles) et l'environnement entre 10 et 20 m (murs, couloir, clôture) ;
  - pourquoi certains runs ont été supprimés, et y a-t-il eu d'autres sessions (le nom dit `s1`).
- **Commit** : `docs(experiments): field form for the 2026-12-10 session`.

### Étape 4 — Découpe en N procédures et fenêtre d'énergie (points 3, 7)

| Sous-étape | Script | Effet |
|---|---|---|
| 4a | `scripts/04_list_premode.py` | pour les 30 runs avec `MODE` : liste des procédures qui précèdent la dernière ligne `MODE` (compteur, nombre de tons, heures) dans `results/premode_procedures.csv` |
| 4b | `scripts/05_count_valid.py` | pour chaque run exploitable, ne retient que les procédures **après** la dernière ligne `MODE` qui sont **valides** : exactement N_canaux lignes I/Q, de canaux distincts et appartenant à la carte. Calcule le plus long bloc consécutif dans le fichier, puis `min` sur tous les runs et **N = 5 · ⌊min / 5⌋** ; écrit `results/valid_procedures.csv` et `results/N_choice.txt` |
| 4c | `scripts/06_trim.py` | écrit `trimmed/<stem>_init.txt` avec les **N premières procédures valides consécutives**, en recopiant exactement les lignes d'origine (I/Q, `PWR`, `Latest`, `Nb steps`) avec leur horodatage |
| 4d | même script | écrit `trimmed/<stem>_lpm.csv` avec la **fenêtre d'énergie** (définie ci-dessous) |
| 4e | même script | écrit `trimmed/manifest.csv` : run, N, premier et dernier compteur, trous de compteur, `t0_s`, `t1_s`, énergie de la fenêtre, énergie par procédure, sha256 des fichiers source et produits |

- **Validité d'une procédure** : la référence est la règle « procédure complète » du protocole §7.2.
  Les lignes coupées par l'entrelacement `printk` / `LOG` sont rejetées par le format strict.
- **Fenêtre d'énergie** :
  - **`t0`** est l'heure de la ligne `PWR` de la procédure qui précède la première gardée ;
  - **`t1`** est l'heure de la ligne `PWR` de la dernière procédure gardée ;
  - la fenêtre couvre exactement N périodes de procédure, soit environ N × 100 ms ;
  - si la première procédure gardée est la toute première du fichier, `t0` est la première ligne
    I/Q moins 50 ms, et ce cas est signalé ;
  - **conversion** de l'heure d'une ligne vers `t_s` du LPM : `t_s = (heure_ligne − start_wall)`. On
    utilise la date de `start_wall` (`meta.json`), le décalage `nrf_recording − start` de
    `monotonic_ns` étant négligeable (< 1 ms) ;
  - **énergie** : `E = V · Σ I · Δt`, avec V = 1,8 V (`meta.json`) et Δt = 1 / 10 000 s.
- **Limites à écrire dans le README** : l'heure d'une ligne est son heure d'arrivée au PC (latence
  UART + USB). Ce décalage est presque constant, donc la **durée** de la fenêtre est juste et son
  **début** est connu à quelques ms ou dizaines de ms près. L'énergie de la fenêtre inclut la sortie
  console.
- **Vérifications** :
  - N procédures exactement par run ;
  - durée de la fenêtre ≈ N × 100 ms (±5 %) ;
  - énergie par procédure cohérente avec l'analyse du 10/12 (36 : 0,38 ; 54 : 0,53 ; 72 : 0,63 mJ) ;
  - aucun fichier de `raw/` modifié (sha256 inchangés).
- **Commits** :
  - `feat(experiments): list procedures recorded before the channel switch` ;
  - `feat(experiments): count valid consecutive procedures and choose N` ;
  - `feat(experiments): trim runs to N procedures with matching energy window`.

### Étape 5 — Analyses pour le papier et `run_all.sh` (points 8, 9)

`analysis/run_all.sh` est créé dès l'étape 1 et **complété à chaque nouveau script**. Il enchaîne :
relabel (contrôle seulement), manifeste, complétude, découpe, analyses, figures. Il écrit tout dans
`analysis/results/` et s'arrête à la première erreur (`set -euo pipefail`).

Les analyses portent sur `trimmed/`, avec N procédures par run. Chaque figure est régénérée par
script ; légendes et axes sont en anglais pour le papier.

| # | Figure / table | Question | Contenu |
|---|---|---|---|
| F1 | Montage et vue d'ensemble | contexte | schéma du banc et photo (sans EXIF) ; carte des 72, 54 et 36 canaux |
| F2 | Erreur en fonction de la distance | Q1 | erreur par procédure (boîtes ou médiane + P10–P90) pour IFFT Nordic, Slope et phase slope, en 72 canaux |
| F3 | Erreur en fonction du nombre de canaux | Q2 | même chose à 72, 54 et 36 canaux, pour 4 distances représentatives (1, 5, 10, 20 m) |
| F4 | CDF de l'erreur absolue | Q1/Q2 | une courbe par configuration de canaux, toutes distances, avec et sans étalonnage (leave-one-distance-out) |
| F5 | Sensibilité à ±20 cm | Q1 | Δd estimé en fonction de Δd réel, dans les triplets 0,8/1,0/1,2, 4,8/5,0/5,2 et 19,8/20,0/20,2 m |
| F6 | Énergie par procédure | énergie | énergie (mJ) par configuration de canaux, partie radio et partie console, sur toutes les distances |
| F7 | Compromis précision / énergie | Q2 | P90 de l'erreur en fonction de l'énergie par procédure, un point par configuration (front de Pareto) |
| F8 | RSSI et qualité en fonction de la distance | Q3 | RSSI médian, % de tons non HIGH et % de procédures reçues ; met en évidence 5,2 m |
| T1 | Table de synthèse | tout | biais, σ, MAE, RMSE, P90, avec et sans étalonnage, par configuration de canaux et par zone (0,8–5 m, 10–20 m) |
| T2 | Paramètres | méthode | configuration CS, banc, nombre de runs et de procédures |

Pour un papier de conférence IEEE, il faut viser **5 à 6 figures et 2 tables** dans le texte, soit F2,
F3 ou F4, F5, F6, F7 et F8. F1 est en option, les autres vont en annexe ou dans le dépôt.

**Commits** : un par script ou par figure, par exemple `feat(analysis): error vs distance per
estimator (2026-12-10)`.

### Étape 6 — Interprétation de la position à 5,2 m (point 5)

- **À partir de** : réponses au formulaire (étape 3), F8 et F2.
- **À écrire dans le README** :
  - **faits** : RSSI de −70 dBm contre −62 dBm à 5,0 m, % de tons non HIGH, % de procédures reçues,
    biais de chaque estimateur, nombre de runs ;
  - **interprétation** : obstacle ou personne dans l'ellipsoïde de Fresnel, réflexion (mur, véhicule),
    trajet direct affaibli, interférence destructive sol / direct. Chaque hypothèse est présentée
    avec ce qui la soutient ou l'écarte ;
  - **décision** pour le papier : garder 5,2 m en le signalant, ou l'exclure de l'étalonnage.
    Elle doit être justifiée **avant** de regarder l'effet sur les résultats.
- **Commit** : `docs(experiments): notes on the anomalous 5.2 m position`.

### Étape 7 — Papier (point 11)

- **Méthode** : figures d'abord (étape 5), puis le texte autour.
- **Structure imposée** : Abstract · Introduction · Context · Experiments · Results · Conclusion.
- **Format** : LaTeX, IEEE conférence, rédaction sur Overleaf.
- **Style** : celui de Thomas Watteyne, à partir de ses papiers publiés et d'exemples donnés par
  l'équipe. Ne rien lire dans `ne_pas_lire_preparation/` ni dans `rec/`.
- **Références** : seulement celles de `papers/` ou vérifiées ; aucun chiffre ni résultat inventé.
- **Commits** : dans le dépôt du papier, ou dans `paper/` si l'équipe le veut ici, une section par
  commit.

## 5. Arborescence visée

```
experiments/2026-12-08_full_exp/
├── PLAN_intervention.md            ce fichier
├── FORMULAIRE_session_20261210.md  étape 3
├── Protocole expérimental.md
├── acquisition/
│   ├── acq.py, README.md
│   ├── raw_original_20261210/      copie intégrale + SHA256SUMS (hors git)
│   ├── raw/                        données corrigées (noms, meta, manifeste) — hors git sauf README/manifest
│   └── trimmed/                    N procédures par run + fenêtre d'énergie — hors git sauf manifest
└── analysis/
    ├── run_all.sh
    ├── scripts/00_backup.sh … 06_trim.py, analyses
    └── results/                    CSV, figures (régénérés)
```

## 6. Questions encore ouvertes

1. **Template du papier** : où est-il (fichier local, Overleaf) ? Quels textes du superviseur
   prendre comme modèle de style ?
2. **Analyse existante** (`2026-12-10_channels-energy-distance/`) : faut-il la refaire dans
   `2026-12-08_full_exp/analysis/` (proposition) ou la mettre à jour sur place ?
3. **Seuil de N** : si `min` est très bas à cause d'un seul run (par exemple < 100), faut-il exclure ce
   run plutôt que réduire N pour tous ?

## 7. Ordre et dépendances

```
0 copie ─▶ 1 étiquettes + manifeste ─▶ 2 complétude ─┬─▶ 4 découpe ─▶ 5 analyses + run_all ─▶ 6 5,2 m ─▶ 7 papier
                                                     └─▶ 3 formulaire (équipe, en parallèle) ──────────▶ 6, 7
```

Si l'étape 2 trouve une case incomplète, il faut une nouvelle mesure avant l'étape 5.



