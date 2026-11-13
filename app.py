"""
Étape 3 : plateforme interactive.   Lancer :  streamlit run app.py
Entrée : une adresse parisienne -> statistiques de son IRIS + carte.
"""
import branca.colormap as cm
import folium
import geopandas as gpd
import requests
import streamlit as st
from shapely.geometry import Point
from streamlit_folium import st_folium

st.set_page_config(page_title="Toilettes publiques & quartier", layout="wide")


@st.cache_data
def load():
    iris = gpd.read_file("data/processed/iris_panel.gpkg", layer="iris")
    toil = gpd.read_file("data/processed/toilettes.gpkg")
    return iris, toil


@st.cache_data
def iris_wgs84(_iris):
    g = _iris.to_crs(4326)
    g["geometry"] = g.geometry.simplify(0.00005)
    return g


@st.cache_data(show_spinner=False)
def geocode(q: str):
    r = requests.get("https://api-adresse.data.gouv.fr/search/",
                     params={"q": f"{q} Paris", "limit": 5}, timeout=15).json()
    feats = [f for f in r.get("features", []) if f["properties"].get("city") == "Paris"]
    if not feats:
        return None
    lon, lat = feats[0]["geometry"]["coordinates"]
    return lat, lon, feats[0]["properties"]["label"]


iris, toil = load()
habitat = iris[iris["typ"] == "H"]

st.title("Toilettes publiques et cadre de vie à Paris")
st.caption("Associations statistiques à l'échelle de l'IRIS. Le score est un indicateur de cadre de vie, pas une mesure du bonheur.")

addr = st.text_input("Adresse à Paris", placeholder="ex. 20 rue de la Folie Méricourt")
layer = st.sidebar.selectbox("Couche de fond", ["Aucune", "score", "col_securite", "col_marche", "col_15min",
                                                "n_toilettes_300m", "dist_toilette_m"])
radius = st.sidebar.slider("Rayon d'affichage des toilettes (m)", 200, 1000, 500, step=100)

center, hit, pt, label = [48.8566, 2.3522], None, None, None
if addr:
    geo = geocode(addr)
    if geo is None:
        st.warning("Adresse introuvable à Paris.")
    else:
        lat, lon, label = geo
        center = [lat, lon]
        pt = gpd.GeoSeries([Point(lon, lat)], crs=4326).to_crs(2154).iloc[0]
        found = iris[iris.contains(pt)]
        if found.empty:
            st.warning("Adresse hors des IRIS chargés.")
        else:
            hit = found.iloc[0]

if hit is not None:
    st.subheader(f"{label}  —  IRIS : {hit['nom_iris']} ({hit['CODE_IRIS']})")
    arr_ref = habitat[habitat["arr"] == hit["arr"]]
    cols = st.columns(4)
    items = [("Toilettes à moins de 300 m", "n_toilettes_300m", "{:.0f}"),
             ("Distance à la plus proche (m)", "dist_toilette_m", "{:.0f}"),
             ("Score cadre de vie", "score", "{:.1f}"),
             ("Sécurité (indicateur site)", "col_securite", "{:.1f}")]
    for col, (name, key, fmt) in zip(cols, items):
        v = hit[key]
        if v == v:  # pas NaN
            col.metric(name, fmt.format(v),
                       f"médiane Paris {fmt.format(habitat[key].median())} | arr. {fmt.format(arr_ref[key].median())}",
                       delta_color="off")
        else:
            col.metric(name, "n.d.")

m = folium.Map(location=center, zoom_start=15 if hit is not None else 12, tiles="cartodbpositron")

if layer != "Aucune":
    g = iris_wgs84(iris)[["nom_iris", layer, "geometry"]].dropna()
    cmap = cm.LinearColormap(["#fff5eb", "#fd8d3c", "#7f2704"], vmin=g[layer].quantile(0.02), vmax=g[layer].quantile(0.98),
                             caption=layer)
    folium.GeoJson(g, style_function=lambda f: {"fillColor": cmap(f["properties"][layer]), "color": "#999",
                                                "weight": 0.4, "fillOpacity": 0.55},
                   tooltip=folium.GeoJsonTooltip(fields=["nom_iris", layer])).add_to(m)
    cmap.add_to(m)

if hit is not None:
    folium.GeoJson(gpd.GeoDataFrame([hit]).set_crs(2154).to_crs(4326)[["geometry"]],
                   style_function=lambda _: {"color": "red", "weight": 3, "fillOpacity": 0.05}).add_to(m)
    near = toil[toil.distance(pt) <= radius].to_crs(4326)
    for p in near.geometry:
        folium.CircleMarker([p.y, p.x], radius=5, color="#1f77b4", fill=True, fill_opacity=0.9).add_to(m)
    folium.Circle(center, radius=300, color="#1f77b4", weight=1, fill=False).add_to(m)
    folium.Marker(center, tooltip=label, icon=folium.Icon(color="red")).add_to(m)
    st.caption(f"{len(near)} toilettes affichées dans un rayon de {radius} m (cercle fin : 300 m).")

st_folium(m, height=600, use_container_width=True, returned_objects=[])
