# Data Warehouse Espacial (dw_spacex) - PostgreSQL + API ETL

Almacen de datos analitico (OLAP) implementado en PostgreSQL 16 bajo un esquema en estrella (Star Schema), alimentado automaticamente con datos historicos reales desde la API oficial de SpaceX ([https://api.spacexdata.com](https://api.spacexdata.com)) mediante Python + Flask + Gunicorn.

## Arquitectura del Esquema en Estrella
- fact_lanzamientos: Tabla de hechos con metricas de vuelo (masa_total_carga_kg, costo_estimado_usd, cantidad_tripulantes, fue_exitoso).
- dim_tiempo: Jerarquia temporal (fecha, anio, decada, trimestre, mes, nombre_mes).
- dim_cohete: Vehiculos de lanzamiento, reutilizacion y costo por lanzamiento.
- dim_plataforma: Sitios de lanzamiento y coordenadas geograficas.
- dim_orbita: Clasificacion de orbitas destino y rango de altitud.
- vw_hechos_completos: Vista analitica desnormalizada para consultas BI rapidas.

## Ejecucion Local (Docker Compose)

    docker compose up --build -d

- Consola Web y API: http://localhost:5000
- PostgreSQL (pgAdmin): localhost:5433 | Base: dw_spacex_db | Usuario: admin_dw | Contrasena: dw_password_2026

## Endpoints Principales
- GET / : Consola web interactiva para cubos OLAP y consultas SELECT.
- GET /api/estado : Conteo de registros en hechos y dimensiones.
- POST /api/etl/sincronizar : Extraccion, transformacion y carga (UPSERT) en vivo.
- GET /api/olap/cubo-cohetes : Agregacion multidimensional ROLLUP por cohete y decada.
- GET /api/olap/orbitas : Tasa de exito y costo USD/kg por orbita.
- POST /api/olap/sql : Ejecutor de consultas analiticas SELECT.