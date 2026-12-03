"""Línea de comandos.

python -m gasolina_mx capturar  --historial historial
python -m gasolina_mx geometria --cache cache
python -m gasolina_mx procesar  --historial historial --cache cache --salida salida
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="gasolina_mx",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = p.add_subparsers(dest="comando", required=True)

    c = sub.add_parser("capturar", help="descarga la foto de la CRE y la guarda en el historial")
    c.add_argument("--historial", type=Path, default=Path("historial"))
    c.add_argument("--precios-xml", type=Path, help="usar un prices.xml local en vez de descargar")
    c.add_argument("--estaciones-xml", type=Path, help="usar un places.xml local")

    g = sub.add_parser("geometria", help="descarga los límites municipales del INEGI a la caché")
    g.add_argument("--cache", type=Path, default=Path("cache"))

    r = sub.add_parser("procesar", help="valida, ubica y calcula KPIs; genera resultados y sitio")
    r.add_argument("--historial", type=Path, default=Path("historial"))
    r.add_argument("--cache", type=Path, default=Path("cache"))
    r.add_argument("--salida", type=Path, default=Path("salida"))
    r.add_argument("--web", type=Path, default=Path("web"), help="archivos estáticos de la página")

    args = p.parse_args(argv)

    if args.comando == "capturar":
        from .historial import capturar

        captura = capturar(
            args.historial,
            precios_xml=args.precios_xml.read_bytes() if args.precios_xml else None,
            estaciones_xml=args.estaciones_xml.read_bytes() if args.estaciones_xml else None,
        )
        print(
            "Sin cambios desde la última captura."
            if captura is None
            else f"Captura {captura.fecha}: {captura.filas_precios} precios de "
            f"{captura.estaciones_con_precio} estaciones."
        )
    elif args.comando == "geometria":
        from .descarga import descargar_geometria

        print(descargar_geometria(args.cache))
    elif args.comando == "procesar":
        from .geo import cargar_municipios
        from .pipeline import procesar

        resumen = procesar(args.historial, args.salida, cargar_municipios(args.cache))
        if args.web.is_dir():
            shutil.copytree(args.web, args.salida / "sitio", dirs_exist_ok=True)
        print(
            json.dumps(
                {k: resumen[k] for k in ("fecha", "capturas", "estaciones")},
                ensure_ascii=False,
                indent=2,
            )
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
