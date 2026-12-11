# Comparaison avec la simulation (analyse à part, hors papier)

Cette comparaison **n'entre pas dans le papier**. Elle sert à l'équipe à vérifier que les mesures du
10/12 et du 11/12/2026 sont cohérentes avec la simulation du protocole v2 (rapport « Simulation de votre
protocole v2 », 7–8/12/2026). Les figures et le texte du papier sont décrits dans
[README.md](README.md), étape 5.

| Script | Sortie |
|---|---|
| `scripts/10_sim_comparison.py` | `results/simulation/sim_comparison.csv`, `sim_comparison.md` (30 éléments) |
| `scripts/fig_sim_comparison.py` | `results/simulation/fig_sim_comparison.pdf`, `.png` |

Les valeurs de la simulation sont dans [`simulation_reference.csv`](simulation_reference.csv). Elles
ont été recopiées du rapport, et la colonne `section` renvoie à la section du rapport. Les deux
scripts sont lancés à la fin de `run_all.sh`.

## Méthode

- **Montage simulé** : cartes sur la tranche à 1,30 m, bitume approché par du béton, 8 placements,
  220 procédures par run.
- **Montage réel** : 3 runs consécutifs par case, sans réinstallation. L'orientation et les points de
  référence de la vérité terrain ne sont pas encore documentés (formulaire).
- **Étalonnage de la mesure** :
  - décalage à 10–20,2 m, comme pour le papier. La simulation recommande ces distances, car
    l'étalonnage y est insensible à la hauteur ;
  - décalage à 1 m (0,72 m), comparé à celui de la simulation (0,93 m).
- **Biais simulé** : il est donné après étalonnage à 1 m. Sur la figure (a), on le recale par sa
  moyenne sur 10–20,2 m, pour avoir le même étalonnage que la mesure.

## Figure

![Mesure contre simulation](results/simulation/fig_sim_comparison.png)

Les panneaux :

- (a) erreur en fonction de la distance, 72 canaux. La bande grise est l'écart-type de la simulation
  entre placements ;
- (b) RSSI de l'initiateur ;
- (c) σ robuste dans un run ;
- (d) économie d'énergie par procédure par rapport à 72 canaux.

## Résultats

Le tableau complet est dans [`results/simulation/sim_comparison.md`](results/simulation/sim_comparison.md).

| Accord | Désaccord |
|---|---|
| biais inchangé par la réduction 72 → 54 → 36 (< 2 cm contre < 1 cm) | dispersion dans un run : 0,14 m contre 0,03 m |
| σ(36)/σ(72) ≈ 1,0 (1,00 contre 1,00–1,07) | RSSI 18 à 21 dB plus bas |
| phase slope nulle à 36 canaux (100 % contre 100 %) | décalage brut 0,72 m (1 m) et 0,56 m (20 m), contre 0,93 et 0,86 m |
| décalage C36-sb de l'IFFT : −1,46 m (−1,3 à −1,6 m) | anomalie à 5,2 m (les deux jours, RSSI plus bas de 9 dB), absente de la simulation |
| économie d'énergie : 39 % à 36 canaux (42 %) | durée radio 11,3 ms contre 13,1 ms (C72) ; 139 µs/canal contre 170 µs/step |
| triplet de 20 m : pas estimés 0,32 et 0,20 m (0,20 et 0,20 prévus) ; triplet de 5 m (4,8 m le 10/12, 5,0–5,2 m le 11/12) faussé par l'anomalie de 5,2 m | phase slope de C54 1,7 fois plus bruitée (4 à 5 fois prévu) |
| | procédures reçues 99,9 % (93 % imposé dans la simulation) |

## Interprétation (à confirmer)

- **Orientation** : selon la simulation, une carte à plat face à une carte sur la tranche perd 20 à
  30 dB. Un RSSI plus bas de 20 dB à toutes les distances peut donc venir d'une orientation
  différente de celle simulée. Il peut aussi venir de pertes d'antenne, de câble ou de support. Le
  formulaire (§4, orientation) doit trancher avant toute conclusion.
- **Dispersion** : la simulation donne σ = 3 cm et ne reproduit pas la dispersion mesurée. Celle-ci
  vient surtout de l'IFFT de `cs_de`, qui saute d'une case de 0,29 m à l'autre, et de quelques
  procédures aberrantes (voir README, interprétation).
- **Durée radio** : 139 µs par canal est proche de la valeur sans créneau d'extension de tonalité
  (130 µs, simulation §1.7). La simulation demandait de signaler ce cas. Cette mesure reste
  indicative, à cause du seuil de 4 mA et de la consommation propre de l'initiateur.
- **Énergie** : l'économie relative est proche de la prédiction. Les deux valeurs ne portent
  pourtant pas sur la même carte : la simulation donne celle du réflecteur, la mesure celle de
  l'initiateur, console comprise.

## Limites

- La simulation ne reproduit peut-être pas le montage des 10 et 11/12 : les cartes y sont sur la tranche et
  le sol est du béton au lieu du bitume.
- Les valeurs de la simulation sont recopiées à la main depuis le rapport. Il faut les vérifier avec
  la colonne `section`.
