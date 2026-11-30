import glob, json, math, os, re
import pandas as pd

DOSSIER = "data/data_rawdata/toilettes_paris_csv"
IRIS_FICHIER = "data/data_rawdata/iris-contours-paris.geojson"
SORTIE = "data/data_processed"
DISTANCE_M = 15   # deux points à moins de 15 m = même toilette
os.makedirs(SORTIE, exist_ok=True)

# 1. Lire et empiler tous les CSV
df = pd.concat(
    [pd.read_csv(p, dtype=str, sep=None, engine="python")
       .assign(annee=int(re.search(r"\d{4}", os.path.basename(p)).group()))
     for p in sorted(glob.glob(DOSSIER + "/*.csv"))],
    ignore_index=True)
for c in ["latitude", "longitude"]:
    df[c] = pd.to_numeric(df[c], errors="coerce")

# 2. Nettoyage : toilettes seulement, gratuites, accès libre, dans Paris
df = df[df["amenity"] == "toilets"]
for col, valeurs_ok in [("fee", ["", "no", "non", "0", "false"]), ("access", ["", "yes"])]:
    if col in df:
        df = df[df[col].fillna("").str.lower().str.strip().isin(valeurs_ok)]
df = df.dropna(subset=["latitude", "longitude"])
df = df[df["latitude"].between(48.80, 48.92) & df["longitude"].between(2.20, 2.50)]

# 3. Code géo : points à moins de 15 m = même toilette (années anciennes d'abord)
df = df.sort_values("annee")
cos_lat = math.cos(math.radians(48.86))
centres, codes = [], []
for lat, lon in zip(df["latitude"], df["longitude"]):
    for k, (clat, clon) in enumerate(centres):
        if math.hypot((lat - clat) * 111000, (lon - clon) * 111000 * cos_lat) < DISTANCE_M:
            break
    else:
        centres.append((lat, lon))
        k = len(centres) - 1
    codes.append(f"G{k + 1:05d}")
df["geo_code"] = codes

coords = df.groupby("geo_code")[["latitude", "longitude"]].mean()

# 4. Code IRIS : polygone du geojson qui contient la toilette
def dans_anneau(x, y, anneau):
    dedans = False
    xj, yj = anneau[-1][:2]
    for xi, yi, *_ in anneau:
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            dedans = not dedans
        xj, yj = xi, yi
    return dedans

with open(IRIS_FICHIER, encoding="utf-8") as f:
    features = json.load(f)["features"]

iris = []   # (code, contour, boîte englobante)
for i, feat in enumerate(features):
    props = feat["properties"] or {}
    code = next((str(v) for k, v in props.items()
                 if k.lower() in ["code_iris", "dcomiris", "codeiris", "iris", "id"]),
                f"IRIS_{i + 1:04d}")
    geom = feat["geometry"]
    polys = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
    for poly in polys:
        xs, ys = zip(*[p[:2] for p in poly[0]])
        iris.append((code, poly[0], (min(xs), min(ys), max(xs), max(ys))))

def trouver_iris(ligne):
    x, y = ligne["longitude"], ligne["latitude"]
    for code, contour, (x0, y0, x1, y1) in iris:
        if x0 <= x <= x1 and y0 <= y <= y1 and dans_anneau(x, y, contour):
            return code
    return None

coords["code_iris"] = coords.apply(trouver_iris, axis=1)

# 5. Panel : une colonne par année (1 = présente, 0 = absente)
annees = pd.crosstab(df["geo_code"], df["annee"]).clip(upper=1)
annees.columns = [str(a) for a in annees.columns]
resultat = coords.join(annees).reset_index()
resultat = resultat[["geo_code", "code_iris", "latitude", "longitude"] + list(annees.columns)]

# 6. Sorties CSV et GeoJSON
resultat.to_csv(SORTIE + "/toilettes_paris.csv", index=False)

features_sortie = [{
    "type": "Feature",
    "properties": {k: v for k, v in l.items() if k not in ["latitude", "longitude"]},
    "geometry": {"type": "Point", "coordinates": [l["longitude"], l["latitude"]]},
} for l in resultat.to_dict("records")]
with open(SORTIE + "/toilettes_paris.geojson", "w", encoding="utf-8") as f:
    json.dump({"type": "FeatureCollection", "features": features_sortie},
              f, ensure_ascii=False, default=int)

print(len(resultat), "toilettes,", len(annees.columns), "années")
