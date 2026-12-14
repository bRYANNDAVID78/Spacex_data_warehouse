# SpaceX Data Warehouse (dw_spacex) - PostgreSQL + Automated ETL API

## Live Web App

- Public URL: https://dw-spacex-api.onrender.com


An analytical Data Warehouse (OLAP) built on PostgreSQL 16 using a Star Schema, automatically populated with real historical launch data from the official SpaceX API (https://api.spacexdata.com) via a Python + Flask + Gunicorn ETL service.

## Star Schema Architecture
- fact_lanzamientos: Central fact table storing flight metrics (payload mass in kg, estimated launch cost in USD, crew count, and mission success status).
- dim_tiempo: Time dimension hierarchy (date, year, decade, quarter, month, month name).
- dim_cohete: Launch vehicle dimension (rocket name, manufacturer, country, reusability flag, launch cost, height, liftoff mass).
- dim_plataforma: Launchpad dimension (site code, full name, locality, region, latitude, longitude).
- dim_orbita: Target orbit dimension (orbit code, description, altitude category).
- vw_hechos_completos: Pre-joined analytical view for fast Business Intelligence queries.

## Local Deployment (Docker Compose)

    docker compose up --build -d

- Web Console & REST API: http://localhost:5000
- PostgreSQL Connection: localhost:5433 | Database: dw_spacex_db | User: admin_dw | Password: dw_password_2026

## REST API & OLAP Endpoints
- GET / : Interactive web console to run OLAP cubes and custom SELECT queries.
- GET /api/estado : Row counts across the fact table and all four dimensions.
- POST /api/etl/sincronizar : Triggers a live idempotent ETL sync (UPSERT) from the SpaceX API.
- GET /api/olap/cubo-cohetes : Multidimensional ROLLUP aggregation by rocket and decade.
- GET /api/olap/orbitas : Success rate and cost efficiency (USD per kg) by target orbit.
- POST /api/olap/sql : Executes read-only analytical SELECT queries against PostgreSQL.
