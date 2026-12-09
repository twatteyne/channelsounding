# ras_initiator_oneline — une ligne par procédure

Variante de [`ras_initiator`](../ras_initiator) : même configuration Channel Sounding
(mode 2 sans RTT, 72 canaux, 1 chemin d'antenne, PHY 2M). La seule différence est la
sortie console : **toutes les données d'une procédure sont écrites sur une seule ligne**
`PROC;…`, au lieu de 72 lignes I/Q, une ligne `PWR` et des lignes de distance séparées.

Avantages :
- une ligne = une procédure : pas de lignes I/Q orphelines ni de procédure coupée en deux ;
- les distances `ifft` / `phase_slope` sont celles **de la procédure**, et non la médiane
  glissante sur 9 procédures du sample Nordic, qui n'est plus affichée ;
- le RSSI, la puissance TX et les I/Q partagent le même compteur et le même horodatage.

Le réflecteur ne change pas : [`ras_reflector`](../ras_reflector).

## Build et flash

Comme pour `ras_initiator` (voir le [README du dépôt](../README.md)) :

```bash
west build -b nrf54l15dk/nrf54l15/cpuapp -d build_initiator_oneline ras_initiator_oneline
west flash -d build_initiator_oneline --dev-id <SN_INITIATEUR>
```

## Format de la ligne

Au démarrage, une ligne d'en-tête décrit les champs. Ensuite, chaque procédure traitée
produit une ligne :

```
PROC;counter;uptime_ms;tx_dbm;rssi_init_dbm;rssi_refl_dbm;n_rssi_init;n_rssi_refl;ifft_m;phase_slope_m;rtt_m;de_quality;tone_quality;n_tones;n_tones_lost;<ton 1>;<ton 2>;…;<ton n_tones>
```

Le séparateur entre champs est `;`. Les 15 premiers champs forment l'en-tête de la
procédure :

| # | Champ | Description |
|---|---|---|
| 0 | `PROC` | marqueur de ligne |
| 1 | `counter` | compteur de procédure RAS (ranging counter) |
| 2 | `uptime_ms` | temps depuis le démarrage de l'initiateur (ms) au moment de l'impression |
| 3 | `tx_dbm` | puissance TX CS choisie par le contrôleur de l'initiateur (dBm) |
| 4 | `rssi_init_dbm` | RSSI moyen mesuré par l'initiateur, signal du réflecteur (dBm, steps mode 0) |
| 5 | `rssi_refl_dbm` | RSSI moyen mesuré par le réflecteur, signal de l'initiateur, reçu via RAS (dBm) |
| 6 | `n_rssi_init` | nombre de valeurs RSSI moyennées côté initiateur |
| 7 | `n_rssi_refl` | nombre de valeurs RSSI moyennées côté réflecteur |
| 8 | `ifft_m` | distance `cs_de` IFFT **de cette procédure** (m), chemin d'antenne 0 |
| 9 | `phase_slope_m` | distance `cs_de` phase slope **de cette procédure** (m) |
| 10 | `rtt_m` | distance RTT (m) ; `nan` en mode 2 sans RTT |
| 11 | `de_quality` | retour de `cs_de_calc` : 0 = OK, 1 = à ne pas utiliser |
| 12 | `tone_quality` | qualité des tons du chemin 0 : 0 = OK (≥ 15 canaux de bonne qualité), 1 = mauvais |
| 13 | `n_tones` | nombre de tons qui suivent |
| 14 | `n_tones_lost` | tons non stockés faute de place (normalement 0) |

Viennent ensuite `n_tones` groupes, un par ton, **dans l'ordre des steps** (ordre de saut de
fréquence, non trié), **avant** le filtrage qualité de `cs_de`. Les valeurs d'un groupe sont
séparées par `,` :

| Valeur | Description |
|---|---|
| `channel` | index de canal CS (2–76) ; fréquence = 2402 + `channel` MHz |
| `antenna` | chemin d'antenne |
| `qi_init`, `qi_refl` | indicateur de qualité du ton (0 = bon, 1 = moyen, 2 = mauvais, 3 = indisponible) |
| `I_init`, `Q_init` | PCT mesuré par l'initiateur (12 bits signés) |
| `I_refl`, `Q_refl` | PCT mesuré par le réflecteur, reçu via RAS (12 bits signés) |

Les valeurs indisponibles sont écrites `nan`. Avec 72 canaux, une ligne fait environ 2 Ko.

Exemple (raccourci à 2 tons) :

```
PROC;12;8431;0;-45.3;-44.7;3;3;1.732;1.905;nan;0;0;72;0;40,0,0,0,312,-518,-247,-566;7,0,0,0,-603,95,598,-120;…
```

## Lecture en Python

```python
def parse_proc(line):
    """Return (header dict, list of tones) for a PROC line, or None."""
    i = line.find("PROC;")
    if i < 0 or line[i:].startswith("PROC;counter"):
        return None
    f = line[i:].strip().split(";")
    keys = ["counter", "uptime_ms", "tx_dbm", "rssi_init_dbm", "rssi_refl_dbm",
            "n_rssi_init", "n_rssi_refl", "ifft_m", "phase_slope_m", "rtt_m",
            "de_quality", "tone_quality", "n_tones", "n_tones_lost"]
    head = dict(zip(keys, map(float, f[1:15])))
    tones = [tuple(map(int, t.split(","))) for t in f[15:]]
    if len(tones) != head["n_tones"]:
        return None  # truncated line
    return head, tones
```

Ne garder que les lignes complètes : si le nombre de groupes diffère de `n_tones`, la ligne
est tronquée et doit être ignorée.

## Limites

- Le volume série est du même ordre que celui de `ras_initiator` (~2 Ko par procédure) :
  à 115200 bauds, les procédures perdues (`Ranging data dropped …`) restent nombreuses.
  Ces messages et les autres logs Nordic restent sur des lignes séparées.
- Les distances ne concernent que le chemin d'antenne 0 (le dépôt utilise 1 seul chemin).
- Le script d'acquisition de `experiments/2026-12-08_full_exp/acquisition/acq.py` compte les
  procédures avec les lignes `PWR;` : il faut l'adapter à `PROC;` pour ce firmware.
- Non testé sur carte : seule la compilation pour `nrf54l15dk/nrf54l15/cpuapp` a été vérifiée.
