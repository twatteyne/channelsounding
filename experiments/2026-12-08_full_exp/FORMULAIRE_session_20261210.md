# Formulaire de session — mesures du 10/12/2026

À remplir par l'équipe. Ce qui n'est pas dans les fichiers ne peut pas être deviné. Si une
information n'a pas été notée le jour même, écrire **« non relevé »** plutôt que de la reconstituer.
Une fois rempli, ce formulaire sert pour le README de l'expérience et pour la section *Experiments*
du papier.

Repères tirés des fichiers (pour aider la mémoire, à corriger si faux) :
runs de **08:40:57 à 14:13:01** (heure du PC) ; distances dans l'ordre croissant de 08:40 à 13:26,
en général 72 → 54 → 36 canaux à chaque distance ; runs de complément de 13:58 à 14:13 (0,8 / 1,0 /
2,0 / 5,0 / 5,2 / 20,0 m) ; tous les noms portent `s1`.

## 1. Session

| Rubrique | Réponse |
|---|---|
| Date | 10/12/2026 |
| Heure d'installation, heure de fin de démontage | |
| Opérateurs (qui a fait quoi : placement, mesure de distance, PC) | |

## 2. Lieu et conditions

| Rubrique | Réponse |
|---|---|
| Nom du lieu, adresse ou coordonnées approximatives | |
| Plan ou schéma du site (fichier) | |
| Photos du montage (fichiers ; l'EXIF/GPS sera supprimé avant commit) | |
| Type de sol | bitume ? |
| Obstacles proches de l'axe (murs, clôtures, véhicules, poteaux) et leur distance à l'axe, en particulier **entre 10 et 20 m** | |
| Météo (soleil, nuages, vent, pluie) | |
| Température (et heure de la lecture) | |
| Passage de véhicules ou de personnes pendant les runs | |
| Scan Wi-Fi fait ? (fichier, heure) | |

## 3. Cartes et firmware

| Rubrique | Initiateur | Réflecteur |
|---|---|---|
| Numéro de série (`nrfutil device list`) | | |
| Commit du firmware flashé | `07a2c9d` (à confirmer) | |
| Alimentation (LPM01A, USB, batterie) | | |
| Carte branchée sur le LPM01A | | |

## 4. Montage

| Rubrique | Réponse |
|---|---|
| Supports (trépied : modèle ; rallonge ou support imprimé, matière) | |
| Hauteur de l'antenne de l'initiateur (sol → antenne), 1ʳᵉ et 2ᵉ lecture | |
| Hauteur de l'antenne du réflecteur, 1ʳᵉ et 2ᵉ lecture | |
| Hauteur remesurée en cours de journée ? (heure, valeurs) | |
| Orientation des cartes : pos1 / pos2 / pos3 (schéma de l'expérience du 03/12) | |
| Orientation identique toute la journée ? | |
| Position du PC et des opérateurs pendant un run (distance à l'axe) | |

## 5. Vérité terrain

| Rubrique | Réponse |
|---|---|
| Outil de mesure (laser, ruban, modèle) | |
| Résolution et incertitude estimée | |
| Points de référence (« carte à carte » ? extrémité côté antenne ? centre de la carte ?) | |
| Méthode (au sol avec un fil à plomb ? directement entre les cartes ?) | |
| Deux lectures par distance ? (sinon, une seule) | |
| Quel trépied a été déplacé dans chaque triplet (0,8/1,0/1,2 ; 4,8/5,0/5,2 ; 19,8/20,0/20,2 m) ? | |

Lectures par distance (remplir ce qui a été noté) :

| d visée (m) | Lecture 1 | Lecture 2 | Remarque |
|---|---|---|---|
| 0,8 | | | |
| 1,0 | | | |
| 1,2 | | | |
| 2,0 | | | |
| 4,8 | | | |
| 5,0 | | | |
| 5,2 | | | |
| 10 | | | |
| 15 | | | |
| 19,8 | | | |
| 20,0 | | | |
| 20,2 | | | |

## 6. Déroulement

| Rubrique | Réponse |
|---|---|
| L'ordre réel (distances croissantes, 72 → 54 → 36) est-il correct ? Exceptions ? | |
| Les cartes ont-elles été déplacées ou remontées entre les configurations d'une même distance ? | |
| Pour les runs de 13:58 à 14:13 : l'installation a-t-elle été remesurée (distance, hauteur) avant ? | |
| Pause vers 11:20 → 12:11 : que s'est-il passé (déplacement, repas, incident) ? | |

## 7. Incidents

| Rubrique | Réponse |
|---|---|
| **5,2 m** (RSSI ≈ −70 dBm contre −62 dBm à 5,0 m) : qu'est-ce qui a changé ? obstacle, personne, position du PC, câbles, autre placement ? | |
| 4 runs ont été enregistrés en 72 canaux alors que le nom disait 54 ou 36 (5,0 m à 11:15 et 12:11 ; 5,2 m à 12:26 ; 20,0 m à 13:14) : bouton non appuyé ? | |
| 5 runs à 1,0 m et 2,0 m ont des logs illisibles (lignes hachées) : un autre programme lisait-il le port série (moniteur VS Code, Cube Monitor) ? | |
| Pourquoi les 35 runs listés dans le manifeste d'`acq.py` ont-ils été supprimés (essais, départs avortés, autre) ? | |
| Autres incidents (reset, déconnexion, batterie, chute) | |

## 8. Sessions

| Rubrique | Réponse |
|---|---|
| Y a-t-il eu d'autres sessions de cette campagne (le nom dit `s1`) ? Dates ? | |
| Les mesures du 08/12 (`acquisition/logs/`) font-elles partie de la campagne ou sont-elles des essais ? | |
