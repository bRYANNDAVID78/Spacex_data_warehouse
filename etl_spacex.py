import os
import time
from datetime import datetime
import psycopg2
import requests

BASE_API = "https://api.spacexdata.com"
HEADERS = {
    "User-Agent": "SpaceX-DataWarehouse-IPN-ESCOM/1.0",
    "Accept": "application/json"
}

MESES_ES = {
    1: "Enero", 2: "Febrero", 3: "Marzo", 4: "Abril",
    5: "Mayo", 6: "Junio", 7: "Julio", 8: "Agosto",
    9: "Septiembre", 10: "Octubre", 11: "Noviembre", 12: "Diciembre"
}

CATALOGO_ORBITAS = {
    "LEO": ("Orbita Terrestre Baja (Low Earth Orbit)", "Baja (< 2,000 km)"),
    "ISS": ("Estacion Espacial Internacional", "Baja (< 2,000 km)"),
    "VLEO": ("Orbita Terrestre Muy Baja", "Baja (< 2,000 km)"),
    "SSO": ("Orbita Heliosincrona", "Baja (< 2,000 km)"),
    "PO": ("Orbita Polar", "Baja (< 2,000 km)"),
    "MEO": ("Orbita Terrestre Media", "Media (2,000 - 35,786 km)"),
    "GTO": ("Orbita de Transferencia Geoestacionaria", "Alta / Transferencia"),
    "HEO": ("Orbita Terrestre Alta", "Alta (> 35,786 km)"),
    "TLI": ("Inyeccion Trans-Lunar", "Espacio Cislunar"),
    "HCO": ("Orbita Heliocentrica", "Espacio Profundo"),
    "ES-L1": ("Punto de Lagrange Sol-Tierra L1", "Espacio Profundo"),
    "SO": ("Orbita Suborbital", "Suborbital"),
    "DESCONOCIDA": ("No especificada en telemetria", "Sin clasificar")
}


def obtener_json_seguro(ruta, reintentos=3):
    url = f"{BASE_API}{ruta}"
    ultimo_error = None
    for intento in range(1, reintentos + 1):
        try:
            resp = requests.get(url, headers=HEADERS, timeout=45)
            resp.raise_for_status()
            texto = (resp.text or "").strip()
            if not texto:
                raise ValueError(f"Respuesta vacia desde {ruta}")
            return resp.json()
        except Exception as exc:
            ultimo_error = exc
            if intento < reintentos:
                time.sleep(2 * intento)
    raise RuntimeError(f"Error al obtener JSON de {ruta}: {ultimo_error}")


def get_db_connection():
    database_url = os.getenv("DATABASE_URL")
    if database_url:
        if database_url.startswith("postgres://"):
            database_url = database_url.replace("postgres://", "postgresql://", 1)
        if "render.com" in database_url and "sslmode=" not in database_url:
            sep = "&" if "?" in database_url else "?"
            database_url = f"{database_url}{sep}sslmode=require"
        return psycopg2.connect(database_url)
    return psycopg2.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=os.getenv("DB_PORT", "5433"),
        dbname=os.getenv("DB_NAME", "dw_spacex_db"),
        user=os.getenv("DB_USER", "admin_dw"),
        password=os.getenv("DB_PASSWORD", "dw_password_2026")
    )


def esperar_postgres(reintentos=30, espera=2):
    for intento in range(1, reintentos + 1):
        try:
            conn = get_db_connection()
            conn.close()
            return
        except Exception as exc:
            print(f"[DB] Esperando PostgreSQL ({intento}/{reintentos}): {exc}", flush=True)
            time.sleep(espera)
    raise RuntimeError("No se pudo conectar a PostgreSQL.")


def inicializar_esquema(conn):
    with open("schema.sql", "r", encoding="utf-8") as f:
        sql = f.read()
    with conn.cursor() as cur:
        cur.execute(sql)
    conn.commit()


def ejecutar_etl():
    rockets = obtener_json_seguro("/v4/rockets")
    launchpads = obtener_json_seguro("/v4/launchpads")
    payloads = obtener_json_seguro("/v4/payloads")
    launches = obtener_json_seguro("/v5/launches")

    valid_rockets = {r["id"] for r in rockets}
    valid_pads = {lp["id"] for lp in launchpads}
    rocket_cost_map = {r["id"]: int(r.get("cost_per_launch") or 0) for r in rockets}
    payload_map = {
        p["id"]: {
            "mass_kg": float(p["mass_kg"]) if p.get("mass_kg") is not None else 0.0,
            "orbit": (p.get("orbit") or "DESCONOCIDA").strip().upper()
        }
        for p in payloads
    }

    conn = get_db_connection()
    inicializar_esquema(conn)

    try:
        with conn.cursor() as cur:
            cur.execute("SET search_path TO dw_spacex;")

            for code, (desc, cat) in CATALOGO_ORBITAS.items():
                cur.execute("""
                    INSERT INTO dim_orbita (orbita_key, descripcion_orbita, categoria_altitud)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (orbita_key) DO UPDATE SET
                        descripcion_orbita = EXCLUDED.descripcion_orbita,
                        categoria_altitud = EXCLUDED.categoria_altitud;
                """, (code, desc, cat))

            cur.execute("""
                INSERT INTO dim_cohete VALUES
                ('DESCONOCIDO', 'No especificado', 'SpaceX', 'United States', FALSE, 0, 0, 0)
                ON CONFLICT (cohete_id) DO NOTHING;
            """)
            for r in rockets:
                reutilizable = bool(r.get("first_stage", {}).get("reusable", False))
                altura = float((r.get("height") or {}).get("meters") or 0)
                masa = int((r.get("mass") or {}).get("kg") or 0)
                cur.execute("""
                    INSERT INTO dim_cohete (
                        cohete_id, nombre_cohete, empresa, pais, es_reutilizable,
                        costo_lanzamiento_usd, altura_metros, masa_despegue_kg
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (cohete_id) DO UPDATE SET
                        nombre_cohete = EXCLUDED.nombre_cohete,
                        es_reutilizable = EXCLUDED.es_reutilizable,
                        costo_lanzamiento_usd = EXCLUDED.costo_lanzamiento_usd;
                """, (
                    r["id"], r["name"], r.get("company", "SpaceX"),
                    r.get("country", "United States"), reutilizable,
                    int(r.get("cost_per_launch") or 0), altura, masa
                ))

            cur.execute("""
                INSERT INTO dim_plataforma VALUES
                ('DESCONOCIDA', 'N/A', 'Plataforma no especificada', 'N/A', 'N/A', 0, 0)
                ON CONFLICT (launchpad_id) DO NOTHING;
            """)
            for lp in launchpads:
                cur.execute("""
                    INSERT INTO dim_plataforma (
                        launchpad_id, codigo_corto, nombre_completo, localidad, region, latitud, longitud
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (launchpad_id) DO UPDATE SET
                        nombre_completo = EXCLUDED.nombre_completo,
                        localidad = EXCLUDED.localidad,
                        region = EXCLUDED.region;
                """, (
                    lp["id"], lp["name"], lp.get("full_name", lp["name"]),
                    lp.get("locality", "N/A"), lp.get("region", "N/A"),
                    lp.get("latitude", 0.0), lp.get("longitude", 0.0)
                ))

            insertados = 0
            for launch in launches:
                if launch.get("upcoming") is True:
                    continue

                dt = datetime.fromisoformat(launch["date_utc"].replace("Z", "+00:00"))
                tiempo_key = int(dt.strftime("%Y%m%d"))
                anio = dt.year
                decada = f"{(anio // 10) * 10}s"
                trimestre = (dt.month - 1) // 3 + 1

                cur.execute("""
                    INSERT INTO dim_tiempo (tiempo_key, fecha, anio, decada, trimestre, mes, nombre_mes)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (tiempo_key) DO NOTHING;
                """, (tiempo_key, dt.date(), anio, decada, trimestre, dt.month, MESES_ES[dt.month]))

                masa_total = 0.0
                orbita = "DESCONOCIDA"
                for pid in (launch.get("payloads") or []):
                    pdata = payload_map.get(pid)
                    if pdata:
                        masa_total += pdata["mass_kg"]
                        if orbita == "DESCONOCIDA" and pdata["orbit"] in CATALOGO_ORBITAS:
                            orbita = pdata["orbit"]

                raw_rocket = launch.get("rocket")
                cohete_id = raw_rocket if raw_rocket in valid_rockets else "DESCONOCIDO"

                raw_pad = launch.get("launchpad")
                launchpad_id = raw_pad if raw_pad in valid_pads else "DESCONOCIDA"

                costo_usd = rocket_cost_map.get(cohete_id, 0)

                cur.execute("""
                    INSERT INTO fact_lanzamientos (
                        lanzamiento_id, numero_vuelo, nombre_mision, tiempo_key,
                        cohete_id, launchpad_id, orbita_key, fue_exitoso,
                        cantidad_tripulantes, masa_total_carga_kg, costo_estimado_usd
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (lanzamiento_id) DO UPDATE SET
                        fue_exitoso = EXCLUDED.fue_exitoso,
                        masa_total_carga_kg = EXCLUDED.masa_total_carga_kg,
                        costo_estimado_usd = EXCLUDED.costo_estimado_usd;
                """, (
                    launch["id"], launch["flight_number"], launch["name"],
                    tiempo_key, cohete_id, launchpad_id, orbita,
                    launch.get("success"), len(launch.get("crew") or []),
                    round(masa_total, 2), costo_usd
                ))
                insertados += 1

        conn.commit()
        return {
            "status": "ok",
            "cohetes": len(rockets),
            "plataformas": len(launchpads),
            "lanzamientos_reales_cargados": insertados
        }
    finally:
        conn.close()


def arranque_autonomo():
    try:
        esperar_postgres()
        conn = get_db_connection()
        try:
            inicializar_esquema(conn)
            with conn.cursor() as cur:
                cur.execute("SELECT COUNT(*) FROM dw_spacex.fact_lanzamientos;")
                total = cur.fetchone()[0]
        finally:
            conn.close()

        if total == 0:
            print("[ETL] Inicializando Data Warehouse...", flush=True)
            res = ejecutar_etl()
            print("[ETL] Carga completada:", res, flush=True)
        else:
            print(f"[ETL] Data Warehouse activo con {total} misiones.", flush=True)
    except Exception as exc:
        print(f"[ETL] Aviso al iniciar: {exc}", flush=True)