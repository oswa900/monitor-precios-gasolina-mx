# Preparación para entrevista

## Pitch de 2 minutos

> Desde febrero de 2025 hay un acuerdo voluntario para vender la Magna debajo de 24 pesos. Quise
> saber quién no lo cumple, así que construí un monitor con los datos abiertos de la CRE.
>
> El reto es que la CRE solo publica la foto del momento: precio por estación, sin fecha ni historial.
> Por eso una GitHub Action descarga esa foto todos los días y la guarda en Parquet en una rama del
> repositorio. Así el historial se va construyendo solo.
>
> Los datos vienen sucios: precios de un centavo que son marcadores, estaciones repetidas con dos
> precios distintos y 90 estaciones sin coordenadas. Cada fila termina en un solo lugar: válida,
> duplicada o rechazada con su motivo, y los totales siempre cuadran. El municipio no viene en los
> datos, así que lo obtengo ubicando cada estación dentro de los límites municipales del INEGI.
> Revisé cinco al azar contra OpenStreetMap y coincidieron todas.
>
> Los KPIs se calculan en SQL con DuckDB y se vuelven a calcular en pandas; si no coinciden, el
> pipeline se detiene. El resultado del 3 de diciembre: 13.3% de las estaciones vende Magna arriba de
> 24 pesos, y se concentran en el sureste: en Quintana Roo son el 85%.
>
> Todo se publica en una página estática con mapa y una búsqueda de la gasolinera más barata cerca
> de ti, que corre en el navegador. El pronóstico tiene una regla fijada desde antes: no se publica
> hasta tener 56 días de historial, y solo si le gana a un modelo simple en un backtest.

## Preguntas probables

**¿Por qué no usaste Prophet o un modelo de machine learning desde el inicio?**
Porque no había historial: la CRE no lo publica. Con el tope, el precio casi no se mueve, y un
modelo complejo con pocos datos casi seguro pierde contra "mañana igual que hoy". Por eso primero
capturo datos y fijo cómo voy a evaluar.

**¿Cómo sabes que el municipio está bien asignado?**
Punto en polígono contra los límites oficiales del INEGI, una prueba con Celaya y revisión manual de
5 estaciones al azar contra OpenStreetMap. Las que caen fuera de todo municipio se asignan al más
cercano solo si está a 2 km o menos, y quedan marcadas.

**¿Qué haces con los duplicados?**
Si la misma estación y combustible aparecen con el mismo precio, conservo uno. Si aparecen con
precios distintos, rechazo los dos, porque no hay forma de saber cuál es el vigente. Fueron 12
casos el 3 de diciembre.

**¿Esto cómo se parece a un trabajo de calidad?**
Es un análisis de no conformidades: un límite (el tope), una tasa fuera de límite, una
estratificación por estado, municipio y razón social para ubicar dónde se concentra, y la
reincidencia para separar un caso aislado de un problema sistemático.

**¿Qué mejorarías?**
Capturar dos veces al día para ver cambios dentro del día, y agregar el tipo de cambio y el WTI
como variables del pronóstico cuando haya historial para evaluarlas.
