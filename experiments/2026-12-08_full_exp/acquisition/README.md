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

**Débits** : [`ras_initiator`](../../../ras_initiator) (depuis le 10/12/2026) a sa console à
**250000 bauds** sur la nRF54L15 DK ; le réflecteur reste à 115200. Il faut donc séparer les débits :

```bash
$PY acq.py --init /dev/ttyACM2 --baud 250000 --refl /dev/ttyACM4 --refl-baud 115200 \
    --lpm /dev/ttyACM0 --variant c72_tx0_s1 --distance-cm 500 --procedures 200 --out raw
```

À 115200 bauds, seules ~40 % des procédures à 72 canaux arrivaient (~2 ko de console par
procédure, ~10 procédures/s) ; à 250000 bauds : 977 procédures reçues sur 978 (test du
10/12/2026, 72, 54 et 36 canaux). [`ras_initiator_oneline_mode`](../../../ras_initiator_oneline_mode)
reste à 115200 bauds (à 250000 bauds, sa sortie était corrompue).

- **Un seul programme sur le port** : deux lecteurs simultanés (moniteur série + `acq.py`, par
  exemple) se partagent les octets et donnent des lignes hachées.
- **Ne pas passer la console de la DK en contrôle de flux** (`hw-flow-control` dans le
  devicetree) : le pilote UART attend CTS sans limite de temps, la carte se bloque dès le
  démarrage (aucune LED, aucun log).
- `--rtscts` (contrôle de flux côté PC, initiateur seulement) ne sert pas avec les firmwares
  actuels.
- Les lignes `MODE` et `MARK` (changement de canaux par bouton) restent dans le log enregistré.

**Alimentation de la carte par le LPM01A** (testé le 10/12/2026, DK alimentée par le LPM01A, sonde
de débogage comprise) : `htc` et `volt get` ne coupent pas l'alimentation ; `volt <x>` la coupe
jusqu'au `pwr on` suivant ; `hrc` la coupe et fait oublier la tension (retour à ~3 V). Chaque coupure
redémarre le nRF54L15 **et** fait disparaître son port USB. Donc :

- au lancement, `acq.py` lit la tension (`volt get`) et n'envoie `volt` que si elle diffère de
  `--volt-mv` de plus de 50 mV : seul le **premier lancement** (ou celui qui suit un `hrc`, un
  débranchement du LPM01A) redémarre la carte ;
- en fin de script, le LPM01A **reste piloté par le PC et la carte reste alimentée** ; `--release`
  rend la main au LPM01A (`hrc`), ce qui éteint la carte. À utiliser en fin de journée, ou avant
  d'ouvrir STM32CubeMonitor-Power.

**Attente de l'initiateur** : avant chaque run, `acq.py` attend une première ligne `PWR` (ou
`PROC`), c'est-à-dire que l'initiateur soit connecté au réflecteur et mesure. Sans ça, un run
lancé juste après un redémarrage de la carte (commande `htc` du LPM01A au lancement, reset,
flash) donnait un log vide. L'attente dure au plus `--wait-timeout` s (120 par défaut ; 0 =
sans limite ; -1 = ne pas attendre) ; `Ctrl+C` l'annule. Si rien n'arrive, le run n'est pas
lancé (aucun fichier, code de sortie 1) : vérifier LED0, au besoin appuyer sur RESET du réflecteur.
La ligne qui déclenche le départ n'est pas enregistrée. Pendant le run, `NO PROCEDURE FOR N s`
s'affiche si aucune procédure n'arrive depuis plus de `--silence-warn` s (5 par défaut).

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
- Commandes LPM01A utilisées : `htc`, `volt get`, `volt`, `pwr on`, `pwrend on`, `format ascii_dec`,
  `freq`, `acqtime 0`, `start`, `stop`, et `hrc` avec `--release`. Le débit par défaut est 3 686 400 bauds. **Script testé uniquement sur un LPM01A
  simulé** : vérifier avec le vrai matériel (manuel UM2269) le débit, les réponses `ack`, la fréquence
  max en `ascii_dec`, et surtout que **l'alimentation de la carte n'est pas coupée** entre deux runs
  (sinon la carte redémarre et la connexion CS est perdue).
- Pour mesurer l'énergie, il faut brancher le LPM01A sur la carte qui imprime peu (le réflecteur), ou
  utiliser un firmware sans sortie I/Q (protocole v2, §8.2).
