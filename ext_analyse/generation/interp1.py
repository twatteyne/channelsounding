valid = r"""
**Interprétation** : 91 à 100 % des valeurs imprimées par le firmware sont retrouvées à moins de 1 cm, avec un écart
médian de 1 à 2 mm, soit l'arrondi à 2 décimales de l'affichage. Les rares écarts plus grands correspondent à des
procédures que le firmware a traitées mais dont des lignes de tonalités ont été abîmées dans le log : elles manquent
dans notre recalcul et décalent la fenêtre de 9. **Le portage est donc fiable**, et les estimations par procédure
qui suivent sont bien celles que `cs_de` aurait produites.
"""

fig1 = r"""
**Interprétation**

- **IFFT** : les points suivent une droite parallèle à y = x, décalée vers le haut, dans les trois configurations et
  jusqu'à 20 m. Les points d'une même distance se superposent : la dispersion est de quelques centimètres.
- **Phase slope** : proche de l'IFFT jusqu'à 5 m. Au-delà, il **surestime de plus en plus** en 72 canaux (28,5 m à
  20 m), un peu moins en 64 canaux (22,4 m). En 36 canaux, il vaut **toujours 0** (section 1.8).
- **RTT** (72 et 64 canaux seulement, médiane sur 9 du firmware) : décalé d'environ **+9 m** à toutes les distances.
  Il n'existe pas en 36 canaux, car le sous-mode RTT avait été désactivé.
"""

fig2 = r"""
**Interprétation : oui, il y a des biais, et ils sont systématiques.**

- **IFFT** : l'erreur est toujours positive, entre **+0,6 et +1,2 m**, à toutes les distances et pour les trois
  configurations. Les boîtes sont étroites (quelques centimètres) : c'est un **décalage**, pas du bruit. Il ne grandit
  pas avec la distance (72ch : 0,79 m à 1 m, 1,01 m à 20 m).
- Le niveau du décalage change d'une série à l'autre : environ 0,6-1,0 m en 72ch, 0,9-1,2 m en 64ch et 1,0-1,15 m
  en 36ch. La section 1.7 montre que ce n'est pas un effet du nombre de canaux.
- **Phase slope** : en 72ch, l'erreur passe de +0,8 m à 1-2 m à **+8,5 m à 20 m**. C'est une erreur d'échelle, pas
  un décalage. En 64ch, elle reste entre +0,9 et +2,4 m.
"""

fig3 = r"""
**Interprétation : les données sont très stables.**

- **IFFT** : écart-type d'une procédure à l'autre de **0,01 à 0,07 m** (médiane 3 à 5 cm). L'écart maximal à la
  médiane du fichier reste sous 0,16 m. C'est le niveau de l'extérieur belge (0,04 m) et environ dix fois moins que
  les cartes XIAO de la semaine dernière (0,4 m).
- **Pas de dérive** : la différence entre la 2e et la 1re moitié de chaque fichier est de quelques centimètres.
- **Exception, 64ch à 2 m** (fichier « with_time_ref ») : l'IFFT saute entre deux niveaux espacés d'environ 0,25 m.
  C'est à peu près le pas de l'IFFT 512 points (c / (2 × 512 MHz) ≈ 0,29 m) : le pic choisi passe d'un point de
  calcul au voisin.
- **Phase slope** : 0,04 à 0,12 m, sauf en 72ch à 15 et 20 m (0,3-0,4 m), là où son biais est le plus fort.
- La **médiane glissante sur 9** du firmware ramène la dispersion à environ 1 cm. En contrepartie, la valeur
  affichée réagit avec un retard d'environ 9 procédures (≈ 0,9 s à 10 Hz).
- **Réserve** : chaque fichier ne couvre que 1 à 3 s. La stabilité sur plusieurs minutes (température, personnes
  qui passent) n'est pas testée.
"""

fit = r"""
**Interprétation**

| Méthode | Décalage *a* | Gain *b* | Lecture |
|---|---|---|---|
| IFFT | **+0,66 m** (72ch), +1,04 m (64ch), +1,05 m (36ch) | **1,00-1,02** | biais purement constant, résidu 3 à 10 cm |
| Phase slope | variable | **1,38** (72ch), 1,07 (64ch) | erreur d'échelle, résidu jusqu'à 0,8 m |
| RTT (médiane 9) | **+9,0 à +9,4 m** | 1,00-1,02 | décalage constant très grand |

- **IFFT** : un gain de 1 et un décalage constant, c'est la signature d'un **retard fixe dans la chaîne radio**,
  non compensé par `cs_de`. Le jeu belge mesuré avec les mêmes cartes DK donne +0,82 m en extérieur (notebook 3).
- **Phase slope** : en 72ch, le gain de 1,38 rappelle celui des XIAO (1,44). Comme pour les XIAO, l'hypothèse est la
  pondération par l'amplitude dans `cs_de_phase_slope` combinée à un peu de multitrajet.
- **RTT** : `rtt_type = AA only` (horodatage sur l'Access Address), sans calibration du retard aller-retour. Un
  décalage de 9 m correspond à environ 60 ns aller-retour. Hypothèse : temps de traitement interne non compensé.
"""

emul = r"""
**Interprétation : le nombre de canaux ne change pas l'IFFT ; les écarts entre séries viennent des sessions.**

- Quand on retire aux **mêmes procédures 72 canaux** les canaux absents des configurations 64 et 36 (pointillés),
  l'erreur IFFT reste identique à 0,1 m près à celle des 72 canaux.
- Les séries **réellement mesurées** en 64 et 36 canaux s'écartent en revanche de 0,2 à 0,5 m (par exemple +1,18 m
  contre +0,68 m à 5 m). Cet écart vient donc de la **session de mesure**, pas du nombre de canaux. Causes possibles,
  à vérifier : repositionnement des cartes à chaque distance, orientation des antennes, personnes ou objets autour,
  référence de distance prise à quelques centimètres près.
- Même constat pour le phase slope : réduit à 64 canaux, le 72ch garde son fort biais (+3,0 m à 10 m), alors que la
  série 64ch mesurée n'a que +1,3 m. Le biais du phase slope dépend de l'environnement de chaque session.
- **Conséquence** : une différence de moins de 0,5 m entre deux séries mesurées à des moments différents n'est pas
  interprétable comme un effet de la configuration. Pour comparer des configurations, il vaudrait mieux les alterner
  sans toucher aux cartes.
"""

ps36 = r"""
**Interprétation**

- Avec k = 2, le phase slope 36 canaux redevient **exploitable** : 2,05 / 3,00 / 11,54 / 16,36 m à 1 / 2 / 10 / 15 m,
  c'est-à-dire l'IFFT à ±0,4 m près. À 20 m, il surestime de 2,5 m par rapport à l'IFFT.
- Sur les 72 et 64 canaux, k = 2 change peu le résultat (72ch : 27,8 m au lieu de 28,5 m à 20 m). Le biais du phase
  slope ne vient donc pas de l'écart entre canaux mais de la pondération par l'amplitude (section 1.6).
- **En pratique** : avec le firmware actuel, la configuration « un canal sur deux » ne donne qu'une seule méthode
  utilisable, l'IFFT. Corriger `cs_de_phase_slope` demanderait une modification d'une ligne dans la bibliothèque, à
  tester sur carte.
"""

cal = r"""
**Interprétation**

- **IFFT** : une seule constante, mesurée à 1 m, ramène l'erreur médiane à **0,05-0,11 m**, avec un P90 de 0,12 à
  0,34 m et un maximum de 0,40 m, **jusqu'à 20 m** et pour les trois configurations. Le biais restant (−0,16 à +0,31 m)
  est de l'ordre de la reproductibilité entre sessions vue en 1.7.
- **Phase slope** : la calibration ne suffit pas en 72ch au-delà de 5 m (+2 m à 10 m, +7,7 m à 20 m), à cause de
  l'erreur d'échelle. En 64ch, l'erreur reste sous 1,5 m.
- Cette calibration est faite dans la même série que la mesure. Si l'on calibrait une fois pour toutes, il faudrait
  ajouter l'écart entre sessions (jusqu'à environ 0,5 m d'après 1.7).
"""

conclusion = r"""
## Conclusion

**Les données sont-elles stables ?** Oui. Pour l'IFFT, l'écart-type d'une procédure à l'autre vaut 1 à 7 cm, sans
dérive sur la durée des fichiers (1 à 3 s), dans les trois configurations et jusqu'à 20 m. C'est dix fois mieux que
les cartes XIAO et c'est le niveau de l'extérieur belge. Le phase slope est stable lui aussi (4 à 12 cm, jusqu'à
0,4 m en 72ch à 15-20 m), mais biaisé. Une seule exception notable : un saut de niveau d'environ 0,25 m à 2 m en 64ch,
dû au pas de l'IFFT.

**Y a-t-il des biais ?** Oui, systématiques :

1. **IFFT : décalage constant d'environ +0,6 à +1,2 m, gain de 1,00.** Signature d'un retard fixe de la chaîne radio,
   non calibré par `cs_de`.
2. **Phase slope : erreur d'échelle** (gain 1,38 en 72ch, jusqu'à +8,5 m à 20 m). Elle dépend de la session, donc de
   l'environnement. **En 36 canaux, il vaut toujours 0** : `cs_de` suppose des canaux adjacents.
3. **RTT : décalage d'environ +9 m**, gain de 1.
4. Le nombre de canaux (72, 64 ou 36) **ne change pas** l'IFFT sur les mêmes procédures. Les écarts de 0,2 à 0,5 m
   entre séries viennent des sessions de mesure.

**Pour obtenir des distances proches des distances réelles**, d'après ces mesures :

- utiliser l'**IFFT**, plutôt que le phase slope de `cs_de` ;
- **calibrer le décalage** une fois par paire de cartes, par exemple à 1 m : l'erreur médiane tombe à 5-11 cm et le
  P90 sous 0,35 m jusqu'à 20 m ;
- répéter la calibration sur plusieurs sessions pour estimer l'écart entre sessions (jusqu'à environ 0,5 m ici) ;
- garder la médiane sur 9 si une latence d'environ 1 s est acceptable ;
- en 36 canaux, corriger le phase slope (écart de 2 MHz) si on veut une deuxième méthode.

Ces conclusions reposent sur 12 à 26 procédures par point, à une seule position par distance, en extérieur dégagé.
Elles seraient à confirmer avec des acquisitions plus longues (fichiers non tronqués) et plusieurs positions par
distance.
"""
