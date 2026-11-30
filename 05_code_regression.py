
#pip install statsmodels
#pip install plotly

import pandas as pd
import statsmodels.api as sm
import plotly.express as px

# 1. CHARGEMENT DES BASES

indice = pd.read_csv(
    "data/data_processed/indice_satisfaction_2023_2024.csv",
    sep=";"
)

toilettes = pd.read_csv(
    "data/data_processed/toilettes_paris.csv"
)



# --------------------------------------------------
# 4. CORRESPONDANCE DES CODES IRIS
# --------------------------------------------------

# On conserve les codes sous forme de texte
indice["IRIS"] = indice["IRIS"].astype(str).str.zfill(9)

toilettes["code_iris"] = (
    pd.to_numeric(toilettes["code_iris"], errors="coerce")
    .astype("Int64")
    .astype(str)
    .str.zfill(4)
)

# Création d'une table de correspondance à partir de l'indice
correspondance = (
    indice[["IRIS", "arrondissement"]]
    .drop_duplicates(subset="IRIS")
    .copy()
)

correspondance["suffixe"] = correspondance["IRIS"].str[-4:]


# Rattachement des codes complets aux toilettes
toilettes = toilettes.merge(
    correspondance,
    left_on="code_iris",
    right_on="suffixe",
    how="left",
    validate="many_to_one",
    indicator=True
)


# On conserve uniquement les toilettes rattachées à un IRIS
toilettes_valides = toilettes.dropna(subset=["IRIS"]).copy()




# --------------------------------------------------
# 7. PREPARATION DE LA BASE DE REGRESSION
# --------------------------------------------------

# On conserve uniquement les IRIS ayant une correspondance
# et on agrège les toilettes par IRIS
toilettes_iris = (
    toilettes_valides
    .groupby("IRIS")[["2023", "2024"]]
    .sum()
    .reset_index()
)

# Passage au format long : une ligne par IRIS et par année
toilettes_long = toilettes_iris.melt(
    id_vars="IRIS",
    value_vars=["2023", "2024"],
    var_name="annee",
    value_name="nombre_toilettes"
)

toilettes_long["annee"] = toilettes_long["annee"].astype(int)

# Fusion avec l'indice de satisfaction
base_regression = indice.merge(
    toilettes_long,
    on=["IRIS", "annee"],
    how="inner",
    validate="one_to_one"
)

# On conserve les observations avec un indice calculé
base_regression = base_regression.dropna(
    subset=["indice_synthetique"]
)

print("\n--- BASE DE REGRESSION ---")
print("Dimensions :", base_regression.shape)
print("IRIS distincts :", base_regression["IRIS"].nunique())

print("\nRépartition par année :")
print(base_regression.groupby("annee").size())

print("\nStatistiques descriptives :")
print(
    base_regression[
        ["indice_synthetique", "nombre_toilettes"]
    ].describe()
)

print("\nPremières observations :")
print(
    base_regression[
        ["IRIS", "annee", "indice_synthetique", "nombre_toilettes"]
    ].head(10)
)

# Sauvegarde de la base
base_regression.to_csv(
    "data/data_processed/base_regression_toilettes.csv",
    sep=";",
    index=False
)



# --------------------------------------------------
# 8. REGRESSIONS LINEAIRES OLS
# --------------------------------------------------

resultats = {}

for annee in [2023, 2024]:

    # Sélection des observations de l'année
    donnees = base_regression[
        base_regression["annee"] == annee
    ].copy()

    # Variable expliquée : indice de satisfaction
    y = donnees["indice_synthetique"]

    # Variable explicative : nombre de toilettes
    X = donnees[["nombre_toilettes"]]

    # Ajout de la constante
    X = sm.add_constant(X)

    # Estimation de la régression
    modele = sm.OLS(y, X).fit(cov_type="HC3")

    resultats[annee] = modele

    print("\n" + "=" * 50)
    print(f"REGRESSION OLS - {annee}")
    print("=" * 50)

    print(modele.summary())

    print("\n--- INDICATEURS PRINCIPAUX ---")
    print("Nombre d'observations :", int(modele.nobs))
    print("Coefficient toilettes :", modele.params["nombre_toilettes"])
    print("P-value :", modele.pvalues["nombre_toilettes"])
    print("R² :", modele.rsquared)
    print("R² ajusté :", modele.rsquared_adj)
    print(
        "Intervalle de confiance :",
        modele.conf_int().loc["nombre_toilettes"].tolist()
    )



# ------------------------------------------------------------------
# VISUALISATION 

# Charger la base de régression
df = pd.read_csv(
    "data/data_processed/base_regression_toilettes.csv",
     sep=";"
)

# Nuage de points 2023 et 2024
fig = px.scatter(
    df,
    x="nombre_toilettes",
    y="indice_synthetique",
    color="annee",
    facet_col="annee",
    trendline="ols",
    hover_data=["IRIS"],
    title="Relation entre toilettes publiques et satisfaction",
    labels={
        "nombre_toilettes": "Nombre de toilettes publiques",
        "indice_synthetique": "Indice synthétique de satisfaction",
        "annee": "Année"
    }
)

fig.update_layout(
    template="plotly_white",
    title_x=0.5,
    showlegend=False
)

#fig.show()



# Boxplot comparatif de l'indice de satisfaction

fig = px.box(
    df,
    x="annee",
    y="indice_synthetique",
    color="annee",
    points="outliers",
    hover_data=["IRIS"],
    title="Distribution de l'indice de satisfaction par année",
    labels={
        "annee": "Année",
        "indice_synthetique": "Indice synthétique de satisfaction"
    }
)

fig.update_layout(
    title_x=0.5,
    template="plotly_white",
    showlegend=False
)

#fig.show()




