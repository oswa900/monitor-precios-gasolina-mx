"""Fase 5: pronóstico de la mediana nacional, evaluado con backtest de origen móvil.

Regla del proyecto: un modelo solo se publica si le gana al mejor modelo base en el backtest.
Antes de tener `MIN_DIAS_PREDICCION` capturas no se publica ningún pronóstico.
"""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
import pandas as pd

from . import config

Modelo = Callable[[np.ndarray, int], np.ndarray]


def ultimo_valor(historia: np.ndarray, h: int) -> np.ndarray:
    return np.repeat(historia[-1], h)


def promedio_7(historia: np.ndarray, h: int) -> np.ndarray:
    return np.repeat(historia[-7:].mean(), h)


def deriva(historia: np.ndarray, h: int) -> np.ndarray:
    """Recta entre la primera y la última observación, extendida h pasos."""
    pendiente = (historia[-1] - historia[0]) / max(len(historia) - 1, 1)
    return historia[-1] + pendiente * np.arange(1, h + 1)


MODELOS_BASE: dict[str, Modelo] = {
    "ultimo_valor": ultimo_valor,
    "promedio_7": promedio_7,
    "deriva": deriva,
}


def backtest(
    serie: np.ndarray, modelos: dict[str, Modelo], horizonte: int, minimo: int
) -> pd.DataFrame:
    """Error absoluto medio por modelo, con un origen por cada punto posible.

    En cada origen el modelo solo ve la historia anterior; el horizonte cuenta capturas.
    """
    filas = []
    for origen in range(minimo, len(serie) - horizonte + 1):
        real = serie[origen : origen + horizonte]
        for nombre, modelo in modelos.items():
            pronostico = modelo(serie[:origen], horizonte)
            filas.append(
                {
                    "origen": origen,
                    "modelo": nombre,
                    "mae": float(np.mean(np.abs(real - pronostico))),
                }
            )
    return pd.DataFrame(filas)


def evaluar(serie: pd.DataFrame, modelos: dict[str, Modelo] | None = None) -> dict:
    """`serie`: salida de sql/serie.sql (fecha, producto, mediana, ...)."""
    modelos = modelos or MODELOS_BASE
    dias = int(serie["fecha"].nunique()) if len(serie) else 0
    if dias < config.MIN_DIAS_PREDICCION:
        return {
            "estado": "historial_insuficiente",
            "capturas": dias,
            "minimo": config.MIN_DIAS_PREDICCION,
            "mensaje": (
                f"Hay {dias} de {config.MIN_DIAS_PREDICCION} capturas diarias necesarias. "
                "No se publica ningún pronóstico hasta poder evaluarlo contra los modelos base."
            ),
        }

    resultados = {}
    for producto, grupo in serie.sort_values("fecha").groupby("producto"):
        valores = grupo["mediana"].to_numpy(dtype=float)
        errores = backtest(valores, modelos, config.HORIZONTE_DIAS, minimo=28)
        mae = errores.groupby("modelo")["mae"].mean().sort_values()
        mejor = mae.index[0]
        resultados[producto] = {
            "mae": {m: round(float(v), 4) for m, v in mae.items()},
            "mejor_modelo": mejor,
            "origenes": int(errores["origen"].nunique()),
            "pronostico": [
                round(float(v), 2) for v in modelos[mejor](valores, config.HORIZONTE_DIAS)
            ],
        }
    return {
        "estado": "evaluado",
        "capturas": dias,
        "horizonte_capturas": config.HORIZONTE_DIAS,
        "productos": resultados,
        "nota": "Solo modelos base por ahora. Un modelo con variables externas se publicará "
        "únicamente si mejora el MAE del mejor modelo base.",
    }
