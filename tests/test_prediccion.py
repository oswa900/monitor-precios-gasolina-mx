import numpy as np
import pandas as pd

from gasolina_mx import config, prediccion


def test_backtest_no_usa_datos_del_futuro():
    vistos = []

    def espia(historia, h):
        vistos.append(len(historia))
        return np.zeros(h)

    prediccion.backtest(np.arange(40.0), {"espia": espia}, horizonte=7, minimo=28)
    assert vistos == list(range(28, 34))


def test_en_una_recta_gana_la_deriva():
    fechas = pd.date_range("2027-01-01", periods=config.MIN_DIAS_PREDICCION).date
    serie = pd.DataFrame(
        {
            "fecha": fechas,
            "producto": "regular",
            "mediana": 23.0 + 0.01 * np.arange(len(fechas)),
        }
    )
    r = prediccion.evaluar(serie)

    assert r["estado"] == "evaluado"
    assert r["productos"]["regular"]["mejor_modelo"] == "deriva"
    assert r["productos"]["regular"]["mae"]["deriva"] < 1e-9


def test_sin_historial_suficiente_no_hay_pronostico():
    serie = pd.DataFrame({"fecha": ["2026-12-03"], "producto": ["regular"], "mediana": [23.99]})
    r = prediccion.evaluar(serie)
    assert r["estado"] == "historial_insuficiente"
    assert "pronostico" not in r
