# ¿Quién vende la gasolina arriba de $24?

[![CI](https://github.com/oswa900/monitor-precios-gasolina-mx/actions/workflows/ci.yml/badge.svg)](https://github.com/oswa900/monitor-precios-gasolina-mx/actions/workflows/ci.yml)
[![Captura diaria](https://github.com/oswa900/monitor-precios-gasolina-mx/actions/workflows/actualizar.yml/badge.svg)](https://github.com/oswa900/monitor-precios-gasolina-mx/actions/workflows/actualizar.yml)
![Python 3.11 | 3.12](https://img.shields.io/badge/python-3.11%20%7C%203.12-blue)
[![Licencia MIT](https://img.shields.io/badge/licencia-MIT-green)](LICENSE)

**Página en vivo:** https://oswa900.github.io/monitor-precios-gasolina-mx/

Monitor diario del precio de la gasolina en las ~14 mil estaciones de México, con los datos abiertos
de la CRE. Responde tres preguntas:

1. **¿Qué estaciones, municipios y razones sociales venden arriba del precio acordado?**
   Desde el 27 de febrero de 2025, el Gobierno federal y los gasolineros mantienen un acuerdo
   voluntario para vender la Magna debajo de $24/L y el diésel debajo de $27/L.
2. **¿Dónde está la más barata cerca de mí?** Búsqueda por radio en el navegador, sin servidor.
3. **¿Cómo va a cambiar el precio?** Solo cuando haya historial suficiente y el modelo le gane a
   uno simple (ver [Pronóstico](#pronóstico)).

> **Estado (3-dic-2026).** Captura, validación, ubicación por municipio, KPIs, página y captura
> diaria automática funcionan con datos reales. El historial empieza el 3 de diciembre de 2026, así
> que la serie diaria y el pronóstico se llenan con el tiempo.

## Resultados de la primera captura (3 de diciembre de 2026)

Todas las cifras salen de `resultados/` en la rama [`datos`](../../tree/datos/resultados).

| Combustible | Estaciones con precio | Mediana | Arriba del tope |
|---|---:|---:|---:|
| Magna | 13,777 | $23.99 | **13.3%** (1,832 estaciones arriba de $24.00) |
| Diésel | 10,454 | $27.00 | **13.3%** (1,386 estaciones arriba de $27.00) |
| Premium | 12,976 | $28.79 | sin precio de referencia |

- **El sureste concentra los precios altos.** Estaciones con Magna arriba de $24: Quintana Roo
  84.8%, Baja California Sur 76.1% y Yucatán 64.2%. En 16 estados es menos del 5%.
- **La mediana está pegada al tope.** En 21 de los 32 estados la mediana de Magna es $23.99:
  el tope funciona como precio de referencia, no solo como límite.
- **Celaya:** 81 estaciones con Magna, ninguna arriba de $24.
- Como referencia, Profeco reportó en agosto de 2026 que cerca del 90% de las estaciones vendía
  debajo de $24. Aquí, el 3 de diciembre, el 86.7% vendía en $24.00 o menos. Son fechas y
  métodos distintos, así que solo sirve como orden de magnitud.

## Arquitectura

```mermaid
flowchart LR
    A[CRE prices.xml] --> C[Captura diaria<br/>GitHub Actions]
    B[CRE places.xml] --> C
    C --> D[(rama datos<br/>Parquet por día)]
    D --> E[Validación<br/>cada fila con destino]
    G[INEGI límites<br/>municipales] --> F
    E --> F[Punto en polígono<br/>geopandas]
    F --> H[(DuckDB<br/>KPIs en SQL)]
    H --> I{pandas = SQL?}
    I -- sí --> J[CSV en resultados/]
    I -- sí --> K[JSON + página<br/>GitHub Pages]
```

## Decisiones y por qué

| Decisión | Por qué |
|---|---|
| Catálogo y coordenadas **reales** de la CRE (`places.xml`) | Sin datos sintéticos: cada estación del mapa existe. |
| Municipio por **punto en polígono** con los límites del INEGI | Asignar por "la capital más cercana" pone estaciones en el estado equivocado. Se revisaron 5 estaciones al azar contra OpenStreetMap: 5 de 5 coinciden. |
| La foto se guarda **tal cual** (texto) y se valida al procesar | Si cambia una regla, se puede recalcular todo el historial. |
| **Cada fila termina en un solo lugar**: válida, duplicada o rechazada con motivo | Los totales cuadran siempre y los rechazos se pueden auditar. |
| KPIs nacionales calculados **dos veces** (DuckDB y pandas) | Si no coinciden, el pipeline se detiene. |
| No se publican marca, calificaciones ni "cumplimiento de NOM" | La CRE no los publica, e inferirlos sería inventar datos. Se usa la razón social. |
| El historial vive en la rama **`datos`** | Los datos son públicos y versionarlos hace el proyecto reproducible sin ensuciar `main`. |
| Página **estática** | Sin servidor ni costos, siempre en línea. La búsqueda cercana corre en el navegador: la ubicación no se envía a ningún lado. |

## Calidad de los datos (3-dic-2026)

| Precios | Filas |
|---|---:|
| Leídas (una por combustible y bloque `<place>`) | 37,389 |
| Válidas con ubicación | 37,207 |
| Duplicado idéntico descartado (la estación viene en varios bloques) | 133 |
| Rechazo: mismo combustible con dos precios distintos | 24 |
| Rechazo: fuera de $15–$40 (p. ej. 0.01 o 1, que son marcadores) | 14 |
| Rechazo: estación sin ubicación válida | 11 |

| Estaciones | Cantidad |
|---|---:|
| En el catálogo | 15,053 |
| Ubicadas en un municipio | 14,959 (1 por cercanía, a menos de 2 km) |
| Sin coordenadas o en (0, 0) | 90 |
| A más de 2 km de cualquier municipio (en el mar o en EE. UU.) | 4 |

## Pronóstico

Con el tope, el precio casi no se mueve, así que el reto no es el modelo sino demostrar que sirve.
Reglas, fijadas antes de tener datos:

- No se publica nada antes de **56 capturas diarias** (alrededor de finales de enero de 2027).
- Se evalúa con **backtest de origen móvil**, a 7 capturas, contra tres modelos simples: último
  valor, promedio de 7 días y tendencia lineal.
- Un modelo con variables externas (tipo de cambio de Banxico, WTI) se publica solo si tiene menor
  error que el mejor modelo simple. Si no gana, se reporta así.

## Cómo correrlo

```bash
python -m venv .venv && source .venv/bin/activate   # en Windows: .venv\Scripts\activate
pip install -e ".[dev]"

python -m gasolina_mx capturar --historial historial       # descarga la foto de hoy
python -m gasolina_mx procesar --historial historial --cache cache --salida salida
python -m http.server -d salida/sitio 8000                 # abre http://localhost:8000
pytest
```

El primer `procesar` descarga los límites municipales del INEGI (~55 MB, unos minutos) y los deja en
`cache/`. No se necesita ninguna llave ni cuenta.

Para publicar desde un fork: en **Settings → Pages**, elige *Source: GitHub Actions*. El workflow
`actualizar.yml` corre todos los días a las 08:00 de Ciudad de México y también se puede lanzar a mano.
GitHub desactiva los workflows programados de un repositorio sin actividad en 60 días; si pasa,
se reactivan en la pestaña Actions.

## Estructura

```
src/gasolina_mx/   descarga, parseo, validación, geo, historial, KPIs, sitio, pronóstico
src/gasolina_mx/sql/   consultas de KPIs (DuckDB)
web/               página estática (HTML, CSS, JS sin build; Leaflet por CDN con SRI)
tests/             pytest con XML pequeños: un caso por regla, KPIs calculados a mano
docs/DISENO.md     reglas de validación, definiciones de KPIs y limitaciones
```

## Limitaciones

- Los precios son los que cada estación **reporta** a la CRE (hoy Comisión Nacional de Energía) y
  pueden no coincidir con el de la bomba. La foto no trae fecha de actualización por estación.
- El acuerdo es **voluntario**: vender arriba no es ilegal.
- Una captura al día. Si la estación cambia su precio en la tarde, se ve al día siguiente.
- La razón social no es la marca: una marca puede operar con muchas razones sociales.

## Fuentes y licencia

- Precios y estaciones: CRE/CNE, [publicación externa](https://publicacionexterna.azurewebsites.net/publicaciones/prices) (datos abiertos).
- Límites municipales y población: INEGI, Marco Geoestadístico (diciembre de 2025) y Censo de
  Población y Vivienda 2020, vía el [servicio de catálogo geográfico](https://gaia.inegi.org.mx/wscatgeo/v2/mgee/).
  Se usan conforme a los Términos de Libre Uso de la Información del INEGI.
- Mapa base: © colaboradores de OpenStreetMap.

Código bajo licencia [MIT](LICENSE). Proyecto personal de portafolio: no está afiliado a la CRE, la
CNE, Profeco, el INEGI ni a ninguna gasolinera.
