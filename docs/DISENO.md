# Diseño

## Pregunta de negocio

El acuerdo voluntario del 27 de febrero de 2025 (renovado varias veces; vigente hasta ~marzo de 2027)
busca que la Magna se venda debajo de $24/L y el diésel debajo de $27/L. Es un problema de
cumplimiento, parecido a medir no conformidades en calidad: qué porcentaje de las estaciones está
fuera, dónde se concentran y quién reincide.

## Fuentes

| Fuente | Qué trae | Qué NO trae |
|---|---|---|
| CRE `prices` | `place_id` y precio por combustible (regular, premium, diésel) | fecha de actualización, historial |
| CRE `places` | `place_id`, razón social, permiso (`cre_id`), lon/lat | estado, municipio, marca, servicios |
| INEGI `wscatgeo` | límites municipales (Marco Geoestadístico dic-2025) y población del Censo 2020 | — |

Peculiaridades medidas en la primera captura:

- Una estación puede venir en **varios bloques `<place>`**, uno por combustible: hay 15,741 bloques
  para 13,832 estaciones.
- Hay precios **marcador** (0.01, 1) y 145 combinaciones estación-combustible repetidas; 12 de ellas
  con precios distintos.
- 90 estaciones del catálogo no tienen coordenadas o las tienen en (0, 0).
- El servicio del INEGI a veces responde **200 con el JSON cortado**. La descarga valida el JSON y
  que `totalReg` coincida con el número de polígonos, y reintenta.

## Almacenamiento (rama `datos`)

```
manifiesto.csv                    fecha, captura UTC, sha256 de cada XML, conteos, archivos
precios/AAAA/AAAA-MM-DD.parquet   place_id, producto, precio_texto (tal como viene)
estaciones/AAAA-MM-DD.parquet     catálogo; se guarda solo cuando cambia su sha256
resultados/                       CSV y JSON de la última corrida
```

- Una foto por día (fecha de Ciudad de México). Una recaptura el mismo día la reemplaza.
- Si los dos sha256 son iguales a los de la última captura, no se escribe nada.
- Se guarda el texto y no el número para poder recalcular todo si cambia una regla.
- ~144 KB por día de precios, unos 50 MB al año.

## Reglas de validación

Precios, en este orden. Cada fila leída termina en exactamente un lugar:
`leídas = válidas + duplicados idénticos descartados + rechazadas`.

| Motivo | Regla |
|---|---|
| `id_invalido` | `place_id` vacío o no numérico |
| `producto_desconocido` | tipo distinto de regular, premium, diesel |
| `precio_no_numerico` | el texto no es un número |
| `duplicado_en_conflicto` | misma estación y combustible con precios distintos: se rechazan todos, porque no se sabe cuál es el vigente |
| (descartado) | misma estación y combustible con el mismo precio: se conserva uno |
| `fuera_de_rango` | precio < $15 o > $40 |
| `estacion_sin_ubicacion` | la estación no quedó ubicada en el catálogo |

Estaciones:

| Motivo | Regla |
|---|---|
| `id_invalido`, `id_duplicado` | `place_id` inválido o repetido (se rechazan todas las copias) |
| `coordenadas_vacias` | sin coordenadas o en 0 |
| `fuera_de_caja` | fuera de la caja lon −118.6…−86.5, lat 14.3…32.9 |
| `fuera_de_mexico` | fuera de todo municipio y a más de 2 km del más cercano |

Ubicación: primero punto en polígono (`within`). Si no cae en ninguno (p. ej. en la línea de costa),
se asigna el municipio más cercano en EPSG:6372 si está a 2 km o menos, y se marca `metodo = cercano`.

## Definiciones de KPIs

| KPI | Definición |
|---|---|
| Arriba del tope | precio **>** $24.00 (Magna) o **>** $27.00 (diésel). $24.00 exacto no cuenta. Premium no tiene tope |
| % arriba | estaciones arriba / estaciones con precio de ese combustible, en la foto más reciente |
| Mediana, p10, p90 | cuantiles con interpolación lineal (`quantile_cont` en DuckDB, igual que pandas y la página) |
| Estaciones por 100 mil hab. | estaciones con al menos un precio válido / población del estado (Censo 2020) × 100,000 |
| Municipio ordenable | tiene 10 estaciones o más con ese combustible; los demás se calculan pero no entran al ranking |
| Razón social | se reporta con 5 estaciones o más |
| Reincidencia | estación arriba del tope en **todas** las últimas 7 capturas (y con precio en todas) |

## Verificación

- Pruebas con XML pequeños: un caso por regla y KPIs calculados a mano.
- Cada corrida recalcula en pandas el % arriba, la mediana y el número de estaciones, y se detiene si
  no coinciden con DuckDB.
- La página recalcula los indicadores nacionales en el navegador y avisa en la consola si no
  coinciden con los del pipeline.
- Revisión manual: 5 estaciones al azar contra OpenStreetMap, 5 de 5 en el mismo municipio.

## Pronóstico (fase 5)

- Serie: mediana nacional diaria por combustible.
- Mínimo 56 capturas antes de publicar cualquier pronóstico.
- Backtest de origen móvil: en cada origen el modelo solo ve el pasado; horizonte de 7 capturas;
  métrica MAE.
- Modelos base: último valor, promedio de 7 capturas y tendencia lineal (deriva).
- Un modelo más complejo se publica solo si su MAE es menor que el del mejor modelo base.

## Fases

| Fase | Estado |
|---|---|
| F0 Base: repo, pruebas, CI | Hecho |
| F1 Ingesta, validación y municipio | Hecho |
| F2 Captura diaria en la rama `datos` | Hecho; corre desde que el repo está en GitHub |
| F3 Monitor del tope | Hecho; la reincidencia aparece desde la 7.ª captura |
| F4 Página en GitHub Pages | Hecho |
| F5 Pronóstico | Código y backtest listos; resultados a partir de ~27-ene-2027 |
