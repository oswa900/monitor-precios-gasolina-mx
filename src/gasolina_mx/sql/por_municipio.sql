-- Por municipio y combustible. `ordenable` = tiene suficientes estaciones para un ranking.
SELECT cvegeo, municipio, estado, producto,
       count(*)                                       AS estaciones,
       round(median(precio), 2)                       AS mediana,
       min(precio)                                    AS minimo,
       max(precio)                                    AS maximo,
       count(*) FILTER (WHERE arriba)                 AS arriba_tope,
       CASE WHEN any_value(tope) IS NULL THEN NULL
            ELSE round(100.0 * count(*) FILTER (WHERE arriba) / count(*), 2) END AS pct_arriba,
       count(*) >= $min_ranking                       AS ordenable
FROM actual
GROUP BY cvegeo, municipio, estado, producto
ORDER BY cvegeo, producto;
