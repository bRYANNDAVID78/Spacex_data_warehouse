SET search_path TO dw_spacex;

-- 1. Row count verification across the Star Schema
SELECT 'fact_lanzamientos' AS table_name, COUNT(*) AS row_count FROM fact_lanzamientos
UNION ALL SELECT 'dim_tiempo', COUNT(*) FROM dim_tiempo
UNION ALL SELECT 'dim_cohete', COUNT(*) FROM dim_cohete
UNION ALL SELECT 'dim_plataforma', COUNT(*) FROM dim_plataforma
UNION ALL SELECT 'dim_orbita', COUNT(*) FROM dim_orbita;

-- 2. OLAP ROLLUP Cube: Flights, success count, and total payload mass by Rocket and Decade
SELECT
    COALESCE(c.nombre_cohete, 'ALL FLEET')   AS rocket,
    COALESCE(t.decada, 'All Decades')        AS decade,
    COUNT(f.lanzamiento_id)                  AS total_flights,
    SUM(CASE WHEN f.fue_exitoso THEN 1 ELSE 0 END) AS successful_flights,
    ROUND(SUM(f.masa_total_carga_kg), 2)     AS total_payload_kg,
    SUM(f.costo_estimado_usd)                AS estimated_investment_usd
FROM fact_lanzamientos f
JOIN dim_cohete c ON f.cohete_id = c.cohete_id
JOIN dim_tiempo t ON f.tiempo_key = t.tiempo_key
GROUP BY ROLLUP (c.nombre_cohete, t.decada)
ORDER BY c.nombre_cohete NULLS LAST, t.decada NULLS LAST;

-- 3. Cost Efficiency (USD per kg) by Target Orbit
SELECT
    o.orbita_key AS orbit_code,
    o.descripcion_orbita AS orbit_description,
    o.categoria_altitud AS altitude_category,
    COUNT(f.lanzamiento_id) AS missions,
    ROUND(100.0 * AVG(CASE WHEN f.fue_exitoso THEN 1.0 ELSE 0.0 END), 1) AS success_rate_pct,
    ROUND(AVG(f.masa_total_carga_kg), 2) AS avg_payload_kg,
    ROUND(SUM(f.costo_estimado_usd)::numeric / NULLIF(SUM(f.masa_total_carga_kg), 0), 2) AS usd_per_kg
FROM fact_lanzamientos f
JOIN dim_orbita o ON f.orbita_key = o.orbita_key
GROUP BY o.orbita_key, o.descripcion_orbita, o.categoria_altitud
ORDER BY missions DESC;

-- 4. Top 10 Heaviest Missions using Window Function (RANK)
SELECT
    RANK() OVER (ORDER BY f.masa_total_carga_kg DESC) AS mass_rank,
    f.numero_vuelo AS flight_number,
    f.nombre_mision AS mission_name,
    t.fecha AS launch_date,
    c.nombre_cohete AS rocket,
    o.orbita_key AS orbit,
    f.masa_total_carga_kg AS payload_kg
FROM fact_lanzamientos f
JOIN dim_tiempo t ON f.tiempo_key = t.tiempo_key
JOIN dim_cohete c ON f.cohete_id = c.cohete_id
JOIN dim_orbita o ON f.orbita_key = o.orbita_key
WHERE f.masa_total_carga_kg > 0
ORDER BY mass_rank ASC
LIMIT 10;