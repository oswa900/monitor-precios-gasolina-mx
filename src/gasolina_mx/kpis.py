"""Corre las consultas de `sql/` en DuckDB sobre las tablas ya validadas."""

from __future__ import annotations

from importlib.resources import files

import duckdb
import pandas as pd

from . import config

CONSULTAS = ["nacional", "por_estado", "por_municipio", "por_razon_social", "serie"]
DIAS_REINCIDENCIA = 7


def _sql(nombre: str) -> str:
    return files("gasolina_mx").joinpath(f"sql/{nombre}.sql").read_text(encoding="utf-8")


def calcular(
    precios: pd.DataFrame, estaciones: pd.DataFrame, municipios: pd.DataFrame
) -> dict[str, pd.DataFrame]:
    topes = pd.DataFrame({"producto": list(config.TOPES), "tope": list(config.TOPES.values())})
    parametros = {
        "por_municipio": {"min_ranking": config.MIN_ESTACIONES_RANKING},
        "por_razon_social": {"min_razon": config.MIN_ESTACIONES_RAZON_SOCIAL},
    }
    con = duckdb.connect()
    try:
        for nombre, df in {
            "precios": precios,
            "estaciones": estaciones,
            "municipios": municipios,
            "topes": topes,
        }.items():
            con.register(nombre, df)
        con.execute(_sql("vistas"))
        tablas = {c: con.execute(_sql(c), parametros.get(c, {})).df() for c in CONSULTAS}

        fechas = precios["fecha"].nunique()
        tablas["reincidencia"] = (
            con.execute(_sql("reincidencia"), {"dias": DIAS_REINCIDENCIA}).df()
            if fechas >= DIAS_REINCIDENCIA
            else pd.DataFrame()
        )
    finally:
        con.close()
    return tablas


def verificar_con_pandas(precios: pd.DataFrame, nacional: pd.DataFrame) -> dict:
    """Recalcula el % arriba del tope y la mediana con pandas y lo compara con DuckDB."""
    ultima = precios[precios["fecha"] == precios["fecha"].max()]
    resultado = {}
    for producto, grupo in ultima.groupby("producto"):
        fila = nacional.set_index("producto").loc[producto]
        tope = config.TOPES.get(producto)
        pct = round(100.0 * (grupo["precio"] > tope).mean(), 2) if tope else None
        resultado[producto] = {
            "pct_arriba_pandas": pct,
            "pct_arriba_sql": None if pd.isna(fila["pct_arriba"]) else float(fila["pct_arriba"]),
            "mediana_pandas": round(float(grupo["precio"].median()), 2),
            "mediana_sql": float(fila["mediana"]),
            "estaciones_pandas": len(grupo),
            "estaciones_sql": int(fila["estaciones"]),
        }
        r = resultado[producto]
        r["coinciden"] = (
            r["pct_arriba_pandas"] == r["pct_arriba_sql"]
            and r["mediana_pandas"] == r["mediana_sql"]
            and r["estaciones_pandas"] == r["estaciones_sql"]
        )
    return resultado
