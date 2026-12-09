# Protocole expérimental — v2

## Compromis précision / énergie / latence du Phase-Based Ranging (Bluetooth Channel Sounding) en fonction du nombre de canaux et de la puissance TX, sur nRF54L15


Les modifications de firmware
décrites en §9 ne sont **pas encore implémentées ni testées sur carte**.

---

## 0. Évaluation de la v1 et changements apportés

### 0.1 Points forts conservés

- Questions de recherche claires, centrées sur un compromis mesurable (précision / énergie / latence).
- Taux de réussite traité comme une métrique à part entière.
- Séparation des effets (canaux d'abord, puissance TX ensuite), répétitions indépendantes, logs bruts conservés.
- Énergie nette (soustraction du repos), mesure des deux cartes.

### 0.2 Problèmes identifiés

| # | Problème dans la v1 | Conséquence | Correction (section) |
|---|---|---|---|
| 1 | « Fast-FAST Ranging » dans le titre | terme inexistant | titre corrigé |
| 2 | La « distance mesurée » est prise dans les logs Nordic | ces valeurs sont une **médiane glissante sur 9 procédures** : pas de valeur par procédure, σ sous-estimé, procédures non indépendantes | distance recalculée **par procédure** à partir des I/Q (§7, §10) |
| 3 | « 200–250 ms par procédure » | c'est la **période** entre procédures fixée par le firmware (`procedure_interval`), pas une durée mesurée. Mesuré : une procédure toutes les **~100 ms** (compteur +5 en 0,5 s, log du 03/12) | trois durées distinctes définies (§8) |
| 4 | Le taux de réussite mélange échecs radio et pertes de l'UART | à 115 200 bauds, 72 lignes I/Q prennent ~165 ms > 100 ms : **~60 % des procédures sont perdues côté hôte** (ex. 03/12 : compteurs 3691, 3695, 3696, 3700… traités, les autres non) | causes d'échec séparées, débit UART relevé (§7.3, §9) |
| 5 | Le format CSV proposé (`time_ms`, `measured_m`, `run_id`) n'existe pas dans le firmware | colonnes impossibles à remplir | format aligné sur la sortie réelle de `ras_initiator` (§10) |
| 6 | Énergie mesurée pour toutes les distances, avec l'UART actif | l'UART coûte plus que la radio ; l'énergie ne dépend pas de la distance à puissance TX fixe | mesure énergétique **au banc**, UART coupé, synchronisée par GPIO (§8.2) |
| 7 | Canaux réduits mesurés par des runs séparés | la variance entre runs (repositionnement) masque l'effet des canaux : le 30/11, les écarts 72/64/36 de 0,2–0,5 m venaient des sessions, pas des canaux | **comparaison appariée** : 54/36 canaux émulés hors ligne sur les mêmes procédures 72 canaux, validée par quelques runs firmware réels (§5) |
| 8 | Sélection des 54 et 36 canaux non définie | résultats non reproductibles ; confusion « moins de canaux » / « moins de bande » | règles exactes : décimation (bande conservée) et sous-bande contiguë (bande réduite) (§4.1) |
| 9 | `phase_slope` Nordic utilisé tel quel | il vaut **toujours 0** quand on garde un canal sur deux (il multiplie chaque canal par son voisin immédiat, absent) ; il surestime fortement à longue distance (jusqu'à +8,5 m à 20 m le 30/11) | estimateurs recalculés hors ligne avec `xiao_analyse/xiao_cs.py` (§11) |
| 10 | Grille de distances incohérente (« onze » distances listées 12 fois, 0,75/1,25 vs 0,8/1,2, 4,2 vs 4,8, 18/19 vs 19,8/20,2) ; total 9 900 vs 10 800 | protocole ambigu | grille unique de 12 distances, volumes recalculés (§6, §12) |
| 11 | « Campagne » désigne à la fois les campagnes A/B/C et les 3 répétitions | ambiguïté | **Campagne** = A/B/C ; **session** = répétition indépendante |
| 12 | RQ5 (compenser la perte de canaux par la puissance) sans hypothèse physique | résultat difficile à interpréter | hypothèse quantitative issue de la borne de Cramér-Rao (§2.3) |
| 13 | Vérité terrain « entre les centres de référence des antennes » sans outil ni incertitude | biais non maîtrisé ; incohérent avec l'expérience du 03/12 (« carte à carte ») | point de référence, outil et incertitude définis (§3.3) |
| 14 | Pas de test d'équivalence | « pas de différence significative » ne prouve pas « pas de dégradation » | test d'équivalence avec marge définie à l'avance (§11.4) |
| 15 | Images et liens tiers (`utm_source=chatgpt.com`) sans rapport avec notre montage | non citables, droits d'auteur | supprimés ; remplacés par nos photos/schémas (`media/`) |
| 16 | Le log démarre après la connexion | la configuration CS (carte des canaux, `t_ip`, `t_pm`, puissance retenue) n'est pas dans les données du 03/12 | enregistrer depuis le reset, ou réimprimer la config (§9) |

---

## 1. Contexte

Le Phase-Based Ranging (PBR, CS mode 2) mesure, sur chaque canal *k* de fréquence *f_k*, la phase
aller-retour φ_k entre initiateur et réflecteur. La distance est la pente de la phase en fréquence :

\[ d = \frac{c}{4\pi}\,\frac{d\varphi}{df} \]

Trois grandeurs du plan de fréquences gouvernent la performance :

| Grandeur | Expression | 72 canaux (2–22, 26–76) | 36 canaux décimés | 36 canaux contigus |
|---|---|---|---|---|
| Bande couverte *B* | *f*_max − *f*_min | 74 MHz | 73 MHz | 38 MHz |
| Résolution multitrajet ≈ c/(2B) | | ≈ 2,0 m | ≈ 2,1 m | ≈ 3,9 m |
| Portée sans ambiguïté c/(2Δf) | Δf = pas entre canaux | 150 m (1 MHz) | 75 m (2 MHz) | 150 m |

Réduire le nombre de canaux **en gardant la bande** ne change ni la résolution ni (jusqu'à 75 m) la
portée sans ambiguïté : cela réduit surtout le **nombre d'échantillons**, donc le gain de traitement
contre le bruit, et la durée radio. Réduire la **bande** dégrade la séparation des trajets. Le protocole
distingue donc ces deux cas.

Travaux existants à positionner : Wieme *et al.* 2025 (IEEE Access, article le plus proche, jeu de
données public), Droemmer & Gardill 2026, Bapat & Nagaraj 2026, Nagaraj 2025 (`papers/`).

## 2. Objectifs et questions de recherche

### 2.1 Objectif principal

Caractériser le compromis **précision – énergie – latence** du PBR sur nRF54L15 en fonction du nombre
de canaux et de la puissance TX, en extérieur dégagé, de 0,8 à 20 m.

### 2.2 Questions de recherche

- **RQ1** — How does reducing the number of channels (72 → 54 → 36) affect ranging accuracy, when the band is kept (decimation) and when it is not (contiguous sub-band)?
- **RQ2** — How much on-air time and energy per procedure does channel reduction save, and how does it change the achievable update rate?
- **RQ3** — How do ranging error and success rate evolve with distance (0.8–20 m, LOS outdoor)?
- **RQ4** — How does transmit power influence ranging accuracy, success rate and energy?
- **RQ5** — Can a higher transmit power compensate for the accuracy loss caused by channel reduction?

### 2.3 Hypothèses testables

Pour l'estimateur de pente, avec un bruit de phase indépendant par canal de variance σ_φ² ∝ 1/SNR :

\[ \operatorname{var}(\hat d) = \left(\frac{c}{4\pi}\right)^2 \frac{\sigma_\varphi^2}{\sum_k (f_k-\bar f)^2} \]

Pour une décimation uniforme qui garde la bande, \(\sum_k (f_k-\bar f)^2 \approx N B^2/12\), donc
\(\sigma_d \propto 1/\sqrt{N\cdot \mathrm{SNR}}\).

- **H1 (régime limité par le bruit)** — σ(36)/σ(72) ≈ √2 ≈ 1,41 et σ(54)/σ(72) ≈ 1,15 ; passer de
  72 à 36 canaux équivaut à perdre 3 dB de SNR, **compensable par +3 dB de TX**.
- **H2 (régime limité par le multitrajet / biais)** — en extérieur à forte SNR, l'erreur est dominée par
  un biais (sol, supports) que ni N ni la puissance TX ne changent tant que la bande est gardée.
  Résultat attendu au vu du 30/11 : à TX 0 dBm, l'écart-type IFFT n'est que de 1–7 cm jusqu'à 20 m, et
  la réduction 72 → 36 canaux (bande gardée) ne change pas l'IFFT.
- **H3** — une sous-bande contiguë de 36 canaux dégrade la précision dès que le trajet réfléchi par le
  sol est proche (différence de marche < c/(2B)).
- **H4** — la durée radio et l'énergie par procédure varient linéairement avec le nombre de steps ;
  la puissance moyenne ne baisse que si la période des procédures est raccourcie ou si la radio dort
  davantage (à période fixe, le gain est dilué par le coût de la connexion ACL et du transfert RAS).

RQ5 n'a donc de sens qu'en **régime bruit** : la campagne B doit inclure des puissances assez faibles
pour l'atteindre (§6.2).

## 3. Matériel et environnement

### 3.1 Matériel

| Élément | Détail |
|---|---|
| Cartes | 2 × nRF54L15 DK (PCA10156) : initiateur + réflecteur. Antenne PCB à l'extrémité opposée à l'USB. Noter le numéro de série de chaque carte et son rôle. |
| Firmware | `channelsounding/ras_initiator` et `ras_reflector`, NCS v3.4.1 ; **noter le commit** de chaque build |
| Supports | 2 trépieds ; la carte est montée sur une **rallonge non métallique** (support imprimé 3D, ≥ 20–30 cm au-dessus de toute pièce métallique) |
| Mesure de distance | télémètre laser ou mètre ruban (outil, résolution et incertitude à noter) |
| Énergie | ST X-NUCLEO-LPM01A (ou PPK2, qui a des entrées logiques pour synchroniser, cf. §8.2) |
| PC | enregistrement série de l'initiateur **et** du réflecteur (deux ports, horodatés) |
| Divers | niveau à bulle, rapporteur / repère d'orientation, thermomètre |

### 3.2 Environnement

| Paramètre | Valeur |
|---|---|
| Lieu | terrain de sport extérieur, dégagé (nom, plan, photo à joindre) |
| Sol | bitume |
| Hauteur des antennes | 1,30 m (mesurée au sol, pour chaque carte, à chaque session) |
| Visibilité | LOS ; **personne ni objet** dans l'ellipsoïde de Fresnel : rayon max ≈ 0,8 m à 20 m (λ ≈ 12 cm) ; opérateurs à ≥ 2 m de l'axe, PC au pied d'un trépied |
| Orientation | une seule position fixe pendant toute l'étude, choisie parmi pos1/pos2/pos3 de l'expérience du 03/12 (schéma `experiments/2026-12-03_antenna-orientation/media/positions.svg`) |
| Conditions à noter | heure, météo, température, présence de véhicules/personnes, réseaux Wi-Fi visibles (scan au début de chaque session) |

**Réflexion sur le sol.** Avec h = 1,30 m, la différence de marche entre trajet direct et trajet réfléchi
est \(\Delta = \sqrt{d^2+4h^2}-d\) : 1,79 m à 1 m, 0,64 m à 5 m, 0,33 m à 10 m, 0,17 m à 20 m. Elle
est toujours inférieure à la résolution (≈ 2 m) : le trajet sol ne peut pas être séparé et produit un biais
dépendant de la distance. C'est un résultat attendu, pas un défaut de montage ; il faut le documenter
(et, en option, le vérifier en refaisant 3 distances à une seconde hauteur).

### 3.3 Vérité terrain

- **Point de référence** : l'extrémité côté antenne du PCB de chaque DK (même définition que le 03/12,
  « carte à carte »). Le décalage entre ce point et le centre de phase de l'antenne est absorbé par
  l'étalonnage (§11.2) ; il doit simplement être **identique** pour toutes les mesures.
- **Mesure** : au sol, par fil à plomb sous chaque point de référence, avec l'outil noté en §3.1 ;
  deux lectures par placement, noter les deux.
- **Incertitude** attendue de quelques millimètres à quelques centimètres : à reporter dans le papier
  (elle limite ce que l'on peut affirmer sur des écarts de quelques cm).

## 4. Variables

### 4.1 Nombre et choix des canaux (variable principale)

Canaux valides : **72** (2–22 et 26–76, indices CS ; 0, 1, 23–25, 77, 78 exclus par la spécification).
La configuration se fait par la carte des canaux (`channel_map`) ; le code de décimation « 1 sur 2 » est
déjà présent, commenté, dans `ras_initiator/src/main.c` (avant `bt_le_cs_create_config`).

| Config | N | Règle (sur la liste ordonnée des 72 canaux valides, index i = 0…71) | Bande | Usage |
|---|---|---|---|---|
| C72 | 72 | tous | 74 MHz | référence |
| C54 | 54 | retirer i ≡ 3 (mod 4) | 73 MHz | décimation |
| C36 | 36 | garder i pair (2, 4, …, 22, 27, 29, …, 75) | 73 MHz | décimation |
| C36-sb | 36 | 36 canaux contigus les plus bas (2–22, 26–40) | 38 MHz | sous-bande (H3), **hors ligne uniquement** |

Autres valeurs de N (18, 24…) : calculables hors ligne sans nouvelle mesure. Limite : < 15 canaux,
`cs_de` ne rend plus de distance.

La liste exacte des canaux de chaque config est générée par un script (`analysis/channel_sets.py`) et
sauvegardée avec les données ; la carte réellement utilisée est relue dans le log (`channel_map: 0x…`).

### 4.2 Puissance TX (variable secondaire)

- Réglage firmware : `max_tx_power` de `bt_le_cs_set_default_settings` (initiateur **et** réflecteur),
  actuellement `BT_HCI_OP_LE_CS_MAX_MAX_TX_POWER` ; le contrôleur choisit une puissance ≤ max.
- La puissance **réellement retenue** est relevée dans les données : `PWR;…;tx_dbm` (initiateur) et
  `PWR_REFL;…;tx_dbm` (réflecteur). Les deux doivent être enregistrées. Le 03/12, la valeur retenue
  était 0 dBm.
- Niveaux : P_high = valeur max retenue par le contrôleur ; P_mid = 0 dBm ; P_low choisi pour que le
  RSSI à 20 m approche le seuil où le taux de réussite commence à baisser (à déterminer par un essai
  rapide). Les niveaux disponibles sont à vérifier (PS nRF54L15, chapitre RADIO) et à confirmer dans
  les lignes `PWR`.

### 4.3 Paramètres contrôlés (identiques pour toutes les mesures)

Valeurs actuelles du firmware (`ras_initiator/src/main.c`, `prj.conf`) :

| Paramètre | Valeur |
|---|---|
| Mode | main mode 2, sans sous-mode (`CONFIG_SAMPLE_RAS_INITIATOR_STEP_MODE_2`) |
| Steps mode 0 | 3 par procédure (→ N + 3 steps attendus, ex. 75 en C72) |
| `channel_map_repetition` | 1 ; sélection des canaux : type 3B, forme « hat », `ch3c_jump` 2 |
| Chemins d'antenne | 1 (A1_B1) |
| PHY CS / synchro | LE 2M / LE 1M |
| Intervalle de connexion | 20 ms (0x10 × 1,25 ms) |
| Période des procédures | `procedure_interval` = 5 événements (RAS temps réel) ou 10 → 100 ou 200 ms ; **~100 ms observé** |
| Sous-événement | `min/max_subevent_len` = 16 ms |
| Estimation embarquée | `cs_de`, NFFT 512, médiane glissante sur 9 procédures |

À garder constants entre configurations, sinon l'effet des canaux est confondu avec eux. Toute
modification est notée dans le README de l'expérience.

### 4.4 Métriques

| Catégorie | Indicateurs |
|---|---|
| Précision | erreur signée par procédure, biais, σ, MAE, RMSE, P90, P95 — **avec et sans étalonnage** |
| Fiabilité | taux de réussite **par cause** (§7.3), procédures complètes / émises |
| Latence | T_air, T_lat, période T_rep (§8) |
| Énergie | énergie par procédure (initiateur, réflecteur, somme), énergie nette, puissance moyenne à période donnée |
| Contexte | RSSI initiateur et réflecteur, nombre de tons de qualité 0 |

## 5. Stratégie expérimentale

Principe : **mesurer une fois en 72 canaux, réduire hors ligne, valider sur carte.**

1. **Précision (RQ1, RQ3)** — les I/Q de chaque procédure C72 contiennent tous les canaux : C54, C36 et
   C36-sb s'obtiennent en ne gardant que les canaux voulus (`keep_channels` dans `xiao_cs.py`). La
   comparaison est **appariée** (mêmes procédures, même placement, même instant) : la variance entre
   placements disparaît de la comparaison.
2. **Validation** — à 4 distances, des runs réellement faits en C54 et C36 (firmware) vérifient que
   l'émulation hors ligne est fidèle. Écart possible : une procédure plus courte subit moins de dérive
   d'horloge et de variation du canal pendant la procédure.
3. **Latence et énergie (RQ2, H4)** — mesurées au banc (§8), car à puissance TX fixe elles ne dépendent
   pas de la distance, et la mesure exige UART coupé et synchronisation GPIO.
4. **Puissance TX (RQ4, RQ5)** — physiquement variée à 4 distances ; l'interaction canaux × puissance
   est obtenue en décimant hors ligne les runs C72 de chaque puissance.

## 6. Plan des campagnes

### 6.1 Campagne A — distance et nombre de canaux

- **Distances (12)** : 0,8 – 1,0 – 1,2 – 2 – 4,8 – 5,0 – 5,2 – 10 – 15 – 19,8 – 20,0 – 20,2 m.
  Les triplets (0,8/1,0/1,2 ; 4,8/5,0/5,2 ; 19,8/20,0/20,2) mesurent la **sensibilité au déplacement**
  : on compare Δd estimé à Δd réel (±20 cm), indépendamment du biais constant. Un seul trépied est
  déplacé à l'intérieur d'un triplet.
- **Configuration** : C72, TX par défaut, et à 1, 5, 10 et 20 m, deux runs supplémentaires en **C54 et
  C36** (validation, §5.2), dans un **ordre aléatoire** tiré à l'avance.
- **Sessions** : 3, à des moments différents (au moins une autre demi-journée). Chaque session =
  réinstallation complète (trépieds remontés, hauteur et distance remesurées, cartes reset).
- **Ordre des distances** : croissant en session 1, décroissant en session 2, aléatoire en session 3,
  pour ne pas confondre distance et dérive temporelle (température, passage).
- **Taille d'un run** : **≥ 200 procédures complètes** (§7.2). Avec une procédure toutes les ~100 ms, il
  faut ~20 s sans pertes, ~50 s avec l'UART à 115 200 bauds. Après un repositionnement, attendre que la
  connexion soit établie et ignorer les 10 premières procédures.

### 6.2 Campagne B — puissance TX

- Distances : 1, 5, 10, 20 m. Puissances : P_low, P_mid, P_high (§4.2), initiateur et réflecteur réglés
  ensemble. Configuration C72 (C54/C36 hors ligne).
- 3 sessions, ≥ 200 procédures complètes par run, ordre des puissances aléatoire à chaque distance.
- Le niveau commun avec la campagne A (P_mid) sert de contrôle de reproductibilité entre campagnes.

### 6.3 Campagne C — compromis

Pas de nouvelle mesure a priori : les combinaisons (N, P) sont toutes disponibles après A et B. On
construit le front de Pareto (erreur P90 vs énergie par procédure) et on ne refait des mesures que pour
**confirmer** sur carte les 2–3 configurations retenues, choisies avec un critère fixé à l'avance
(ex. : énergie minimale telle que ΔP90 ≤ 5 cm par rapport à C72 à toutes les distances).

### 6.4 Banc latence / énergie

Au laboratoire, cartes à 1 m, UART coupé. Pour chaque (N ∈ {72, 54, 36}) × (P ∈ {low, mid, high}) ×
(carte ∈ {initiateur, réflecteur}) : 3 acquisitions d'au moins 60 s, plus une acquisition de référence
« connexion ACL sans CS » et une « repos ».

## 7. Procédure de mesure sur le terrain

### 7.1 Par session

1. Installer, mettre à niveau, mesurer hauteurs (×2 cartes) ; photo du montage (EXIF supprimé avant commit).
2. Noter dans le cahier de session (§10.4) : date, opérateurs, météo, température, scan Wi-Fi, commits, numéros de série.
3. Laisser chauffer les cartes 5 min connectées.
4. Lancer l'enregistrement série des **deux** cartes **avant** de relâcher le reset de l'initiateur, pour
   capturer `CS config creation complete` (carte des canaux, `t_ip1`, `t_ip2`, `t_fcs`, `t_pm`) et
   `CS procedures enabled` (puissance retenue, période). *(Reset uniquement à ce moment, jamais pendant
   une mesure.)*

### 7.2 Par run

1. Placer à la distance cible, mesurer deux fois, noter.
2. Vérifier que les procédures s'enchaînent (lignes `PWR`).
3. Enregistrer jusqu'à ≥ 200 procédures complètes ; ne pas bouger pendant l'enregistrement.
4. Fermer le fichier, noter heure de fin et incidents dans le cahier.

Une **procédure complète** = une ligne `PWR` précédée d'exactement N lignes I/Q de canaux distincts
appartenant à la carte des canaux. Le 03/12, certaines procédures traitées n'avaient que 69 lignes, et la
première ligne d'un fichier est souvent tronquée.

### 7.3 Taux de réussite, par cause

| Cause | Indice dans le log | Origine |
|---|---|---|
| procédure avortée | `W: Procedure %u aborted`, `All subevents … were aborted` | radio |
| tons de mauvaise qualité | `qi_init` ou `qi_refl` ≠ 0 ; `cs_de` qualité non OK | radio |
| résultats non transférés | `Ranging data dropped as peer ranging counter doesn't match…`, `Dropped subevent results` | hôte (UART, RAS) |
| procédure incomplète | < N lignes I/Q | hôte |
| compteurs manquants | trous dans la suite des `ranging_counter` | hôte ou radio |

\[ \text{Success}_{\text{radio}} = \frac{N_{\text{non avortées}}}{N_{\text{émises}}},\qquad \text{Success}_{\text{estim}} = \frac{N_{\text{distance valide}}}{N_{\text{complètes}}} \]

N_émises = dernier compteur − premier compteur + 1. Seules les causes **radio** entrent dans le résultat
du papier ; les pertes hôte sont un artefact du banc et doivent être réduites (§9), puis rapportées.

## 8. Latence et énergie

### 8.1 Latence

Trois grandeurs à ne pas confondre :

| Grandeur | Définition | Mesure |
|---|---|---|
| T_rep | période entre deux procédures | paramètre du firmware (`procedure_interval`) ; vérifiée par Δ compteurs / Δ temps |
| T_air | durée radio d'une procédure (début du 1er step → fin du dernier) | théorique : formules de durée des steps de la spécification Core 6.0 à partir de `t_ip1/t_ip2/t_fcs/t_pm` et du nombre de steps (estimation du 30/11 : ≈ 10,2 ms en C72, ≈ 5,5 ms en C36, **à vérifier avant citation**) ; mesurée : largeur du pic de courant au banc |
| T_lat | fin de procédure → distance disponible (transfert RAS du réflecteur + calcul `cs_de`) | horodatage firmware (§9, ligne `TIM`) |

Les horodatages du terminal (`HH:MM:SS:mmm -> `) ne servent **pas** de référence temporelle
(mise en tampon USB, ~2 ms d'UART par ligne). Le « temps mesuré » de 100 vs 192 ms observé le 30/11
venait de l'impression UART, pas du Channel Sounding.

### 8.2 Énergie

- **Instrument** : sur le domaine d'alimentation du nRF54L15 seul, en suivant la procédure de mesure de
  courant du guide utilisateur du DK (le MCU d'interface et les LED ne doivent pas être mesurés).
  Vérifier dans la fiche du LPM01A la plage de tension et le courant crête admissible, et que la
  fréquence d'échantillonnage permet de résoudre un événement de quelques ms.
- **Firmware dédié** : `CONFIG_SAMPLE_RAS_INITIATOR_CSV_IQ_OUTPUT=n`, `CONFIG_SAMPLE_RAS_INITIATOR_POWER_OUTPUT=n`,
  logs désactivés ; **un GPIO basculé** au début/à la fin de chaque procédure (et du calcul `cs_de`)
  pour découper la trace. Si le LPM01A ne peut pas enregistrer ce signal, utiliser un PPK2 (entrées
  logiques) ou repérer les procédures par leur signature de courant.
- **Calculs** :
  \[ E_{\text{proc}} = \frac{1}{K}\sum_{j=1}^{K}\int_{t_j^{\text{start}}}^{t_j^{\text{end}}} V\,I(t)\,dt,\qquad E_{\text{net}} = E_{\text{proc}} - P_{\text{ACL}}\cdot T_{\text{air}} \]
  avec P_ACL la puissance moyenne « connexion sans CS ». Rapporter aussi la puissance moyenne pour
  T_rep = 100 ms, et pour le T_rep minimal permis par chaque N (H4).
- Initiateur et réflecteur mesurés séparément ; énergie système = somme.

## 9. Modifications firmware recommandées (à implémenter et tester)

| # | Changement | Pourquoi |
|---|---|---|
| F1 | Débit UART relevé (ex. 1 000 000 bauds par overlay `current-speed`) **ou** une ligne I/Q compacte par procédure | supprimer les ~60 % de pertes hôte ; à valider : 0 `Ranging data dropped` sur 1 min |
| F2 | Ligne `DIST;counter;ifft;phase_slope;quality` **par procédure**, avant la médiane glissante | distance Nordic non filtrée, comparable à la reproduction hors ligne |
| F3 | Ligne `TIM;counter;t_first_subevent_us;t_peer_data_us;t_de_done_us` (`k_cycle_get_32` → µs) | mesure de T_lat |
| F4 | Ligne `CFG;n_channels;channel_map_hex;tx_max_dbm;procedure_interval` réimprimée à chaque changement et toutes les 10 s | la configuration figure dans chaque fichier même si le log démarre en cours |
| F5 | Choix de la carte des canaux (C72/C54/C36) et de `max_tx_power` par Kconfig, et idéalement par les boutons du DK (reconfiguration CS sans reflasher) | changer de configuration sans toucher au montage |
| F6 | GPIO de synchronisation (§8.2) | découpage des traces de courant |

Formats proposés (en anglais, cohérents avec les lignes existantes) ; aucune ligne actuelle n'est
supprimée, pour que les scripts existants restent valables.

## 10. Format des données

### 10.1 Sortie actuelle de `ras_initiator` (ce qui est réellement enregistré)

Chaque ligne est préfixée par l'horodatage du terminal série : `HH:MM:SS:mmm -> `.

| Ligne | Format | Quand |
|---|---|---|
| en-tête CSV | `initiator_quality;reflector_quality;channel;antenna;initiator_I;initiator_Q;reflector_I;reflector_Q` | une fois au démarrage |
| I/Q par ton | `qi_init;qi_refl;channel;antenna;I_init;Q_init;I_refl;Q_refl` | N lignes par procédure traitée, **avant** sa ligne `PWR`, **sans numéro de procédure** ; ordre des canaux = ordre de saut (pas trié) ; tous les tons, avant filtrage qualité |
| puissance / RSSI | `PWR;counter;tx_dbm;rssi_init_dbm;rssi_refl_dbm;path_loss_db;n_init;n_refl` | 1 par procédure traitée ; porte le `ranging_counter` qui identifie la procédure ; RSSI = moyenne des 3 steps mode 0 ; `nan` si indisponible |
| steps | `Nb steps reported 75` | 1 par sous-événement (= N + 3 steps) |
| distance Nordic | `I: Latest distance estimates on antenna path 0: ifft: X, phase_slope: Y meters` | après une procédure acceptée par `cs_de` ; **médiane glissante sur 9** |
| pertes | `I: Ranging data dropped as peer ranging counter doesn't match local ranging data counter. (peer: P, local: L)`, `I: Dropped subevent results…`, `W: All subevents in ranging counter C were aborted`, `W: Procedure C aborted` | à chaque perte |
| configuration | `CS config creation complete.` (+ `channel_map`, `t_ip1_time_us`…), `CS procedures enabled:` (+ `selected_tx_power`, intervalles) | une fois, après connexion — **absent si l'enregistrement démarre après** |

Réflecteur : `PWR_REFL;counter;tx_dbm` (1 par procédure).

Exemple réel (`experiments/2026-12-03_antenna-orientation/data/raw/20261203-150236_d100cm_pos1.txt`) :

```
15:02:36:511 -> 0;1;19;0;142;72;-99;99
15:02:36:513 -> 0;2;21;0;36;158;26;138
...                                         (lignes I/Q de la procédure 3691)
15:02:36:583 -> PWR;3691;0;-43.3;-42.3;42.3;3;3
15:02:36:589 -> Nb steps reported 75
15:02:36:590 -> I: Latest distance estimates on antenna path 0: ifft: 1.62, phase_slope: 1.80 meters
15:02:36:619 -> I: Ranging data dropped as peer ranging counter doesn't match local ranging data counter. (peer: 3692, local: 3693)
```

`printk` et `LOG_INF` s'entrelacent : ne garder que les lignes complètes qui correspondent exactement
à un format ci-dessus.

### 10.2 Organisation (règle du dépôt)

```
channelsounding/experiments/AAAA-MM-JJ_channel-count-outdoor/
├── README.md
├── data/
│   ├── manifest.csv
│   ├── sessions.csv              cahier de session (§10.4)
│   ├── channel_sets.csv          liste exacte des canaux de C72, C54, C36, C36-sb
│   └── raw/                      jamais modifiés
│       ├── AAAAMMJJ-HHMMSS_dXXXXcm_c72_tx0_s1_init.txt
│       └── AAAAMMJJ-HHMMSS_dXXXXcm_c72_tx0_s1_refl.txt
├── media/                        photos (EXIF supprimé), schéma du site
└── analysis/
    ├── run_all.sh, requirements.txt
    ├── parse_logs.py             raw → procedures.csv, tones.csv
    ├── channel_sets.py
    └── results/                  généré
```

Nom de fichier : distance sur 4 chiffres en cm (20,2 m → `d2020cm`), `cNN` = config canaux réellement
flashée, `txN` = puissance max demandée (`txm8` pour −8 dBm), `sN` = session, rôle `init`/`refl`.

### 10.3 `manifest.csv` (une ligne par fichier brut)

Reprend les colonnes du manifeste du 03/12 et ajoute les variables de l'étude :

```
file,role,board_sn,campaign,session,run,distance_m,distance_read2_m,height_init_m,height_refl_m,position,channel_config,n_channels,channel_map_hex,tx_max_dbm,firmware_commit,start_time_local,end_time_local,n_pwr_lines,n_complete_procedures,n_distance_estimates,n_dropped_procedures,n_aborted_procedures,n_iq_lines,first_counter,last_counter,sha256_16,original_name,notes
```

`n_*`, `first/last_counter` et `sha256_16` sont **calculés par script** à partir du fichier brut.

### 10.4 `sessions.csv` (cahier de terrain, rempli à la main)

```
session,date,start_time,end_time,operators,site,weather,temperature_c,wifi_scan_file,distance_tool,distance_tool_uncertainty_m,orientation,notes
```

### 10.5 Tables dérivées (générées par `parse_logs.py`, jamais éditées à la main)

**`procedures.csv`** — une ligne par procédure (clé : `file` + `ranging_counter`) :

| Colonne | Source |
|---|---|
| `file`, `campaign`, `session`, `distance_m`, `channel_config`, `n_channels`, `tx_max_dbm` | manifeste |
| `ranging_counter` | ligne `PWR` |
| `host_time` | horodatage terminal de la ligne `PWR` (indicatif seulement) |
| `tx_dbm_init`, `rssi_init_dbm`, `rssi_refl_dbm`, `path_loss_db`, `n_rssi_init`, `n_rssi_refl` | ligne `PWR` |
| `tx_dbm_refl` | ligne `PWR_REFL` du même compteur |
| `n_steps_reported` | ligne `Nb steps reported` |
| `n_tones`, `n_tones_q0` | lignes I/Q (total, `qi_init = qi_refl = 0`) |
| `complete` | `n_tones == n_channels` et canaux distincts |
| `status` | `ok` / `aborted` / `incomplete` / `bad_quality` / `de_failed` |
| `subset` | `C72`, `C54`, `C36`, `C36-sb` (une ligne par sous-ensemble émulé hors ligne ; `emulated` = 1 si hors ligne) |
| `d_ifft_m`, `d_phase_slope_m` | portage Python de `cs_de` (`xiao_cs.nordic`) **par procédure** |
| `d_slope_m`, `d_music_m`, `d_mvdr_m` | autres estimateurs de `xiao_cs` |
| `d_nordic_ifft_med9_m`, `d_nordic_ps_med9_m` | ligne Nordic qui suit (médiane glissante, contrôle uniquement) |
| `d_fw_ifft_m`, `d_fw_ps_m`, `t_lat_us` | lignes `DIST` / `TIM` si F2/F3 implémentés, sinon vide |

**`tones.csv`** — format long, une ligne par ton : `file,ranging_counter,order,channel,freq_mhz,qi_init,qi_refl,i_init,q_init,i_refl,q_refl`
(`freq_mhz = 2402 + channel` ; `order` = rang d'apparition dans la procédure).

**`energy/*.csv`** — export brut de l'instrument (non modifié) + `energy_summary.csv` :
`file,board,role,channel_config,n_channels,tx_max_dbm,n_procedures,e_proc_uj,e_net_uj,p_avg_mw,t_air_ms`.

## 11. Analyse

Bibliothèque : `xiao_analyse/xiao_cs.py` (portage exact de `cs_de`, estimateurs Slope/FFT/MUSIC/MVDR).
Python 3.13 (`~/.pyenv/versions/3.13.9/bin/python`), jamais dans un shell où la toolchain NCS est sourcée.
Chaque figure est régénérée par `analysis/run_all.sh` à partir de `data/raw/`.

### 11.1 Erreur

\(e_i = \hat d_i - d_{\text{réel}}\) par procédure complète ; biais = moyenne, σ, MAE, RMSE, P90, P95,
par (distance, config, puissance, session).

### 11.2 Étalonnage

Le 30/11, l'IFFT présentait un décalage constant de +0,6 à +1,2 m (pente 1,00). On rapporte donc :
1. **brut** ;
2. **décalage seul** estimé à 1 m sur la **session 1**, appliqué aux sessions 2 et 3 (inter-sessions, honnête) ;
3. **affine** (gain + décalage) en leave-one-distance-out.
Toujours indiquer lequel est utilisé ; ne jamais étalonner et évaluer sur les mêmes données sans le dire.

### 11.3 Unité statistique

Les procédures d'un même run sont fortement corrélées (canal statique) : 200 procédures ne sont pas 200
mesures indépendantes. L'unité de réplication est le **placement** (session × distance).
- Intervalles de confiance par **bootstrap par blocs** (rééchantillonnage des placements).
- Modèle à effets mixtes pour l'erreur : `e ~ config * distance (+ tx) + (1 | session/placement)`.
- La variabilité **entre sessions** est rapportée à part : c'est elle qui limite la précision réelle.

### 11.4 Comparaisons de configurations (RQ1, RQ5)

- Appariées (mêmes procédures, sous-ensembles émulés) : différence |e|(C) − |e|(C72) par procédure,
  agrégée par placement, test de Wilcoxon signé sur les placements.
- **Équivalence** (TOST) avec une marge fixée **avant** l'analyse (proposition : 5 cm sur la MAE après
  étalonnage, à discuter) : c'est ce test qui permet d'écrire « pas de dégradation ».
- Validation de l'émulation : runs firmware C54/C36 vs émulation à la même distance, même session.
- Vérification de H1 : rapport σ(C)/σ(C72) vs √(72/N), et σ vs RSSI (campagne B).

### 11.5 Énergie et latence

Moyenne, médiane, σ, P95 de E_proc et T_lat ; gain \( (E_{72}-E_C)/E_{72} \) avec intervalle de
confiance ; régression E_proc ~ n_steps (H4).

### 11.6 Figures prévues (papier, en anglais)

| Fig. | Contenu |
|---|---|
| 1 | Schéma du site et du montage (hauteur, Fresnel, trajet sol) |
| 2 | Error vs distance, C72, par estimateur (IFFT, phase slope, Slope, MUSIC), brut et étalonné |
| 3 | Error CDF pour C72 / C54 / C36 / C36-sb (bande gardée vs réduite) |
| 4 | σ ratio vs N (mesuré vs √(72/N)) et σ vs RSSI — test de H1/H2 |
| 5 | Energy per procedure and T_air vs number of steps, initiator + reflector |
| 6 | Pareto P90 error vs energy, toutes les (N, P) |
| 7 | Success rate (radio) vs distance and TX power |

Règles : une échelle par axe, couleurs catégorielles en ordre fixe + marqueurs différents, lisible en N&B.

## 12. Volume et durée

| Bloc | Runs | Procédures complètes |
|---|---|---|
| A — C72 | 12 distances × 3 sessions = 36 | 7 200 |
| A — validation C54/C36 | 4 × 2 × 3 = 24 | 4 800 |
| B — puissance (P_low, P_high ; P_mid = A) | 4 × 2 × 3 = 24 | 4 800 |
| **Total terrain** | **84** | **16 800** |
| Banc énergie | 3 N × 3 P × 2 cartes × 3 = 54 acquisitions + références | — |

Temps d'enregistrement pur : ~20 s par run sans pertes (~50 s à 115 200 bauds), soit < 1 h 15 au total ;
le coût réel est le **placement** (mesure, mise à niveau, vérification) : compter ~5 min par run, donc
~2,5 h par session de la campagne A et ~1 h par session de la campagne B.

## 13. Limites attendues (à reporter dans le papier)

- Un seul site extérieur, LOS, une hauteur, une orientation : pas de généralisation au NLOS ni à l'intérieur
  (le jeu de données de Wieme *et al.* sert de comparaison intérieure).
- Trajet sol non résolu (Δ < 2 m) : biais dépendant de la distance propre à ce montage.
- Une seule paire de cartes : pas de variabilité entre exemplaires (option : refaire 3 distances avec une autre paire).
- Énergie mesurée sur DK (domaine nRF54L15), pas sur un produit final.
- Émulation hors ligne des canaux réduits : validée à 4 distances seulement.

## 14. Ordre recommandé

1. Implémenter et tester F1, F2, F4 (au minimum) ; vérifier sur table : 0 perte hôte, `n_steps = N + 3`
   en C72/C54/C36, ligne `CFG` correcte.
2. Écrire `parse_logs.py` et le tester sur les données du 03/12 (même format de base).
3. Banc énergie / latence (indépendant de la météo).
4. Campagne A, session 1 → analyse rapide (biais, σ, pertes) → ajuster si besoin → sessions 2 et 3.
5. Campagne B, puis C (analyse).
