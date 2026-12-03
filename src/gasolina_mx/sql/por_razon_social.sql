-- Por razón social (el nombre que publica la CRE), solo con varias estaciones.
-- No es la marca: la CRE no publica la marca comercial.
SELECT nombre AS razon_social, producto,
       count(*)                                       AS estaciones,
       count(DISTINCT cve_ent)                        AS estados,
       round(median(precio), 2)                       AS mediana,
       count(*) FILTER (WHERE arriba)                 AS arriba_tope,
       CASE WHEN any_value(tope) IS NULL THEN NULL
            ELSE round(100.0 * count(*) FILTER (WHERE arriba) / count(*), 2) END AS pct_arriba
FROM actual
WHERE nombre <> ''
GROUP BY nombre, producto
HAVING count(*) >= $min_razon
ORDER BY estaciones DESC, razon_social, producto;
