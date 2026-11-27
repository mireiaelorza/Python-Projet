# pip install pandas
#
# Resultat : data/data_processed/toilettes_paris.csv  et  toilettes_paris.geojson
# 1 ligne par toilette (code geo) : code IRIS, latitude, longitude, puis une colonne par annee (1 = present, 0 = absent)

import glob
import json
import math
import os
import re

import pandas as pd

# ------------------------------------------------------------------
# REGLAGES
# ------------------------------------------------------------------
DOSSIER = "data/data_rawdata/toilettes_paris_csv"
IRIS_FICHIER = "data/data_rawdata/iris-contours-paris.geojson"
SORTIE = "data/data_processed"
DISTANCE_M = 15   # deux points a moins de 15 m = meme toilette

os.makedirs(SORTIE, exist_ok=True)

# ------------------------------------------------------------------
# 1. Lire tous les fichiers et les empiler
# ------------------------------------------------------------------
tables = []
for chemin in sorted(glob.glob(DOSSIER + "/*.csv")):
    t = pd.read_csv(chemin, dtype=str, sep=None, engine="python")
    t["annee"] = int(re.search(r"\d{4}", os.path.basename(chemin)).group())
    tables.append(t)
df = pd.concat(tables, ignore_index=True)
df["latitude"] = pd.to_numeric(df["latitude"], errors="coerce")
df["longitude"] = pd.to_numeric(df["longitude"], errors="coerce")

# ------------------------------------------------------------------
# 2. Nettoyage automatique
# ------------------------------------------------------------------
# seulement les toilettes (pas de fontaines a eau, etc.)
df = df[df["amenity"] == "toilets"]

# pas de toilettes payantes (fee vide ou "no" = gratuit)
df["fee"] = df["fee"].fillna("").str.lower().str.strip()
df = df[df["fee"].isin(["", "no", "non", "0", "false"])]

# pas de coordonnees manquantes ni de points hors de Paris (mal geolocalises)
df = df.dropna(subset=["latitude", "longitude"])
df = df[df["latitude"].between(48.80, 48.92) & df["longitude"].between(2.20, 2.50)]

# acces : on garde seulement si access est vide ou "yes" (supprime private, customers, no, permissive...)
if "access" in df.columns:
    df["access"] = df["access"].fillna("").str.lower().str.strip()
    df = df[df["access"].isin(["", "yes"])]
# ------------------------------------------------------------------
# 3. Code geographique : les points a moins de 15 m sont la meme toilette
#    (on commence par les annees les plus anciennes)
# ------------------------------------------------------------------
df = df.sort_values("annee")
centres = []
codes = []
for lat, lon in zip(df["latitude"], df["longitude"]):
    trouve = None
    for k in range(len(centres)):
        dy = (lat - centres[k][0]) * 111000
        dx = (lon - centres[k][1]) * 111000 * math.cos(math.radians(48.86))
        if math.sqrt(dx * dx + dy * dy) < DISTANCE_M:
            trouve = k
            break
    if trouve is None:
        centres.append((lat, lon))
        trouve = len(centres) - 1
    codes.append("G" + str(trouve + 1).zfill(5))
df["geo_code"] = codes

# coordonnees de chaque code geo (moyenne de ses points)
coords = df.groupby("geo_code")[["latitude", "longitude"]].mean()

# ------------------------------------------------------------------
# 4. Code IRIS : dans quel polygone du geojson tombe chaque toilette
#    (si le geojson n'a pas de code IRIS, on en cree un : IRIS_0001, IRIS_0002...)
# ------------------------------------------------------------------
def point_dans_anneau(x, y, anneau):
    dedans = False
    j = len(anneau) - 1
    for i in range(len(anneau)):
        xi, yi = anneau[i][0], anneau[i][1]
        xj, yj = anneau[j][0], anneau[j][1]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            dedans = not dedans
        j = i
    return dedans


def point_dans_polygone(x, y, polygone):   # polygone = [contour, trou1, trou2, ...]
    if not point_dans_anneau(x, y, polygone[0]):
        return False
    return not any(point_dans_anneau(x, y, trou) for trou in polygone[1:])


with open(IRIS_FICHIER, encoding="utf-8") as f:
    features = json.load(f)["features"]
print("IRIS :", len(features), "polygones ; infos dans le geojson :", list((features[0]["properties"] or {}).keys()))

liste_iris = []   # (code iris, polygones, boite englobante)
for i, feat in enumerate(features):
    props = feat["properties"] or {}
    code = None
    for cle in props:
        if cle.lower() in ["code_iris", "dcomiris", "codeiris", "iris", "id"]:
            code = str(props[cle])
            break
    if code is None:
        code = "IRIS_" + str(i + 1).zfill(4)

    geom = feat["geometry"]
    polygones = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
    pts = [p for poly in polygones for p in poly[0]]
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    liste_iris.append((code, polygones, (min(xs), min(ys), max(xs), max(ys))))

iris_des_toilettes = []
for g, ligne in coords.iterrows():
    x, y = ligne["longitude"], ligne["latitude"]
    trouve = None
    for code, polygones, boite in liste_iris:
        if x < boite[0] or x > boite[2] or y < boite[1] or y > boite[3]:
            continue
        if any(point_dans_polygone(x, y, poly) for poly in polygones):
            trouve = code
            break
    iris_des_toilettes.append(trouve)
coords["code_iris"] = iris_des_toilettes

# ------------------------------------------------------------------
# 5. Panel : une colonne par annee (1 = presente, 0 = absente)
# ------------------------------------------------------------------
df["present"] = 1
annees = df.pivot_table(index="geo_code", columns="annee", values="present", aggfunc="max", fill_value=0)
annees.columns = [str(a) for a in annees.columns]

resultat = coords.join(annees).reset_index()
resultat = resultat[["geo_code", "code_iris", "latitude", "longitude"] + list(annees.columns)]

# ------------------------------------------------------------------
# 6. Les deux fichiers de sortie : CSV et GeoJSON (meme contenu)
# ------------------------------------------------------------------
resultat.to_csv(SORTIE + "/toilettes_paris.csv", index=False)

features_sortie = []
for ligne in resultat.to_dict("records"):
    props = {k: v for k, v in ligne.items() if k not in ["latitude", "longitude"]}
    features_sortie.append({
        "type": "Feature",
        "properties": props,
        "geometry": {"type": "Point", "coordinates": [ligne["longitude"], ligne["latitude"]]},
    })
with open(SORTIE + "/toilettes_paris.geojson", "w", encoding="utf-8") as f:
    json.dump({"type": "FeatureCollection", "features": features_sortie}, f, ensure_ascii=False, default=int)

print(len(resultat), "toilettes,", len(annees.columns), "annees ->", SORTIE + "/toilettes_paris.csv et .geojson")
