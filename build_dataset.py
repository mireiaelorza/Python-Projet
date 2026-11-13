"""


Étape 1 : construit data/processed/iris_panel.gpkg (une ligne = un IRIS parisien).

Entrées (dans data/raw/) :
  avisquartier.xlsx    colonnes : Quartier | Sécurité | Marché | 15 min | (Score)
  toilettes.csv|xlsx   avec latitude/longitude (ou geo_point_2d de Paris Data)
  CONTOURS-IRIS.gpkg   IGN « Contours IRIS » (colonnes INSEE_COM, CODE_IRIS, NOM_IRIS, TYP_IRIS)
  controles.csv        OPTIONNEL : CODE_IRIS + variables INSEE (revenu, part_cadres, ...)
"""
import pathlib
import re
import unicodedata

import geopandas as gpd
import numpy as np
import pandas as pd
from sklearn.neighbors import BallTree

RAW = pathlib.Path("/Users/mireiaelorza/Desktop/DEPP/M1/S1/Python/projet/data_raw")
OUT = pathlib.Path("/Users/mireiaelorza/Desktop/DEPP/M1/S1/Python/projet/data_processed")
OUT.mkdir(parents=True, exist_ok=True)
AVIS_XLSX = RAW / "avis_quartier.xlsx"
TOILETTES = RAW / "toilettes.csv"          # ou .xlsx
# Livraison IGN : copier tout le dossier décompressé dans data/raw/ ; le fichier est cherché tout seul.
_cands = sorted(p for p in RAW.rglob("*")
                if p.suffix.lower() in (".gpkg", ".shp") and "IRIS" in p.name.upper()
                and "METADONNEES" not in str(p).upper())
_cands.sort(key=lambda p: not any(k in p.name.upper() for k in ("FXX", "FRA", "METRO")))  # métropole d'abord
IRIS_FILE = _cands[0] if _cands else RAW / "contours_iris.gpkg"
print("Fond IRIS utilisé :", IRIS_FILE)
CONTROLES = RAW / "controles.csv"


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[’'`\-]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def load_avis() -> pd.DataFrame:
    df = pd.read_excel(AVIS_XLSX).iloc[:, :4]
    df.columns = ["name", "col_securite", "col_marche", "col_15min"]
    df = df.dropna(subset=["name"])
    df["name"] = df["name"].astype(str).str.strip()
    for c in df.columns[1:]:
        df[c] = pd.to_numeric(df[c].astype(str).str.replace(",", ".", regex=False), errors="coerce")
    df["score"] = df[["col_securite", "col_marche", "col_15min"]].mean(axis=1)  # votre « Score »
    return df


def load_iris() -> gpd.GeoDataFrame:
    g = gpd.read_file(IRIS_FILE)
    g = g[g["INSEE_COM"].astype(str).str.startswith("751")].to_crs(2154).reset_index(drop=True)
    if g.empty:
        raise SystemExit(f"Aucun IRIS parisien (INSEE_COM 751xx) dans {IRIS_FILE} : "
                         "mauvais territoire ? Colonnes lues : " + ", ".join(gpd.read_file(IRIS_FILE, rows=1).columns))
    g = g.rename(columns={"NOM_IRIS": "nom_iris", "TYP_IRIS": "typ"})
    g["arr"] = g["CODE_IRIS"].str[3:5]                       # 751114107 -> "11"
    g["surface_km2"] = g.geometry.area / 1e6
    return g[["CODE_IRIS", "nom_iris", "typ", "arr", "surface_km2", "geometry"]]


def match_avis_to_iris(avis: pd.DataFrame, iris: gpd.GeoDataFrame) -> pd.DataFrame:
    g = iris[["CODE_IRIS", "nom_iris"]].copy()
    g["key"] = g["nom_iris"].map(norm)
    g["rk"] = g.sort_values("CODE_IRIS").groupby("key").cumcount() + 1   # homonymes : hypothèse
    a = avis.copy()
    a["rk"] = a["name"].str.extract(r"#(\d+)")[0].fillna(1).astype(int)
    a["key"] = a["name"].str.replace(r"\s*#\d+", "", regex=True).map(norm)
    m = a.merge(g[["CODE_IRIS", "key", "rk"]], on=["key", "rk"], how="left")

    n = m["name"].str.extract(r"\s(\d+)$")[0]
    ok = n.isna() | (m["CODE_IRIS"].str[-2:].astype("Int64") == n.astype("Int64"))
    print(f"Avis : {len(m)} lignes | sans code IRIS : {m['CODE_IRIS'].isna().sum()} | code incohérent : {(~ok).sum()}")
    print("À vérifier :", m.loc[m["CODE_IRIS"].isna() | ~ok, "name"].tolist())
    m = m[m["CODE_IRIS"].notna() & ok].drop_duplicates("CODE_IRIS")
    return m[["CODE_IRIS", "name", "col_securite", "col_marche", "col_15min", "score"]]


def _num(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s.astype(str).str.replace(",", ".", regex=False), errors="coerce")


def load_toilets() -> gpd.GeoDataFrame:
    df = pd.read_excel(TOILETTES) if TOILETTES.suffix == ".xlsx" else pd.read_csv(TOILETTES, sep=None, engine="python")
    low = {c.lower().strip(): c for c in df.columns}
    if "geo_point_2d" in low:                                # format Paris Data : "48.85, 2.35"
        ll = df[low["geo_point_2d"]].astype(str).str.split(",", expand=True)
        lat, lon = _num(ll[0]), _num(ll[1])
    else:
        lat = _num(df[next(low[k] for k in ("latitude", "lat", "y") if k in low)])
        lon = _num(df[next(low[k] for k in ("longitude", "lon", "lng", "long", "x") if k in low)])
    t = gpd.GeoDataFrame(geometry=gpd.points_from_xy(lon, lat), crs=4326)
    t = t[~(lat.isna() | lon.isna()).values].to_crs(2154)
    t = t[~t.geometry.apply(lambda p: (round(p.x), round(p.y))).duplicated()].reset_index(drop=True)
    print(f"Toilettes : {len(t)} points")
    return t


def add_toilet_features(iris: gpd.GeoDataFrame, toil: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    pts = iris.geometry.representative_point()
    cx = np.c_[pts.x, pts.y]
    tree = BallTree(np.c_[toil.geometry.x, toil.geometry.y])
    iris["dist_toilette_m"] = tree.query(cx, k=1)[0].ravel()
    for r in (300, 500):
        iris[f"n_toilettes_{r}m"] = tree.query_radius(cx, r=r, count_only=True)
    j = gpd.sjoin(toil[["geometry"]], iris[["geometry"]], predicate="within")
    iris["n_toilettes_iris"] = j.groupby("index_right").size().reindex(iris.index).fillna(0).astype(int)
    iris["dens_toilettes"] = iris["n_toilettes_iris"] / iris["surface_km2"]
    return iris


if __name__ == "__main__":
    iris = load_iris()
    toil = load_toilets()
    avis = match_avis_to_iris(load_avis(), iris)

    iris = add_toilet_features(iris, toil)
    iris = iris.merge(avis, on="CODE_IRIS", how="left")
    if CONTROLES.exists():
        ctrl = pd.read_csv(CONTROLES, dtype={"CODE_IRIS": str}, sep=None, engine="python")
        iris = iris.merge(ctrl, on="CODE_IRIS", how="left")
        print("Contrôles ajoutés :", [c for c in ctrl.columns if c != "CODE_IRIS"])

    iris.to_file(OUT / "iris_panel.gpkg", layer="iris", driver="GPKG")
    toil.to_file(OUT / "toilettes.gpkg", driver="GPKG")
    iris.drop(columns="geometry").to_csv(OUT / "iris_panel.csv", index=False, sep=";", decimal=",", encoding="utf-8-sig")
    print(f"OK : {len(iris)} IRIS, dont {iris['score'].notna().sum()} avec score AvisQuartier")
