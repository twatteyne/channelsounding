contenu = r"""
**Interprétation** : dans toutes les procédures belges, les **72 premières tonalités couvrent déjà les 72 canaux**.
Les 87 suivantes ne sont que des **répétitions** : chaque canal est vu deux fois, et 15 canaux trois fois. Une
procédure de 160 steps ne mesure donc **aucune fréquence nouvelle** par rapport à 75 steps. Elle ne peut apporter
qu'un moyennage, c'est-à-dire moins de bruit, pas plus de bande ni plus de résolution.
"""

cout = r"""
**Interprétation** : 160 steps coûtent environ **2,1 fois plus** sur tous les postes. La partie radio passe de 10 à
21 ms et ne tient plus dans le sous-événement de 16 ms configuré : il faudrait l'allonger ou découper la procédure en
deux sous-événements. Les données RAS que le réflecteur envoie passent d'environ 600 à 1 280 octets, ce qui demande
plus de notifications GATT. Avec le firmware de log actuel, l'impression des tonalités passerait d'environ 160 à
355 ms par procédure : le rythme utile tomberait à environ une procédure sur quatre (notebook 2, § 2.3). Le nombre
d'octets par step est une estimation ; à vérifier dans le format RAS.
"""

precision = r"""
**Interprétation**

- **Extérieur (jeu belge, mêmes procédures)** : avec les estimateurs du papier, 159 tonalités donnent **la même
  erreur et la même dispersion** que les 72 premières (écart-type 0,04 m dans les deux cas). Dans un canal propre,
  une seule tonalité par canal suffit déjà.
- **Intérieur (multitrajet)** : l'erreur médiane ne change pas (Slope 3,8 m, FFT 4,9 m, MUSIC 3,8 m), mais la
  **dispersion baisse** : Slope de 0,79 à 0,32 m, MUSIC de 1,69 à 1,08 m, IFFT Nordic (moyenne de H) de 0,59 à
  0,25 m. Les répétitions stabilisent l'estimation sans corriger le biais dû au multitrajet.
- **Calcul Nordic tel quel** : avec 159 tonalités, la dispersion **augmente fortement** en extérieur (IFFT de 0,04 à
  0,44 m, phase slope de 0,07 à 0,43 m). En fusionnant deux de nos procédures, l'IFFT passe de 0,05 à 0,10 m et le
  phase slope de 0,06 à 0,35 m. La variante qui moyenne H n'a pas ce défaut (0,04-0,05 m).
- **Nos mesures fusionnées par deux** (144 tonalités) : aucun gain pour les méthodes du papier. C'est attendu, puisque
  la dispersion est déjà de 4-5 cm en extérieur.
"""

nordic = r"""
**Interprétation** : avec la moyenne de H (bleu), l'amplitude reste proche de celle d'un seul passage (rapport ≈ 1).
Avec la moyenne séparée des I/Q de `cs_de` (orange), elle varie entre 0 et 1 et tombe souvent sous 0,5 ; sa phase est faussée. Les deux
passages s'additionnent avec des phases d'oscillateur différentes et se compensent en partie. C'est la cause de la
dispersion accrue du calcul Nordic avec 159 tonalités. L'exemple Nordic suppose implicitement
`channel_map_repetition = 1`, ce qui correspond à la configuration actuelle de nos cartes.
"""

conclusion = r"""
## Conclusion : y a-t-il un avantage à 160 steps ?

| | 75 steps (3 + 72) | 160 steps (3 + 72 + 72 + 13) |
|---|---|---|
| Canaux mesurés | 72 (toute la bande) | les mêmes 72, vus 2 ou 3 fois |
| Durée radio (théorique) | ≈ 10 ms | ≈ 21 ms (> sous-événement de 16 ms) |
| Énergie radio, données RAS | référence | ≈ × 2,1 |
| Précision, extérieur | référence | identique |
| Dispersion, intérieur (estimateurs du papier, ou moyenne de H) | référence | 1,5 à 2,5 fois plus faible |
| Calcul Nordic `cs_de` tel quel | référence | **pire** (dispersion × 2 à × 10) |

1. **En extérieur, aucun avantage** : même erreur, même dispersion, pour deux fois plus de temps radio et d'énergie.
2. **En intérieur, un avantage limité** : les répétitions réduisent la dispersion d'un facteur 1,5 à 2,5, mais pas le
   biais dû au multitrajet. Deux procédures de 75 steps donneraient le même moyennage, à coût égal, avec en plus un
   résultat intermédiaire.
3. **Avec le calcul Nordic actuel, c'est un inconvénient** : `cs_de` moyenne les I/Q de chaque côté avant de les
   multiplier, ce qui est destructif quand un canal est vu plusieurs fois. Pour profiter des répétitions, il faudrait
   modifier `cs_processing.c` pour moyenner H = IQ_init · IQ_refl.

**Recommandation provisoire** : garder **75 steps** (`channel_map_repetition = 1`) avec la bibliothèque Nordic. Pour
réduire la dispersion, mieux vaut combiner plusieurs procédures (médiane sur 9, ou moyenne de H sur quelques
procédures) que d'allonger chaque procédure. À confirmer sur nos propres cartes en intérieur, avec une série
`channel_map_repetition = 2` et une acquisition non tronquée.
"""
