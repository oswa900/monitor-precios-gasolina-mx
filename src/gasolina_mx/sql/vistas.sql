-- Tablas de entrada (registradas desde Python):
--   precios(fecha DATE, place_id BIGINT, producto VARCHAR, precio DOUBLE)   solo filas válidas
--   estaciones(place_id, nombre, cre_id, lon, lat, cvegeo, cve_ent, municipio, estado,
--              poblacion, metodo, distancia_m)
--   municipios(cvegeo, cve_ent, municipio, estado, poblacion)
--   topes(producto VARCHAR, tope DOUBLE)                                     regular y diésel

-- Precios de la foto más reciente con su ubicación y su tope.
CREATE OR REPLACE VIEW actual AS
SELECT p.fecha, p.place_id, p.producto, p.precio, t.tope,
       CASE WHEN t.tope IS NULL THEN NULL ELSE p.precio > t.tope END AS arriba,
       e.nombre, e.cvegeo, e.cve_ent, e.municipio, e.estado
FROM precios p
JOIN estaciones e USING (place_id)
LEFT JOIN topes t USING (producto)
WHERE p.fecha = (SELECT max(fecha) FROM precios);
