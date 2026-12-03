from pathlib import Path

import pandas as pd
import pytest

from gasolina_mx import geo, parseo, validacion


def _estaciones(estaciones_xml):
    return validacion.validar_estaciones(parseo.leer_estaciones(estaciones_xml)).validas


def test_asignacion_por_poligono_y_por_cercania(estaciones_xml, municipios):
    r = geo.asignar_municipio(_estaciones(estaciones_xml), municipios)
    asignadas = r.validas.set_index("place_id")

    assert r.cuadra()
    assert asignadas.loc[1, "cvegeo"] == "11001"
    assert asignadas.loc[2, "cvegeo"] == "22001"
    assert asignadas.loc[1, "metodo"] == "dentro"
    # A ~0.009° (~940 m) al oeste del límite de A.
    assert asignadas.loc[4, "cvegeo"] == "11001"
    assert asignadas.loc[4, "metodo"] == "cercano"
    assert 800 < asignadas.loc[4, "distancia_m"] < 1_100


def test_estacion_lejos_de_todo_municipio_se_rechaza(estaciones_xml, municipios):
    r = geo.asignar_municipio(_estaciones(estaciones_xml), municipios)
    assert r.rechazadas["place_id"].tolist() == [5]
    assert r.por_motivo == {"fuera_de_mexico": 1}


CACHE = Path(__file__).resolve().parents[1] / "cache" / "municipios.parquet"


@pytest.mark.skipif(not CACHE.exists(), reason="requiere la geometría del INEGI en cache/")
def test_celaya_con_la_geometria_real():
    municipios = geo.cargar_municipios(CACHE.parent)
    celaya = pd.DataFrame(
        {"place_id": [1], "nombre": ["x"], "cre_id": ["x"], "lon": [-100.8157], "lat": [20.5235]}
    )
    r = geo.asignar_municipio(celaya, municipios)
    assert r.validas.loc[0, ["cvegeo", "municipio", "estado"]].tolist() == [
        "11007",
        "Celaya",
        "Guanajuato",
    ]
