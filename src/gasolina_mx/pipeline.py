"""Procesamiento: historial -> validación -> municipio -> KPIs -> resultados y sitio."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import geopandas as gpd
import pandas as pd

from . import geo, historial, kpis, prediccion, sitio, validacion

# Con BOM para que Excel reconozca UTF-8 y muestre bien los acentos.
CSV = "utf-8-sig"


def procesar(dir_historial: Path, salida: Path, municipios: gpd.GeoDataFrame) -> dict:
    # 1. Catálogo de estaciones vigente: validar y ubicar en su municipio.
    catalogo = historial.leer_catalogo_vigente(dir_historial)
    val_est = validacion.validar_estaciones(catalogo)
    geo_est = geo.asignar_municipio(val_est.validas, municipios)
    estaciones = geo_est.validas
    rechazos_estaciones = pd.concat(
        [val_est.rechazadas, geo_est.rechazadas.astype({"place_id": "string"})],
        ignore_index=True,
    )

    # 2. Precios de cada foto: validar y descartar los de estaciones sin ubicación.
    con_ubicacion = set(estaciones["place_id"])
    partes, resumen_validacion, rechazos_ultima = [], [], pd.DataFrame()
    fotos = historial.leer_fotos(dir_historial)
    for fecha, foto in fotos:
        r = validacion.validar_precios(foto)
        sin_ubicacion = ~r.validas["place_id"].isin(con_ubicacion)
        rechazadas = pd.concat(
            [r.rechazadas, r.validas[sin_ubicacion].assign(motivo="estacion_sin_ubicacion")],
            ignore_index=True,
        )
        validas = r.validas[~sin_ubicacion]
        assert r.leidas == len(validas) + len(rechazadas) + r.duplicados_descartados
        partes.append(validas.assign(fecha=pd.Timestamp(fecha).date()))
        resumen_validacion.append(
            {
                "fecha": fecha,
                "leidas": r.leidas,
                "validas": len(validas),
                "duplicados_identicos_descartados": r.duplicados_descartados,
                **{m: int((rechazadas["motivo"] == m).sum()) for m in validacion.MOTIVOS_PRECIO},
            }
        )
        rechazos_ultima = rechazadas.assign(fecha=fecha)
    precios = pd.concat(partes, ignore_index=True)
    precios["fecha"] = pd.to_datetime(precios["fecha"]).dt.date

    # 3. KPIs en DuckDB y verificación con pandas.
    municipios_tabla = pd.DataFrame(municipios.drop(columns="geometry"))
    tablas = kpis.calcular(precios, estaciones, municipios_tabla)
    verificacion = kpis.verificar_con_pandas(precios, tablas["nacional"])
    if not all(v["coinciden"] for v in verificacion.values()):
        raise AssertionError(f"pandas y SQL no coinciden: {verificacion}")
    pronostico = prediccion.evaluar(tablas["serie"])

    # 4. Resultados en CSV/JSON y datos del sitio.
    manifiesto = historial.leer_manifiesto(dir_historial)
    ultima = max(manifiesto, key=lambda f: f["fecha"])
    resumen = {
        "generado_utc": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "fecha": ultima["fecha"],
        "captura_utc": ultima["captura_utc"],
        "capturas": len(fotos),
        "primera_fecha": fotos[0][0],
        "fuente_geometria": municipios.attrs.get("fuente", "INEGI. Marco Geoestadístico"),
        "estaciones": {
            "catalogo": val_est.leidas,
            "ubicadas": len(estaciones),
            "ubicadas_por_cercania": int((estaciones["metodo"] == "cercano").sum()),
            "rechazadas": {
                **val_est.por_motivo,
                **geo_est.por_motivo,
            },
        },
        "validacion_precios": resumen_validacion[-1],
        "verificacion_pandas_sql": verificacion,
    }
    dir_resultados = salida / "resultados"
    dir_resultados.mkdir(parents=True, exist_ok=True)
    for nombre, df in tablas.items():
        df.to_csv(dir_resultados / f"{nombre}.csv", index=False, encoding=CSV)
    pd.DataFrame(resumen_validacion).to_csv(
        dir_resultados / "validacion_precios.csv", index=False, encoding=CSV
    )
    rechazos_estaciones.to_csv(
        dir_resultados / "rechazos_estaciones.csv", index=False, encoding=CSV
    )
    rechazos_ultima.to_csv(
        dir_resultados / "rechazos_precios_ultima_fecha.csv", index=False, encoding=CSV
    )
    (dir_resultados / "resumen.json").write_text(
        json.dumps(resumen, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (dir_resultados / "prediccion.json").write_text(
        json.dumps(pronostico, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
    )

    sitio.escribir_datos(
        salida / "sitio" / "datos", resumen, tablas, precios, estaciones, pronostico
    )
    return resumen
