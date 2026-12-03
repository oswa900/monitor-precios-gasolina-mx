import json
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pandas as pd
import pytest

from gasolina_mx import historial, pipeline

ZONA = ZoneInfo("America/Mexico_City")
DIA_1 = datetime(2026, 12, 3, 8, 0, tzinfo=ZONA)


@pytest.fixture
def procesado(tmp_path, precios_xml, estaciones_xml, municipios):
    hist, salida = tmp_path / "historial", tmp_path / "salida"
    historial.capturar(hist, DIA_1, precios_xml, estaciones_xml)
    resumen = pipeline.procesar(hist, salida, municipios)
    return resumen, salida


def test_kpis_nacionales_calculados_a_mano(procesado):
    _, salida = procesado
    nacional = pd.read_csv(salida / "resultados" / "nacional.csv").set_index("producto")

    # Magna: 23.50, 24.50, 24.00 (no está arriba: el tope es "mayor que"), 25.00
    assert nacional.loc["regular", "estaciones"] == 4
    assert nacional.loc["regular", "arriba_tope"] == 2
    assert nacional.loc["regular", "pct_arriba"] == 50.0
    assert nacional.loc["regular", "mediana"] == 24.25
    # Diésel: 26.5, 27.5, 27.0
    assert nacional.loc["diesel", "arriba_tope"] == 1
    assert nacional.loc["diesel", "pct_arriba"] == 33.33
    # Premium no tiene tope.
    assert nacional.loc["premium", "estaciones"] == 1
    assert pd.isna(nacional.loc["premium", "pct_arriba"])


def test_resumen_cuadra_y_pandas_coincide_con_sql(procesado):
    resumen, _ = procesado
    v = resumen["validacion_precios"]

    assert v["leidas"] == 17
    assert v["validas"] == 8
    assert v["estacion_sin_ubicacion"] == 2
    motivos = sum(
        v[m]
        for m in v
        if m not in {"fecha", "leidas", "validas", "duplicados_identicos_descartados"}
    )
    assert v["leidas"] == v["validas"] + v["duplicados_identicos_descartados"] + motivos
    assert all(p["coinciden"] for p in resumen["verificacion_pandas_sql"].values())
    assert resumen["estaciones"]["ubicadas_por_cercania"] == 1


def test_rankings_por_estado_y_municipio(procesado):
    _, salida = procesado
    estados = pd.read_csv(salida / "resultados" / "por_estado.csv", dtype={"cve_ent": str})
    magna = estados[estados["producto"] == "regular"].set_index("cve_ent")

    assert magna.loc["11", "estaciones"] == 3  # 1, 3 y 4 (por cercanía)
    assert magna.loc["22", "pct_arriba"] == 100.0
    # Densidad: 3 estaciones con precio por cada 100 mil habitantes en A.
    assert magna.loc["11", "estaciones_por_100k_hab"] == 3.0

    municipios = pd.read_csv(salida / "resultados" / "por_municipio.csv")
    assert not municipios["ordenable"].any()  # ninguno llega a 10 estaciones


def test_sitio_tiene_los_json_esperados(procesado):
    _, salida = procesado
    datos = salida / "sitio" / "datos"
    estaciones = json.loads((datos / "estaciones.json").read_text(encoding="utf-8"))
    filas = {f[0]: dict(zip(estaciones["columnas"], f, strict=True)) for f in estaciones["filas"]}

    assert sorted(filas) == [1, 2, 3, 4]
    assert filas[1]["premium"] == 28.0
    assert filas[3]["premium"] is None
    prediccion = json.loads((datos / "prediccion.json").read_text(encoding="utf-8"))
    assert prediccion["estado"] == "historial_insuficiente"


def test_captura_repetida_no_escribe_nada(tmp_path, precios_xml, estaciones_xml):
    hist = tmp_path / "h"
    assert historial.capturar(hist, DIA_1, precios_xml, estaciones_xml) is not None
    assert historial.capturar(hist, DIA_1, precios_xml, estaciones_xml) is None
    assert len(historial.leer_manifiesto(hist)) == 1


def test_recaptura_del_mismo_dia_reemplaza_y_el_catalogo_no_se_duplica(
    tmp_path, precios_xml, estaciones_xml
):
    hist = tmp_path / "h"
    otro = precios_xml.replace(b"23.50", b"23.40")
    historial.capturar(hist, DIA_1, precios_xml, estaciones_xml)
    historial.capturar(hist, DIA_1 + timedelta(hours=6), otro, estaciones_xml)
    historial.capturar(hist, DIA_1 + timedelta(days=1), precios_xml, estaciones_xml)

    manifiesto = historial.leer_manifiesto(hist)
    assert [f["fecha"] for f in manifiesto] == ["2026-12-03", "2026-12-04"]
    assert len(list((hist / "estaciones").iterdir())) == 1
    fotos = dict(historial.leer_fotos(hist))
    assert "23.40" in fotos["2026-12-03"]["precio_texto"].tolist()


def test_reincidencia_con_siete_capturas(tmp_path, precios_xml, estaciones_xml, municipios):
    hist = tmp_path / "h"
    for dia in range(7):
        # Cambia un precio que no afecta a la estación 2, para que cada día sea una foto distinta.
        xml = precios_xml.replace(b"23.50", f"23.{50 + dia}".encode())
        historial.capturar(hist, DIA_1 + timedelta(days=dia), xml, estaciones_xml)
    pipeline.procesar(hist, tmp_path / "salida", municipios)

    reincidentes = pd.read_csv(tmp_path / "salida" / "resultados" / "reincidencia.csv")
    assert set(zip(reincidentes["place_id"], reincidentes["producto"], strict=True)) == {
        (2, "regular"),
        (2, "diesel"),
        (4, "regular"),
    }
    serie = pd.read_csv(tmp_path / "salida" / "resultados" / "serie.csv")
    assert serie["fecha"].nunique() == 7
