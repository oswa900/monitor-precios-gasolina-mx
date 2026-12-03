"""Captura diaria: guarda la foto de la CRE en el historial (la rama `datos`).

Estructura:
    manifiesto.csv                      una fila por captura guardada
    precios/AAAA/AAAA-MM-DD.parquet     precios tal como vienen (texto), una foto por día
    estaciones/AAAA-MM-DD.parquet       catálogo, solo cuando cambia

La fecha es la de Ciudad de México. Si se captura dos veces el mismo día, la segunda foto
reemplaza a la primera. Si el contenido no cambió desde la última captura, no se escribe nada.
"""

from __future__ import annotations

import csv
import hashlib
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from . import config, parseo
from .descarga import descargar_xml

ZONA = ZoneInfo("America/Mexico_City")
CAMPOS_MANIFIESTO = [
    "fecha",
    "captura_utc",
    "sha256_precios",
    "sha256_estaciones",
    "filas_precios",
    "estaciones_con_precio",
    "estaciones_catalogo",
    "archivo_precios",
    "archivo_estaciones",
]


@dataclass
class Captura:
    fecha: str
    captura_utc: str
    sha256_precios: str
    sha256_estaciones: str
    filas_precios: int
    estaciones_con_precio: int
    estaciones_catalogo: int
    archivo_precios: str
    archivo_estaciones: str


def _sha(contenido: bytes) -> str:
    return hashlib.sha256(contenido).hexdigest()


def leer_manifiesto(historial: Path) -> list[dict]:
    ruta = historial / "manifiesto.csv"
    if not ruta.exists():
        return []
    with ruta.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def capturar(
    historial: Path,
    ahora: datetime | None = None,
    precios_xml: bytes | None = None,
    estaciones_xml: bytes | None = None,
) -> Captura | None:
    """Descarga (o recibe) las dos fotos y las guarda. Devuelve None si nada cambió."""
    ahora = ahora or datetime.now(tz=ZONA)
    precios_xml = precios_xml if precios_xml is not None else descargar_xml(config.URL_PRECIOS)
    estaciones_xml = (
        estaciones_xml if estaciones_xml is not None else descargar_xml(config.URL_ESTACIONES)
    )
    sha_p, sha_e = _sha(precios_xml), _sha(estaciones_xml)

    manifiesto = leer_manifiesto(historial)
    anterior = manifiesto[-1] if manifiesto else None
    if anterior and anterior["sha256_precios"] == sha_p and anterior["sha256_estaciones"] == sha_e:
        return None

    fecha = ahora.astimezone(ZONA).date().isoformat()
    precios = parseo.leer_precios(precios_xml)
    archivo_p = f"precios/{fecha[:4]}/{fecha}.parquet"
    _escribir(precios, historial / archivo_p)

    # El catálogo cambia poco: se guarda solo si su contenido es distinto al último guardado.
    archivo_e = anterior["archivo_estaciones"] if anterior else ""
    if not anterior or anterior["sha256_estaciones"] != sha_e:
        archivo_e = f"estaciones/{fecha}.parquet"
        _escribir(parseo.leer_estaciones(estaciones_xml), historial / archivo_e)

    captura = Captura(
        fecha=fecha,
        captura_utc=ahora.astimezone(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%SZ"),
        sha256_precios=sha_p,
        sha256_estaciones=sha_e,
        filas_precios=len(precios),
        estaciones_con_precio=precios["place_id"].nunique(),
        estaciones_catalogo=len(parseo.leer_estaciones(estaciones_xml)),
        archivo_precios=archivo_p,
        archivo_estaciones=archivo_e,
    )
    # Una fila por fecha: una recaptura del mismo día reemplaza la fila anterior.
    filas = [f for f in manifiesto if f["fecha"] != fecha] + [asdict(captura)]
    _escribir_manifiesto(historial, filas)
    return captura


def _escribir(df: pd.DataFrame, ruta: Path) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(ruta, index=False, compression="zstd")


def _escribir_manifiesto(historial: Path, filas: list[dict]) -> None:
    historial.mkdir(parents=True, exist_ok=True)
    with (historial / "manifiesto.csv").open("w", encoding="utf-8", newline="") as f:
        escritor = csv.DictWriter(f, fieldnames=CAMPOS_MANIFIESTO, lineterminator="\n")
        escritor.writeheader()
        escritor.writerows(filas)


def leer_fotos(historial: Path) -> list[tuple[str, pd.DataFrame]]:
    """[(fecha, precios en texto)] en orden cronológico, según el manifiesto."""
    return [
        (f["fecha"], pd.read_parquet(historial / f["archivo_precios"]).astype("string"))
        for f in sorted(leer_manifiesto(historial), key=lambda f: f["fecha"])
    ]


def leer_catalogo_vigente(historial: Path) -> pd.DataFrame:
    manifiesto = leer_manifiesto(historial)
    if not manifiesto:
        raise FileNotFoundError(f"{historial} no tiene capturas")
    ultimo = max(manifiesto, key=lambda f: f["fecha"])
    return pd.read_parquet(historial / ultimo["archivo_estaciones"]).astype("string")
