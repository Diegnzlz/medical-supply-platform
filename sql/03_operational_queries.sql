-- CONSULTA 1 (JOIN + Filtros + Ordenamiento):
-- Comparar todas las ofertas disponibles para solicitudes abiertas en La Guaira, ordenadas por precio.
SELECT
    s.id AS solicitud_id,
    s.hospital_origen,
    s.descripcion_libre,
    p.nombre_comercial AS proveedor,
    p.plan,
    c.marca_ofertada,
    c.precio_unitario_usd,
    (c.precio_unitario_usd * s.cantidad) AS total_usd,
    c.disponibilidad
FROM solicitudes s
INNER JOIN cotizaciones c ON s.id = c.solicitud_id
INNER JOIN proveedores p ON c.proveedor_id = p.id
WHERE s.estado = 'abierta'
  AND p.despacha_la_guaira = TRUE
ORDER BY s.id ASC, c.precio_unitario_usd ASC;


-- CONSULTA 2 (Agregaciones + GROUP BY + Cálculo de intervalos):
-- Medir el desempeño de cada casa médica: total de ofertas enviadas y tiempo promedio de respuesta en minutos.
SELECT
    p.nombre_comercial,
    p.plan,
    COUNT(c.id) AS total_ofertas,
    ROUND(
        AVG(EXTRACT(EPOCH FROM (c.creado_en - s.creado_en)) / 60)::NUMERIC,
        1
    ) AS tiempo_promedio_respuesta_min,
    MIN(c.precio_unitario_usd) AS oferta_minima_usd
FROM proveedores p
LEFT JOIN cotizaciones c ON p.id = c.proveedor_id
LEFT JOIN solicitudes s ON c.solicitud_id = s.id
GROUP BY p.id, p.nombre_comercial, p.plan
ORDER BY tiempo_promedio_respuesta_min ASC NULLS LAST;


-- CONSULTA 3 (CTE + Función de ventana ROW_NUMBER):
-- Obtener la mejor oferta (más económica) por cada solicitud abierta sin duplicar filas.
WITH ofertas_rankeadas AS (
    SELECT
        s.id AS solicitud_id,
        s.descripcion_libre,
        s.urgencia,
        p.nombre_comercial AS mejor_proveedor,
        c.precio_unitario_usd,
        c.disponibilidad,
        ROW_NUMBER() OVER (
            PARTITION BY s.id
            ORDER BY c.precio_unitario_usd ASC, c.creado_en ASC
        ) AS posicion
    FROM solicitudes s
    INNER JOIN cotizaciones c ON s.id = c.solicitud_id
    INNER JOIN proveedores p ON c.proveedor_id = p.id
    WHERE s.estado = 'abierta'
)
SELECT
    solicitud_id,
    descripcion_libre,
    urgencia,
    mejor_proveedor,
    precio_unitario_usd,
    disponibilidad
FROM ofertas_rankeadas
WHERE posicion = 1;


-- CONSULTA 4 (Subconsulta con NOT EXISTS):
-- Detectar solicitudes abiertas que aún NO tienen ninguna oferta (para disparar alertas de rescate).
SELECT
    s.id,
    s.hospital_origen,
    s.descripcion_libre,
    s.urgencia,
    ROUND(EXTRACT(EPOCH FROM (NOW() - s.creado_en)) / 60) AS minutos_sin_respuesta
FROM solicitudes s
WHERE s.estado = 'abierta'
  AND NOT EXISTS (
      SELECT 1
      FROM cotizaciones c
      WHERE c.solicitud_id = s.id
  )
ORDER BY minutos_sin_respuesta DESC;