#pip install pandas 
#pip install openpyxl
#pip install geopandas
import pandas as pd
import geopandas as gpd
import zipfile



# ---------------------------------------------------------------------------
# QUALITÉ DE L'AIR 

qualite_air = pd.read_csv("data/data indice/qualite_air_2015_2025.csv",sep=";")

#années de l'indice
qualite_air_2ans = qualite_air[qualite_air["Année"].isin([2023, 2024])].copy()


polluants = {
    "NO2": (
        "NO2 Fond-urbain Moyenne annuelle - Airparif",
        "NO2 Recommandation OMS"
    ),
    "PM25": (
        "PM2-5 Fond urbain Moyenne annuelle - Airparif",
        "PM2-5 Recommandation OMS"
    ),
    "PM10": (
        "PM10 Fond urbain Moyenne annuelle - Airparif",
        "PM10 Recommandation OMS"
    )
}


# Calcul des scores normalisés
for nom, (col_concentration, col_seuil) in polluants.items():

    qualite_air_2ans[f"Score_{nom}"] = (
        100 * (
            qualite_air_2ans[col_seuil]
            / qualite_air_2ans[col_concentration]
        )
    ).clip(upper=100)

# Calcul de l'indice global
scores = [f"Score_{nom}" for nom in polluants]

qualite_air_2ans["Indice_qualite_air"] = (
    qualite_air_2ans[scores].mean(axis=1)
)

# Affichage
resultat_air = qualite_air_2ans[
    ["Année"] + scores + ["Indice_qualite_air"]
].sort_values("Année")

#print(resultat_air.to_string(index=False))




# ------------------------------------------------------------------------------
# DÉLINQUANCE 

# 1. Importer le fichier
delinquance = pd.read_csv(
    "data/data indice/données délinquance",
    sep=";",
    decimal=",",
    dtype={"Code_region": str}
)

# 2. Convertir l'année en entier
delinquance["annee"] = pd.to_numeric(
    delinquance["annee"]
).astype(int)

# 3. Sélectionner les années 2023 et 2024
delinquance_2ans = delinquance[
    delinquance["annee"].isin([2023, 2024])
].copy()

# 4. Sélectionner l'Île-de-France
delinquance_idf = delinquance_2ans[
    delinquance_2ans["Code_region"] == "11"
].copy()


# Indicateurs retenus
indicateurs_retenus = [
    "Homicides",
    "Tentatives d'homicide",
    "Violences physiques intrafamiliales",
    "Violences physiques hors cadre familial",
    "Violences sexuelles",
    "Vols avec armes",
    "Vols violents sans arme",
    "Vols sans violence contre des personnes",
    "Cambriolages de logement",
    "Vols de véhicule",
    "Vols dans les véhicules",
    "Vols d'accessoires sur véhicules",
    "Destructions et dégradations volontaires"
]

# Sélection des observations
delinquance_selection = delinquance_idf[
    delinquance_idf["indicateur"].isin(indicateurs_retenus)
].copy()

# On conserve uniquement les taux des indicateurs sélectionnés
delinquance_taux = delinquance_selection[
    ["indicateur", "annee", "taux_pour_mille"]
].copy()

# On transforme les années en colonnes
delinquance_pivot = delinquance_taux.pivot(
    index="indicateur",
    columns="annee",
    values="taux_pour_mille"
)

# On calcule l'évolution en pourcentage entre 2023 et 2024
delinquance_pivot["Evolution_%"] = (
    (delinquance_pivot[2024] - delinquance_pivot[2023])
    / delinquance_pivot[2023]
) * 100

# NORMALISATION DES INDICATEURS DE SECURITE

delinquance_normalisee = delinquance_pivot[[2023, 2024]].copy()

for indicateur in delinquance_normalisee.index:
    minimum = delinquance_normalisee.loc[indicateur].min()
    maximum = delinquance_normalisee.loc[indicateur].max()

    if maximum != minimum:
        delinquance_normalisee.loc[indicateur] = (
            (maximum - delinquance_normalisee.loc[indicateur])
            / (maximum - minimum)
        )
    else:
        delinquance_normalisee.loc[indicateur] = 0.5

# CALCUL DU SCORE GLOBAL DE SECURITE

score_delinquance = delinquance_normalisee.mean()

#print("Score de délinquance de Paris :")
#print(score_delinquance)


# ------------------------------------------------------------------------------------
# ARRÊTS DE TRANSPORT 

transport = pd.read_csv(
    "data/data indice/arrets_transport.csv",
    sep=";",
    decimal=",",
)


# FILTRAGE DES ARRETS DE PARIS
transports_paris = transport[
    transport["ArRTown"].str.startswith("Paris ")
].copy()


#on veut avoir le nombre d'arrêts par carré IRIS 
iris = gpd.read_file(
    "data/data_rawdata/iris-contours-paris.geojson"
)

# CREATION DES POINTS GEOGRAPHIQUES DES ARRETS

transports_points = gpd.GeoDataFrame(
    transports_paris,
    geometry=gpd.points_from_xy(
        transports_paris["ArRXEpsg2154"],
        transports_paris["ArRYEpsg2154"]
    ),
    crs="EPSG:2154"
)

# CONVERSION DANS LE MEME SYSTEME QUE LA BASE IRIS

transports_points = transports_points.to_crs(iris.crs)

#on extrait les années 
# CONVERSION DES DATES DE CREATION

transport["ArRCreated"] = pd.to_datetime(
    transport["ArRCreated"],
    utc=True
)

# ARRETS EXISTANTS FIN 2023
arrets_2023 = transport[
    transport["ArRCreated"] < "2024-01-01"
].copy()

# ARRETS EXISTANTS FIN 2024
arrets_2024 = transport[
    transport["ArRCreated"] < "2025-01-01"
].copy()


# nombre d'arrêts par IRIS 2023

# CREATION DES POINTS GEOGRAPHIQUES DES ARRETS 2023

transports_points_2023 = gpd.GeoDataFrame(
    arrets_2023,
    geometry=gpd.points_from_xy(
        arrets_2023["ArRXEpsg2154"],
        arrets_2023["ArRYEpsg2154"]
    ),
    crs="EPSG:2154"
)

# CONVERSION DANS LE MEME SYSTEME QUE LES IRIS

transports_points_2023 = transports_points_2023.to_crs(iris.crs)

# JOINTURE SPATIALE

transports_iris_2023 = gpd.sjoin(
    transports_points_2023,
    iris[["code_iris", "nom_iris", "geometry"]],
    how="left",
    predicate="within"
)

# NOMBRE D'ARRETS PAR IRIS ET PAR TYPE DE TRANSPORT

arrets_iris_2023 = transports_iris_2023.dropna(
    subset=["code_iris"]
).groupby(
    ["code_iris", "ArRType"]
).size().unstack(fill_value=0)

# AJOUT DE TOUS LES IRIS

arrets_iris_2023 = iris[["code_iris", "nom_iris"]].merge(
    arrets_iris_2023,
    on="code_iris",
    how="left"
)

arrets_iris_2023 = arrets_iris_2023.fillna(0)


#nombre d'arrets par IRIS 2024 
# CREATION DES POINTS GEOGRAPHIQUES DES ARRETS 2023

transports_points_2024 = gpd.GeoDataFrame(
    arrets_2024,
    geometry=gpd.points_from_xy(
        arrets_2024["ArRXEpsg2154"],
        arrets_2024["ArRYEpsg2154"]
    ),
    crs="EPSG:2154"
)

# CONVERSION DANS LE MEME SYSTEME QUE LES IRIS

transports_points_2024 = transports_points_2024.to_crs(iris.crs)

# JOINTURE SPATIALE

transports_iris_2024 = gpd.sjoin(
    transports_points_2024,
    iris[["code_iris", "nom_iris", "geometry"]],
    how="left",
    predicate="within"
)

# NOMBRE D'ARRETS PAR IRIS ET PAR TYPE DE TRANSPORT

arrets_iris_2024 = transports_iris_2024.dropna(
    subset=["code_iris"]
).groupby(
    ["code_iris", "ArRType"]
).size().unstack(fill_value=0)

# AJOUT DE TOUS LES IRIS

arrets_iris_2024 = iris[["code_iris", "nom_iris"]].merge(
    arrets_iris_2024,
    on="code_iris",
    how="left"
)

arrets_iris_2024 = arrets_iris_2024.fillna(0)


#création du score agrégé 
# 2023

colonnes_transport = [
    col for col in arrets_iris_2023.columns
    if col not in ["code_iris", "nom_iris"]
]

arrets_iris_2023["score_transport"] = arrets_iris_2023[
    colonnes_transport
].sum(axis=1)


#2024 

colonnes_transport = [
    col for col in arrets_iris_2024.columns
    if col not in ["code_iris", "nom_iris"]
]

arrets_iris_2024["score_transport"] = arrets_iris_2024[
    colonnes_transport
].sum(axis=1)




#------------------------------------------------------------------------------------------
# EXPOSITION AU BRUIT 
# pour le bruit je vais récuperer le taux d'habitants exposés de 2022 et l'utiliser pour toutes 
#les années comme il est décrit comme stable par le gouvernment 

#je dois utiliser une fonction que je ne connias pas car impossible d'importer le ficher en autre chose que du zip
with zipfile.ZipFile("data/data indice/pop_iris_2022.CSV.zip", "r") as archive:
    with archive.open("pop_iris_2022.CSV") as fichier_csv:
        population = pd.read_csv(
            fichier_csv,
            sep=";",
            dtype={
                "IRIS": "string",
                "COM": "string",
                "LAB_IRIS": "string"
            },
            low_memory=False
        )


# Identifier les lignes correspondant à Paris
paris_population = population[
    population["COM"].str.startswith("75", na=False)
].copy()

# PREPARATION DE LA BASE DE POPULATION

population_iris = paris_population[
    ["IRIS", "COM", "TYP_IRIS", "P22_POP"]
].copy()

# Nettoyage des codes IRIS
population_iris["IRIS"] = population_iris["IRIS"].str.strip()

# Vérification du format numérique de la population
population_iris["P22_POP"] = pd.to_numeric(
    population_iris["P22_POP"],
    errors="coerce"
)

# création de variable DE L'ARRONDISSEMENT
population_iris["arrondissement"] = (
    population_iris["COM"].str[-2:].astype(int)
)



# POPULATION TOTALE PAR ARRONDISSEMENT

population_arrondissement = (
    population_iris
    .groupby("arrondissement")["P22_POP"]
    .sum()
    .reset_index()
)

population_arrondissement.columns = [
    "arrondissement",
    "population_arrondissement"
]


# POPULATION DES IRIS H PAR ARRONDISSEMENT

population_H = (
    population_iris[population_iris["TYP_IRIS"] == "H"]
    .groupby("arrondissement")["P22_POP"]
    .sum()
)

# CALCUL DE L'EXPOSITION AU BRUIT PAR IRIS

# On conserve uniquement les IRIS résidentiels

# CHARGEMENT DES DONNÉES DE BRUIT

bruit = pd.read_json(
    "data/data indice/exposition_bruit.json",
)

exposition_iris = population_iris[
    population_iris["TYP_IRIS"] == "H"
].copy()


# CALCUL DE L'EXPOSITION AU BRUIT PAR IRIS

# Les quatre indicateurs à calculer
indicateurs_bruit = {
    "lden_oms": "lden_exposition_oms",
    "lden_vr": "lden_exposition_vr",
    "ln_oms": "ln_exposition_oms",
    "ln_vr": "ln_exposition_vr"
}

# On utilise uniquement les données de bruit de 2022
bruit["annee"] = bruit["annee"].astype(str)

ligne_bruit = bruit[bruit["annee"] == "2022"].iloc[0]

# Calcul de la répartition pour chaque indicateur
for indicateur, prefixe in indicateurs_bruit.items():

    colonne_exposition = f"exposes_{indicateur}_2022"

    exposition_iris[colonne_exposition] = 0.0

    # Répartition arrondissement par arrondissement
    for arr in range(1, 21):

        iris_arr = exposition_iris[
            exposition_iris["arrondissement"] == arr
        ]

        # En 2022, les arrondissements 1 à 4
        # sont regroupés sous Paris Centre
        if arr <= 4:

            suffixe = "pariscentre"

            population_reference = exposition_iris[
                exposition_iris["arrondissement"].isin([1, 2, 3, 4])
            ]["P22_POP"].sum()

        else:

            suffixe = f"{arr}eme"

            population_reference = iris_arr["P22_POP"].sum()

        nom_colonne = f"{prefixe}_{suffixe}"

        personnes_exposees = pd.to_numeric(
            ligne_bruit[nom_colonne],
            errors="coerce"
        )

        # Répartition proportionnelle à la population
        if population_reference > 0:

            exposition_iris.loc[
                iris_arr.index, colonne_exposition
            ] = (
                personnes_exposees
                * iris_arr["P22_POP"]
                / population_reference
            )

    # Calcul du taux d'exposition
    colonne_taux = f"taux_{indicateur}_2022"

    exposition_iris[colonne_taux] = (
        exposition_iris[colonne_exposition]
        / exposition_iris["P22_POP"]
        * 100
    )


# PLAFONNEMENT DES TAUX D'EXPOSITION A 100 %

colonnes_taux = [
    "taux_lden_oms_2022",
    "taux_lden_vr_2022",
    "taux_ln_oms_2022",
    "taux_ln_vr_2022"
]

for colonne in colonnes_taux:
    exposition_iris[colonne] = exposition_iris[colonne].clip(upper=100)

print(exposition_iris[colonnes_taux].describe())


# MISE A JOUR DES NOMBRES DE PERSONNES EXPOSEES

for indicateur in ["lden_oms", "lden_vr", "ln_oms", "ln_vr"]:

    colonne_exposes = f"exposes_{indicateur}_2022"
    colonne_taux = f"taux_{indicateur}_2022"

    exposition_iris[colonne_exposes] = (
        exposition_iris["P22_POP"]
        * exposition_iris[colonne_taux]
        / 100
    )


    # BASE FINALE EXPOSITION AU BRUIT

bruit_iris = exposition_iris[
    [
        "IRIS",
        "taux_lden_oms_2022",
        "taux_lden_vr_2022",
        "taux_ln_oms_2022",
        "taux_ln_vr_2022"
    ]
].copy()




# -------------------------------------------------------------------------------------
# Revenus 

# REVENUS MEDIANS PAR IRIS - INSEE 2021

revenus_iris = pd.read_csv(
    "data/data indice/revenus_2021_IRIS.csv",
    sep=None,
    engine="python",
    dtype=str
)

# Nettoyer les noms de colonnes
revenus_iris.columns = revenus_iris.columns.str.strip()

# Nettoyer les valeurs
for col in revenus_iris.columns:
    revenus_iris[col] = revenus_iris[col].str.strip()


# EXTRACTION DES IRIS DE PARIS

revenus_paris = revenus_iris[
    revenus_iris["IRIS"].str.startswith("751", na=False)
].copy()


# CONVERSION DU REVENU MEDIAN

revenus_paris["revenu_median_2021"] = pd.to_numeric(
    revenus_paris["DISP_MED21"],
    errors="coerce"
)

# CONVERSION DU REVENU MEDIAN EN NUMERIQUE

revenus_paris["revenu_median_2021"] = pd.to_numeric(
    revenus_paris["DISP_MED21"].str.replace(",", ".", regex=False),
    errors="coerce"
)


# SELECTION DES IRIS DE TYPE H

population_h = population_iris[
    population_iris["TYP_IRIS"] == "H"
][["IRIS"]].copy()


# JOINTURE AVEC LES REVENUS

revenus_h = population_h.merge(
    revenus_paris[["IRIS", "revenu_median_2021"]],
    on="IRIS",
    how="left",
    validate="one_to_one",
    indicator=True
)

# AJOUT DE LA POPULATION ET DE L'ARRONDISSEMENT

revenus_h = revenus_h.merge(
    population_iris[["IRIS", "P22_POP", "arrondissement"]],
    on="IRIS",
    how="left",
    validate="one_to_one"
)

# CONVERSION DE LA POPULATION EN NUMERIQUE

revenus_h["P22_POP"] = pd.to_numeric(
    revenus_h["P22_POP"],
    errors="coerce"
)


# NORMALISATION DES REVENUS A L'ECHELLE DES IRIS

# On conserve le revenu médian propre à chaque IRIS
revenus_h["score_revenus"] = (
    100 * (
        revenus_h["revenu_median_2021"]
        - revenus_h["revenu_median_2021"].min()
    ) / (
        revenus_h["revenu_median_2021"].max()
        - revenus_h["revenu_median_2021"].min()
    )
)

# BASE FINALE DU SCORE DE REVENUS PAR IRIS

score_revenus_iris = revenus_h[
    ["IRIS", "score_revenus"]
].copy()





# ==========================================================================================
# CALCUL DE L'INDICE FINAL 
# ==========================================================================================




# ========================================================================================
# CREATION DE L'INDICE SYNTHETIQUE
# ========================================================================================

# 1. BASE DE DEPART : IRIS RESIDENTIELS

indice_iris = population_iris[
    population_iris["TYP_IRIS"] == "H"
][["IRIS", "P22_POP", "arrondissement"]].copy()

# Création des observations 2023 et 2024
indice_iris = pd.concat(
    [
        indice_iris.assign(annee=2023),
        indice_iris.assign(annee=2024)
    ],
    ignore_index=True
)


# 2. QUALITE DE L'AIR

score_air = qualite_air_2ans[
    ["Année", "Indice_qualite_air"]
].rename(columns={
    "Année": "annee",
    "Indice_qualite_air": "score_air"
})

indice_iris = indice_iris.merge(
    score_air,
    on="annee",
    how="left"
)


# 3. SECURITE

score_securite = (
    score_delinquance * 100
).rename("score_securite").rename_axis("annee").reset_index()

indice_iris = indice_iris.merge(
    score_securite,
    on="annee",
    how="left"
)


# 4. TRANSPORT

transport_iris = pd.concat(
    [
        arrets_iris_2023[["code_iris", "score_transport"]].assign(annee=2023),
        arrets_iris_2024[["code_iris", "score_transport"]].assign(annee=2024)
    ],
    ignore_index=True
)

transport_iris = transport_iris.rename(
    columns={"code_iris": "IRIS"}
)

# Normalisation commune aux deux années
minimum = transport_iris["score_transport"].min()
maximum = transport_iris["score_transport"].max()

if maximum != minimum:
    transport_iris["score_transport"] = (
        100 * (
            transport_iris["score_transport"] - minimum
        ) / (maximum - minimum)
    )
else:
    transport_iris["score_transport"] = 50

indice_iris = indice_iris.merge(
    transport_iris,
    on=["IRIS", "annee"],
    how="left"
)


# 5. BRUIT

# Inversion des taux d'exposition
# 100 = meilleure situation

for colonne in colonnes_taux:
    bruit_iris[colonne.replace("taux_", "score_").replace("_2022", "")] = (
        100 - bruit_iris[colonne]
    )

colonnes_scores_bruit = [
    "score_lden_oms",
    "score_lden_vr",
    "score_ln_oms",
    "score_ln_vr"
]

bruit_iris["score_bruit"] = (
    bruit_iris[colonnes_scores_bruit].mean(axis=1)
)

indice_iris = indice_iris.merge(
    bruit_iris[["IRIS", "score_bruit"]],
    on="IRIS",
    how="left"
)


# 6. REVENUS

indice_iris = indice_iris.merge(
    score_revenus_iris,
    on="IRIS",
    how="left"
)


# 7. CALCUL DE L'INDICE SYNTHETIQUE

dimensions = [
    "score_air",
    "score_securite",
    "score_transport",
    "score_bruit",
    "score_revenus"
]

# Vérification de la disponibilité des cinq dimensions
indice_iris["nombre_dimensions_valides"] = (
    indice_iris[dimensions].notna().sum(axis=1)
)

# Pondération égale : 20 % par dimension
indice_iris["indice_synthetique"] = (
    indice_iris[dimensions].mean(axis=1)
    .where(indice_iris["nombre_dimensions_valides"] == 5)
)


# 8. VERIFICATIONS


print("\nStatistiques de l'indice synthétique :")
print(
    indice_iris.groupby("annee")["indice_synthetique"].describe()
)

print(indice_iris.head())



# EXPORT DE L'INDICE SYNTHETIQUE EN CSV
#pareil pour l'exportation, je ne connais pas la fonction 
indice_iris.to_csv(
    "data/data_processed/indice_satisfaction_2023_2024.csv",
    index=False,
    sep=";",
    encoding="utf-8-sig"
)

print("Indice de satisfaction exporté avec succès !")