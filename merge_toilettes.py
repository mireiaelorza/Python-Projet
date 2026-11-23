import glob
import os
import re

import pandas as pd

# ------------------------------------------------------------------
# REGLAGES (a modifier si besoin)
# ------------------------------------------------------------------
DOSSIER = "data/data_rawdata/toilettes_paris_csv"
SORTIE = "data/data_processed"
IRIS_FICHIER = "data/data indice/iris_paris.geojson"

os.makedirs(SORTIE, exist_ok=True)

# ------------------------------------------------------------------
# 1. Lire tous les fichiers et les empiler
# ------------------------------------------------------------------
tables = []
for chemin in sorted(glob.glob(DOSSIER + "/*.csv")):
    t = pd.read_csv(chemin, dtype=str, sep=None, engine="python")
    nom = os.path.basename(chemin)
    t["annee"] = int(re.search(r"\d{4}", nom).group())   # annee prise dans le nom du fichier
    tables.append(t)
    print(nom, len(t), "lignes")

df = pd.concat(tables, ignore_index=True)
df["latitude"] = pd.to_numeric(df["latitude"], errors="coerce")
df["longitude"] = pd.to_numeric(df["longitude"], errors="coerce")
print("Total :", len(df), "lignes")

# ------------------------------------------------------------------
# 2. Retirer ce qui ne nous interesse pas
# ------------------------------------------------------------------
# a) garder seulement les toilettes (retire fontaines a eau, etc.)
df = df[df["amenity"] == "toilets"]
print("Apres filtre amenity = toilets :", len(df))

# b) retirer les toilettes payantes (colonne fee : vide ou "no" = gratuit)
df["fee"] = df["fee"].fillna("").str.lower().str.strip()
df = df[df["fee"].isin(["", "no", "non", "0", "false"])]
print("Apres retrait des payantes :", len(df))

# c) retirer les colonnes handicap (wheelchair...)
colonnes_handicap = [c for c in df.columns if "wheelchair" in c or "handicap" in c]
df = df.drop(columns=colonnes_handicap)

# ------------------------------------------------------------------
# 3. Toilettes mal geolocalisees : pas de coordonnees ou hors de Paris
# ------------------------------------------------------------------
dans_paris = (
    df["latitude"].between(48.80, 48.92) & df["longitude"].between(2.20, 2.50)
)
df[~dans_paris].to_csv(SORTIE + "/toilettes_hors_paris.csv", index=False)
df = df[dans_paris]
print("Apres retrait des points hors Paris / sans coordonnees :", len(df))

# Un meme osm_id qui bouge de plus de ~50 m entre deux annees = a verifier
ecart_lat = df.groupby("osm_id")["latitude"].transform("max") - df.groupby("osm_id")["latitude"].transform("min")
ecart_lon = df.groupby("osm_id")["longitude"].transform("max") - df.groupby("osm_id")["longitude"].transform("min")
suspects = df[(ecart_lat > 0.0005) | (ecart_lon > 0.0005)]
suspects.to_csv(SORTIE + "/toilettes_a_verifier.csv", index=False)
print("osm_id qui ont bouge (a verifier a la main) :", suspects["osm_id"].nunique())

# ------------------------------------------------------------------
# 4. Code geographique + doublons
#    code geo = latitude/longitude arrondies a 4 decimales (~10 m)
#    deux toilettes avec le meme code la meme annee = doublon
# ------------------------------------------------------------------
df["geo_code"] = df["latitude"].round(4).astype(str) + "_" + df["longitude"].round(4).astype(str)

avant = len(df)
df = df.drop_duplicates(subset=["geo_code", "annee"])
print("Doublons retires :", avant - len(df))

df.to_csv(SORTIE + "/toilettes_toutes_annees_propres.csv", index=False)

# ------------------------------------------------------------------
# 5. Coordonnees de chaque code geo + IRIS (a partir du geojson des IRIS)
#    -> chaque toilette recoit un iris_id = le polygone IRIS qui la contient
#    -> si le geojson n'a pas de code IRIS, on en invente un : IRIS_0001, IRIS_0002...
# ------------------------------------------------------------------
coords = df.groupby("geo_code")[["latitude", "longitude"]].mean()
coords["iris_id"] = None
table_iris = None


def point_dans_anneau(x, y, anneau):
    """Vrai si le point (x, y) est dans la liste de points 'anneau' (methode du rayon)."""
    dedans = False
    j = len(anneau) - 1
    for i in range(len(anneau)):
        xi, yi = anneau[i][0], anneau[i][1]
        xj, yj = anneau[j][0], anneau[j][1]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            dedans = not dedans
        j = i
    return dedans


def point_dans_polygone(x, y, polygone):
    """polygone = [contour exterieur, trou1, trou2, ...]"""
    if not point_dans_anneau(x, y, polygone[0]):
        return False
    for trou in polygone[1:]:
        if point_dans_anneau(x, y, trou):
            return False
    return True


if IRIS_FICHIER:
    import json

    with open(IRIS_FICHIER, encoding="utf-8") as f:
        features = json.load(f)["features"]
    print("IRIS :", len(features), "polygones ; infos disponibles :", list((features[0]["properties"] or {}).keys()))

    liste_iris = []   # un element par IRIS : (iris_id, polygones, boite englobante)
    lignes_iris = []
    for i, feat in enumerate(features):
        props = feat["properties"] or {}

        # on cherche un code IRIS dans les infos, sinon on en cree un
        iris_id = None
        for cle in props:
            if cle.lower() in ["code_iris", "dcomiris", "codeiris", "iris", "id"]:
                iris_id = str(props[cle])
                break
        if iris_id is None:
            iris_id = "IRIS_" + str(i + 1).zfill(4)

        # Polygon -> 1 polygone ; MultiPolygon -> plusieurs
        geom = feat["geometry"]
        if geom["type"] == "Polygon":
            polygones = [geom["coordinates"]]
        else:
            polygones = geom["coordinates"]

        # boite englobante (pour aller vite) et centre approximatif
        pts = [p for poly in polygones for p in poly[0]]
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        boite = (min(xs), min(ys), max(xs), max(ys))
        liste_iris.append((iris_id, polygones, boite))

        ligne = dict(props)
        ligne["iris_id"] = iris_id
        ligne["centre_lat"] = sum(ys) / len(ys)
        ligne["centre_lon"] = sum(xs) / len(xs)
        lignes_iris.append(ligne)

    table_iris = pd.DataFrame(lignes_iris)
    if table_iris["centre_lon"].abs().max() > 180:
        print("ATTENTION : le geojson n'est pas en latitude/longitude (WGS84), le rattachement sera faux")
    table_iris.to_csv(SORTIE + "/iris_table.csv", index=False)

    # pour chaque code geo, on cherche dans quel IRIS il tombe
    for g in coords.index:
        x = coords.loc[g, "longitude"]
        y = coords.loc[g, "latitude"]
        for iris_id, polygones, boite in liste_iris:
            if x < boite[0] or x > boite[2] or y < boite[1] or y > boite[3]:
                continue   # hors de la boite : inutile de tester
            if any(point_dans_polygone(x, y, poly) for poly in polygones):
                coords.loc[g, "iris_id"] = iris_id
                break

    print("Toilettes sans IRIS (hors des polygones) :", int(coords["iris_id"].isna().sum()))

# ------------------------------------------------------------------
# 6. Panel : une ligne par code geo, une colonne par annee (1 = present, 0 = absent)
# ------------------------------------------------------------------
df["present"] = 1
panel = df.pivot_table(index="geo_code", columns="annee", values="present", aggfunc="max", fill_value=0)
annees = list(panel.columns)

# ------------------------------------------------------------------
# 7. Ajouts et retraits d'une annee a l'autre
# ------------------------------------------------------------------
lignes = []
for avant_an, apres_an in zip(annees[:-1], annees[1:]):
    ajoutes = panel[(panel[avant_an] == 0) & (panel[apres_an] == 1)].index
    retires = panel[(panel[avant_an] == 1) & (panel[apres_an] == 0)].index
    print(apres_an, ": +", len(ajoutes), "ajoutees, -", len(retires), "retirees")
    for g in ajoutes:
        lignes.append({"annee": apres_an, "geo_code": g, "evenement": "ajoutee"})
    for g in retires:
        lignes.append({"annee": apres_an, "geo_code": g, "evenement": "retiree"})

changements = pd.DataFrame(lignes, columns=["annee", "geo_code", "evenement"])
changements = changements.join(coords, on="geo_code")
changements.to_csv(SORTIE + "/toilettes_ajouts_retraits.csv", index=False)

panel = panel.join(coords)
panel.to_csv(SORTIE + "/toilettes_panel.csv")

# ------------------------------------------------------------------
# 8. Nombre de toilettes par IRIS et par annee (tous les IRIS, meme ceux sans toilettes)
# ------------------------------------------------------------------
if table_iris is not None:
    df = df.join(coords["iris_id"], on="geo_code")
    par_iris = df.groupby(["iris_id", "annee"]).size().unstack(fill_value=0)
    par_iris = par_iris.reindex(table_iris["iris_id"].unique(), fill_value=0)
    par_iris.to_csv(SORTIE + "/toilettes_par_iris.csv")

print("Termine. Fichiers dans", SORTIE)
