"""XML de la CRE -> tablas. Los valores se guardan como texto: la validación decide."""

from __future__ import annotations

import xml.etree.ElementTree as ET

import pandas as pd


def leer_precios(xml: bytes) -> pd.DataFrame:
    """Una fila por cada <gas_price>. Una estación puede venir en varios <place>."""
    filas = [
        (lugar.get("place_id"), precio.get("type"), (precio.text or "").strip())
        for lugar in ET.fromstring(xml)
        for precio in lugar.findall("gas_price")
    ]
    return pd.DataFrame(filas, columns=["place_id", "producto", "precio_texto"], dtype="string")


def leer_estaciones(xml: bytes) -> pd.DataFrame:
    filas = [
        (
            lugar.get("place_id"),
            lugar.findtext("name"),
            lugar.findtext("cre_id"),
            lugar.findtext("location/x"),
            lugar.findtext("location/y"),
        )
        for lugar in ET.fromstring(xml)
    ]
    return pd.DataFrame(
        filas, columns=["place_id", "nombre", "cre_id", "lon_texto", "lat_texto"], dtype="string"
    )
