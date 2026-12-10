# Analyse — précision, énergie et temps selon le nombre de canaux et la distance (10/12/2026)

Analyse des acquisitions du 10 décembre 2026 faites avec [`acq.py`](../2026-12-08_full_exp/acquisition)
(protocole : [`2026-12-08_full_exp/Protocole expérimental.md`](../2026-12-08_full_exp/Protocole%20expérimental.md)).
Pour chaque run : validité, énergie et temps par procédure de l'initiateur (LPM01A), et distance
**recalculée par procédure** à partir des I/Q (portage exact de `cs_de` de Nordic, estimateurs Slope et FFT).

| | |
|---|---|
| Date | 10 décembre 2026, 05:51 → 13:26 (heure locale, horodatages des fichiers) |
| Cartes | 2 × nRF54L15 DK (PCA10156) |
| Firmware initiateur | [`ras_initiator`](../../ras_initiator), commit `07a2c9d` (choix 72/54/36 canaux par boutons, console 250000 bauds) |
| Mesure d'énergie | STM32 LPM01A sur l'initiateur, **1,8 V, 10 kHz** (valeurs lues dans `*_meta.json`) |
| Données | 130 runs × 4 fichiers (`_init.txt`, `_lpm.csv`, `_lpm.txt`, `_meta.json`), 1,6 Go, **non versionnés** (voir « Données ») |

## 1. Configuration

| Paramètre | Valeur |
|---|---|
| Mode | main mode 2 (PBR), sans RTT, PHY 2M, TX 0 dBm, 1 chemin d'antenne |
| Cartes de canaux | 72 (2–22, 26–76), 54 (3 canaux sur 4), 36 (1 canal sur 2), même bande |
| Période des procédures | 100 ms (mesuré : 10,0 procédures/s) |
| Durée d'un run | ~30 s, ~300 procédures |
| Distances déclarées | 0,8 · 1,0 · 1,2 · 2,0 · 4,8 · 5,0 · 5,2 · 10 · 15 · 19,8 · 20 · 20,2 m |

**Vérité terrain : non documentée** (points de référence, outil, environnement entre 10 et 20 m).
À compléter par l'équipe : le biais ci-dessous en dépend.

## 2. Validité des runs

Règles ([`analysis/analyse_runs.py`](analysis/analyse_runs.py)) : on ignore les procédures qui précèdent
le dernier changement de mode (`MODE;…`). Le nombre de canaux réel est le nombre de canaux distincts des
procédures. Un run est **valide** s'il a ≥ 200 procédures complètes, ≥ 80 % de procédures reçues
(compteur) et un rythme de 9 à 11 procédures/s.

| Statut | Runs |
|---|---|
| Valides | **101** (dont 93 sans réserve) |
| — reclassés en 72 canaux (étiquette c36 ou c54, oubli de bouton probable) | 4 : `111538`, `121137`, `122653`, `131411` |
| — 84 à 88 % de procédures reçues (72 canaux à 5,2 et 19,8 m) | 4 : `121740`, `121846`, `125450`, `125540` |
| Rejetés (départs avortés < 20 procédures, runs cassés) | 29 |

Runs valides par distance et nombre de canaux (`results/summary.txt`) : 2 à 5 par case,
**aucun en 72 canaux à 0,8 m** et un seul à 1,0 m en 72 canaux.

## 3. Résultats

### 3.1 Énergie et temps par procédure (initiateur, 1,8 V)

![Énergie par procédure](analysis/results/energie_par_procedure.png)

| Canaux | Énergie / procédure | radio | plateau ~3 mA (sortie série) | fond | durée radio | durée plateau |
|---|---|---|---|---|---|---|
| 36 | **0,380 mJ** | 0,102 mJ | 0,247 mJ | 0,031 mJ | 14,3 ms | 43 ms |
| 54 | **0,528 mJ** | 0,138 mJ | 0,369 mJ | 0,021 mJ | 16,9 ms | 62 ms |
| 72 | **0,628 mJ** | 0,177 mJ | 0,447 mJ | 0,004 mJ | 18,6 ms | 76 ms |

- L'énergie par procédure varie de moins de ±4 % entre 0,8 et 20,2 m pour un nombre de canaux donné.
- Procédures reçues : 100 % à 36 canaux, ≥ 98,6 % à 54 canaux, mais **88 à 96 %** à 72 canaux à 5,2 m et
  entre 19,8 et 20,2 m.

### 3.2 Précision (erreur = estimation − distance déclarée, par procédure)

![Erreur en fonction de la distance](analysis/results/erreur_vs_distance.png)

Moyenne des distances, hors 5,2 m (`results/precision_by_zone.csv`) :

| Estimateur | Canaux | Biais 0,8–5 m | σ 0,8–5 m | Biais 10–20 m | σ 10–20 m |
|---|---|---|---|---|---|
| Nordic IFFT | 36 / 54 / 72 | +0,60 / +0,56 / +0,57 | 0,33 / 0,31 / 0,30 | +0,55 / +0,50 / +0,47 | 0,30 / 0,42 / 0,48 |
| Slope (LS) | 36 / 54 / 72 | +0,90 / +0,85 / +0,87 | 0,37 / 0,33 / 0,22 | +0,57 / +0,61 / +0,57 | 0,38 / 0,74 / 0,74 |
| FFT | 54 / 72 | +0,85 / +0,87 | 0,27 / 0,22 | +0,54 / +0,53 | 0,20 / 0,28 |
| Nordic phase slope | 54 / 72 | +1,16 / +1,16 | 0,32 / 0,15 | +3,48 / +3,31 | 0,80 / 0,70 |

Régression estimation = a·d + b sur toutes les procédures (`results/summary.txt`) :
Nordic IFFT a = 1,00–1,01, b = +0,2 à +0,5 m ; Slope a ≈ 0,97, b = +1,0 à +1,3 m ;
Nordic phase slope a ≈ 1,13.

- Nordic phase slope vaut 0 à 36 canaux (produit de canaux adjacents, absents) : exclu à 36 canaux.
- FFT à 36 canaux : inutilisable (σ jusqu'à 10 m, sauts de repliement).
- RMSE après étalonnage d'un décalage constant, évalué en **leave-one-distance-out** :
  `results/precision_by_distance.csv` (colonne `rmse_cal`).

### 3.3 Points anormaux

- **5,2 m** : RSSI médian ≈ −70 dBm (−65,7 dBm à 10 m), 6 % de tons non HIGH, IFFT −1,0 à −1,6 m,
  Slope +1,9 à +2,5 m, quel que soit le nombre de canaux.
- **10 à 20 m** : RSSI quasi constant (−66 à −71 dBm).

## 4. Interprétation (à confirmer)

- L'énergie mesurée est dominée par le plateau à ~3 mA, dont la durée correspond au temps d'envoi des
  lignes de la console à 250000 bauds : c'est le coût du **log**, pas du Channel Sounding. La part
  « radio » (0,10 → 0,18 mJ) est la plus proche du coût du CS. Le découpage repose sur des seuils
  heuristiques (écart-type local > 1,2 mA = radio ; moyenne < 1,2 mA = fond).
- Le biais positif quasi constant (+0,5 m pour l'IFFT) évoque un décalage fixe (retard matériel ou
  référence de distance) ; à vérifier avec la définition de la vérité terrain.
- Le point à 5,2 m et le RSSI plat entre 10 et 20 m suggèrent un changement d'environnement
  (obstacle, couloir) : non documenté.

## 5. Limites

- 2 à 5 runs de 30 s par point, une seule orientation.
- L'énergie est celle de l'initiateur seul, console active ; le réflecteur n'est pas mesuré.
- L'étalonnage leave-one-distance-out utilise toutes les autres distances, y compris 5,2 m.

## 6. Données

Les fichiers bruts (1,6 Go, dont 1,5 Go de traces LPM01A) ne sont **pas versionnés**. Ils restent dans
`experiments/2026-12-08_full_exp/acquisition/raw/` sur le poste d'acquisition.
[`data/manifest.csv`](data/manifest.csv) liste chaque fichier (taille, `sha256`, verdict du run) pour
vérifier une copie.

Format des noms : `AAAAMMJJ-HHMMSS_dXXXXcm_c<canaux>_tx<dBm>_s<session>_<rôle>.<ext>`.

## 7. Reproduire

```bash
cd analysis
pip install -r requirements.txt
RAW=/chemin/vers/raw ./run_all.sh        # par défaut ../../2026-12-08_full_exp/acquisition/raw
```

`run_all.sh` régénère `analysis/results/` et `data/manifest.csv` (~2 min).
[`cs_estimators.py`](analysis/cs_estimators.py) est une copie des fonctions de `xiao_analyse/xiao_cs.py`
(hors dépôt), pour que l'analyse soit autonome.
