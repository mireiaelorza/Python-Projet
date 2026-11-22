import os
import glob
import json
import math
import re
import pandas as pd
import numpy as np

# ============================================================
# 1. PARAMÈTRES
# ============================================================

from pathlib import Path

DOSSIER = str(
    Path(__file__).resolve().parent
    / "data"
    / "data_rawdata"
    / "toilettes_paris_csv"
)

ANNEES = range(2013, 2027)

# Distance maximale pour considérer deux points comme doublons
DISTANCE_DOUBLON_METRES = 10

# Emprise géographique approximative de Paris
# Les points en dehors seront signalés, pas supprimés automatiquement.
PARIS_BBOX = {
    "lon_min": 2.22,
    "lon_max": 2.48,
    "lat_min": 48.80,
    "lat_max": 48.92
}

DOSSIER_SORTIE = str(
    Path(__file__).resolve().parent
    / "data"
    / "data_processed"
    / "resultats_merge"
)

os.makedirs(DOSSIER_SORTIE, exist_ok=True)

# ============================================================
# 2. FONCTIONS UTILITAIRES
# ============================================================

def valeur(row, colonnes):
    """Renvoie la première valeur non vide parmi plusieurs colonnes."""
    for col in colonnes:
        if col in row.index and pd.notna(row[col]):
            texte = str(row[col]).strip()
            if texte and texte.lower() not in ["nan", "none", "null"]:
                return texte
    return None


def est_vrai(x):
    if pd.isna(x):
        return False
    return str(x).strip().lower() in [
        "yes", "true", "1", "oui", "designated"
    ]


def distance_metres(lon1, lat1, lon2, lat2):
    """Distance approximative entre deux coordonnées GPS."""
    rayon = 6371000

    lat1 = math.radians(lat1)
    lat2 = math.radians(lat2)
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)

    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1) * math.cos(lat2)
        * math.sin(dlon / 2) ** 2
    )

    return 2 * rayon * math.asin(math.sqrt(a))


# ============================================================
# 3. LECTURE ET FUSION DES FICHIERS ANNUELS
# ============================================================

fichiers = glob.glob(
    os.path.join(DOSSIER, "toilettes_paris_*.csv")
)

donnees = []

for fichier in fichiers:

    nom = os.path.basename(fichier)

    # Récupération de l'année depuis le nom du fichier
    match = re.search(r"toilettes_paris_(\d{4})\.csv", nom)

    if not match:
        continue

    annee = int(match.group(1))

    if annee not in ANNEES:
        continue

    df = pd.read_csv(fichier)

    df["annee"] = annee

    donnees.append(df)

if not donnees:
    raise ValueError(
        "Aucun fichier annuel trouvé. Vérifie le dossier et les noms des CSV."
    )

df = pd.concat(donnees, ignore_index=True)

print("Nombre total de lignes importées :", len(df))


# ============================================================
# 4. NETTOYAGE DES COORDONNÉES
# ============================================================

df["longitude"] = pd.to_numeric(
    df["longitude"], errors="coerce"
)

df["latitude"] = pd.to_numeric(
    df["latitude"], errors="coerce"
)

df = df.dropna(
    subset=["longitude", "latitude", "osm_id", "type"]
).copy()

df["osm_id"] = df["osm_id"].astype(str)
df["type"] = df["type"].astype(str)

# Identifiant unique d'un objet OpenStreetMap
df["id_osm"] = df["type"] + "_" + df["osm_id"]

# ============================================================
# 5. IDENTIFICATION DU CODE GÉOGRAPHIQUE
# ============================================================

# Priorité :
# 1. Code INSEE renseigné dans OSM
# 2. Code géographique déjà présent
# 3. Code postal
# 4. Code d'arrondissement
# 5. Code Paris par défaut

def trouver_code_geo(row):

    code = valeur(row, [
        "ref:FR:INSEE",
        "ref:INSEE",
        "code_geo",
        "insee",
        "addr:postcode",
        "postal_code"
    ])

    if code:
        return code

    arrondissement = valeur(row, [
        "addr:district",
        "addr:suburb"
    ])

    if arrondissement:
        return arrondissement

    return "75056"


df["code_geo"] = df.apply(trouver_code_geo, axis=1)

# Attention : 75056 est le code INSEE de la commune de Paris.
# Les codes postaux 75001 à 75020 ne sont pas des codes INSEE.


# ============================================================
# 6. EXCLUSION DES OBJETS QUI NE SONT PAS DES TOILETTES
# ============================================================

def est_une_toilette(row):

    amenity = str(row.get("amenity", "")).lower()

    # On conserve uniquement les toilettes
    if amenity != "toilets":
        return False

    # Exclusion explicite des fontaines et points d'eau
    if amenity in ["drinking_water", "fountain"]:
        return False

    return True


df = df[df.apply(est_une_toilette, axis=1)].copy()

print("Après exclusion des objets non-toilettes :", len(df))


# ============================================================
# 7. EXCLUSION DES TOILETTES PAYANTES OU PRIVÉES
# ============================================================

def est_payante(row):

    fee = str(row.get("fee", "")).strip().lower()
    charge = str(row.get("charge", "")).strip().lower()

    if fee in ["yes", "true", "1", "oui"]:
        return True

    if charge not in ["", "nan", "none", "no", "0"]:
        return True

    return False


def est_privee(row):

    access = str(row.get("access", "")).strip().lower()

    return access in [
        "private",
        "customers",
        "no"
    ]


df["toilette_payante"] = df.apply(est_payante, axis=1)
df["toilette_privee"] = df.apply(est_privee, axis=1)

# On conserve une copie des toilettes explicitement payantes
payantes = df[df["toilette_payante"]].copy()

# On conserve aussi une copie des toilettes privées
privees = df[df["toilette_privee"]].copy()

# Exclusion des toilettes payantes et privées
df = df[
    (~df["toilette_payante"])
    & (~df["toilette_privee"])
].copy()

# Les toilettes situées dans une gare sont signalées
# mais ne sont pas supprimées automatiquement.
def est_potentiellement_en_gare(row):

    texte = " ".join(
        str(row.get(col, ""))
        for col in [
            "railway",
            "building",
            "operator",
            "name",
            "station"
        ]
    ).lower()

    mots = ["gare", "station", "railway", "sncf"]

    return any(mot in texte for mot in mots)


df["gare_a_verifier"] = df.apply(
    est_potentiellement_en_gare,
    axis=1
)

gare_a_verifier = df[df["gare_a_verifier"]].copy()

# ============================================================
# 8. ACCESSIBILITÉ HANDICAPÉ
# ============================================================

# IMPORTANT :
# wheelchair=yes signifie que la toilette est accessible.
# Ce n'est pas un autre type d'équipement.
# On conserve donc la toilette et on garde l'information
# dans la base si elle est présente.

# Les colonnes wheelchair et autres tags restent disponibles.


# ============================================================
# 9. DÉTECTION DES MAUVAISES GÉOLOCALISATIONS
# ============================================================

def hors_paris(row):

    return not (
        PARIS_BBOX["lon_min"] <= row["longitude"] <= PARIS_BBOX["lon_max"]
        and
        PARIS_BBOX["lat_min"] <= row["latitude"] <= PARIS_BBOX["lat_max"]
    )


df["hors_paris"] = df.apply(hors_paris, axis=1)

anomalies_geo = df[df["hors_paris"]].copy()

# On les exclut de la base principale, mais on les conserve
# dans un fichier séparé pour contrôle.
df = df[~df["hors_paris"]].copy()

# ============================================================
# 10. DÉTECTION ET SUPPRESSION DES DOUBLONS
# ============================================================

def supprimer_doublons_proches(groupe):

    groupe = groupe.copy().reset_index(drop=True)

    n = len(groupe)

    if n <= 1:
        return groupe, pd.DataFrame()

    # Chaque ligne commence dans son propre groupe
    parent = list(range(n))

    def trouver(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def unir(i, j):
        ri = trouver(i)
        rj = trouver(j)

        if ri != rj:
            parent[rj] = ri

    # Comparaison des coordonnées dans une même année
    for i in range(n):
        for j in range(i + 1, n):

            d = distance_metres(
                groupe.loc[i, "longitude"],
                groupe.loc[i, "latitude"],
                groupe.loc[j, "longitude"],
                groupe.loc[j, "latitude"]
            )

            if d <= DISTANCE_DOUBLON_METRES:
                unir(i, j)

    groupes = {}

    for i in range(n):
        racine = trouver(i)
        groupes.setdefault(racine, []).append(i)

    lignes_a_garder = []
    doublons_detectes = []

    for indices in groupes.values():

        sous_groupe = groupe.loc[indices].copy()

        if len(sous_groupe) == 1:
            lignes_a_garder.append(sous_groupe.iloc[0])
            continue

        # On privilégie l'objet ayant le plus de tags renseignés
        colonnes_tags = [
            c for c in sous_groupe.columns
            if c not in [
                "annee", "osm_id", "type",
                "longitude", "latitude", "id_osm",
                "code_geo"
            ]
        ]

        sous_groupe["nombre_tags"] = (
            sous_groupe[colonnes_tags].notna().sum(axis=1)
        )

        sous_groupe = sous_groupe.sort_values(
            "nombre_tags",
            ascending=False
        )

        # On conserve le premier objet
        meilleur = sous_groupe.iloc[0].drop(
            labels=["nombre_tags"]
        )

        lignes_a_garder.append(meilleur)

        # Les autres sont enregistrés pour contrôle
        for _, ligne in sous_groupe.iloc[1:].iterrows():

            doublon = ligne.drop(labels=["nombre_tags"]).to_dict()
            doublon["id_objet_conserve"] = meilleur["id_osm"]

            doublons_detectes.append(doublon)

    df_garde = pd.DataFrame(lignes_a_garder)
    df_doublons = pd.DataFrame(doublons_detectes)

    return df_garde, df_doublons


resultats_nettoyes = []
liste_doublons = []

for annee, groupe in df.groupby("annee"):

    print(f"Recherche de doublons pour {annee}...")

    propre, doublons = supprimer_doublons_proches(groupe)

    resultats_nettoyes.append(propre)

    if not doublons.empty:
        liste_doublons.append(doublons)

df = pd.concat(resultats_nettoyes, ignore_index=True)

if liste_doublons:
    doublons_a_verifier = pd.concat(
        liste_doublons,
        ignore_index=True
    )
else:
    doublons_a_verifier = pd.DataFrame()

print("Nombre de lignes après dédoublonnage :", len(df))


# ============================================================
# 11. CONSTRUCTION DU PANEL ANNUEL PAR CODE GÉOGRAPHIQUE
# ============================================================

panel = (
    df.groupby(["code_geo", "annee"])
    .agg(
        nombre_toilettes=("id_osm", "nunique")
    )
    .reset_index()
)

panel_large = panel.pivot(
    index="code_geo",
    columns="annee",
    values="nombre_toilettes"
).fillna(0)

panel_large.columns = [
    f"toilettes_{int(annee)}"
    for annee in panel_large.columns
]

panel_large = panel_large.reset_index()

# ============================================================
# 12. IDENTIFICATION DES AJOUTS ET SUPPRESSIONS
# ============================================================

evolution = []

for annee in range(2014, 2027):

    precedent = df[df["annee"] == annee - 1]
    actuel = df[df["annee"] == annee]

    ids_precedents = set(precedent["id_osm"])
    ids_actuels = set(actuel["id_osm"])

    ajouts = ids_actuels - ids_precedents
    suppressions = ids_precedents - ids_actuels

    # Toilettes ajoutées
    for identifiant in ajouts:

        ligne = actuel[
            actuel["id_osm"] == identifiant
        ].iloc[0]

        evolution.append({
            "annee": annee,
            "evenement": "AJOUT",
            "id_osm": identifiant,
            "code_geo": ligne["code_geo"],
            "longitude": ligne["longitude"],
            "latitude": ligne["latitude"]
        })

    # Toilettes supprimées
    for identifiant in suppressions:

        ligne = precedent[
            precedent["id_osm"] == identifiant
        ].iloc[0]

        evolution.append({
            "annee": annee,
            "evenement": "SUPPRESSION",
            "id_osm": identifiant,
            "code_geo": ligne["code_geo"],
            "longitude": ligne["longitude"],
            "latitude": ligne["latitude"]
        })

evolution_df = pd.DataFrame(evolution)


# ============================================================
# 13. EXPORT DES RÉSULTATS
# ============================================================

# Base fusionnée et nettoyée
df.to_csv(
    os.path.join(DOSSIER_SORTIE, "toilettes_fusionnees_nettoyees.csv"),
    index=False,
    encoding="utf-8"
)

# Panel par code géographique
panel_large.to_csv(
    os.path.join(DOSSIER_SORTIE, "panel_toilettes_par_code_geo.csv"),
    index=False,
    encoding="utf-8"
)

# Détail des ajouts et suppressions
evolution_df.to_csv(
    os.path.join(DOSSIER_SORTIE, "evolution_ajouts_suppressions.csv"),
    index=False,
    encoding="utf-8"
)

# Anomalies géographiques
anomalies_geo.to_csv(
    os.path.join(DOSSIER_SORTIE, "anomalies_geographiques.csv"),
    index=False,
    encoding="utf-8"
)

# Doublons détectés
doublons_a_verifier.to_csv(
    os.path.join(DOSSIER_SORTIE, "doublons_a_verifier.csv"),
    index=False,
    encoding="utf-8"
)

# Toilettes explicitement payantes
payantes.to_csv(
    os.path.join(DOSSIER_SORTIE, "toilettes_payantes_exclues.csv"),
    index=False,
    encoding="utf-8"
)

# Toilettes privées
privees.to_csv(
    os.path.join(DOSSIER_SORTIE, "toilettes_privees_exclues.csv"),
    index=False,
    encoding="utf-8"
)

# Toilettes situées potentiellement en gare
gare_a_verifier.to_csv(
    os.path.join(DOSSIER_SORTIE, "toilettes_gare_a_verifier.csv"),
    index=False,
    encoding="utf-8"
)


# ============================================================
# 14. RÉSUMÉ
# ============================================================

print("\n" + "=" * 55)
print("RÉSUMÉ DU NETTOYAGE")
print("=" * 55)

print("Nombre de toilettes dans la base finale :", len(df))
print("Nombre de codes géographiques :", df["code_geo"].nunique())
print("Nombre d'anomalies géographiques :", len(anomalies_geo))
print("Nombre de doublons détectés :", len(doublons_a_verifier))
print("Nombre de toilettes payantes exclues :", len(payantes))
print("Nombre de toilettes privées exclues :", len(privees))
print("Nombre de toilettes en gare à vérifier :", len(gare_a_verifier))

print("\nNombre d'ajouts et suppressions par année :")

if not evolution_df.empty:
    print(
        evolution_df.groupby(
            ["annee", "evenement"]
        ).size().unstack(fill_value=0)
    )

print("\nTous les résultats sont enregistrés dans :")
print(DOSSIER_SORTIE)