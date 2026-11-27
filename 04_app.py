import pandas as pd
import folium
from geopy.geocoders import Nominatim
from geopy.distance import geodesic
import webbrowser

# 1. Charger les données
df = pd.read_csv(
    "data/data_rawdata/toilettes_paris_csv/toilettes_paris_2026.csv"
)

# 2. Nettoyer les toilettes payantes
def est_gratuit(fee):
    fee = str(fee).strip().lower().replace(",", ".")

    if fee in ["yes", "oui"]:
        return False

    # Supprimer les montants (ex : 0.50, 1€, 2 euros)
    if any(char.isdigit() for char in fee):
        return False

    return fee in ["no", "non", "", "nan", "none"]

df = df[df["fee"].apply(est_gratuit)].copy()

# 3. Supprimer les coordonnées manquantes
df["latitude"] = pd.to_numeric(df["latitude"], errors="coerce")
df["longitude"] = pd.to_numeric(df["longitude"], errors="coerce")
df = df.dropna(subset=["latitude", "longitude"])

# 4. Demander l'adresse de l'utilisateur
adresse = input("Entrez votre adresse : ")

geolocator = Nominatim(user_agent="toilettes_paris")
location = geolocator.geocode(adresse + ", Paris, France")

if location is None:
    print("Adresse introuvable.")
    exit()

user_position = (location.latitude, location.longitude)

# 5. Calculer la distance pour chaque toilette
df["distance"] = df.apply(
    lambda row: geodesic(
        user_position,
        (row["latitude"], row["longitude"])
    ).meters,
    axis=1
)

# 6. Trouver la toilette la plus proche
toilette = df.loc[df["distance"].idxmin()]

print("\nToilette gratuite la plus proche :")
print("Distance :", round(toilette["distance"]), "mètres")
print("Opérateur :", toilette["operator"])

# 7. Créer la carte
carte = folium.Map(
    location=user_position,
    zoom_start=16
)

# Position de l'utilisateur
folium.Marker(
    user_position,
    popup="Votre position",
    icon=folium.Icon(color="blue")
).add_to(carte)

# Position de la toilette
toilet_position = (
    toilette["latitude"],
    toilette["longitude"]
)

folium.Marker(
    toilet_position,
    popup="Toilettes gratuites les plus proches",
    icon=folium.Icon(color="green")
).add_to(carte)

# 8. Enregistrer et ouvrir la carte
carte.save("carte_toilettes.html")
webbrowser.open("carte_toilettes.html")
