-- Serie diaria nacional: una fila por fecha capturada y combustible.
SELECT p.fecha, p.producto,
       count(*)                                       AS estaciones,
       round(median(p.precio), 2)                     AS mediana,
       round(avg(p.precio), 2)                        AS promedio,
       CASE WHEN any_value(t.tope) IS NULL THEN NULL
            ELSE round(100.0 * count(*) FILTER (WHERE p.precio > t.tope) / count(*), 2)
       END                                            AS pct_arriba
FROM precios p
JOIN estaciones e USING (place_id)
LEFT JOIN topes t USING (producto)
GROUP BY p.fecha, p.producto
ORDER BY p.fecha, p.producto;
