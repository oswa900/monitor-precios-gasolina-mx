"""Asigna cada estación a su municipio con punto-en-polígono (límites del INEGI)."""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import pandas as pd

from . import config
from .validacion import Resultado

COLUMNAS_MUNICIPIO = ["cvegeo", "cve_ent", "municipio", "estado", "poblacion"]


def cargar_municipios(cache: Path) -> gpd.GeoDataFrame:
    from .descarga import descargar_geometria

    municipios = gpd.read_parquet(descargar_geometria(cache))
    fuente = cache / "municipios_fuente.txt"
    if fuente.exists():
        municipios.attrs["fuente"] = fuente.read_text(encoding="utf-8").strip()
    return municipios


def asignar_municipio(estaciones: pd.DataFrame, municipios: gpd.GeoDataFrame) -> Resultado:
    """Entrada: estaciones válidas (place_id, nombre, cre_id, lon, lat).

    Salida válida: las mismas columnas más cvegeo, cve_ent, municipio, estado, poblacion,
    `metodo` ('dentro' o 'cercano') y `distancia_m` (0 si está dentro).
    """
    puntos = gpd.GeoDataFrame(
        estaciones,
        geometry=gpd.points_from_xy(estaciones["lon"], estaciones["lat"]),
        crs="EPSG:4326",
    )
    poligonos = municipios[[*COLUMNAS_MUNICIPIO, "geometry"]].to_crs("EPSG:4326")

    dentro = gpd.sjoin(puntos, poligonos, how="left", predicate="within")
    # Un punto exactamente sobre el límite compartido puede caer en dos polígonos.
    dentro = dentro[~dentro.index.duplicated(keep="first")].drop(columns="index_right")
    asignadas = dentro[dentro["cvegeo"].notna()].assign(metodo="dentro", distancia_m=0.0)

    sin_poligono = puntos.loc[dentro.index[dentro["cvegeo"].isna()]]
    cercanas = pd.DataFrame()
    if len(sin_poligono):
        cercanas = gpd.sjoin_nearest(
            sin_poligono.to_crs(config.CRS_METRICO),
            poligonos.to_crs(config.CRS_METRICO),
            how="left",
            max_distance=config.DISTANCIA_MAX_CERCANO_M,
            distance_col="distancia_m",
        )
        cercanas = cercanas[~cercanas.index.duplicated(keep="first")].drop(columns="index_right")
        cercanas = cercanas.assign(metodo="cercano")

    rechazadas = pd.DataFrame(columns=[*estaciones.columns, "motivo"])
    if len(cercanas):
        lejos = cercanas["cvegeo"].isna()
        rechazadas = sin_poligono.loc[lejos[lejos].index, list(estaciones.columns)].assign(
            motivo="fuera_de_mexico"
        )
        cercanas = cercanas[~lejos]

    columnas = [*estaciones.columns, *COLUMNAS_MUNICIPIO, "metodo", "distancia_m"]
    validas = pd.concat(
        [
            pd.DataFrame(asignadas)[columnas],
            pd.DataFrame(cercanas)[columnas] if len(cercanas) else None,
        ],
        ignore_index=True,
    ).sort_values("place_id", ignore_index=True)
    validas["distancia_m"] = validas["distancia_m"].astype(float).round(1)

    por_motivo = {"fuera_de_mexico": len(rechazadas)} if len(rechazadas) else {}
    r = Resultado(validas, rechazadas.reset_index(drop=True), len(estaciones), 0, por_motivo)
    assert r.cuadra(), "el conteo de estaciones no cuadra"
    return r
