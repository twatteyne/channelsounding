# Acquisition synchronisée nRF54L15 + LPM01A

`acq.py` enregistre en même temps la console de l'initiateur, celle du réflecteur (optionnelle) et le
courant mesuré par le X-NUCLEO-LPM01A. Les flux démarrent et s'arrêtent ensemble.

## Prérequis

- Python ≥ 3.10 avec `pyserial` (`~/.pyenv/versions/3.13.9/bin/python` l'a déjà).
- **STM32CubeMonitor-Power et le moniteur série de VS Code fermés** : un port série ne peut être
  ouvert que par un seul programme.
- Utilisateur dans le groupe `uucp`.
- Repérer les ports : `ls -l /dev/serial/by-id/` (noms stables, contrairement à `ttyACMx`).

## Utilisation

```bash
PY=~/.pyenv/versions/3.13.9/bin/python
# un run : 5 m, arrêt après 200 procédures traitées
$PY acq.py --init /dev/ttyACM1 --refl /dev/ttyACM3 --lpm /dev/ttyACM0 \
    --variant c72_tx0_s1 --distance-cm 500 --procedures 200 --out raw

# terrain : une session, on saisit la distance avant chaque run
$PY acq.py --init /dev/ttyACM1 --refl /dev/ttyACM3 --lpm /dev/ttyACM0 \
    --variant c72_tx0_s1 --procedures 200 --interactive --out raw
```

Avec [`ras_initiator_oneline_mode`](../../../ras_initiator_oneline_mode) sur la nRF54L15 DK, la
console de l'initiateur est à **1 Mbaud avec contrôle de flux RTS/CTS** (sans lui, la puce de
débogage de la DK perd la plupart des octets des lignes `PROC`). Le réflecteur reste à 115200 :

```bash
$PY acq.py --init /dev/ttyACM2 --baud 1000000 --rtscts \
    --refl /dev/ttyACM4 --refl-baud 115200 --lpm /dev/ttyACM0 \
    --variant c72_tx0_s1 --distance-cm 500 --procedures 200 --out raw
```

`--rtscts` ne s'applique qu'à l'initiateur ; `--refl-baud` vaut `--baud` s'il est omis.
Ouvrir le port **avant** de lancer les mesures : avec le contrôle de flux, la carte peut attendre
quand personne ne lit.

Le run s'arrête après `--procedures N` procédures traitées (lignes `PWR` de `ras_initiator`
ou `PROC` de `ras_initiator_oneline`), après `--duration S` secondes, ou avec `Ctrl+C`.
L'état s'affiche en direct : procédures traitées, pertes, échantillons et courant moyen.

## Fichiers produits

Les noms suivent `AAAAMMJJ-HHMMSS_dXXXXcm_<variante>` :

| Fichier | Contenu |
|---|---|
| `*_init.txt`, `*_refl.txt` | console, lignes préfixées `HH:MM:SS:mmm -> ` (même format que VS Code) |
| `*_lpm.txt` | flux brut du LPM01A, non modifié |
| `*_lpm.csv` | `t_s,current_a`, avec `t_s` = 0 à l'acquittement du `start` |
| `*_meta.json` | ports, réglages, heures de début et de fin (horloge murale et monotone) |
| `manifest.csv` | une ligne par fichier : comptages, compteurs de procédure, SHA-256 |

## Limites

- Synchronisation **logicielle** (latence USB de quelques ms à quelques dizaines de ms). Elle suffit
  pour l'énergie d'un run, pas pour découper l'énergie de chaque procédure. Pour ça, il faut un GPIO
  (protocole v2, §9 F6).
- Commandes LPM01A utilisées : `htc`, `format ascii_dec`, `freq`, `acqtime 0`, `volt`, `start`,
  `stop`, `hrc`. Le débit par défaut est 3 686 400 bauds. **Script testé uniquement sur un LPM01A
  simulé** : vérifier avec le vrai matériel (manuel UM2269) le débit, les réponses `ack`, la fréquence
  max en `ascii_dec`, et surtout que **l'alimentation de la carte n'est pas coupée** entre deux runs
  (sinon la carte redémarre et la connexion CS est perdue).
- Pour mesurer l'énergie, il faut brancher le LPM01A sur la carte qui imprime peu (le réflecteur), ou
  utiliser un firmware sans sortie I/Q (protocole v2, §8.2).
