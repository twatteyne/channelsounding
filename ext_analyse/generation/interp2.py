mesure = r"""
**Interprétation** : les trois séries mesurées ont la **même précision**, à la reproductibilité entre sessions
près : un écart-type de 2 à 5 cm, et une erreur médiane calibrée de 5 à 19 cm (P90 de 0,12 à 0,35 m). Le 36ch est
même le meilleur. Sur ces mesures en extérieur dégagé, réduire de 72 à 36 canaux **n'a donc pas fait perdre de
précision**. La section 2.2 le vérifie à procédures identiques.
"""

sous = r"""
**Interprétation : en extérieur, c'est la largeur de bande qui compte, pas le nombre de canaux.**

- **Décimation, extérieur** (nos mesures et extérieur belge) : de 72 à 18 canaux, l'IFFT Nordic et la FFT gardent une
  erreur médiane d'environ 0,1 m, un P90 de 0,2-0,3 m et le même écart-type (4-5 cm). Tant que la bande reste
  d'environ 74 MHz, la résolution reste c / (2B) ≈ 2 m, et dans un canal sans multitrajet, quelques points suffisent
  à placer le pic.
- **Les limites de la décimation** :
  1. **Moins de 15 canaux : plus d'estimation `cs_de`** (12 canaux : 0 % de valeurs valides), car la qualité de
     tonalité est déclarée « BAD » sous 15 canaux.
  2. **Portée sans ambiguïté** : c / (2 Δf) passe de 150 m (1 MHz) à 37,5 m (1 canal sur 4) et 25 m (1 sur 6). Le
     Slope, qui déroule la phase d'un canal au suivant, échoue dès que la phase tourne de plus de π entre deux canaux
     retenus : sur nos mesures, son P90 passe de 0,26 à 2,4 m dès 36 canaux, et à plus de 30 m à 18 canaux (échecs à 15-20 m).
  3. **Multitrajet** (intérieur belge) : MUSIC passe de 2,2 à 4,9 m d'erreur médiane dès 48 canaux, et le P90 de la
     FFT explose (80 m : choix d'un pic « miroir » à +75 m). Seule l'IFFT Nordic reste stable (médiane 0,8-0,9 m,
     P90 4,5 m).
- **Bloc central (bande réduite)** : l'erreur augmente quand la bande rétrécit. Le P90 de la FFT passe de 0,23 m (75 MHz)
  à 1,3 m (20 MHz) sur nos mesures. L'IFFT Nordic se dégrade beaucoup plus vite (médiane 1,5 m à 39 canaux, 4,6 m à
  20 canaux). Hypothèse : `cs_de` corrige la position du pic avec une largeur de lobe prévue pour 75 canaux
  (`NORMAL_PEAK_TO_NULL`), fausse quand la bande est plus étroite.
- MUSIC n'apparaît pas sur la figure : avec le réglage du papier, sa recherche s'arrête à 12 m, d'où un P90 d'environ
  15 m dû aux mesures à 15 et 20 m (voir le notebook 4).

**Le principe « moins de canaux = moins de précision » n'est donc vrai qu'en partie** : il est faux en extérieur
dégagé si l'on garde toute la bande. Il devient vrai si la bande rétrécit, en présence de multitrajet, au-delà de la
portée sans ambiguïté, et sous 15 canaux avec `cs_de`.
"""

temps = r"""
**Interprétation**

- **Mesure demandée** (délai entre deux débuts de procédure imprimés) : **100 ms en 36 canaux, 192 ms en moyenne en
  64 canaux** (médiane 165 ms, et des délais de 300 ms). En apparence, le 36ch donne donc près de deux fois plus de
  mesures par seconde.
- **Mais la radio tourne au même rythme dans les deux cas** : les compteurs de procédure du 64ch et les lignes
  « Nb steps reported » du 36ch donnent tous deux **une procédure toutes les 100 ms**, soit l'intervalle de procédure
  configuré (5 événements de connexion de 20 ms).
- **Ce qui ralentit le 64ch, c'est l'impression des tonalités** : chaque ligne fait environ 26 octets, soit 2,25 ms à
  115 200 bauds. Les 64 lignes d'une procédure prennent environ 144 ms, plus que la période de 100 ms. Pendant
  l'impression, le firmware rejette la procédure suivante (« Dropped subevent results », « Ranging data dropped »,
  « aborted ») : seule une procédure sur deux environ produit une distance (50 sur environ 94). En 36 canaux,
  l'impression dure 79 ms, ce qui tient dans la période : aucune perte.
- **Conclusion** : le gain de temps mesuré est réel **avec ce firmware de test** (environ 10 Hz contre 5 Hz), mais il
  vient de la **sortie UART des données brutes**, proportionnelle au nombre de canaux, et non de la procédure CS.
  Sans impression des tonalités, les deux configurations tourneraient à 10 Hz.
"""

duree = r"""
**Interprétation**

- La partie **radio** d'une procédure dure environ **5,5 ms en 36 canaux, 9,2 ms en 64 et 10,2 ms en 72** (sans
  RTT), soit 1,85 fois plus en 72 qu'en 36. Les mesures 72 et 64 canaux contenaient en plus environ 20 steps RTT
  (14,1 et 12,5 ms).
- Cette durée ne représente que **6 à 14 % de la période de 100 ms**. Le rythme des mesures est fixé par
  l'intervalle de procédure et, dans nos logs, par l'impression UART, pas par le nombre de canaux.
- **Où réduire les canaux ferait vraiment gagner du temps** : si l'on raccourcit l'intervalle de procédure pour
  mesurer plus souvent, si plusieurs paires doivent se partager le temps radio, et pour la latence. Il faudrait alors
  mesurer le temps de transfert RAS (proportionnel au nombre de steps) et le temps de calcul de `cs_de` (fixe :
  l'IFFT fait toujours 512 points).
"""

energie = r"""
**Interprétation** (ordres de grandeur, radio seule, pour une carte)

- Énergie radio par procédure : environ **68 µJ en 36 canaux contre 125 µJ en 72** (174 µJ avec les steps RTT des
  mesures). À 10 Hz, cela fait environ 0,23 mA contre 0,42 mA de courant moyen.
- Le gain relatif réel de 36 par rapport à 72 canaux sera **inférieur à ce facteur 1,85** : les coûts fixes ne
  dépendent pas du nombre de canaux (événements de connexion, démarrage de l'oscillateur et de la radio, calcul
  `cs_de` sur 512 points). Le transfert RAS, lui, est proportionnel au nombre de steps.
- **L'impression UART des tonalités coûterait 5 à 9 fois plus que la radio** (0,6 à 1,1 mJ par procédure si le
  processeur reste actif pendant l'impression). Une mesure d'énergie faite avec ce firmware de log mesurerait donc
  surtout l'UART.
"""

pistes = r"""
## 2.7 Pistes à explorer pour l'énergie

1. **Mesure de référence** : firmware sans log des tonalités, PPK2 sur l'initiateur puis sur le réflecteur, GPIO de
   synchronisation, 72 / 64 / 48 / 36 / 24 / 18 canaux à réglages égaux. On obtient ainsi la charge par procédure
   en fonction du nombre de steps, avec une pente (coût d'un step) et une ordonnée à l'origine (coûts fixes).
2. **Mode 2 seul contre mode 2 + sous-mode RTT** : les steps RTT ajoutent environ 40 % de temps radio en 72 canaux,
   pour un RTT décalé de 9 m que nous n'utilisons pas (notebook 1).
3. **Réglages de step** : T_PM (10 / 20 / 40 µs), nombre de steps de mode 0 (1 à 3), T_IP et T_FCS minimaux,
   CS_SYNC en 2M (T_SY plus court). Chaque microseconde gagnée par step compte 36 à 72 fois.
4. **Puissance d'émission** (0 dBm actuellement) contre portée et qualité des tonalités.
5. **Énergie par mesure utile** plutôt que par procédure : si 36 canaux donnent la même précision, le coût d'une
   distance à ±0,25 m serait environ deux fois plus faible ; inversement, la médiane sur 9 multiplie le coût par 9.
6. **Stratégie adaptative** : peu de canaux décimés en suivi, toute la bande de temps en temps ou quand la qualité
   baisse (multitrajet détecté par la variation de |H| d'un canal à l'autre).
7. **Fréquence de mesure** : l'intervalle de procédure fixe le courant moyen. Le choisir selon l'application (par
   exemple 1 Hz au lieu de 10 Hz).
8. **Côté réflecteur** : il émet autant que l'initiateur et transmet ses données RAS. Sur un objet suivi alimenté
   sur pile, c'est souvent lui qui compte.
"""

conclusion = r"""
## Conclusion

| | 72 canaux | 64 canaux | 36 canaux |
|---|---|---|---|
| Précision (IFFT calibrée, médiane / P90) | 0,10 / 0,22 m | 0,11 / 0,34 m | 0,05 / 0,12 m |
| Précision à procédures identiques (émulation, extérieur) | référence | identique | identique |
| Durée radio théorique (sans RTT) | 10,2 ms | 9,2 ms | 5,5 ms |
| Délai mesuré entre procédures imprimées | — | 192 ms (1 sur 2 perdue) | 100 ms |
| Énergie radio estimée par procédure | ≈ 125 µJ | ≈ 113 µJ | ≈ 68 µJ |

- **Précision** : en extérieur dégagé, passer de 72 à 36 canaux (ou même 18) en gardant toute la bande **ne dégrade
  pas** la précision. La dégradation attendue apparaît si l'on réduit la bande, en multitrajet, au-delà de la portée
  sans ambiguïté (75 m en 36 canaux), et sous 15 canaux avec `cs_de`.
- **Temps** : la procédure radio est 1,85 fois plus courte en 36 qu'en 72 canaux, mais elle n'occupe que 6 à 10 % de
  la période. Le doublement du rythme observé dans les logs vient de l'impression UART, pas de la radio.
- **Énergie** : la partie radio devrait suivre le nombre de steps (≈ 1,85 fois moins en 36 canaux), avec des coûts
  fixes qui réduisent ce gain. Elle reste à mesurer, sans logs, avec un PPK2.

Le principe de départ est donc **vrai pour le temps radio et l'énergie radio, mais pas pour la précision** dans ces
conditions. Ce serait un argument pour des configurations décimées (36 canaux) en extérieur, à confirmer en
intérieur avec nos propres cartes et en mesurant réellement la consommation.
"""
