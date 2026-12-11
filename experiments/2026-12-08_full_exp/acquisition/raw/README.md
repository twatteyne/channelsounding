# Données brutes du 10/12/2026 : distance × nombre de canaux × énergie

Ce dossier contient les sorties brutes de [`acq.py`](../acq.py) pour la journée de mesure du
**10 décembre 2026**. Ce README rassemble ce qu'il faut savoir pour réutiliser les fichiers.
Les chiffres viennent des fichiers eux-mêmes (`*_meta.json`, `manifest.csv`, lignes des logs), relus le
10/12/2026. Ce qui n'est pas dans les fichiers est marqué **« non documenté »**.

> **Mise à jour du 11/12/2026 ([plan d'intervention](../../PLAN_intervention.md)).** Les fichiers
> d'origine sont copiés, en lecture seule, dans `../raw_original_20261210/` (avec `SHA256SUMS`). Ce
> dossier n'a reçu que des **corrections d'identité**, faites par
> [`01_relabel.py`](../../analysis/scripts/01_relabel.py) et journalisées dans `relabel_log.csv` :
> les 4 runs du §5.1 s'appellent maintenant `…_c72_…`, et le `meta.json` de `102231` dit `c36`.
> Le contenu des `_init.txt`, `_lpm.txt` et `_lpm.csv` n'a pas changé. `manifest.csv` est régénéré
> par [`02_manifest.py`](../../analysis/scripts/02_manifest.py) (une ligne par fichier, sha256
> complet, statut) ; celui d'`acq.py` est gardé dans `manifest_acq_original.csv`. Les noms et
> l'inventaire ci-dessous sont **ceux d'avant la correction**.
>
> **Session du 11/12/2026 (16:40–17:56), même montage.** 42 runs à 4,9 / 5,0 / 5,1 / 5,2 m
> (et un essai de 4,6 s) ont été ajoutés ici, sauvegardés d'abord dans `../raw_original_20261211/`.
> Leurs lignes d'`acq.py` sont gardées dans `manifest_acq_20261211.csv`. Quatre runs enregistrés à
> 5,2 m mais nommés 5,1 m ont été renommés (déclaration de l'équipe, `relabel_log.csv`). Les runs du
> 10/12 à 5,0 et 5,2 m, remplacés par cette session, et les runs écartés sont rangés dans `autres/`
> avec leur raison (`exclusion_log.csv`, [`01b_exclude.py`](../../analysis/scripts/01b_exclude.py)).
> **Décision du 12/12/2026 (équipe)** : 4,8, 4,9, 5,1 et 5,2 m sont retirés de l'analyse ; seuls
> les runs de 5,0 m du 11/12 restent autour de 5 m. Les 37 runs de ces distances sont dans `autres/`
> (même mécanisme, rien n'est supprimé).
> L'inventaire ci-dessous ne décrit que le 10/12 ; l'état à jour est dans `manifest.csv` et dans
> [`analysis/README.md`](../../analysis/README.md).
>
> **Ne jamais modifier les fichiers à la main.** Toute correction passe par un script. Ce dossier
> n'est **pas versionné** (1,7 Go), sauf ce README et les manifestes.

## 1. En bref

| | |
|---|---|
| Date | 10/12/2026. Fichiers présents : runs de **08:40:57 à 14:13:01** (heure locale du PC) |
| Contenu | **117 runs** × 4 fichiers (`_init.txt`, `_lpm.txt`, `_lpm.csv`, `_meta.json`) + `manifest.csv`, soit 469 fichiers |
| Runs exploitables | **112** (5 rejetés : logs illisibles, voir §5) |
| Variables | distance (12 valeurs, 0,8 à 20,2 m) × nombre de canaux CS (72, 54, 36) |
| Constantes | TX 0 dBm (lu dans chaque ligne `PWR`), session `s1`, mode 2 (PBR) sans RTT, 1 chemin d'antenne |
| Durée d'un run | ~30 s, ~300 procédures (1 procédure / 100 ms) |
| Protocole | [`../../Protocole expérimental.md`](../../Protocole%20expérimental.md) (v2), campagne A (§6.1) |
| Analyse existante | [`experiments/2026-12-10_channels-energy-distance/`](../../../2026-12-10_channels-energy-distance/README.md) : porte sur 130 runs, faite à 13:39, **avant** les 11 derniers runs (voir §6) |

### Runs exploitables par distance et nombre de canaux **réels**

Le nombre de canaux réels est le nombre de tons par procédure dans le log, pas l'étiquette du nom de
fichier (voir §5.1).

| d (m) | 72 | 54 | 36 |
|---|---|---|---|
| 0,8 | 3 | 3 | 3 |
| 1,0 | 3 | 3 | 3 |
| 1,2 | 3 | 3 | 3 |
| 2,0 | 3 | 3 | 3 |
| 4,8 | 3 | 3 | 3 |
| 5,0 | 5 | 3 | 3 |
| 5,2 | 4 | 3 | 3 |
| 10 | 3 | 3 | 3 |
| 15 | 3 | 3 | 3 |
| 19,8 | 3 | 3 | 3 |
| 20,0 | 4 | 3 | 3 |
| 20,2 | 3 | 3 | 3 |

Les triplets 0,8/1,0/1,2 m, 4,8/5,0/5,2 m et 19,8/20,0/20,2 m servent à mesurer la **sensibilité à un
déplacement de ±20 cm** (protocole §6.1).

## 2. Dispositif

| Élément | Valeur | Source |
|---|---|---|
| Cartes | 2 × nRF54L15 DK (PCA10156) | protocole, analyse |
| Firmware initiateur | [`ras_initiator`](../../../../ras_initiator), commit **`07a2c9d`** : choix 72/54/36 canaux par les boutons de la DK, console à 250000 bauds, sorties I/Q + `PWR` | `git log`, lignes `MODE` |
| Firmware réflecteur | [`ras_reflector`](../../../../ras_reflector) ; commit **non documenté** | — |
| Console initiateur | `/dev/ttyACM2`, 250000 bauds, sans contrôle de flux | `*_meta.json` |
| Console réflecteur | **non enregistrée** (`ports.refl = null`) : pas de `PWR_REFL` | `*_meta.json` |
| Mesure de courant | X-NUCLEO-LPM01A sur `/dev/ttyACM0` (3 686 400 bauds), **10 kHz**, **1,8 V**, sur l'**initiateur** | `*_meta.json`, analyse |
| Synchronisation | logicielle (horloge monotone du PC). `t_s = 0` à l'acquittement `start` du LPM01A ; l'enregistrement série démarre juste après | `*_meta.json` (`sync`, `monotonic_ns`) |
| Hauteur, orientation, lieu, outil de mesure de la distance, points de référence | **non documentés** pour le 10/12. Le protocole prévoit 1,30 m, extérieur, « carte à carte » ; à confirmer par l'équipe | — |
| Opérateurs, météo, scan Wi-Fi, numéros de série | **non documentés** (pas de `sessions.csv`) | — |

## 3. Configuration CS (relue dans les logs)

Les runs qui commencent par un changement de mode contiennent la configuration complète. Les
29 blocs `CS procedures enabled` de ces logs sont tous identiques :

| Paramètre | Valeur |
|---|---|
| Mode | 2 (PBR), `mode_0_steps` 3, `rtt_type` AA only (RTT non utilisé) |
| Sélection des canaux | algorithme #3b, forme « hat », `ch3c_jump` 2, `channel_map_repetition` 1 |
| PHY | synchro LE 1M (CS en 2M d'après le protocole) |
| Temps | `t_ip1` 30 µs, `t_ip2` 20 µs, `t_fcs` 60 µs, `t_pm` 10 µs |
| Procédure | sous-événement 16 000 µs, 1 sous-événement par événement, `event interval` 2, `procedure interval` 5, longueur max 128 |
| Puissance | `TX power: 0 dbm` (et `tx_dbm = 0` dans **toutes** les lignes `PWR`) |
| Antennes | `antenna configuration index` 0 (1 chemin) |

| Mode bouton (`MODE;…;config;N`) | N | `channel_map` | Canaux (indices CS) |
|---|---|---|---|
| 0 | 72 | non relue dans ces logs | 2–22, 26–76 |
| 1 | 54 | `0x0EEEEEEEEEEEEC5DDDDC` | 3 canaux sur 4 de la liste des 72 (2, 3, 4, 6, 7, 8, 10…) |
| 2 | 36 | `0x0AAAAAAAAAAAA8555554` | 1 sur 2 (2, 4, …, 22, 27, 29, …, 75) |

Steps par procédure : N + 3 (`Nb steps reported` 75, 57, 39).

## 4. Fichiers et formats

Nom : `AAAAMMJJ-HHMMSS_dXXXXcm_c<canaux>_tx<dBm>_s<session>_<rôle>.<ext>`, avec l'heure de début du run.
**L'étiquette `c<canaux>` est saisie à la main** : elle peut être fausse (§5.1).

| Fichier | Taille typique (run de 30 s) | Contenu |
|---|---|---|
| `*_init.txt` | 0,5–0,9 Mo | console de l'initiateur, chaque ligne préfixée `HH:MM:SS:mmm -> ` (heure du PC à la réception) |
| `*_lpm.txt` | 2,7 Mo | flux brut du LPM01A, non modifié (`PowerShield > ack start`, `TimeStamp: …`, échantillons `2195-08` = 2195·10⁻⁸ A) |
| `*_lpm.csv` | 6,6 Mo | `t_s,current_a`, 10 000 échantillons/s, `t_s` = index / 10 000 |
| `*_meta.json` | 1,6 ko | stem, distance, variante, ports, débits, réglages LPM, heures (murale + `monotonic_ns` : `start`, `nrf_recording`, `nrf_stop`, `stop`), copie des lignes du manifeste |
| `manifest.csv` | — | ajouté par `acq.py` à chaque run : comptages, compteurs de procédure, `sha256_16` (16 premiers caractères), voir §5.4 |

### Lignes de `*_init.txt`

| Ligne | Format | Remarque |
|---|---|---|
| I/Q par ton | `qi_init;qi_refl;channel;antenna;I_init;Q_init;I_refl;Q_refl` | N lignes par procédure, **avant** la ligne `PWR` ; `qi` 0 = qualité HIGH |
| Puissance | `PWR;counter;tx_dbm;rssi_init_dbm;rssi_refl_dbm;path_loss_db;n_init;n_refl` | 1 par procédure traitée ; RSSI issus des 3 steps mode 0 (`n_* = 3`) |
| Distance Nordic | `I: Latest distance estimates on antenna path 0: ifft: X, phase_slope: Y meters` | **médiane glissante sur 9 procédures**, pas une valeur par procédure |
| Steps | `Nb steps reported 75` | N + 3 |
| Mode | `MODE;uptime_ms;config_id;n_channels` | changement de canaux par bouton (30 runs, au début du fichier) |
| Config | `I: CS config creation complete.` + lignes ` - …` ; `I: CS procedures enabled:` + ` - …` | après chaque `MODE` |
| Pertes | `I: Dropped subevent results. Waiting for ranging data from peer.` ; `W: All subevents in ranging counter N were aborted` | rares (§5.6) |

Pour relire les I/Q et recalculer la distance par procédure : `xiao_analyse/xiao_cs.py` (portage de
`cs_de`) ou sa copie autonome
[`cs_estimators.py`](../../../2026-12-10_channels-energy-distance/analysis/cs_estimators.py).

## 5. Pièges et anomalies (à gérer dans les scripts)

### 5.1 Étiquette de canaux fausse dans 4 runs

Le bouton n'a probablement pas été appuyé. Le log montre 72 tons par procédure et un courant de
~3,45 mA, typique des 72 canaux :

| Run | Étiquette | Réel |
|---|---|---|
| `20261210-111538_d0500cm` | c54 | 72 |
| `20261210-121137_d0500cm` | c36 | 72 |
| `20261210-122653_d0520cm` | c36 | 72 |
| `20261210-131411_d2000cm` | c36 | 72 |

À l'inverse, `20261210-102231_d0120cm_c36_tx0_s1_*` a été **renommé** de c54 en c36 après
l'acquisition. Son log contient bien 36 canaux, mais son `meta.json` et `manifest.csv` disent encore
`c54_tx0_s1`. Toujours déterminer N à partir des tons du log.

### 5.2 Changement de mode au début de 30 runs (08:40 → 11:13)

Ces logs commencent par `CS procedures disabled`, `MODE;…` puis la configuration. Les **premières
procédures sont donc encore à 72 canaux** (jusqu'à 10 par run), parfois incomplètes. Il faut ignorer
tout ce qui précède la dernière ligne `MODE`. Les runs suivants (à partir de 11:13:56) n'ont pas de ligne
`MODE` : le mode avait été choisi avant le lancement.

### 5.3 Runs rejetés (5)

Lignes hachées (octets perdus ou mélangés, ex. `PWR;47.7;3I: Lattance a path…`). La cause n'est pas
établie : un deuxième programme lisait peut-être le port en même temps. Le `manifest.csv` leur attribue
quand même des `n_pwr_lines` (lignes `PWR` fragmentées).

| Run | Durée | Autres runs exploitables au même point |
|---|---|---|
| `090146_d0100cm_c72` | 316 s | `140205`, `140251` (1,0 m, c72) |
| `090738_d0100cm_c72` | 1014 s | idem |
| `092901_d0100cm_c72` | 180 s | idem |
| `093348_d0100cm_c54` | 283 s | `093250`, `100733`, `140404` |
| `104542_d0200cm_c36` | 59 s | `104225`, `104944`, `140539` |

### 5.4 `manifest.csv` ≠ contenu du dossier

`manifest.csv` a 303 lignes (152 runs) pour **117 runs présents**. Il manque 35 runs (71 fichiers) :

- 05:51 → 08:25 : essais à 5 m et 0,8 m (dont 2 runs vides), supprimés avant l'analyse ;
- 24 départs avortés ou runs cassés (< 20 procédures), rejetés par l'analyse puis supprimés.

Aucun fichier présent ne manque dans le manifeste. Le manifeste de l'analyse donne le `sha256` complet
et la taille. Les 106 fichiers communs ont la même taille.

### 5.5 `phase_slope` de Nordic inutilisable à 36 canaux

Avec 36 canaux (1 sur 2), `cs_de` affiche `phase_slope: -0.00`, car il n'y a pas de canaux adjacents.
L'IFFT reste valable.

### 5.6 Distances et RSSI particuliers

- **5,2 m** : RSSI médian ≈ −70 dBm (≈ −62 dBm à 5,0 m et −66 dBm à 10 m), 2 à 10 % de tons non
  HIGH, distance Nordic ≈ 7–9 m. Environnement probablement différent ; **non documenté**.
- **10 → 20 m** : RSSI presque plat (−65 à −71 dBm).
- Quelques procédures `dropped` / `aborted` en 72 canaux à 5,2 m et 19,8–20 m (84 à 96 % reçues).

### 5.7 Autres

- `printk` et `LOG_INF` s'entrelacent, donc certaines lignes sont coupées. Ne garder que celles qui
  correspondent exactement au format.
- Le compteur de procédure (`PWR;counter`) repart de 1 ou 2 à chaque run : le réflecteur et la
  connexion sont probablement relancés entre deux runs (`acq.py` envoie `htc` au LPM01A, qui coupe l'alimentation de la carte ; voir `../README.md`).
- Le courant moyen inclut la sortie console à 250000 bauds (plateau ~3 mA). C'est le coût du log, pas
  seulement du CS (analyse §4).

## 6. Après l'analyse du 10/12 (13:39)

11 runs ont été ajoutés de 13:58 à 14:13 pour combler les trous : 72 canaux à 0,8 m (3) et à 1,0 m (2),
et un run de remplacement à 54 canaux (1,0 et 5,0 m) et à 36 canaux (2,0, 5,0, 5,2 et 20,0 m). Les
24 runs rejetés ont été supprimés. **Il faut relancer `run_all.sh`** de l'analyse pour intégrer ces
runs. La règle de l'analyse « ≥ 200 procédures complètes, ≥ 80 % reçues, 9–11 proc./s » reste
valable.

Courant moyen de l'initiateur par run (112 runs exploitables, `lpm_mean_current_a`) :

| Canaux réels | Runs | min | médiane | max |
|---|---|---|---|---|
| 36 | 36 | 2,06 mA | 2,13 mA | 2,39 mA |
| 54 | 36 | 2,82 mA | 2,93 mA | 3,09 mA |
| 72 | 40 | 3,34 mA | 3,47 mA | 3,69 mA |

## 7. Éléments connexes

| Chemin | Rôle |
|---|---|
| [`../acq.py`](../acq.py), [`../README.md`](../README.md) | script d'acquisition (série + LPM01A), options, limites |
| [`../../Protocole expérimental.md`](../../Protocole%20expérimental.md) | protocole v2 (plan, vérité terrain prévue, métriques) |
| [`experiments/2026-12-10_channels-energy-distance/`](../../../2026-12-10_channels-energy-distance/README.md) | analyse : validité, énergie et temps par procédure, précision (IFFT, Slope, FFT, phase slope), `data/manifest.csv` avec les `sha256` |
| [`../logs/`](../logs) | logs du **08/12** (VS Code + STM32CubeMonitor-Power `.stpm`, 72 canaux, h = 1,30 m, 0,8/1,0/1,2 m) : essais précédents, pas les données du 10/12 |
| [`ras_initiator`](../../../../ras_initiator) @ `07a2c9d`, [`ras_reflector`](../../../../ras_reflector) | firmwares |
| `xiao_analyse/xiao_cs.py` (hors dépôt) | lecture des logs, portage `cs_de`, estimateurs |

## 8. À compléter par l'équipe

- vérité terrain : outil, points de référence, deux lectures par placement ;
- lieu, hauteur des antennes, orientation (pos1/2/3), photos ;
- commit du réflecteur, numéros de série des cartes et rôle de chacune ;
- ordre réel des distances et incidents, en particulier pour 5,2 m et le passage de 10 à 20 m ;
- statut de « session 1 » : y a-t-il eu d'autres sessions ?

## Annexe — inventaire des 117 runs

Colonnes :

- *Proc. (PWR)* : lignes `PWR` lisibles.
- *Proc. complètes* : procédures dont le nombre de tons est le plus fréquent du run et dont tous les
  canaux sont distincts.
- *RSSI init.* : médiane de `rssi_init_dbm`.
- *I moyen* : `lpm_mean_current_a`.

Ce tableau a été généré à partir des fichiers le 10/12/2026.

| Heure | d (m) | Étiquette | Canaux réels | Proc. (PWR) | Proc. complètes | RSSI init. méd. (dBm) | I moyen (mA) | Remarques |
|---|---|---|---|---|---|---|---|---|
| 08:40:57 | 0.8 | c54 | 54 | 302 | 298 | -45.3 | 2.82 | `MODE` au début |
| 08:42:13 | 0.8 | c54 | 54 | 303 | 284 | -46.3 | 2.87 | `MODE` au début |
| 08:43:24 | 0.8 | c54 | 54 | 302 | 274 | -45.7 | 2.87 | `MODE` au début |
| 08:54:10 | 0.8 | c36 | 36 | 302 | 290 | -46.7 | 2.08 | `MODE` au début |
| 08:55:14 | 0.8 | c36 | 36 | 302 | 287 | -45.0 | 2.11 | `MODE` au début |
| 08:56:34 | 0.8 | c36 | 36 | 303 | 282 | -45.3 | 2.15 | `MODE` au début |
| 13:58:43 | 0.8 | c72 | 72 | 301 | 289 | -43.7 | 3.48 | après l'analyse du 10/12 |
| 13:59:30 | 0.8 | c72 | 72 | 300 | 296 | -44.3 | 3.48 | après l'analyse du 10/12 |
| 14:00:16 | 0.8 | c72 | 72 | 300 | 291 | -44.7 | 3.47 | après l'analyse du 10/12 |
| 09:00:38 | 1 | c72 | 72 | 300 | 299 | -47.0 | 3.40 |  |
| 09:01:46 | 1 | c72 | — | — | — | — | 3.27 | **rejeté : lignes hachées, aucune procédure lisible** |
| 09:07:38 | 1 | c72 | — | — | — | — | 3.34 | **rejeté : lignes hachées** |
| 09:29:01 | 1 | c72 | — | — | — | — | 3.43 | **rejeté : lignes hachées** |
| 09:32:50 | 1 | c54 | 54 | 303 | 285 | -47.3 | 2.97 | `MODE` au début |
| 09:33:48 | 1 | c54 | — | — | — | — | 2.94 | **rejeté : lignes hachées** |
| 10:07:33 | 1 | c54 | 54 | 302 | 269 | -47.7 | 2.96 | `MODE` au début |
| 10:08:58 | 1 | c36 | 36 | 303 | 266 | -47.3 | 2.26 | `MODE` au début |
| 10:10:27 | 1 | c36 | 36 | 302 | 277 | -47.0 | 2.21 | `MODE` au début |
| 10:11:31 | 1 | c36 | 36 | 303 | 279 | -47.3 | 2.23 | `MODE` au début |
| 14:02:05 | 1 | c72 | 72 | 301 | 288 | -46.3 | 3.46 | après l'analyse du 10/12 |
| 14:02:51 | 1 | c72 | 72 | 301 | 288 | -46.7 | 3.42 | après l'analyse du 10/12 |
| 14:04:04 | 1 | c54 | 54 | 301 | 300 | -46.3 | 2.90 | après l'analyse du 10/12 |
| 10:14:21 | 1.2 | c72 | 72 | 300 | 299 | -48.3 | 3.52 |  |
| 10:15:20 | 1.2 | c72 | 72 | 300 | 299 | -48.0 | 3.57 |  |
| 10:18:44 | 1.2 | c72 | 72 | 301 | 299 | -48.7 | 3.48 |  |
| 10:22:31 | 1.2 | c36 | 36 | 302 | 276 | -48.0 | 2.22 | `MODE` au début; renommé c54→c36 (meta : c54) |
| 10:25:38 | 1.2 | c54 | 54 | 302 | 282 | -48.7 | 2.92 | `MODE` au début |
| 10:26:34 | 1.2 | c54 | 54 | 302 | 286 | -48.3 | 2.92 | `MODE` au début; 1 « dropped » |
| 10:27:56 | 1.2 | c54 | 54 | 303 | 282 | -48.3 | 2.92 | `MODE` au début |
| 10:29:11 | 1.2 | c36 | 36 | 303 | 286 | -48.3 | 2.14 | `MODE` au début |
| 10:30:22 | 1.2 | c36 | 36 | 302 | 229 | -48.5 | 2.39 | `MODE` au début |
| 10:33:36 | 2 | c72 | 72 | 300 | 299 | -53.0 | 3.39 |  |
| 10:35:15 | 2 | c72 | 72 | 300 | 298 | -52.3 | 3.43 |  |
| 10:36:34 | 2 | c72 | 72 | 300 | 297 | -52.7 | 3.44 |  |
| 10:38:14 | 2 | c54 | 54 | 303 | 286 | -53.0 | 2.93 | `MODE` au début |
| 10:40:01 | 2 | c54 | 54 | 303 | 283 | -53.0 | 2.88 | `MODE` au début |
| 10:41:11 | 2 | c54 | 54 | 302 | 285 | -52.3 | 2.90 | `MODE` au début |
| 10:42:25 | 2 | c36 | 36 | 302 | 283 | -53.0 | 2.14 | `MODE` au début |
| 10:45:42 | 2 | c36 | — | — | — | -54.0 | 2.13 | **rejeté : lignes hachées, 16 procédures lisibles** |
| 10:49:44 | 2 | c36 | 36 | 303 | 287 | -52.3 | 2.14 | `MODE` au début |
| 14:05:39 | 2 | c36 | 36 | 300 | 300 | -50.0 | 2.08 | après l'analyse du 10/12 |
| 10:52:56 | 4.8 | c72 | 72 | 300 | 299 | -57.0 | 3.55 |  |
| 10:53:51 | 4.8 | c72 | 72 | 305 | 305 | -57.0 | 3.53 |  |
| 10:54:47 | 4.8 | c72 | 72 | 300 | 298 | -57.0 | 3.56 |  |
| 10:56:26 | 4.8 | c54 | 54 | 303 | 259 | -57.3 | 3.05 | `MODE` au début |
| 10:57:20 | 4.8 | c54 | 54 | 302 | 286 | -57.3 | 3.02 | `MODE` au début |
| 10:59:05 | 4.8 | c54 | 54 | 303 | 287 | -57.3 | 3.07 | `MODE` au début |
| 11:00:13 | 4.8 | c36 | 36 | 303 | 287 | -57.0 | 2.27 | `MODE` au début |
| 11:01:08 | 4.8 | c36 | 36 | 303 | 287 | -57.0 | 2.23 | `MODE` au début |
| 11:02:04 | 4.8 | c36 | 36 | 303 | 286 | -57.3 | 2.23 | `MODE` au début |
| 11:04:40 | 5 | c72 | 72 | 300 | 298 | -61.7 | 3.64 |  |
| 11:05:50 | 5 | c72 | 72 | 300 | 298 | -61.7 | 3.60 |  |
| 11:12:01 | 5 | c72 | 72 | 301 | 300 | -62.0 | 3.45 |  |
| 11:13:00 | 5 | c54 | 54 | 302 | 286 | -62.7 | 2.89 | `MODE` au début |
| 11:13:56 | 5 | c54 | 54 | 300 | 299 | -62.3 | 2.88 |  |
| 11:15:38 | 5 | c54 | 72 | 301 | 299 | -62.0 | 3.43 | **étiquette fausse → 72 canaux** |
| 11:18:15 | 5 | c36 | 36 | 301 | 300 | -62.7 | 2.08 |  |
| 11:19:35 | 5 | c36 | 36 | 300 | 300 | -62.3 | 2.06 |  |
| 12:11:37 | 5 | c36 | 72 | 300 | 297 | -62.3 | 3.47 | **étiquette fausse → 72 canaux** |
| 14:08:06 | 5 | c36 | 36 | 301 | 301 | -56.7 | 2.09 | après l'analyse du 10/12 |
| 14:09:19 | 5 | c54 | 54 | 301 | 301 | -57.3 | 2.91 | après l'analyse du 10/12 |
| 12:13:54 | 5.2 | c72 | 72 | 300 | 290 | -70.3 | 3.49 |  |
| 12:17:40 | 5.2 | c72 | 72 | 304 | 261 | -64.4 | 3.44 | 7 « dropped » |
| 12:18:46 | 5.2 | c72 | 72 | 301 | 260 | -69.7 | 3.47 |  |
| 12:19:49 | 5.2 | c54 | 54 | 301 | 298 | -71.3 | 2.98 |  |
| 12:21:06 | 5.2 | c54 | 54 | 300 | 294 | -70.7 | 2.94 |  |
| 12:22:01 | 5.2 | c54 | 54 | 301 | 295 | -71.0 | 2.95 |  |
| 12:23:18 | 5.2 | c36 | 36 | 301 | 300 | -67.7 | 2.15 |  |
| 12:25:51 | 5.2 | c36 | 36 | 300 | 300 | -70.7 | 2.12 |  |
| 12:26:53 | 5.2 | c36 | 72 | 304 | 279 | -70.5 | 3.48 | **étiquette fausse → 72 canaux**; 2 « dropped » |
| 14:11:04 | 5.2 | c36 | 36 | 301 | 300 | -65.3 | 2.07 | après l'analyse du 10/12 |
| 12:29:19 | 10 | c72 | 72 | 301 | 295 | -66.0 | 3.63 |  |
| 12:30:11 | 10 | c72 | 72 | 301 | 299 | -65.3 | 3.69 |  |
| 12:31:10 | 10 | c72 | 72 | 300 | 296 | -66.0 | 3.68 |  |
| 12:32:10 | 10 | c54 | 54 | 301 | 299 | -65.3 | 3.09 |  |
| 12:33:03 | 10 | c54 | 54 | 304 | 303 | -65.7 | 3.05 |  |
| 12:34:03 | 10 | c54 | 54 | 301 | 299 | -65.3 | 3.03 |  |
| 12:35:34 | 10 | c36 | 36 | 300 | 300 | -65.3 | 2.20 |  |
| 12:36:26 | 10 | c36 | 36 | 300 | 299 | -66.0 | 2.16 |  |
| 12:37:32 | 10 | c36 | 36 | 300 | 300 | -65.7 | 2.17 |  |
| 12:39:43 | 15 | c72 | 72 | 301 | 293 | -71.3 | 3.53 |  |
| 12:40:50 | 15 | c72 | 72 | 300 | 291 | -70.7 | 3.55 |  |
| 12:41:42 | 15 | c72 | 72 | 300 | 293 | -70.7 | 3.56 |  |
| 12:42:42 | 15 | c54 | 54 | 300 | 298 | -71.0 | 2.98 |  |
| 12:43:40 | 15 | c54 | 54 | 300 | 300 | -71.0 | 2.97 |  |
| 12:44:36 | 15 | c54 | 54 | 304 | 303 | -71.0 | 2.93 |  |
| 12:45:53 | 15 | c36 | 36 | 301 | 300 | -70.7 | 2.09 |  |
| 12:47:04 | 15 | c36 | 36 | 301 | 300 | -69.3 | 2.09 |  |
| 12:48:06 | 15 | c36 | 36 | 301 | 300 | -70.0 | 2.09 |  |
| 12:53:54 | 19.8 | c72 | 72 | 304 | 286 | -69.3 | 3.42 | 2 « dropped » |
| 12:54:50 | 19.8 | c72 | 72 | 300 | 256 | -69.3 | 3.39 | 6 « dropped » |
| 12:55:40 | 19.8 | c72 | 72 | 303 | 273 | -69.0 | 3.34 | 6 « dropped » |
| 12:56:48 | 19.8 | c54 | 54 | 301 | 299 | -69.0 | 2.90 |  |
| 12:57:44 | 19.8 | c54 | 54 | 305 | 303 | -69.3 | 2.89 |  |
| 12:59:06 | 19.8 | c54 | 54 | 301 | 296 | -69.3 | 2.88 |  |
| 13:00:08 | 19.8 | c36 | 36 | 301 | 301 | -69.3 | 2.07 |  |
| 13:01:00 | 19.8 | c36 | 36 | 300 | 300 | -69.0 | 2.09 |  |
| 13:02:13 | 19.8 | c36 | 36 | 300 | 300 | -69.3 | 2.09 |  |
| 13:05:21 | 20 | c72 | 72 | 300 | 282 | -69.0 | 3.38 |  |
| 13:06:31 | 20 | c72 | 72 | 304 | 285 | -69.0 | 3.37 | 2 « dropped » |
| 13:07:29 | 20 | c72 | 72 | 304 | 293 | -68.7 | 3.39 |  |
| 13:08:37 | 20 | c54 | 54 | 301 | 299 | -68.7 | 2.89 |  |
| 13:09:34 | 20 | c54 | 54 | 302 | 297 | -69.0 | 2.87 | 2 « dropped » |
| 13:10:37 | 20 | c54 | 54 | 301 | 297 | -69.0 | 2.87 |  |
| 13:11:41 | 20 | c36 | 36 | 301 | 301 | -68.7 | 2.07 |  |
| 13:13:20 | 20 | c36 | 36 | 301 | 301 | -68.7 | 2.09 |  |
| 13:14:11 | 20 | c36 | 72 | 301 | 293 | -68.7 | 3.42 | **étiquette fausse → 72 canaux** |
| 14:13:01 | 20 | c36 | 36 | 301 | 301 | -70.0 | 2.10 | après l'analyse du 10/12 |
| 13:16:58 | 20.2 | c72 | 72 | 301 | 293 | -69.3 | 3.45 |  |
| 13:17:52 | 20.2 | c72 | 72 | 301 | 291 | -69.3 | 3.47 |  |
| 13:18:44 | 20.2 | c72 | 72 | 300 | 279 | -69.3 | 3.46 |  |
| 13:19:40 | 20.2 | c54 | 54 | 304 | 300 | -69.7 | 2.93 |  |
| 13:20:52 | 20.2 | c54 | 54 | 300 | 299 | -69.7 | 2.93 |  |
| 13:21:48 | 20.2 | c54 | 54 | 300 | 298 | -69.0 | 2.95 |  |
| 13:24:06 | 20.2 | c36 | 36 | 301 | 301 | -68.3 | 2.13 |  |
| 13:25:08 | 20.2 | c36 | 36 | 301 | 300 | -69.3 | 2.14 |  |
| 13:26:20 | 20.2 | c36 | 36 | 300 | 300 | -69.3 | 2.13 |  |
