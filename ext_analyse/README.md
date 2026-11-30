# Analyse des mesures extérieures nRF54L15 DK (72 / 64 / 36 canaux)

Données brutes : `../data_wieme25performance/our_raw_data_exterior/` (30/11/2026, 1-20 m, espace dégagé).
Firmware : `../channelsounding/ras_initiator` (exemple Nordic, NCS v3.4.1).

| Fichier | Question |
|---|---|
| `1_erreurs_nordic_72_64_36.ipynb` | 1. Erreurs des estimations Nordic par configuration et distance : stabilité, biais, calibration |
| `2_precision_temps_energie.ipynb` | 2. Précision, temps (fichiers « with_time_ref ») et énergie en fonction du nombre de canaux |
| `3_csv_et_comparaison_belges.ipynb` | 3. Export CSV au format du jeu belge et comparaison aux mêmes distances |
| `4_analyses_papier.ipynb` | 4. Analyses du papier Wieme *et al.* (2025) sur nos CSV, comparées au papier |
| `5_160_vs_75_steps.ipynb` | 5. 160 steps (3 + 72 + 72 + 13) contre 75 steps (3 + 72) |
| `ext_cs.py` | lecture des logs, export, calculs (s'appuie sur `../xiao_analyse/xiao_cs.py`) |
| `csv/<config>/outdoor/<d>_meter.csv` | procédures complètes au format Wieme, + `outdoor_mapping.csv` |
| `resultats/comparaison_papier_exterieur.csv` | tableau de synthèse du notebook 4 |
| `generation/` | scripts qui génèrent et exécutent les notebooks (`buildN.py`) et textes d'interprétation (`interpN.py`) |
| `cache/` | estimations par procédure (supprimer pour tout recalculer) |

Régénérer un notebook : `cd generation && python build1.py` (il est exécuté automatiquement).

Modification de `../xiao_analyse/xiao_cs.py` : `unwrapped_phase` (estimateur Slope) prend désormais l'écart entre
canaux le plus fréquent quand aucune paire de canaux n'est à l'écart du PGCD. C'est le cas de la configuration « un
canal sur deux » (2, 4, …, 22 puis 27, 29, …). Avant ce correctif, la pente initiale valait 0 et le Slope décrochait
à 15-20 m. Les résultats XIAO déjà en cache ne sont pas concernés : leurs procédures ont des canaux adjacents.
