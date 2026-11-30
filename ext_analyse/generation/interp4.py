cdf = r"""
**Interprétation**

- **En brut** (convention du papier), aucune de nos mesures n'est sous 0,5 m : la CDF démarre vers 0,6-0,8 m. C'est
  le **décalage matériel** (≈ 0,8 m en 72ch, même valeur pour toutes les méthodes, tableau ci-dessus). Au-delà de ce
  décalage, les courbes de l'IFFT Nordic, de la FFT et du Slope sont presque verticales : erreur médiane 0,8 m, P90 1,0 m,
  maximum 1,1 m (sauf quelques sauts du Slope à 20 m).
- **Décalage retiré** : IFFT Nordic et FFT ont **100 % des mesures sous 0,3 m** (médiane 0,10-0,12 m, P90 0,22-0,23 m).
  Le Slope a 90 % des mesures sous 0,5 m ; les 10 % restants sont les sauts de phase à 20 m.
- **MUSIC, MUSIC + OWCR et MVDR plafonnent** : 66 %, 49 % et 66 % de bonnes mesures, puis une erreur de 7 à 15 m.
  Ce sont exactement les mesures au-delà de leur plage de recherche (12 m, 8 m pour OWCR). Avec une recherche étendue
  à 30 m, MUSIC rejoint la FFT (100 % sous 0,3 m après calibration).
- Le **jeu belge extérieur** aux mêmes distances, avec ses 159 tonalités, donne les mêmes courbes, un peu plus serrées
  (médiane calibrée 0,05-0,08 m).
"""

fig7 = r"""
**Interprétation**

- **En brut**, l'erreur est **plate entre 0,6 et 1,0 m de 1 à 20 m** pour l'IFFT, la FFT et MUSIC (30 m) : c'est le
  décalage. Le papier, en intérieur, trouve 0,1 / 0,6 / 0,3 m à 1 / 2 / 5 m pour MUSIC ; nous trouvons 0,8 / 0,6 / 0,7 m.
- **Décalage retiré** : 0,00 / 0,20 / 0,10 m à 1 / 2 / 5 m pour MUSIC, et moins de 0,25 m jusqu'à 20 m pour l'IFFT et la
  FFT. C'est **aussi bon ou meilleur que le papier**, mais la comparaison n'est pas à environnement égal (extérieur
  contre intérieur).
- **Ruptures** : MUSIC et MVDR à 15-20 m, OWCR dès 10 m (plage de recherche), le Slope à 20 m (déroulement de phase),
  le phase slope Nordic dès 10 m (erreur d'échelle, notebook 1).
"""

fig8 = r"""
**Interprétation**

- **Part des mesures sous 2 m** : 90 à 100 % pour le Slope, **100 % pour la FFT et l'IFFT Nordic**, dans les trois
  configurations, en brut comme après calibration. Le papier donne 92 % (Slope) et 86 % (FFT), mais sur 1-72 m : les
  grandes distances, absentes de nos mesures, expliqueraient l'écart. Le jeu belge restreint à 1-20 m donne lui
  aussi 100 %.
- **MUSIC** : médiane de 0,95 à 1,25 m en brut (papier : 10 m) et P90 d'environ 14 m (papier : 25 m). Dans les deux
  cas, les mauvaises valeurs viennent des distances hors de la plage de recherche. Avec 30 m de plage, son P90
  tombe à 1,0-1,25 m en brut et à 0,2-0,3 m après calibration.
- **Le nombre de canaux ne change pas ces résultats** : 72, 64 et 36 canaux donnent tous 100 % sous 2 m pour la FFT
  et l'IFFT.
"""

fig9 = r"""
**Interprétation** : en brut, **0 %** de nos mesures MUSIC sont sous 0,5 m (papier, intérieur LOS : 60 %), à cause
du décalage de 0,8 à 1,05 m. Décalage retiré, on trouve **60 à 74 %** pour MUSIC avec le réglage du papier (la part
restante correspond aux distances au-delà de 12 m), et **100 %** pour MUSIC (30 m) et l'IFFT Nordic. Le Slope a 85 %
des mesures sous 1 m en brut en 72ch (papier : 50 %). Il n'en a que 37 % en 64ch et 1 % en 36ch : le décalage de ces
séries dépasse légèrement 1 m, et la mesure bascule juste au-dessus du seuil. Ces parts dépendent donc surtout du
décalage. Le seuil de 1 m n'est pas un bon indicateur quand le décalage est de cet ordre.
"""

tab1 = r"""
**Interprétation**

- **Sur nos mesures extérieures, réduire la bande ne dégrade presque pas MUSIC, la FFT ni le Slope entre 1 et 10 m** :
  après calibration, l'erreur moyenne de MUSIC passe de 0,12 m (72 canaux) à 0,18 m (20 canaux). Le papier, en
  intérieur, trouve 0,68 → 1,80 m. En brut, nos valeurs restent autour de 0,77 m, c'est-à-dire le décalage.
- Ce qui reste vrai du papier : la tendance va dans le même sens (moins de bande, plus d'erreur), mais elle est faible
  en extérieur. **Le Tableau 1 du papier mesurerait donc surtout la perte de résolution face au multitrajet**
  intérieur : avec 20 MHz, deux trajets distants de moins de c / (2 × 20 MHz) ≈ 7,5 m ne se séparent plus.
- **L'IFFT Nordic, elle, se dégrade nettement** quand la bande rétrécit (2,5 m d'erreur moyenne calibrée à 20 canaux,
  1,2 m à 39 canaux), comme au notebook 2 : son calcul de pic suppose une bande de 75 MHz (hypothèse).
"""

fig20 = r"""
**Interprétation**

- **FFT, Slope et MUSIC** : garder les 72, 60, 50, 40, 30 ou 20 premières tonalités ne change presque pas l'erreur
  médiane calibrée (0,11-0,25 m). Le maximum augmente un peu pour le Slope. En extérieur, une vingtaine de canaux
  répartis dans la bande suffisent à ces méthodes.
- **IFFT Nordic : dégradation nette sous 40 tonalités.** Le P90 calibré passe de 0,22 m (72) à 0,43 m (40), puis
  6,7 m (30) et 12,5 m (20). La part sous 2 m tombe à 67 % à 20 tonalités. Les n premiers canaux de CSA #3b sont
  répartis **au hasard**, avec des trous irréguliers qui créent des lobes secondaires dans l'IFFT. Or `cs_de` cherche
  un premier pic dépassant max / 2,5, et il peut s'arrêter sur un de ces lobes. Avec une décimation **régulière**
  (notebook 2), l'IFFT Nordic restait bonne jusqu'à 18 canaux.
- **Comparaison au papier** : le papier observe une dégradation dès 140 steps sur 159. Nos 72 tonalités sont déjà le
  minimum « une par canal » ; nous ne pouvons donc tester que la perte de canaux, équivalente à moins de 72 steps dans
  le papier. Notre reproduction belge montrait déjà que 159, 140, 100 et 75 steps donnent les mêmes résultats (voir
  aussi le notebook 5).
"""

conclusion = r"""
## Conclusion

| Indicateur | Papier | Wieme ext. 1-20 m | Nous 72ch brut | Nous 72ch − décalage |
|---|---|---|---|---|
| Slope : % < 2 m (Fig. 8, ext.) | 92 % | 100 % | 90 % | 90 % |
| FFT : % < 2 m (Fig. 8, ext.) | 86 % | 100 % | 100 % | 100 % |
| MUSIC : médiane / P90 (Fig. 8) | 10 / 25 m | 0,95 / 14,4 m | 0,95 / 13,6 m | 0,20 / 14,4 m |
| MUSIC (recherche 30 m) : P90 | — | 1,00 m | 1,00 m | 0,24 m |
| MUSIC : % < 0,5 m (Fig. 9) | 60 % (int.) | 0 % | 0 % | 66 % (100 % avec 30 m) |
| MUSIC : 20 → 72 canaux (Tab. 1) | 1,80 → 0,68 m (int.) | — | 0,84 → 0,77 m | 0,18 → 0,12 m |

1. **Le décalage matériel domine toutes les erreurs brutes** (≈ 0,8 m en 72ch, ≈ 0,9 m dans le jeu belge). C'est pour
   cela que les indicateurs à 0,5 m et 1 m du papier valent 0 % ou presque en brut. Le papier ne mentionne pas de
   calibration ; un décalage du même ordre pourrait expliquer une partie de ses erreurs.
2. **Décalage retiré, nos mesures sont au niveau du jeu belge extérieur et meilleures que les valeurs intérieures du
   papier** : IFFT Nordic et FFT ont 100 % des mesures sous 0,3 m jusqu'à 20 m.
3. **Les « mauvais » résultats de MUSIC en extérieur viennent de sa plage de recherche** (12 m), pas de l'algorithme :
   avec 30 m, il rejoint la FFT. Ce serait le même mécanisme que pour la Fig. 8 du papier.
4. **Moins de canaux** (Tab. 1, Fig. 20) : en extérieur, peu d'effet sur les méthodes du papier. Le Tableau 1 du papier
   refléterait surtout le multitrajet intérieur. **L'IFFT Nordic est la plus sensible** à une bande réduite ou à des
   canaux répartis irrégulièrement. Elle reste bonne avec une décimation régulière.
5. **Hors de portée de nos mesures** : NLOS, intérieur, orientation, hauteur, puissance, PHY (Fig. 9 à 19 du papier).
"""
