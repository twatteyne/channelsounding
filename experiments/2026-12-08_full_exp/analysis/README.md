# Nettoyage et découpe des données du 10/12/2026

Ce dossier applique le [plan d'intervention](../PLAN_intervention.md), étapes 0 à 4. Toutes les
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
