"""Datos de prueba pequeños, con un caso para cada regla.

Municipios: dos cuadros de 1°x1°. A = (-101,-100) x (20,21), B = (-100,-99) x (20,21).

Estaciones (places):
  1  dentro de A          2  dentro de B           3  dentro de A
  4  a ~1 km al oeste de A (se asigna por cercanía)
  5  a ~200 km de A, dentro de la caja de México -> fuera_de_mexico
  6  coordenadas en 0     7  sin coordenadas

Precios (prices), ver PRECIOS_XML.
"""

from __future__ import annotations

import geopandas as gpd
import pytest
from shapely.geometry import box

PRECIOS_XML = b"""<?xml version="1.0" encoding="utf-8"?>
<places>
  <place place_id="1">
    <gas_price type="regular">23.50</gas_price>
    <gas_price type="premium">28</gas_price>
    <gas_price type="diesel">26.5</gas_price>
  </place>
  <place place_id="2">
    <gas_price type="regular">24.50</gas_price>
    <gas_price type="premium">29</gas_price>
    <gas_price type="diesel">27.50</gas_price>
  </place>
  <place place_id="2"><gas_price type="premium">29.50</gas_price></place>
  <place place_id="3"><gas_price type="regular">24.00</gas_price></place>
  <place place_id="3"><gas_price type="diesel">27</gas_price></place>
  <place place_id="4"><gas_price type="regular">25.00</gas_price></place>
  <place place_id="4"><gas_price type="regular">25.00</gas_price></place>
  <place place_id="5"><gas_price type="regular">23</gas_price></place>
  <place place_id="6"><gas_price type="regular">0.01</gas_price></place>
  <place place_id="9"><gas_price type="regular">23</gas_price></place>
  <place place_id="1"><gas_price type="gas">20</gas_price></place>
  <place place_id="abc"><gas_price type="regular">23</gas_price></place>
  <place place_id="7"><gas_price type="diesel">N/D</gas_price></place>
</places>
"""

# 17 filas leídas (una por <gas_price>):
#   válidas para validar_precios: 10 -> 1(reg,prem,die) 2(reg,die) 3(reg,die) 4, 5 y 9 (reg)
#   duplicado idéntico descartado: 1  -> segunda fila de 4/regular
#   rechazadas: 6 -> duplicado_en_conflicto 2 (premium de 2), fuera_de_rango 1 (6),
#                    producto_desconocido 1, id_invalido 1, precio_no_numerico 1
# En el pipeline, 5 (fuera de México) y 9 (no está en el catálogo) pasan a
# estacion_sin_ubicacion, así que quedan 8 precios con ubicación.

ESTACIONES_XML = """<?xml version="1.0" encoding="utf-8"?>
<places>
  <place place_id="1"><name>GASOLINERA UNO SA DE CV</name><cre_id>PL/1/EXP/ES/2015</cre_id>
    <location><x>-100.5</x><y>20.5</y></location></place>
  <place place_id="2"><name>GASOLINERA DOS SA DE CV</name><cre_id>PL/2/EXP/ES/2016</cre_id>
    <location><x>-99.5</x><y>20.5</y></location></place>
  <place place_id="3"><name>GASOLINERA UNO SA DE CV</name><cre_id>PL/3/EXP/ES/2017</cre_id>
    <location><x>-100.9</x><y>20.2</y></location></place>
  <place place_id="4"><name>ESTACIÓN COSTERA</name><cre_id>PL/4/EXP/ES/2018</cre_id>
    <location><x>-101.009</x><y>20.5</y></location></place>
  <place place_id="5"><name>LEJANA</name><cre_id>PL/5/EXP/ES/2019</cre_id>
    <location><x>-103</x><y>20.5</y></location></place>
  <place place_id="6"><name>EN CERO</name><cre_id>PL/6/EXP/ES/2020</cre_id>
    <location><x>0</x><y>0</y></location></place>
  <place place_id="7"><name>SIN COORDENADAS</name><cre_id>PL/7/EXP/ES/2021</cre_id>
    <location><x></x><y></y></location></place>
</places>
""".encode()


@pytest.fixture
def precios_xml() -> bytes:
    return PRECIOS_XML


@pytest.fixture
def estaciones_xml() -> bytes:
    return ESTACIONES_XML


@pytest.fixture
def municipios() -> gpd.GeoDataFrame:
    return gpd.GeoDataFrame(
        {
            "cvegeo": ["11001", "22001"],
            "cve_ent": ["11", "22"],
            "municipio": ["Municipio A", "Municipio B"],
            "estado": ["Guanajuato", "Querétaro"],
            "poblacion": [100_000, 50_000],
        },
        geometry=[box(-101, 20, -100, 21), box(-100, 20, -99, 21)],
        crs="EPSG:4326",
    )
