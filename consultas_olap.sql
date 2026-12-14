SET search_path TO dw_spacex;

-- 1. Conteo general del Esquema Estrella
SELECT 'fact_lanzamientos' AS tabla, COUNT(*) AS filas FROM fact_lanzamientos
UNION ALL SELECT 'dim_tiempo', COUNT(*) FROM dim_tiempo
UNION ALL SELECT 'dim_cohete', COUNT(*) FROM dim_cohete
UNION ALL SELECT 'dim_plataforma', COUNT(*) FROM dim_plataforma
UNION ALL SELECT 'dim_orbita', COUNT(*) FROM dim_orbita;

-- 2. Cubo OLAP con ROLLUP (Cohete x Decada)
SELECT
    COALESCE(c.nombre_cohete, 'TOTAL FLOTA') AS cohete,
    COALESCE(t.decada, 'Todas las decadas')  AS decada,
    COUNT(f.lanzamiento_id)                  AS total_vuelos,
    SUM(CASE WHEN f.fue_exitoso THEN 1 ELSE 0 END) AS exitosos,
    ROUND(SUM(f.masa_total_carga_kg), 2)     AS masa_total_kg,
    SUM(f.costo_estimado_usd)                AS inversion_usd
FROM fact_lanzamientos f
JOIN dim_cohete c ON f.cohete_id = c.cohete_id
JOIN dim_tiempo t ON f.tiempo_key = t.tiempo_key
GROUP BY ROLLUP (c.nombre_cohete, t.decada)
ORDER BY c.nombre_cohete NULLS LAST, t.decada NULLS LAST;

-- 3. Eficiencia USD por kg por Orbita Destino
SELECT
    o.orbita_key,
    o.descripcion_orbita,
    COUNT(f.lanzamiento_id) AS misiones,
    ROUND(100.0 * AVG(CASE WHEN f.fue_exitoso THEN 1.0 ELSE 0.0 END), 1) AS tasa_exito_pct,
    ROUND(SUM(f.costo_estimado_usd)::numeric / NULLIF(SUM(f.masa_total_carga_kg), 0), 2) AS usd_por_kg
FROM fact_lanzamientos f
JOIN dim_orbita o ON f.orbita_key = o.orbita_key
GROUP BY o.orbita_key, o.descripcion_orbita
ORDER BY misiones DESC;