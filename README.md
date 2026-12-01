# Étude de l’impact de l’installation de toilettes publiques sur le bien-être des Parisiens à l'échelle de leur quartier (IRIS)

## Introduction

Deux Français sur trois ont le sentiment que les toilettes publiques sont difficiles d'accès (80% en région parisienne). 76% se plaignent du « nombre insuffisant » de toilettes publiques dans leur commune ou leur agglomération. (1) 

Face à cette problématique, nous avons construit un indice de satisfaction à l'échelle des quartiers parisiens. Il inclut cinq dimensions, pondérées de manière égale : la qualité de l'air (données Géorisques (2)), la sécurité, mesurée à partir des données de délinquance (SSMSI (3)), l'accessibilité des transports en commun, mesurée par le nombre d'arrêts (Île-de-France Mobilités (4)), l'exposition au bruit (CEREMA (5)) et le revenu médian (INSEE, Filosofi (6)). Chaque dimension fait l'objet d'un score normalisé, permettant leur agrégation au sein d'un indice unique et facilitant la comparaison entre quartiers. Nous avons extrait les toilettes publiques sur Open Street Map (7) à chaque 1er janvier entre 2013 et 2026, puis nous les avons fusionnées pour connaître l'évolution des toilettes publiques sur cette période. 

Enfin, nous avons utilisé une régression linéaire pour étudier la relation entre le nombre de toilettes publiques et l'indice synthétique de satisfaction. L'objectif est de déterminer si les quartiers qui ont plus de toilettes publiques présentent également un niveau de satisfaction plus élevé, toutes choses égales par ailleurs.

## Résultats
La base de régression finale comprend 772 observations, correspondant à 386 IRIS observés sur deux années (2023 et 2024). L'indice synthétique de satisfaction présente une moyenne de 42,79 sur 100, avec une dispersion de 4,92 points entre les quartiers. Le nombre de toilettes publiques est quant à lui de 1,32 par IRIS en moyenne, avec des disparités importantes entre quartiers (de 0 à 11 toilettes).

Les régressions linéaires pour 2023 et 2024 ne mettent pas en évidence de relation statistiquement significative entre le nombre de toilettes publiques et l'indice de satisfaction. En 2023, le coefficient associé au nombre de toilettes est de -0,23 (p-value = 0,227), contre -0,17 en 2024 (p-value = 0,341). Dans les deux cas, les coefficients sont négatifs, mais leur effet n'est pas statistiquement significatif.

Par ailleurs, les coefficients de détermination (R²) sont particulièrement faibles : 0,005 en 2023 et 0,003 en 2024. Le nombre de toilettes publiques explique donc une part infime des variations de l'indice synthétique.

En conclusion, notre analyse ne permet malheureusement pas d'établir de lien statistique significatif entre le nombre de toilettes publiques et la qualité de vie mesurée par notre indice à l'échelle des IRIS parisiens. Ce résultat suggère que la qualité de vie dans un quartier dépend de nombreux autres facteurs et semble refléter l'usage de plus en plus courant des toilettes dites "privées" (chez les habitants, bars, restaurants...) non prises en compte dans notre modèle ainsi que les rejets des sanitaires publics.

<img width="2970" height="1432" alt="image" src="https://github.com/user-attachments/assets/4feae342-b8ea-4e9b-a603-71ae40f45aeb" />


## Extension 
Dans l'hypothèse que la proximité des toilettes publiques rende réellement les Parisiens heureux, il nous a semblé important de les équiper d'outils leur permettant d'y accéder, peu importe où ils se trouvent. Pour cela, nous avons développé un code qui demande à l'usager son adresse et qui retourne le toilette le plus proche sur une carte html.

## Sources

(1) « Étude Ifop pour Diogène-France.fr réalisée par questionnaire auto-administré en ligne du 9 au 12 avril 2021 auprès d’un échantillon de 1010 personnes, de la population française âgée de 18 ans et plus résidant en France métropolitaine »

(2) Jeu de données - Installations industrielles rejetant des polluants (2025, May 14) https://www.georisques.gouv.fr/donnees/bases-de-donnees/installations-industrielles-rejetant-des-polluants

(3) Jeu de données - Bases statistiques communales, départementales et régionales de la délinquance enregistrée par la police et la gendarmerie nationales  | data.gouv.fr. (2026, July 9). data.gouv.fr. https://www.data.gouv.fr/datasets/bases-statistiques-communale-departementale-et-regionale-de-la-delinquance-enregistree-par-la-police-et-la-gendarmerie-nationales

(4) Jeu de données - Référentiel des arrêts. (2026, November 30). https://data.iledefrance-mobilites.fr/explore/dataset/arrets/information

(5) Jeu de données - Carte de bruit. BruitParis (2023) https://www.bruitparif.fr/pages/En-tete/800%20Le%20bruit%20en%20%C3%8Ele-de-France/300%20carto-air-bruit-en-idf/600%20Opendata%20air-bruit/Couches%20SIG%20air-bruit%202024_9_classes.zip

(6) Jeu de données - Indicateurs sur les revenus et la pauvreté au niveau local. Insee. (n.d.). https://www.insee.fr/fr/statistiques/8984752

(7) Open Street Map https://www.openstreetmap.org
