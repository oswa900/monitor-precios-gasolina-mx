"""Descarga con reintentos y validación del contenido.

Los dos servicios a veces responden 200 con el cuerpo cortado, así que cada respuesta se
valida (XML o JSON completo) antes de aceptarla.
"""

from __future__ import annotations

import json
import time
import xml.etree.ElementTree as ET
from collections.abc import Callable
from pathlib import Path

import requests

from . import config


class DescargaFallida(RuntimeError):
    pass


def _obtener(url: str, validar: Callable[[bytes], None], intentos: int, timeout: int) -> bytes:
    ultimo_error: Exception | None = None
    for intento in range(1, intentos + 1):
        try:
            r = requests.get(url, timeout=timeout, headers={"User-Agent": config.USER_AGENT})
            r.raise_for_status()
            validar(r.content)
            return r.content
        except (requests.RequestException, ValueError, ET.ParseError) as e:
            ultimo_error = e
            if intento < intentos:
                time.sleep(2**intento)
    raise DescargaFallida(f"{url}: {intentos} intentos fallidos; último error: {ultimo_error}")


def _validar_xml(contenido: bytes) -> None:
    raiz = ET.fromstring(contenido)
    if raiz.tag != "places" or len(raiz) == 0:
        raise ValueError("XML sin elementos <place>")


def descargar_xml(url: str, intentos: int = 4, timeout: int = 120) -> bytes:
    return _obtener(url, _validar_xml, intentos, timeout)


def descargar_json(url: str, intentos: int = 5, timeout: int = 180) -> dict:
    def validar(contenido: bytes) -> None:
        datos = json.loads(contenido)
        total = datos.get("totalReg")
        if "features" in datos and total is not None and int(total) != len(datos["features"]):
            raise ValueError(f"respuesta incompleta: {len(datos['features'])} de {total}")

    return json.loads(_obtener(url, validar, intentos, timeout))


def descargar_geometria(cache: Path) -> Path:
    """Descarga los límites municipales del INEGI y los guarda como GeoParquet en `cache`.

    Si el archivo ya existe no descarga nada. Son unos 100 MB de GeoJSON (32 llamadas).
    """
    import geopandas as gpd
    import pandas as pd

    destino = cache / "municipios.parquet"
    if destino.exists():
        return destino
    cache.mkdir(parents=True, exist_ok=True)

    estados = descargar_json(config.URL_INEGI_ESTADOS)["datos"]
    nombres = {e["cve_ent"]: e["nomgeo"] for e in estados}
    partes = []
    for cve_ent in sorted(nombres):
        datos = descargar_json(config.URL_INEGI_MUNICIPIOS.format(cve_ent=cve_ent))
        partes.append(gpd.GeoDataFrame.from_features(datos["features"], crs="EPSG:4326"))
        fuente = datos.get("metadatos", {}).get("Fuente_informacion_vectorial", "")
    municipios = pd.concat(partes, ignore_index=True)
    municipios = gpd.GeoDataFrame(
        {
            "cvegeo": municipios["cvegeo"],
            "cve_ent": municipios["cve_ent"],
            "municipio": municipios["nomgeo"],
            "estado": municipios["cve_ent"].map(nombres),
            "poblacion": pd.to_numeric(municipios["pob_total"], errors="coerce").astype("Int64"),
        },
        geometry=municipios.geometry,
        crs="EPSG:4326",
    )
    municipios.attrs["fuente"] = fuente
    tmp = destino.with_suffix(".tmp")
    municipios.to_parquet(tmp, compression="zstd")
    tmp.replace(destino)
    (cache / "municipios_fuente.txt").write_text(fuente + "\n", encoding="utf-8")
    return destino
