"""Reglas de validación. Cada fila leída termina en un solo lugar:

    leídas = válidas + rechazadas + duplicados idénticos descartados

Las rechazadas conservan sus valores originales y el motivo.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from . import config

MOTIVOS_PRECIO = {
    "id_invalido": "place_id vacío o no numérico",
    "producto_desconocido": "tipo de combustible distinto de regular, premium o diésel",
    "precio_no_numerico": "el precio no es un número",
    "duplicado_en_conflicto": "la misma estación y combustible aparecen con precios distintos",
    "fuera_de_rango": f"precio fuera de {config.PRECIO_MIN:.0f}–{config.PRECIO_MAX:.0f} $/L",
    "estacion_sin_ubicacion": "la estación no tiene ubicación válida en el catálogo",
}

MOTIVOS_ESTACION = {
    "id_invalido": "place_id vacío o no numérico",
    "id_duplicado": "el mismo place_id aparece más de una vez en el catálogo",
    "coordenadas_vacias": "sin coordenadas o con coordenadas en 0",
    "fuera_de_caja": "coordenadas fuera de la caja que contiene a México",
    "fuera_de_mexico": f"a más de {config.DISTANCIA_MAX_CERCANO_M} m de cualquier municipio",
}


@dataclass
class Resultado:
    validas: pd.DataFrame
    rechazadas: pd.DataFrame
    leidas: int
    duplicados_descartados: int = 0
    por_motivo: dict[str, int] = field(default_factory=dict)

    def cuadra(self) -> bool:
        return self.leidas == len(self.validas) + len(self.rechazadas) + self.duplicados_descartados


def _separar(df: pd.DataFrame, mascara: pd.Series, motivo: str, rechazos: list) -> pd.DataFrame:
    if mascara.any():
        rechazos.append(df[mascara].assign(motivo=motivo))
    return df[~mascara]


def _resultado(validas, rechazos, leidas, descartados, columnas) -> Resultado:
    rechazadas = (
        pd.concat(rechazos, ignore_index=True)
        if rechazos
        else pd.DataFrame(columns=[*columnas, "motivo"])
    )
    por_motivo = rechazadas["motivo"].value_counts().to_dict() if len(rechazadas) else {}
    r = Resultado(validas.reset_index(drop=True), rechazadas, leidas, descartados, por_motivo)
    assert r.cuadra(), "el conteo de filas no cuadra"
    return r


def validar_precios(precios: pd.DataFrame) -> Resultado:
    """Entrada: salida de `parseo.leer_precios`. Salida válida: place_id, producto, precio."""
    leidas = len(precios)
    rechazos: list[pd.DataFrame] = []
    df = precios.copy()

    df = _separar(df, ~df["place_id"].fillna("").str.fullmatch(r"\d+"), "id_invalido", rechazos)
    df = _separar(df, ~df["producto"].isin(config.PRODUCTOS), "producto_desconocido", rechazos)
    df = df.assign(precio=pd.to_numeric(df["precio_texto"], errors="coerce"))
    df = _separar(df, df["precio"].isna(), "precio_no_numerico", rechazos)

    # Duplicados: si los valores coinciden se conserva uno; si no, no hay forma de saber
    # cuál es el vigente y se rechazan todos.
    clave = ["place_id", "producto"]
    distintos = df.groupby(clave)["precio"].transform("nunique")
    df = _separar(df, distintos > 1, "duplicado_en_conflicto", rechazos)
    antes = len(df)
    df = df.drop_duplicates(clave)
    descartados = antes - len(df)

    fuera = (df["precio"] < config.PRECIO_MIN) | (df["precio"] > config.PRECIO_MAX)
    df = _separar(df, fuera, "fuera_de_rango", rechazos)

    validas = df.assign(place_id=df["place_id"].astype("int64"))[["place_id", "producto", "precio"]]
    validas["producto"] = validas["producto"].astype(str)
    return _resultado(validas, rechazos, leidas, descartados, list(precios.columns))


def validar_estaciones(estaciones: pd.DataFrame) -> Resultado:
    """Entrada: salida de `parseo.leer_estaciones`. Salida válida con lon/lat numéricos."""
    leidas = len(estaciones)
    rechazos: list[pd.DataFrame] = []
    df = estaciones.copy()

    df = _separar(df, ~df["place_id"].fillna("").str.fullmatch(r"\d+"), "id_invalido", rechazos)
    df = _separar(df, df["place_id"].duplicated(keep=False), "id_duplicado", rechazos)
    df = df.assign(
        lon=pd.to_numeric(df["lon_texto"], errors="coerce"),
        lat=pd.to_numeric(df["lat_texto"], errors="coerce"),
    )
    vacias = df["lon"].isna() | df["lat"].isna() | (df["lon"] == 0) | (df["lat"] == 0)
    df = _separar(df, vacias, "coordenadas_vacias", rechazos)
    lon_min, lat_min, lon_max, lat_max = config.CAJA_MEXICO
    fuera = ~df["lon"].between(lon_min, lon_max) | ~df["lat"].between(lat_min, lat_max)
    df = _separar(df, fuera, "fuera_de_caja", rechazos)

    validas = df.assign(
        place_id=df["place_id"].astype("int64"),
        nombre=df["nombre"].fillna("").str.strip(),
        cre_id=df["cre_id"].fillna("").str.strip(),
    )[["place_id", "nombre", "cre_id", "lon", "lat"]]
    return _resultado(validas, rechazos, leidas, 0, list(estaciones.columns))
