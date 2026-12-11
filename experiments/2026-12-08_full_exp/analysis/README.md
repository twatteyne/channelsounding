# Nettoyage et découpe des données du 10/12/2026

Ce dossier applique le [plan d'intervention](../PLAN_intervention.md), étapes 0 à 4 (l'étape 3 est
le [formulaire](../FORMULAIRE_session_20261210.md) ; l'étape 5, analyses et figures, n'est pas faite). Toutes les
opérations sont faites par des scripts rejouables et idempotents. Pour tout régénérer :

```bash
analysis/run_all.sh      # Python : ~/.pyenv/versions/3.13.9/bin/python (variable PY)
```

| Étape | Script | Entrée → sortie |
|---|---|---|
| 0 | `scripts/00_backup.sh` | `acquisition/raw/` → `acquisition/raw_original_20261210/` + `SHA256SUMS` (copie en lecture seule, hors git) |
| 1a, 1b | `scripts/01_relabel.py` | renomme les runs mal étiquetés, aligne les `meta.json` ; journal `acquisition/raw/relabel_log.csv` |
| 1c | `scripts/02_manifest.py` | `acquisition/raw/manifest.csv` régénéré (ancien : `manifest_acq_original.csv`) |
| 2 | `scripts/03_completeness.py` | `results/completeness.csv`, `results/completeness.md` |
| 4a | `scripts/04_list_premode.py` | `results/premode_procedures.csv` |
| 4b | `scripts/05_count_valid.py` | `results/valid_procedures.csv`, `results/N_choice.txt` |
| 4c–4e | `scripts/06_trim.py` | `acquisition/trimmed/<stem>_init.txt`, `<stem>_lpm.csv`, `manifest.csv` (hors git sauf le manifeste) |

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

Le nombre de canaux d'un run est celui du log : taille des blocs I/Q (après la dernière ligne
`MODE`) qui correspondent à une des cartes de canaux 72/54/36. Après correction, l'étiquette est égale
au log pour les **112 runs lisibles sur 112**. Les 5 runs illisibles n'ont aucun bloc exploitable
(statut `rejected:garbled_log`) : `090146`, `090738`, `092901` (1,0 m, c72), `093348` (1,0 m, c54),
`104542` (2,0 m, c36).

Le nouveau `manifest.csv` a une ligne par fichier présent (117 runs × 4 = 468 lignes), avec le
sha256 complet. L'ancien manifeste d'`acq.py` (152 runs) liste 35 runs supprimés depuis par l'équipe.

## Étape 2 — Complétude

Grille : 12 distances × 3 configurations × 3 runs visés. Nombre de runs **exploitables** par case
(entre parenthèses : runs illisibles présents) — généré par `03_completeness.py` :

| d (m) | 72 | 54 | 36 |
|---|---|---|---|
| 0,8 | 3 | 3 | 3 |
| 1,0 | 3 (+3 illisibles) | 3 (+1 illisible) | 3 |
| 1,2 | 3 | 3 | 3 |
| 2,0 | 3 | 3 | 3 (+1 illisible) |
| 4,8 | 3 | 3 | 3 |
| 5,0 | 5 | 3 | 3 |
| 5,2 | 4 | 3 | 3 |
| 10 | 3 | 3 | 3 |
| 15 | 3 | 3 | 3 |
| 19,8 | 3 | 3 | 3 |
| 20,0 | 4 | 3 | 3 |
| 20,2 | 3 | 3 | 3 |

**36 cases sur 36 complètes** (≥ 3 runs exploitables), 112 runs exploitables. Aucune nouvelle mesure
n'est nécessaire. Les runs supprimés connus (ancien manifeste) sont listés par case dans
`results/completeness.csv`.

## Étape 4 — Découpe en N procédures et fenêtre d'énergie

### Procédures avant le changement de canaux (4a)

29 runs exploitables commencent par une ligne `MODE` (choix des canaux par bouton). Les 639
procédures qui la précèdent (4 à 73 par run, surtout à 72 tons) sont exclues. Le plan annonçait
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

413 lignes I/Q sont récupérées sur les 112 runs. Sans cette récupération, le plus long bloc de
procédures valides consécutives tombait à 19 dans un run qui en a 300 (run `125450`, 44 procédures
à 71 tons réparties dans tout le run), ce qui rendait impossible N ≥ 100. Il reste 68 procédures
invalides : 48 sont la première procédure du run ou la première après `MODE` (partielles), et 20
sont réellement incomplètes (il manque un ton, sans ligne récupérable).

Le plus long bloc consécutif le plus court est celui du run `130631_d2000cm_c72` (171 procédures),
ce qui donne la borne 5 · ⌊171 / 5⌋ = 170. **L'équipe a fixé N = 150** (décision du 11/12/2026,
`N_TARGET` dans `05_count_valid.py`) : multiple de 5, compris entre 100 et 170. Les 112 runs sont gardés.

### Découpe (4c–4e)

- **Procédures gardées** : le premier bloc de 150 procédures valides consécutives dont la procédure
  précédente est postérieure à la dernière ligne `MODE`. Ce choix permet de toujours définir `t0`
  par une ligne `PWR` (112 runs sur 112 ; la règle de secours « 1ʳᵉ I/Q − 50 ms » n'est pas utilisée).
- **`trimmed/<stem>_init.txt`** : les lignes d'origine, copiées octet pour octet, de la 1ʳᵉ ligne
  I/Q de la 1ʳᵉ procédure gardée jusqu'à la dernière ligne avant la procédure suivante (`Latest`
  et `Nb steps` compris). Les lignes récupérées y restent telles quelles : il faut les relire avec
  `common.read_log`. Après découpe, chaque fichier est relu : il contient 150 procédures, toutes
  valides, avec les mêmes compteurs.
- **Fenêtre d'énergie** : `t0` est l'heure de la ligne `PWR` de la procédure qui précède la
  première gardée, `t1` celle de la ligne `PWR` de la dernière gardée, et `t_s = heure − start_wall`.
  On a `E = V · Σ I · Δt` (1,8 V, 10 kHz).
- **Énergie par procédure** : E divisé par le nombre de procédures **émises** dans la fenêtre
  (écart des compteurs). Dans 4 runs, l'hôte a perdu 1 à 7 procédures (trous de compteur) que la
  radio a quand même faites. `energy_per_kept_procedure_mj` (E / 150) est aussi donné.

Vérifications (`06_trim.py`) :

| Contrôle | Résultat |
|---|---|
| procédures par run | 150, toutes valides à la relecture, 112 runs |
| durée de la fenêtre / (procédures émises × 100 ms) | 0,997 à 1,004 (aucun run hors ±5 % ; fenêtres de 14,95 à 15,69 s) |
| fichiers de `raw/` | sha256 identiques au manifeste (468 fichiers) |
| idempotence | deux passages donnent le même `trimmed/manifest.csv` |

Énergie de l'initiateur par procédure (médiane sur les runs, `trimmed/manifest.csv`) :

| Canaux | Runs | Énergie / procédure | σ entre runs | Courant moyen |
|---|---|---|---|---|
| 36 | 36 | 0,377 mJ | 0,008 mJ | 2,09 mA |
| 54 | 36 | 0,524 mJ | 0,011 mJ | 2,91 mA |
| 72 | 40 | 0,623 mJ | 0,015 mJ | 3,46 mA |

Ces valeurs sont cohérentes avec l'analyse du 10/12 (0,38 ; 0,53 ; 0,63 mJ).

### Limites

- **Heure des lignes** : c'est l'heure d'arrivée au PC (latence UART + USB). Ce décalage est presque
  constant, donc la **durée** de la fenêtre est juste (rapport à 0,4 % près), mais son **début** n'est
  connu qu'à quelques ms ou dizaines de ms près. La fenêtre n'est pas alignée procédure par procédure.
- **Console comprise** : l'énergie mesurée inclut la sortie console à 250 000 bauds, dont le volume
  est proportionnel au nombre de canaux. Ce n'est pas l'énergie du Channel Sounding seul.
- **Une seule carte** : le LPM01A mesurait l'initiateur seulement (raw/README.md §2), à 1,8 V.
- **Règle de récupération** : elle a été établie sur les artefacts observés dans ces fichiers. Un
  autre firmware ou une autre console peut produire d'autres découpes.
