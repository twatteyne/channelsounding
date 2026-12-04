# Expérimentation — orientation des antennes et distance (03/12/2026)

Mesure de distance par **Bluetooth Channel Sounding** (Phase-Based Ranging) entre deux
nRF54L15 DK, pour **4 distances** et **3 orientations** des cartes, avec collecte des
données brutes nécessaires pour :

1. comparer les deux estimateurs de Nordic (`ifft`, `phase_slope`) à la distance réelle ;
2. tester d'autres algorithmes d'estimation à partir des I/Q par canal ;
3. estimer la distance à partir du **RSSI** des deux cartes et la comparer au PBR.

| | |
|---|---|
| Date | 3 décembre 2026, 15:02 → 16:21 (heure locale, début du premier et du dernier enregistrement) |
| Opérateurs | Lova RAFANOMEZANTSOA, Ny Hasina VAGNO, Alexandre Douyere |
| Cartes | 2 × nRF54L15 DK (PCA10156) — une initiatrice, une réflectrice |
| Firmware | [`ras_initiator`](../../ras_initiator) et [`ras_reflector`](../../ras_reflector), commit `4da736e` |
| Données | 14 logs série de l'initiateur (5 à 19 s chacun, 20 à 75 procédures traitées) → [`data/`](data) |

---

## 1. Dispositif

### 1.1 Environnement

Les mesures ont été faites dans une **enceinte isolée** : absorbants RF en mousse pyramidale
sur 5 faces, **face du haut sans mousse**. Chaque carte est fixée par un support imprimé
en 3D en haut d'un mât en profilé aluminium, et reliée au PC par son câble USB
(alimentation + port série).

| Vue d'ensemble | Carte en vis-à-vis | Les deux mâts |
|---|---|---|
| ![environnement 1](media/photos/environment_1.jpg) | ![environnement 2](media/photos/environment_2.jpg) | ![environnement 3](media/photos/environment_3.jpg) |

### 1.2 Les trois positions

L'antenne de la nRF54L15 DK est une **antenne PCB** située à l'extrémité opposée au
connecteur USB (côté logo NORDIC). La distance `d` est mesurée **carte à carte**.

![Schéma des 3 positions](media/positions.svg)

| Position | Description | Photo |
|---|---|---|
| **1 — parallèle** `\| \|` | Cartes debout sur la tranche, plans parallèles, **faces composants en vis-à-vis**, antennes du **même côté**. | ![position 1](media/photos/position_1.jpg) |
| **2 — face à face** `_ _` | Cartes debout sur la tranche, **alignées bout à bout** dans le même plan, **antennes pointées l'une vers l'autre**. | ![position 2](media/photos/position_2.jpg) |
| **3 — parallèle inversé** `\| \|` | **Symétrique de la position 1** : chaque carte est tournée de 180° sur elle-même, les **faces arrière** sont en vis-à-vis et les antennes passent **de l'autre côté** (toujours du même côté pour les deux cartes). | ![position 3](media/photos/position_3.jpg) |

> Les photos de positions ont été prises hors enceinte, pour illustrer l'orientation.

### 1.3 Configuration Channel Sounding

| Paramètre | Valeur |
|---|---|
| Mode | main mode 2 (PBR), **sans** sous-mode RTT |
| Canaux | 72 canaux (2–22 et 26–76), une procédure = **75 steps** (3 steps mode 0 + 72 steps mode 2) |
| Chemins d'antenne | 1 (`A1_B1`) |
| PHY | LE 2M |
| Puissance TX sélectionnée | 0 dBm (valeur retournée par le contrôleur, lignes `PWR`) |
| Estimation embarquée | `cs_de` de Nordic : `ifft` et `phase_slope`, **médiane glissante sur 9 procédures** |
| Console | UART 115200 bauds, initiateur uniquement |

---

## 2. Protocole

1. Fixer les deux cartes dans la position voulue, à la distance `d` (carte à carte).
2. Vérifier que l'initiateur est connecté au réflecteur et que les procédures CS s'enchaînent.
3. Enregistrer la console série de l'initiateur (un fichier par configuration, 5 à 19 s).
4. Changer de position, puis de distance.

Ordre réel des acquisitions (voir [`data/manifest.csv`](data/manifest.csv)) : 1,0 m → 0,9 m →
0,8 m → 0,7 m, les trois positions à chaque distance. Deux configurations ont été
**répétées** en fin de session pour évaluer la reproductibilité : 0,8 m pos3 et 0,9 m pos1.

| Distance | pos1 | pos2 | pos3 |
|---|---|---|---|
| 1,0 m | 1 | 1 | 1 |
| 0,9 m | **2** | 1 | 1 |
| 0,8 m | 1 | 1 | **2** |
| 0,7 m | 1 | 1 | 1 |

---

## 3. Données

```
data/
├── manifest.csv      une ligne par fichier : distance, position, n° de répétition, heure,
│                     nombre de procédures, empreinte SHA-256, nom d'origine
└── raw/              logs série bruts, NON modifiés (seul le nom a été normalisé)
    └── AAAAMMJJ-HHMMSS_dXXXcm_posN.txt
```

Chaque ligne est préfixée par l'horodatage du terminal série (`HH:MM:SS:mmm -> `).
Types de lignes utiles :

| Ligne | Format | Fréquence |
|---|---|---|
| I/Q par canal | `qi_init;qi_refl;channel;antenna;I_init;Q_init;I_refl;Q_refl` | 72 par procédure |
| Puissance | `PWR;counter;tx_dbm;rssi_init_dbm;rssi_refl_dbm;path_loss_db;n_init;n_refl` | 1 par procédure traitée |
| Distance Nordic | `I: Latest distance estimates on antenna path 0: ifft: X, phase_slope: Y meters` | 1 par procédure traitée |
| Steps | `Nb steps reported 75` | 1 par sous-événement |
| Procédure perdue | `I: Ranging data dropped as peer ranging counter doesn't match …` | voir manifeste |

- **I/Q** : PCT 12 bits signés de l'initiateur et du réflecteur (`channel` = index de canal CS,
  `qi_*` = indicateur de qualité du ton, 0 = bon).
- **RSSI** : moyenne du `Packet_RSSI` des 3 steps mode 0 de la procédure, mesuré par
  l'initiateur (`rssi_init`) et par le réflecteur (`rssi_refl`, reçu via RAS) ;
  `path_loss_db = tx_dbm − rssi_refl_dbm`.
- Les distances `ifft` / `phase_slope` affichées sont des **médianes glissantes sur 9 procédures**
  et non des valeurs par procédure.

---

## 4. Analyse

Scripts dans [`analysis/`](analysis), résultats régénérables dans [`analysis/results/`](analysis/results).

```bash
cd analysis
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
./run_all.sh
```

| Script | Sortie | Contenu |
|---|---|---|
| `plot_rssi_distance.py` | `rssi_vs_distance.png` | RSSI (initiateur, réflecteur) en fonction de la distance, par position |
| `plot_distance_estimate.py` | `distance_estimate_vs_distance.png` | `ifft` et `phase_slope` en fonction de la distance, régression par position |
| `rssi_to_distance.py` | `rssi_distance_vs_distance.png` | Distance déduite du RSSI (modèle log-distance : espace libre, calibré à 1 m, ajusté en leave-one-out), erreurs comparées au PBR |
| `compare_methods.py` | `compare_methods_by_position.png/.csv` | Toutes les méthodes, une figure par position |

Chaque script écrit aussi son tableau numérique dans `results/<script>.txt`.

### Figures

![RSSI vs distance](analysis/results/rssi_vs_distance.png)

![Distance estimée (PBR) vs distance réelle](analysis/results/distance_estimate_vs_distance.png)

![Distance depuis le RSSI](analysis/results/rssi_distance_vs_distance.png)

![Comparaison des méthodes par position](analysis/results/compare_methods_by_position.png)

### Erreurs globales (14 fichiers, 0,7–1,0 m)

| Méthode | Biais | MAE | RMSE | Erreur max |
|---|---|---|---|---|
| RSSI, espace libre (sans calibration) | +0,40 m | 0,40 m | 0,45 m | 0,87 m |
| RSSI, n = 2, calibré à 1 m | −0,05 m | 0,11 m | 0,13 m | 0,22 m |
| RSSI, A et n ajustés (leave-one-out) | +0,01 m | 0,09 m | 0,12 m | 0,27 m |
| PBR `ifft` (brut) | +0,77 m | 0,77 m | 0,79 m | 1,04 m |
| PBR `phase_slope` (brut) | +0,95 m | 0,95 m | 0,97 m | 1,25 m |

Source : [`analysis/results/rssi_to_distance.txt`](analysis/results/rssi_to_distance.txt).

---

## 5. Limites connues

- **Plage de distance courte** (0,7–1,0 m, pas de 10 cm) : du même ordre que les écarts dus
  au placement des cartes ; elle ne permet pas d'extrapoler aux longues distances.
- **Procédures perdues** : une partie des procédures n'est pas traitée par l'initiateur
  (`Ranging data dropped`, colonne `n_dropped_procedures` du manifeste), probablement à cause
  du volume de lignes I/Q sur l'UART à 115200 bauds.
- **RSSI** issu de seulement 3 steps mode 0 par procédure, non étalonné.
- **Console du réflecteur non enregistrée** : la puissance TX du réflecteur (`PWR_REFL`)
  n'est pas dans les données ; elle est supposée égale à celle de l'initiateur (même firmware,
  mêmes réglages).
- **Calibration à 1 m** évaluée sur les mêmes données (optimiste pour les points à 1 m).
