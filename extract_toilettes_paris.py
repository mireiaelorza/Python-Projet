
import os
import time
import json
import getpass
import requests
import pandas as pd
import s3fs

from datetime import datetime

# ============================================================
# 1. PARAMÈTRES
# ============================================================

ANNEES = range(2013, 2027)

DOSSIER_SORTIE = "/home/onyxia/work/resultats_toilettes_paris"

SERVERS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
]

# Attente exponentielle - erreur 520 fréquente avec l'API (API déjà utilisé) = doubler le temps d'attente est conseillé pour relancer
ATTENTE_INITIALE = 30       # secondes
ATTENTE_MAXIMALE = 600      # 10 minutes
NOMBRE_TENTATIVES = 4       # par serveur

# Pause entre deux années
PAUSE_ENTRE_ANNEES = 600    # 10 minutes

os.makedirs(DOSSIER_SORTIE, exist_ok=True)

session = requests.Session()
session.headers.update({
    "User-Agent": "ParisToilettesHistory/1.0 (contact: mireia.elorza@gmail.com)",
    "Accept": "application/json",
})

# ============================================================
# 2. CONNEXION S3 (Onyxia personnel) 
# ============================================================

print("Connexion à l'espace de stockage S3")

access_key = os.environ.get("AWS_ACCESS_KEY_ID")
secret_key = os.environ.get("AWS_SECRET_ACCESS_KEY")
session_token = os.environ.get("AWS_SESSION_TOKEN")

if not access_key:
    access_key = getpass.getpass("Access key : ")

if not secret_key:
    secret_key = getpass.getpass("Secret key : ")

if not session_token:
    session_token = getpass.getpass("Session token : ")

fs = s3fs.S3FileSystem(
    key=access_key,
    secret=secret_key,
    token=session_token,
    client_kwargs={
        "endpoint_url": "https://minio-simple.lab.groupe-genes.fr",
        "region_name": "us-east-1"
    }
)

buckets = fs.ls("")

if not buckets:
    raise RuntimeError("Aucun bucket disponible sur S3.")

print("\nBuckets disponibles :")
for i, bucket in enumerate(buckets):
    print(f"{i + 1}. {bucket}")

choix = int(input("\nNuméro du bucket à utiliser : ")) - 1
BUCKET = buckets[choix].strip("/")

DOSSIER_S3 = f"{BUCKET}/toilettes_publiques_paris"

fs.makedirs(DOSSIER_S3, exist_ok=True)

print(f"\nLes fichiers seront envoyés dans : {DOSSIER_S3}")

# ============================================================
# 3. REQUÊTE OVERPASS AVEC BACKOFF EXPONENTIEL
# ============================================================

def recuperer_donnees(annee):

    date = f"{annee}-01-01T00:00:00Z"

    query = f"""
    [out:json][timeout:300][date:"{date}"];
    rel(7444);
    map_to_area;
    nwr["amenity"="toilets"](area);
    out center;
    """

    for serveur in SERVERS:

        print(f"\nServeur testé : {serveur}")

        for tentative in range(NOMBRE_TENTATIVES):

            try:
                print(
                    f"Tentative {tentative + 1}/{NOMBRE_TENTATIVES}"
                )

                response = session.post(
                    serveur,
                    data={"data": query},
                    timeout=(30, 660)
                )

                response.raise_for_status()

                donnees = response.json()

                if "remark" in donnees:
                    raise RuntimeError(
                        f"Erreur Overpass : {donnees['remark']}"
                    )

                if "elements" not in donnees:
                    raise RuntimeError(
                        "La réponse ne contient pas de liste elements."
                    )

                print(
                    f"Succès : {len(donnees['elements'])} éléments récupérés."
                )

                return donnees["elements"]

            except Exception as erreur:

                print(f"Échec : {erreur}")

                if tentative < NOMBRE_TENTATIVES - 1:
                    attente = min(
                        ATTENTE_INITIALE * (2 ** tentative),
                        ATTENTE_MAXIMALE
                    )

                    print(
                        f"Nouvel essai dans {attente} secondes..."
                    )
                    time.sleep(attente)

                else:
                    print(
                        "Nombre maximal de tentatives atteint "
                        "pour ce serveur."
                    )

        print("Passage au serveur suivant.")

    print(f"ÉCHEC : impossible de récupérer l'année {annee}.")
    return None

# ============================================================
# 4. EXTRACTION DES COORDONNÉES
# ============================================================

def obtenir_coordonnees(element):

    if element["type"] == "node":
        return element["lon"], element["lat"]

    if "center" in element:
        return (
            element["center"]["lon"],
            element["center"]["lat"]
        )

    return None, None

# ============================================================
# 5. SAUVEGARDE CSV ET GEOJSON
# ============================================================

def sauvegarder_fichiers(annee, elements):

    lignes = []
    features = []

    for element in elements:

        lon, lat = obtenir_coordonnees(element)

        if lon is None or lat is None:
            continue

        tags = element.get("tags", {})

        ligne = {
            "annee": annee,
            "osm_id": element["id"],
            "type": element["type"],
            "longitude": lon,
            "latitude": lat,
        }

        ligne.update(tags)
        lignes.append(ligne)

        feature = {
            "type": "Feature",
            "geometry": {
                "type": "Point",
                "coordinates": [lon, lat]
            },
            "properties": {
                "annee": annee,
                "osm_id": element["id"],
                "type": element["type"],
                **tags
            }
        }

        features.append(feature)

    # CSV
    df = pd.DataFrame(lignes)

    chemin_csv = os.path.join(
        DOSSIER_SORTIE,
        f"toilettes_paris_{annee}.csv"
    )

    df.to_csv(chemin_csv, index=False, encoding="utf-8")

    # GeoJSON
    geojson = {
        "type": "FeatureCollection",
        "features": features
    }

    chemin_geojson = os.path.join(
        DOSSIER_SORTIE,
        f"toilettes_paris_{annee}.geojson"
    )

    with open(chemin_geojson, "w", encoding="utf-8") as fichier:
        json.dump(geojson, fichier, ensure_ascii=False)

    print(f"{annee} : {len(df)} toilettes sauvegardées.")

    return df, chemin_csv, chemin_geojson

# ============================================================
# 6. ENVOI DES FICHIERS SUR S3
# ============================================================

def envoyer_sur_s3(chemin_local):

    nom_fichier = os.path.basename(chemin_local)
    chemin_distant = f"{DOSSIER_S3}/{nom_fichier}"

    fs.put(chemin_local, chemin_distant)

    print(f"Envoyé sur S3 : {chemin_distant}")

# ============================================================
# 7. EXTRACTION DE TOUTES LES ANNÉES
# ============================================================

resultats_evolution = []

for annee in ANNEES:

    print("\n" + "=" * 60)
    print(f"EXTRACTION DE L'ANNÉE {annee}")
    print("=" * 60)

    elements = recuperer_donnees(annee)

    if elements is None:
        print(f"Année {annee} ignorée après les échecs.")
    else:

        df, chemin_csv, chemin_geojson = sauvegarder_fichiers(
            annee,
            elements
        )

        # Sauvegarde locale et envoi S3
        envoyer_sur_s3(chemin_csv)
        envoyer_sur_s3(chemin_geojson)

        resultats_evolution.append({
            "annee": annee,
            "nombre_toilettes": len(df)
        })

    if annee != list(ANNEES)[-1]:
        print("\nPause de 10 minutes avant l'année suivante...")
        time.sleep(PAUSE_ENTRE_ANNEES)

# ============================================================
# 8. FICHIER D'ÉVOLUTION
# ============================================================

df_evolution = pd.DataFrame(resultats_evolution)

chemin_evolution = os.path.join(
    DOSSIER_SORTIE,
    "evolution_toilettes_paris_2013_2026.csv"
)

df_evolution.to_csv(
    chemin_evolution,
    index=False,
    encoding="utf-8"
)

envoyer_sur_s3(chemin_evolution)

print("\n" + "=" * 60)
print("EXTRACTION TERMINÉE")
print("=" * 60)

print(df_evolution)
print(f"\nFichiers locaux : {DOSSIER_SORTIE}")
print(f"Fichiers S3 : {DOSSIER_S3}")
