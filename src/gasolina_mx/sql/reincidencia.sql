-- Estaciones arriba del tope en todas las capturas de los últimos $dias días con datos.
-- Una estación cuenta solo si reportó precio en todas esas capturas.
WITH fechas AS (
    SELECT DISTINCT fecha FROM precios ORDER BY fecha DESC LIMIT $dias
), ventana AS (
    SELECT p.place_id, p.producto, p.precio, p.precio > t.tope AS arriba
    FROM precios p JOIN fechas USING (fecha) JOIN topes t USING (producto)
)
SELECT v.place_id, e.nombre, e.municipio, e.estado, v.producto,
       count(*)                       AS capturas,
       round(avg(v.precio), 2)        AS precio_promedio
FROM ventana v JOIN estaciones e USING (place_id)
GROUP BY v.place_id, e.nombre, e.municipio, e.estado, v.producto
HAVING count(*) = (SELECT count(*) FROM fechas) AND bool_and(v.arriba)
ORDER BY v.producto, precio_promedio DESC;
