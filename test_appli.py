#pip install customtkinter tkintermapview pandas geopy
import customtkinter as ctk
import tkintermapview
import pandas as pd
from geopy.geocoders import Nominatim
from geopy.distance import geodesic
from tkinter import messagebox
from pathlib import Path

# -----------------------------
# 1. CHARGEMENT DES DONNÉES
# -----------------------------

CSV_PATH = Path("data/data_rawdata/toilettes_paris_csv/toilettes_paris_2026.csv")

df = pd.read_csv(CSV_PATH)

# Conversion des coordonnées
df["latitude"] = pd.to_numeric(df["latitude"], errors="coerce")
df["longitude"] = pd.to_numeric(df["longitude"], errors="coerce")

# Suppression des toilettes payantes
def toilettes_payantes(fee):
    if pd.isna(fee):
        return False

    fee = str(fee).strip().lower()

    if fee in ["yes", "oui"]:
        return True

    if any(char.isdigit() for char in fee):
        return True

    return fee not in ["no", "non", ""]

df = df[~df["fee"].apply(toilettes_payantes)]

# Suppression des coordonnées manquantes
df = df.dropna(subset=["latitude", "longitude"])

# -----------------------------
# 2. FONCTION DE RECHERCHE
# -----------------------------

def rechercher_toilettes():

    adresse = entree_adresse.get().strip()

    if not adresse:
        messagebox.showwarning("Attention", "Entre une adresse.")
        return

    bouton.configure(state="disabled", text="Recherche...")
    fenetre.update_idletasks()

    try:
        geolocator = Nominatim(
            user_agent="application_toilettes_paris"
        )

        location = geolocator.geocode(
            adresse + ", Paris, France",
            timeout=15
        )

        if location is None:
            messagebox.showerror(
                "Erreur",
                "Adresse introuvable."
            )
            return

        position_utilisateur = (
            location.latitude,
            location.longitude
        )

        # Calcul des distances
        df["distance"] = df.apply(
            lambda row: geodesic(
                position_utilisateur,
                (row["latitude"], row["longitude"])
            ).meters,
            axis=1
        )

        # Toilette la plus proche
        toilette = df.loc[df["distance"].idxmin()]

        position_toilette = (
            toilette["latitude"],
            toilette["longitude"]
        )

        distance = round(toilette["distance"])

        # Mise à jour de la carte
        carte.set_position(
            location.latitude,
            location.longitude
        )

        carte.set_zoom(16)

        carte.delete_all_marker()
        carte.delete_all_path()

        # Marqueur utilisateur
        carte.set_marker(
            location.latitude,
            location.longitude,
            text="Votre position"
        )

        # Marqueur toilettes
        carte.set_marker(
            toilette["latitude"],
            toilette["longitude"],
            text="Toilettes gratuites"
        )

        # Ligne entre les deux positions
        carte.set_path([
            position_utilisateur,
            position_toilette
        ])

        # Résultat
        operateur = toilette.get("operator", "Non renseigné")

        resultat.configure(
            text=(
                f"Toilettes gratuites les plus proches\n\n"
                f"Distance : {distance} mètres\n"
                f"Opérateur : {operateur}\n"
                f"ID OSM : {toilette['osm_id']}\n\n"
                f"Le trait représente une ligne droite."
            )
        )

    except Exception as erreur:
        messagebox.showerror(
            "Erreur",
            str(erreur)
        )

    finally:
        bouton.configure(
            state="normal",
            text="Trouver les toilettes"
        )


# -----------------------------
# 3. CRÉATION DE L'INTERFACE
# -----------------------------

ctk.set_appearance_mode("light")
ctk.set_default_color_theme("blue")

fenetre = ctk.CTk()

fenetre.title("Toilettes publiques Paris")
fenetre.geometry("1100x700")

# Partie gauche
gauche = ctk.CTkFrame(
    fenetre,
    width=300
)

gauche.pack(
    side="left",
    fill="y",
    padx=10,
    pady=10
)

gauche.pack_propagate(False)

titre = ctk.CTkLabel(
    gauche,
    text="🚻 Toilettes Paris",
    font=("Arial", 24, "bold")
)

titre.pack(pady=30)

description = ctk.CTkLabel(
    gauche,
    text="Trouve les toilettes gratuites\nles plus proches de ton adresse."
)

description.pack(pady=10)

entree_adresse = ctk.CTkEntry(
    gauche,
    placeholder_text="Entre ton adresse...",
    width=250,
    height=40
)

entree_adresse.pack(pady=20)

bouton = ctk.CTkButton(
    gauche,
    text="Trouver les toilettes",
    width=250,
    height=40,
    command=rechercher_toilettes
)

bouton.pack(pady=10)

resultat = ctk.CTkLabel(
    gauche,
    text="Les résultats apparaîtront ici.",
    wraplength=250,
    justify="left"
)

resultat.pack(pady=30)

# Partie droite : carte
carte = tkintermapview.TkinterMapView(
    fenetre,
    width=800,
    height=700,
    corner_radius=10
)

carte.pack(
    side="right",
    fill="both",
    expand=True,
    padx=10,
    pady=10
)

# Position initiale : Paris
carte.set_position(48.8566, 2.3522)
carte.set_zoom(12)

# -----------------------------
# 4. LANCEMENT
# -----------------------------

fenetre.mainloop()
