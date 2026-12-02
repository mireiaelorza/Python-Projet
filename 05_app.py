import math, webbrowser
import pandas as pd
import folium
from geopy.geocoders import Nominatim

# 1. Charger et nettoyer : gratuit (fee vide ou "no") et coordonnées présentes
df = pd.read_csv("data/data_rawdata/toilettes_paris_csv/toilettes_paris_2026.csv")
df = df[df["fee"].fillna("").str.lower().str.strip().isin(["", "no", "non"])]
for c in ["latitude", "longitude"]:
    df[c] = pd.to_numeric(df[c], errors="coerce")
df = df.dropna(subset=["latitude", "longitude"])

# 2. Adresse de l'utilisateur
adresse = input("Entrez votre adresse : ")
loc = Nominatim(user_agent="toilettes_paris").geocode(adresse + ", Paris, France")
if loc is None:
    raise SystemExit("Adresse introuvable.")
lat0, lon0 = loc.latitude, loc.longitude

# 3. Distance approchée en mètres (suffisante à l'échelle de Paris)
cos_lat = math.cos(math.radians(lat0))
df["distance"] = ((df["latitude"] - lat0) ** 2
                  + ((df["longitude"] - lon0) * cos_lat) ** 2) ** 0.5 * 111000

# 4. Toilette la plus proche
t = df.loc[df["distance"].idxmin()]
print(f"\nToilette gratuite la plus proche : {round(t['distance'])} m")
print("Opérateur :", t.get("operator"))

# 5. Carte
carte = folium.Map(location=(lat0, lon0), zoom_start=16)
folium.Marker((lat0, lon0), popup="Votre position", icon=folium.Icon(color="blue")).add_to(carte)
folium.Marker((t["latitude"], t["longitude"]), popup="Toilettes gratuites les plus proches",
              icon=folium.Icon(color="green")).add_to(carte)
carte.save("carte_toilettes.html")
webbrowser.open("carte_toilettes.html")

import math, webbrowser
import pandas as pd
import folium
from geopy.geocoders import Nominatim
from IPython.display import display

# 1. Charger et nettoyer : gratuit (fee vide ou "no") et coordonnées présentes
df = pd.read_csv("data/data_rawdata/toilettes_paris_csv/toilettes_paris_2026.csv")
df = df[df["fee"].fillna("").str.lower().str.strip().isin(["", "no", "non"])]
for c in ["latitude", "longitude"]:
    df[c] = pd.to_numeric(df[c], errors="coerce")
df = df.dropna(subset=["latitude", "longitude"])

# 2. Adresse de l'utilisateur
adresse = input("Entrez votre adresse : ")

# Création d'un géocodeur avec le service Nominatim(basé sur OpenStreetMap)
loc = Nominatim(user_agent="toilettes_paris").geocode(adresse + ", Paris, France")
if loc is None:
    raise SystemExit("Adresse introuvable.")
lat0, lon0 = loc.latitude, loc.longitude

# 3. Distance approchée en mètres (suffisante à l'échelle de Paris)
cos_lat = math.cos(math.radians(lat0))
df["distance"] = ((df["latitude"] - lat0) ** 2
                  + ((df["longitude"] - lon0) * cos_lat) ** 2) ** 0.5 * 111000

# 4. Toilette la plus proche
t = df.loc[df["distance"].idxmin()] # idxmin() renvoie l'index de la toilette la plus proche.
print(f"\nToilette gratuite la plus proche : {round(t['distance'])} m") # Affichage de la distance arrondie au mètre près.

# 5. Carte
carte = folium.Map(location=(lat0, lon0), zoom_start=16) #Création d'une carte centrée sur la position de l'utilisateur.
folium.Marker((lat0, lon0), popup="Votre position", icon=folium.Icon(color="blue")).add_to(carte) # Ajout d'un marqueur bleu indiquant la position de l'utilisateur.
folium.Marker((t["latitude"], t["longitude"]), popup="Toilettes gratuites les plus proches", icon=folium.Icon(color="green")).add_to(carte) # Ajout d'un marqueur vert indiquant les toilettes gratuites les plus proches de l'utilisateur

# Affichage de la carte interactive.
display(carte)
