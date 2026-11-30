format = r"""
**Interprétation** : les CSV ont **le format du jeu belge** : 8 champs par step, une seule antenne (0), qualités
0/1/2, des amplitudes I/Q du même ordre (170 à 250 contre 158 à 195). Chaque ligne contient exactement une tonalité
par canal de la configuration (72, 64 ou 36 canaux distincts), puisque seules les procédures complètes sont exportées.
Ils se lisent donc avec les mêmes outils (`xiao_cs.read_procedures`, `reproduction_papier.ipynb`, notebook 4).

Deux remarques :

- **Peu de procédures** : 12 à 14 par distance en 72 et 64 canaux, 26 en 36 canaux, 39 à 2 m en 64 canaux (fichier
  « with_time_ref »), contre 25 dans le jeu belge. Les logs `.log` étaient limités à environ 1 000 lignes.
- **Pas de 5 m en 36 canaux**, et le fichier 36ch « with_time_ref » n'est pas exporté, faute de distance indiquée
  (son IFFT médiane de 2,1 m suggère environ 1 m, mais nous ne l'avons pas supposé).
"""

erreur = r"""
**Interprétation : nos mesures se comportent comme l'extérieur belge.**

- **IFFT, FFT et Slope** : les deux jeux ont un décalage positif presque constant, de **+0,6 à +1,2 m pour nous** et
  de **+0,78 à +1,0 m pour le jeu belge**. Les courbes se chevauchent à ±0,3 m près, ce qui est l'écart entre nos
  propres sessions (notebook 1, § 1.7).
- **Seule exception, le Slope à 20 m en 72ch** (+3,7 m) : la phase saute de 2π au passage de creux profonds de |H|
  (section 3.4), et la régression linéaire sur la phase déroulée décroche. La FFT et l'IFFT, qui n'ont pas besoin de
  dérouler la phase, ne sont pas touchées.
- **Phase slope Nordic** : biaisé dans les deux jeux, mais pas de la même façon. En 72ch, notre biais croît avec la
  distance (+8,5 m à 20 m). Celui du jeu belge a un pic à 10 m (+5,1 m) puis revient à environ +1,2 m. Le biais du
  phase slope dépend donc du canal propre à chaque lieu et à chaque session.
"""

fit = r"""
**Interprétation**

| | Nous (72 / 64 / 36ch) | Jeu belge (mêmes canaux) |
|---|---|---|
| Décalage IFFT | +0,66 / +1,04 / +1,05 m | **+0,87 m** (identique pour les trois sous-ensembles) |
| Gain IFFT | 1,02 / 1,00 / 1,00 | 1,00 |
| Écart-type IFFT | 0,05 / 0,03 / 0,03 m | 0,04 m |
| Gain du phase slope Nordic | 1,38 / 1,07 / — | 1,03 |

- Même gain (1,00) et même dispersion (3 à 5 cm) que le jeu belge : **la chaîne CS est linéaire et stable dans les
  deux cas**.
- Le décalage est du même ordre (+0,66 à +1,05 m contre +0,87 m). Les cartes sont du même modèle (nRF54L15 DK), ce qui
  appuie l'hypothèse d'un retard matériel propre à la carte, d'environ 0,9 m. Les écarts de ±0,2 m d'une série à
  l'autre seraient dus à la mise en place (antennes, repère de distance).
- Dans le jeu belge, réduire de 72 à 64 ou 36 canaux ne change ni le décalage ni la dispersion. C'est la confirmation,
  sur un second jeu de données, du résultat du notebook 1.
"""

canal = r"""
**Interprétation**

- **Multitrajet** : le CV de |H| vaut environ 0,18 à 0,26 pour nous et 0,28 pour le jeu belge, sans tendance nette
  avec la distance. Nos mesures sont donc bien dans un **canal de type extérieur**, contrairement aux XIAO de la
  semaine dernière (0,5-0,8).
- **Forme du canal à 10 m** : nos procédures et celles du jeu belge ont **les mêmes ondulations, aux mêmes canaux**
  (pics vers les canaux 8, 16, 27, 51…). Puisque les deux jeux ont été mesurés dans des lieux différents, ces
  ondulations viendraient surtout de la **réponse en fréquence des cartes** (antenne, adaptation, correction des PCT
  par canal) plutôt que de l'environnement. Hypothèse à vérifier avec deux cartes reliées par câble.
- **À 20 m**, nos procédures ont des ondulations plus fortes (creux à 0,2 de la moyenne) et une phase qui varie d'une
  procédure à l'autre. C'est là que le Slope décroche. Le jeu belge reste plus régulier.
- **Tonalités dégradées** : moins de 1 % dans les deux jeux. **Amplitude I/Q** du même ordre (175-190).
"""

conclusion = r"""
## Conclusion

**Export** : 17 fichiers CSV au format du jeu belge (dossier `csv/<config>/outdoor/`, plus `outdoor_mapping.csv`),
soit 312 procédures complètes. Les lignes contiennent les 72 / 64 / 36 tonalités de mode 2 de chaque procédure de
75 / 67 / 39 steps. Les 3 steps de mode 0 n'ont pas de tonalité à exporter.

**Comparaison aux mêmes distances (1-20 m) et aux mêmes canaux**

| | Nous | Jeu belge extérieur |
|---|---|---|
| Décalage IFFT / FFT / Slope | +0,66 à +1,08 m selon la série | +0,87 à +0,90 m |
| Gain | 1,00-1,02 (sauf Slope 72ch : 1,12, à cause de 20 m) | 1,00 |
| Écart-type d'une procédure à l'autre | 2-5 cm | 4 cm |
| Phase slope Nordic | gain 1,38 (72ch), 1,07 (64ch), inutilisable en 36ch | gain 1,03, pic de +5 m à 10 m |
| Multitrajet (CV de \|H\|) | 0,18-0,26 | 0,28 |
| Tonalités non HIGH | < 1 % | < 1 % |

**Nos mesures extérieures reproduisent le jeu belge extérieur** : même linéarité, même stabilité, décalage du même
ordre (environ 0,9 m, probablement matériel). C'est cohérent avec l'utilisation de cartes du même modèle et d'un
environnement dégagé dans les deux cas. Les différences restantes (±0,2 à 0,3 m sur le décalage, Slope et phase slope
à 20 m) sont de l'ordre de la variabilité entre sessions.
"""
