-- Resumen nacional por combustible en la foto más reciente.
-- arriba_tope: precio estrictamente mayor que el precio del acuerdo ($24 Magna, $27 diésel).
SELECT producto,
       count(*)                                       AS estaciones,
       round(median(precio), 2)                       AS mediana,
       round(avg(precio), 2)                          AS promedio,
       round(quantile_cont(precio, 0.10), 2)          AS p10,
       round(quantile_cont(precio, 0.90), 2)          AS p90,
       min(precio)                                    AS minimo,
       max(precio)                                    AS maximo,
       any_value(tope)                                AS tope,
       count(*) FILTER (WHERE arriba)                 AS arriba_tope,
       CASE WHEN any_value(tope) IS NULL THEN NULL
            ELSE round(100.0 * count(*) FILTER (WHERE arriba) / count(*), 2) END AS pct_arriba
FROM actual
GROUP BY producto
ORDER BY CASE producto WHEN 'regular' THEN 1 WHEN 'premium' THEN 2 ELSE 3 END;
