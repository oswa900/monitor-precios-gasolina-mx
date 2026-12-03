-- Por estado y combustible. La densidad usa la población del Censo 2020 (INEGI).
WITH poblacion AS (
    SELECT cve_ent, sum(poblacion) AS poblacion FROM municipios GROUP BY cve_ent
), con_precio AS (
    SELECT cve_ent, count(DISTINCT place_id) AS estaciones_con_precio FROM actual GROUP BY cve_ent
)
SELECT a.cve_ent, a.estado, a.producto,
       count(*)                                       AS estaciones,
       round(median(a.precio), 2)                     AS mediana,
       min(a.precio)                                  AS minimo,
       max(a.precio)                                  AS maximo,
       count(*) FILTER (WHERE a.arriba)               AS arriba_tope,
       CASE WHEN any_value(a.tope) IS NULL THEN NULL
            ELSE round(100.0 * count(*) FILTER (WHERE a.arriba) / count(*), 2) END AS pct_arriba,
       any_value(c.estaciones_con_precio)             AS estaciones_con_precio,
       round(100000.0 * any_value(c.estaciones_con_precio) / any_value(p.poblacion), 1)
                                                      AS estaciones_por_100k_hab
FROM actual a
JOIN poblacion p USING (cve_ent)
JOIN con_precio c USING (cve_ent)
GROUP BY a.cve_ent, a.estado, a.producto
ORDER BY a.cve_ent, a.producto;
