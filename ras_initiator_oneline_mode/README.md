# ras_initiator_oneline_mode — une ligne par procédure, nombre de canaux au bouton

Variante de [`ras_initiator_oneline`](../ras_initiator_oneline) : même sortie console (une
ligne `PROC` par procédure). En plus, les boutons de la nRF54L15 DK permettent de **changer le
nombre de canaux CS pendant la mesure**, sans redémarrer la carte ni la reconnecter.

| Bouton (DK) | Action | LED allumée |
|---|---|---|
| BUTTON0 | 72 canaux (configuration CS 0), **mode au démarrage** | LED1 |
| BUTTON1 | 54 canaux (configuration CS 1) | LED2 |
| BUTTON2 | 36 canaux (configuration CS 2) | LED3 |
| BUTTON3 | écrit une ligne `MARK` (repère dans le log, ex. changement de position) | — |

LED0 indique la connexion, comme dans le sample Nordic. Les noms sont ceux sérigraphiés sur
la DK ; dans le code, ce sont `DK_BTN1`…`DK_BTN4` et `DK_LED1`…`DK_LED4`.

Le reste de la configuration ne change pas : mode 2 sans RTT, 1 chemin d'antenne, PHY 2M.
Le réflecteur ne change pas non plus : [`ras_reflector`](../ras_reflector).

## Fonctionnement

- Au démarrage, l'initiateur crée **une configuration CS par nombre de canaux** (ID 0, 1, 2).
  Le réflecteur les reçoit par la liaison Bluetooth (`LOCAL_AND_REMOTE`). Les paramètres de
  procédure sont fixés pour chacune.
- Un appui sur un bouton arrête les procédures de la configuration active, puis lance
  celles de la configuration choisie. La connexion et la sécurité CS sont conservées.
- La LED du mode s'allume dès le démarrage et dès l'appui, même avant la connexion : le mode
  choisi est appliqué quand la mise en place CS est terminée. **LED0 éteinte = pas connecté
  au réflecteur** (aucune ligne `PROC` ni `MODE` tant que la connexion n'est pas établie).
- Si le réflecteur annonce moins de 3 configurations possibles, seuls les premiers modes
  sont créés ; les boutons des autres modes affichent un avertissement.

### Choix des canaux

On part des 72 canaux valides (2–22 et 26–76), numérotés de 0 à 71 par fréquence croissante :

| Mode | Canaux gardés | Espacement |
|---|---|---|
| 72 | tous | 1 MHz (sauf le trou 23–25) |
| 54 | 3 sur 4 (on retire le rang 3, 7, 11…) : 2, 3, 4, 6, 7, 8, 10… | irrégulier : 1, 1, 2 MHz |
| 36 | 1 sur 2 : 2, 4, 6, … 22, 27, 29, … 75 | 2 MHz |

L'espacement irrégulier à 54 canaux peut influencer l'estimateur `ifft` de `cs_de` ; à
évaluer.

## Build et flash

```bash
west build -b nrf54l15dk/nrf54l15/cpuapp -d build_initiator_mode ras_initiator_oneline_mode
west flash -d build_initiator_mode --dev-id <SN_INITIATEUR>
```

## Format console

Au démarrage, trois lignes d'en-tête décrivent les formats `PROC`, `MODE` et `MARK`.

### `PROC` — une ligne par procédure

Format de [`ras_initiator_oneline`](../ras_initiator_oneline/README.md#format-de-la-ligne),
avec **deux champs de plus** à la fin de l'en-tête (17 champs au lieu de 15) :

```
PROC;counter;uptime_ms;tx_dbm;rssi_init_dbm;rssi_refl_dbm;n_rssi_init;n_rssi_refl;ifft_m;phase_slope_m;rtt_m;de_quality;tone_quality;n_tones;n_tones_lost;config_id;n_channels;<ton 1>;…;<ton n_tones>
```

| # | Champ | Description |
|---|---|---|
| 15 | `config_id` | configuration CS utilisée par **cette** procédure (0, 1, 2) |
| 16 | `n_channels` | nombre de canaux de cette configuration (72, 54, 36) |

`config_id` vient des résultats de la procédure elle-même : une procédure en cours au moment
d'un changement de mode garde la bonne valeur. Chaque ton reste
`channel,antenna,qi_init,qi_refl,I_init,Q_init,I_refl,Q_refl`.

### `MODE` — changement de mode

```
MODE;uptime_ms;config_id;n_channels
```

Écrite quand les procédures de la nouvelle configuration sont lancées, y compris au démarrage.

### `MARK` — repère manuel (BUTTON3)

```
MARK;uptime_ms;count
```

`count` commence à 1 et augmente à chaque appui.

## Lecture en Python

```python
PROC_KEYS = ["counter", "uptime_ms", "tx_dbm", "rssi_init_dbm", "rssi_refl_dbm",
             "n_rssi_init", "n_rssi_refl", "ifft_m", "phase_slope_m", "rtt_m",
             "de_quality", "tone_quality", "n_tones", "n_tones_lost",
             "config_id", "n_channels"]


def parse_line(line):
    """Return ("PROC", header, tones), ("MODE", dict), ("MARK", dict) or None."""
    for tag in ("PROC;", "MODE;", "MARK;"):
        i = line.find(tag)
        if i >= 0:
            break
    else:
        return None
    f = line[i:].strip().split(";")
    if not f[1].isdigit():          # header line printed at startup
        return None
    if tag == "MODE;":
        return "MODE", dict(zip(["uptime_ms", "config_id", "n_channels"], map(int, f[1:4])))
    if tag == "MARK;":
        return "MARK", dict(zip(["uptime_ms", "count"], map(int, f[1:3])))
    head = dict(zip(PROC_KEYS, map(float, f[1:17])))
    tones = [tuple(map(int, t.split(","))) for t in f[17:]]
    if len(tones) != head["n_tones"]:
        return None                 # truncated line
    return "PROC", head, tones
```

Pour regrouper les procédures par nombre de canaux, utiliser `n_channels` de chaque ligne
`PROC`, et non la dernière ligne `MODE`.

## Limites

- **Non testé sur carte** : seule la compilation pour `nrf54l15dk/nrf54l15/cpuapp` a été
  vérifiée. À vérifier en premier : la création des 3 configurations au démarrage (le
  réflecteur doit en accepter au moins 3) et le changement de mode sans perte de connexion.
- Le réflecteur ne fixe ses paramètres de procédure que pour la configuration 0. Si les
  procédures des configurations 1 et 2 sont refusées, il faudra faire de même pour chaque
  configuration dans `ras_reflector`.
- Juste après un changement de mode, la première procédure peut être incomplète
  (`n_tones` < `n_channels`) : l'écarter à l'analyse.
- Le volume série reste ~2 Ko par procédure à 72 canaux (~1 Ko à 36) : à 115200 bauds,
  beaucoup de procédures sont perdues (`Ranging data dropped`).
- [`acq.py`](../experiments/2026-12-08_full_exp/acquisition/acq.py) compte bien les lignes
  `PROC` ; il ignore les lignes `MODE` et `MARK`, qui restent dans le log enregistré.
