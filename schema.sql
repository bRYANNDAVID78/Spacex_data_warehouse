CREATE SCHEMA IF NOT EXISTS dw_spacex;
SET search_path TO dw_spacex;

-- Dimension 1: Tiempo
CREATE TABLE IF NOT EXISTS dim_tiempo (
    tiempo_key      INT PRIMARY KEY,
    fecha           DATE NOT NULL UNIQUE,
    anio            INT NOT NULL,
    decada          VARCHAR(10) NOT NULL,
    trimestre       INT NOT NULL CHECK (trimestre BETWEEN 1 AND 4),
    mes             INT NOT NULL CHECK (mes BETWEEN 1 AND 12),
    nombre_mes      VARCHAR(15) NOT NULL
);

-- Dimension 2: Cohete
CREATE TABLE IF NOT EXISTS dim_cohete (
    cohete_id               VARCHAR(30) PRIMARY KEY,
    nombre_cohete           VARCHAR(60) NOT NULL,
    empresa                 VARCHAR(60) NOT NULL,
    pais                    VARCHAR(40) NOT NULL,
    es_reutilizable         BOOLEAN NOT NULL,
    costo_lanzamiento_usd   BIGINT NOT NULL,
    altura_metros           NUMERIC(6,2) NOT NULL DEFAULT 0,
    masa_despegue_kg        BIGINT NOT NULL DEFAULT 0
);

-- Dimension 3: Plataforma de Lanzamiento
CREATE TABLE IF NOT EXISTS dim_plataforma (
    launchpad_id        VARCHAR(30) PRIMARY KEY,
    codigo_corto        VARCHAR(40) NOT NULL,
    nombre_completo     VARCHAR(120) NOT NULL,
    localidad           VARCHAR(60) NOT NULL,
    region              VARCHAR(60) NOT NULL,
    latitud             NUMERIC(9,5) NOT NULL,
    longitud            NUMERIC(9,5) NOT NULL
);

-- Dimension 4: Orbita Destino
CREATE TABLE IF NOT EXISTS dim_orbita (
    orbita_key          VARCHAR(25) PRIMARY KEY,
    descripcion_orbita  VARCHAR(80) NOT NULL,
    categoria_altitud   VARCHAR(35) NOT NULL
);

-- Tabla de Hechos Central: Lanzamientos Espaciales Reales
CREATE TABLE IF NOT EXISTS fact_lanzamientos (
    lanzamiento_id          VARCHAR(30) PRIMARY KEY,
    numero_vuelo            INT NOT NULL,
    nombre_mision           VARCHAR(100) NOT NULL,
    tiempo_key              INT NOT NULL REFERENCES dim_tiempo(tiempo_key),
    cohete_id               VARCHAR(30) NOT NULL REFERENCES dim_cohete(cohete_id),
    launchpad_id            VARCHAR(30) NOT NULL REFERENCES dim_plataforma(launchpad_id),
    orbita_key              VARCHAR(25) NOT NULL REFERENCES dim_orbita(orbita_key),
    fue_exitoso             BOOLEAN,
    cantidad_tripulantes    INT NOT NULL DEFAULT 0,
    masa_total_carga_kg     NUMERIC(10,2) NOT NULL DEFAULT 0,
    costo_estimado_usd      BIGINT NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_lanz_tiempo     ON fact_lanzamientos(tiempo_key);
CREATE INDEX IF NOT EXISTS idx_lanz_cohete     ON fact_lanzamientos(cohete_id);
CREATE INDEX IF NOT EXISTS idx_lanz_plataforma ON fact_lanzamientos(launchpad_id);
CREATE INDEX IF NOT EXISTS idx_lanz_orbita     ON fact_lanzamientos(orbita_key);

CREATE OR REPLACE VIEW vw_hechos_completos AS
SELECT
    f.numero_vuelo,
    f.nombre_mision,
    t.fecha,
    t.anio,
    t.decada,
    t.trimestre,
    c.nombre_cohete,
    c.es_reutilizable,
    p.codigo_corto AS plataforma,
    p.region,
    o.orbita_key AS orbita,
    o.categoria_altitud,
    f.fue_exitoso,
    f.cantidad_tripulantes,
    f.masa_total_carga_kg,
    f.costo_estimado_usd
FROM fact_lanzamientos f
JOIN dim_tiempo t     ON f.tiempo_key   = t.tiempo_key
JOIN dim_cohete c     ON f.cohete_id    = c.cohete_id
JOIN dim_plataforma p ON f.launchpad_id = p.launchpad_id
JOIN dim_orbita o     ON f.orbita_key   = o.orbita_key;