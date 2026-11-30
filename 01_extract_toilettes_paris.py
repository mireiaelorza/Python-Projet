import time, json, requests, s3fs
import pandas as pd

ANNEES = range(2013, 2027)
SERVERS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
]
PAUSE = 600  # seconds between two years because the API needed it to extract without the error 502 to appeat

fs = s3fs.S3FileSystem(
    client_kwargs={"endpoint_url": "https://minio-simple.lab.groupe-genes.fr"}
) # onyxia environment
buckets = fs.ls("")
for i, b in enumerate(buckets):
    print(i + 1, b)
dossier = buckets[int(input("Bucket number: ")) - 1].strip("/") + "/toilettes_publiques_paris"
fs.makedirs(dossier, exist_ok=True)


def recuperer(annee):
    query = f"""[out:json][timeout:300][date:"{annee}-01-01T00:00:00Z"];
    rel(7444); map_to_area; nwr["amenity"="toilets"](area); out center;"""
    for serveur in SERVERS:
        for essai in range(4):
            try:
                r = requests.post(serveur, data={"data": query}, timeout=(30, 660),
                                  headers={"User-Agent": "ParisToilettesHistory/1.0"})
                r.raise_for_status()
                return r.json()["elements"]
            except Exception as e:
                print(f"{serveur} try {essai + 1} failed: {e}")
                time.sleep(min(30 * 2 ** essai, 600))
    return None


def sauvegarder(annee, elements):
    lignes = []
    for e in elements:
        c = e if e["type"] == "node" else e.get("center")
        if c:
            lignes.append({"annee": annee, "osm_id": e["id"], "type": e["type"],
                           "longitude": c["lon"], "latitude": c["lat"],
                           **e.get("tags", {})})
    df = pd.DataFrame(lignes)

    with fs.open(f"{dossier}/toilettes_paris_{annee}.csv", "w", encoding="utf-8") as f:
        df.to_csv(f, index=False)

    features = [{"type": "Feature",
                 "geometry": {"type": "Point", "coordinates": [l["longitude"], l["latitude"]]},
                 "properties": l} for l in lignes]
    with fs.open(f"{dossier}/toilettes_paris_{annee}.geojson", "w", encoding="utf-8") as f:
        json.dump({"type": "FeatureCollection", "features": features}, f, ensure_ascii=False)

    print(f"{annee}: {len(df)} toilets saved")


for annee in ANNEES:
    elements = recuperer(annee)
    if elements is None:
        print(f"{annee}: skipped after repeated failures")
    else:
        sauvegarder(annee, elements)
    if annee != ANNEES[-1]:
        time.sleep(PAUSE)
