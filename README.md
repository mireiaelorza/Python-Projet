# Studying the Impact of Public Toilet Installations on Parisians’ Well-Being at the Neighbourhood Level (IRIS)

## Introduction

Two out of three French people feel that public toilets are difficult to access (80% in the Paris region). Furthermore, 76% complain about the “insufficient number” of public toilets in their municipality or urban area (1).

To address this issue, we developed a neighbourhood-level satisfaction index for Paris. It incorporates five dimensions, each assigned an equal weight: air quality (Géorisques data (2)), safety, measured using crime statistics (SSMSI (3)), public transport accessibility, measured by the number of stops (Île-de-France Mobilités (4)), noise exposure (CEREMA (5)), and median income (INSEE, Filosofi (6)). Each dimension is converted into a normalised score, allowing them to be combined into a single index and facilitating comparisons between neighbourhoods.

We extracted public toilet locations from OpenStreetMap (7) for each January 1st between 2013 and 2026, and combined these datasets to track changes in the number and distribution of public toilets over this period.

Finally, we used linear regression to examine the relationship between the number of public toilets and the synthetic satisfaction index. Our objective was to determine whether neighbourhoods with more public toilets also tend to have higher levels of satisfaction, all else being equal.

## Results

The final regression dataset contains 772 observations, corresponding to 386 IRIS areas observed over two years (2023 and 2024). The synthetic satisfaction index has an average score of 42.79 out of 100, with a standard deviation of 4.92 points across neighbourhoods. The average number of public toilets is 1.32 per IRIS area, with substantial disparities between neighbourhoods, ranging from 0 to 11 toilets.

The linear regressions conducted separately for 2023 and 2024 do not reveal any statistically significant relationship between the number of public toilets and the satisfaction index. In 2023, the coefficient associated with the number of toilets is -0.23 (p-value = 0.227), compared with -0.17 in 2024 (p-value = 0.341). In both cases, the coefficients are negative, but the estimated effects are not statistically significant.

Furthermore, the coefficients of determination (R²) are particularly low: 0.005 in 2023 and 0.003 in 2024. The number of public toilets therefore explains only a very small proportion of the variation in the synthetic satisfaction index.

In conclusion, our analysis unfortunately does not establish a statistically significant relationship between the number of public toilets and quality of life, as measured by our index at the Parisian IRIS level. This result suggests that neighbourhood quality of life depends on many other factors. It may also reflect the increasingly common use of so-called “private” toilets (in residents’ homes, bars, restaurants, etc.), which are not accounted for in our model, as well as the potential misuse of public toilet facilities.

<img width="1678" height="909" alt="relation-between-public-toilets-and-sati" src="https://github.com/user-attachments/assets/1a78e3bb-fa24-4b81-8d1f-98daa52424a0" />


## Extension 

Assuming that being close to public toilets can genuinely improve Parisians’ well-being, we considered it important to develop a tool that would allow residents to locate the nearest facility wherever they are. To this end, we developed a Python script that asks users to enter their address and displays the nearest public toilet on an interactive HTML map.

## Sources

(1) “Study conducted by Ifop for Diogène-France.fr through an online self-administered questionnaire from 9 to 12 April 2021, among a sample of 1,010 people aged 18 and over living in metropolitan France.”

(2) Dataset – Industrial facilities releasing pollutants (14 May 2025). Géorisques.
https://www.georisques.gouv.fr/donnees/bases-de-donnees/installations-industrielles-rejetant-des-polluants

(3) Dataset – Statistical databases on recorded crime at the municipal, departmental and regional levels, collected by the French National Police and Gendarmerie. data.gouv.fr (9 July 2026).
https://www.data.gouv.fr/datasets/bases-statistiques-communale-departementale-et-regionale-de-la-delinquance-enregistree-par-la-police-et-la-gendarmerie-nationales

(4) Dataset – Public Transport Stops Reference Database (30 November 2026). Île-de-France Mobilités.
https://data.iledefrance-mobilites.fr/explore/dataset/arrets/information

(5) Dataset – Noise Map. Bruitparif (2023).
https://www.bruitparif.fr/pages/En-tete/800%20Le%20bruit%20en%20%C3%8Ele-de-France/300%20carto-air-bruit-en-idf/600%20Opendata%20air-bruit/Couches%20SIG%20air-bruit%202024_9_classes.zip

(6) Dataset – Indicators on Income and Poverty at the Local Level. INSEE. (n.d.).
https://www.insee.fr/fr/statistiques/8984752

(7) OpenStreetMap.
https://www.openstreetmap.org
