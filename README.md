# Channel Sounding sur nRF54L15 — mesure de distance par phase

Firmware et expérimentations de mesure de distance par **Bluetooth Channel Sounding (CS)**
entre deux nRF54L15 DK, dans le cadre du projet *Phase-Based Low-Power Wireless Ranging*.

```
.
├── ras_initiator/     firmware de l'initiateur (basé sur le sample Nordic, export I/Q + RSSI)
├── ras_initiator_oneline/  variante de l'initiateur : une ligne console par procédure
├── ras_initiator_oneline_mode/  idem + nombre de canaux (72/54/36) choisi aux boutons
├── ras_reflector/     firmware du réflecteur (basé sur le sample Nordic, puissance TX)
├── experiments/       une expérimentation par dossier daté : données brutes, analyse, README
│   └── 2026-12-03_antenna-orientation/
└── blinky/            test de prise en main de la carte
```

## Matériel

**nRF54L15 DK (PCA10156)** — kit de développement Nordic Semiconductor autour du SoC
**nRF54L15** :

- CPU Arm Cortex-M33 à 128 MHz, 1,5 Mo de RRAM, 256 Ko de RAM ;
- radio 2,4 GHz multiprotocole, **Bluetooth 6.0 Channel Sounding**, jusqu'à +8 dBm ;
- antenne PCB intégrée (extrémité opposée au connecteur USB) ;
- débogueur J-Link intégré (programmation et port série virtuel par l'USB).

Documentation : [page produit nRF54L15](https://www.nordicsemi.com/Products/nRF54L15) (datasheet,
*Product Specification*) · [page produit nRF54L15 DK](https://www.nordicsemi.com/Products/Development-hardware/nRF54L15-DK)
(guide utilisateur, schémas).

Deux cartes sont nécessaires : une **initiatrice** et une **réflectrice**.

## Prérequis

### Firmware

| Outil | Version utilisée | Rôle |
|---|---|---|
| [VS Code](https://code.visualstudio.com/) | — | éditeur |
| [nRF Connect for VS Code Extension Pack](https://marketplace.visualstudio.com/items?itemName=nordic-semiconductor.nrf-connect-extension-pack) | — | build, flash, terminal série |
| nRF Connect SDK + toolchain | **v3.4.1** (Zephyr 4.4.2) | installés depuis l'extension (*Manage SDKs* / *Manage toolchains*) |
| [SEGGER J-Link](https://www.segger.com/downloads/jlink/) | — | pilote du débogueur intégré de la DK |
| [nRF Util](https://www.nordicsemi.com/Products/Development-tools/nRF-Util) (`nrfutil device`) | — | runner de flash par défaut |

Sous Linux, installer aussi les règles udev de Nordic/SEGGER pour accéder aux cartes sans `sudo`.

### Analyse

| Outil | Version |
|---|---|
| Python | ≥ 3.10 (testé avec 3.13.9) |
| Dépendances | `pip install -r experiments/<expérience>/analysis/requirements.txt` (matplotlib) |

## Principe : Phase-Based Ranging (PBR)

En CS *mode 2*, l'initiateur et le réflecteur échangent un ton non modulé sur chacun des
canaux CS (72 ici, de 2,404 à 2,478 GHz, espacés de 1 MHz). Chaque carte mesure la phase
du ton reçu (I/Q, *Phase Correction Term*) ; le produit des deux mesures annule les
décalages d'oscillateur et ne garde que la phase due à l'aller-retour :

```
φ(f) = −4π · f · d / c      ⇒      d = −c / (4π) · Δφ / Δf
```

La distance se lit donc dans la **pente de la phase en fonction de la fréquence**
(`phase_slope`), ou dans la position du pic de la **réponse impulsionnelle** obtenue par IFFT
sur les canaux (`ifft`), plus robuste aux trajets multiples. Ces deux estimateurs sont
fournis par la bibliothèque `cs_de` de Nordic. Le *mode 0* (3 steps par procédure) sert à la
synchronisation et fournit le RSSI des paquets.

## Firmware

| Dossier | Rôle | Ajouts par rapport au sample Nordic |
|---|---|---|
| [`ras_initiator/`](ras_initiator) | client RAS, lance les procédures CS et calcule la distance | mode 2 sans RTT ; export CSV des I/Q par canal ; ligne `PWR` (puissance TX, RSSI des deux cartes) par procédure |
| [`ras_initiator_oneline/`](ras_initiator_oneline) | variante de `ras_initiator` | même configuration ; toutes les données d'une procédure (puissance, RSSI, distances de la procédure, I/Q des 72 tons) sur **une seule ligne** `PROC` |
| [`ras_initiator_oneline_mode/`](ras_initiator_oneline_mode) | variante de `ras_initiator_oneline` | nombre de canaux CS choisi pendant la mesure avec les boutons de la DK (72 / 54 / 36), bouton de repère `MARK` ; `config_id` et `n_channels` dans chaque ligne `PROC` |
| [`ras_reflector/`](ras_reflector) | serveur RAS, répond aux procédures CS | ligne `PWR_REFL` (puissance TX du réflecteur) par procédure |

### Build et flash avec VS Code

1. *nRF Connect* → *Applications* → **Open an existing application** → `ras_reflector/`.
2. **Add build configuration** : SDK v3.4.1, board target **`nrf54l15dk/nrf54l15/cpuapp`**,
   puis **Build Configuration**.
3. Brancher la carte réflectrice, la sélectionner dans *Connected Devices*, puis **Flash**.
4. Recommencer avec `ras_initiator/` sur la carte initiatrice.

### Build et flash en ligne de commande

Depuis un terminal où la toolchain NCS est active (*nRF Connect: Open Terminal Profile*) :

```bash
nrfutil device list                                  # numéros de série des deux DK

west build -b nrf54l15dk/nrf54l15/cpuapp -d build_reflector ras_reflector
west flash -d build_reflector --dev-id <SN_REFLECTEUR>

west build -b nrf54l15dk/nrf54l15/cpuapp -d build_initiator ras_initiator
west flash -d build_initiator --dev-id <SN_INITIATEUR>
```

### Lecture des mesures

Ouvrir le port série de l'initiateur (115200 bauds, 8N1) avec le terminal série de
l'extension ou `python3 -m serial.tools.miniterm /dev/ttyACMx 115200`. L'initiateur se
connecte automatiquement au réflecteur (nom `Nordic CS Reflector`) et affiche, pour chaque
procédure, les I/Q des 72 canaux, la ligne `PWR` et les distances `ifft` / `phase_slope`.
Le format détaillé est décrit dans le README de chaque expérimentation.

## Expérimentations

| Date | Dossier | Objet |
|---|---|---|
| 03/12/2026 | [`experiments/2026-12-03_antenna-orientation`](experiments/2026-12-03_antenna-orientation) | 4 distances (0,7–1,0 m) × 3 orientations en enceinte absorbante ; PBR vs RSSI |

## Licence

Voir [`LICENSE`](LICENSE). Les dossiers `ras_initiator/` et `ras_reflector/` dérivent des
samples du nRF Connect SDK (licence `LicenseRef-Nordic-5-Clause`).
