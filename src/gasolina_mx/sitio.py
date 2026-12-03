"""JSON compactos para la página estática."""

from __future__ import annotations

import json
import math
from pathlib import Path

import pandas as pd

from . import config


def _limpio(valor):
    if valor is None or (isinstance(valor, float) and math.isnan(valor)) or valor is pd.NA:
        return None
    if hasattr(valor, "item"):  # numpy -> python
        valor = valor.item()
    if isinstance(valor, float):
        return round(valor, 4)
    return valor


def _tabla(df: pd.DataFrame) -> dict:
    """Formato columnar {columnas, filas}: pesa menos que una lista de dicts."""
    df = df.copy()
    for c in df.columns:
        if (
            str(df[c].dtype).startswith(("datetime", "date"))
            or df[c].map(type).eq(type(pd.Timestamp(0).date())).any()
        ):
            df[c] = df[c].astype(str)
    return {
        "columnas": list(df.columns),
        "filas": [[_limpio(v) for v in fila] for fila in df.itertuples(index=False)],
    }


def _escribir(ruta: Path, datos) -> None:
    ruta.write_text(json.dumps(datos, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def escribir_datos(
    destino: Path,
    resumen: dict,
    tablas: dict[str, pd.DataFrame],
    precios: pd.DataFrame,
    estaciones: pd.DataFrame,
    pronostico: dict,
) -> None:
    destino.mkdir(parents=True, exist_ok=True)

    # Estaciones de la última foto, una fila con los tres precios.
    ultima = precios[precios["fecha"] == precios["fecha"].max()]
    anchos = ultima.pivot(index="place_id", columns="producto", values="precio")
    anchos = anchos.reindex(columns=list(config.PRODUCTOS))
    tabla = estaciones.merge(anchos, left_on="place_id", right_index=True, how="inner")
    tabla = tabla.assign(lat=tabla["lat"].round(5), lon=tabla["lon"].round(5))
    _escribir(
        destino / "estaciones.json",
        _tabla(tabla[["place_id", "nombre", "cre_id", "lat", "lon", "cvegeo", *config.PRODUCTOS]]),
    )
    municipios = estaciones.drop_duplicates("cvegeo").set_index("cvegeo")
    _escribir(
        destino / "municipios_nombres.json",
        {cvegeo: [fila.municipio, fila.estado] for cvegeo, fila in municipios.iterrows()},
    )

    _escribir(
        destino / "resumen.json",
        {
            **resumen,
            "topes": config.TOPES,
            "nacional": _tabla(tablas["nacional"]),
        },
    )
    for nombre in ["por_estado", "por_municipio", "por_razon_social", "serie", "reincidencia"]:
        _escribir(destino / f"{nombre}.json", _tabla(tablas[nombre]))
    _escribir(destino / "prediccion.json", json.loads(json.dumps(pronostico, default=str)))
