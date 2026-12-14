import os
import time
from datetime import datetime
import psycopg2
import requests

BASE_API = "https://api.spacexdata.com"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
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

RESPALDO_COHETES = [
    {"id": "falcon1", "name": "Falcon 1", "company": "SpaceX", "country": "Republic of the Marshall Islands", "first_stage": {"reusable": False}, "cost_per_launch": 6700000, "height": {"meters": 22.25}, "mass": {"kg": 30146}},
    {"id": "falcon9", "name": "Falcon 9", "company": "SpaceX", "country": "United States", "first_stage": {"reusable": True}, "cost_per_launch": 50000000, "height": {"meters": 70.0}, "mass": {"kg": 549054}},
    {"id": "falconheavy", "name": "Falcon Heavy", "company": "SpaceX", "country": "United States", "first_stage": {"reusable": True}, "cost_per_launch": 90000000, "height": {"meters": 70.0}, "mass": {"kg": 1420788}},
    {"id": "starship", "name": "Starship", "company": "SpaceX", "country": "United States", "first_stage": {"reusable": True}, "cost_per_launch": 7000000, "height": {"meters": 118.0}, "mass": {"kg": 1335000}}
]

RESPALDO_PLATAFORMAS = [
    {"id": "5e9e4501f509094ba4566f84", "name": "Kwajalein Atoll", "full_name": "Kwajalein Atoll Omelek Island", "locality": "Omelek Island", "region": "Marshall Islands", "latitude": 9.0477206, "longitude": 167.7431292},
    {"id": "5e9e4501f509094189566f88", "name": "CCAFS SLC 40", "full_name": "Cape Canaveral Space Force Station Space Launch Complex 40", "locality": "Cape Canaveral", "region": "Florida", "latitude": 28.5618571, "longitude": -80.577366},
    {"id": "5e9e4502f5090995de566f86", "name": "KSC LC 39A", "full_name": "Kennedy Space Center Historic Launch Complex 39A", "locality": "Cape Canaveral", "region": "Florida", "latitude": 28.6080585, "longitude": -80.6039558},
    {"id": "5e9e4502f509092b78566f87", "name": "VAFB SLC 4E", "full_name": "Vandenberg Space Force Base Space Launch Complex 4E", "locality": "Lompoc", "region": "California", "latitude": 34.632093, "longitude": -120.610829}
]

RESPALDO_CARGAS = {
    "p1": {"mass_kg": 20.0, "orbit": "LEO"},
    "p2": {"mass_kg": 180.0, "orbit": "LEO"},
    "p3": {"mass_kg": 525.0, "orbit": "LEO"},
    "p4": {"mass_kg": 2490.0, "orbit": "ISS"},
    "p5": {"mass_kg": 3170.0, "orbit": "GTO"},
    "p6": {"mass_kg": 9600.0, "orbit": "SSO"},
    "p7": {"mass_kg": 15600.0, "orbit": "VLEO"},
    "p8": {"mass_kg": 60000.0, "orbit": "LEO"}
}

RESPALDO_LANZAMIENTOS = [
    {"id": "l01", "flight_number": 1, "name": "FalconSat", "date_utc": "2006-03-24T22:30:00.000Z", "rocket": "falcon1", "launchpad": "5e9e4501f509094ba4566f84", "success": False, "upcoming": False, "payloads": ["p1"], "crew": []},
    {"id": "l02", "flight_number": 4, "name": "RatSat", "date_utc": "2008-09-28T23:15:00.000Z", "rocket": "falcon1", "launchpad": "5e9e4501f509094ba4566f84", "success": True, "upcoming": False, "payloads": ["p2"], "crew": []},
    {"id": "l03", "flight_number": 6, "name": "COTS Demo Flight 1", "date_utc": "2010-12-08T15:43:00.000Z", "rocket": "falcon9", "launchpad": "5e9e4501f509094189566f88", "success": True, "upcoming": False, "payloads": ["p3"], "crew": []},
    {"id": "l04", "flight_number": 20, "name": "CRS-7", "date_utc": "2015-06-28T14:21:00.000Z", "rocket": "falcon9", "launchpad": "5e9e4501f509094189566f88", "success": False, "upcoming": False, "payloads": ["p4"], "crew": []},
    {"id": "l05", "flight_number": 35, "name": "SES-10", "date_utc": "2017-03-30T22:27:00.000Z", "rocket": "falcon9", "launchpad": "5e9e4502f5090995de566f86", "success": True, "upcoming": False, "payloads": ["p5"], "crew": []},
    {"id": "l06", "flight_number": 54, "name": "Falcon Heavy Demo", "date_utc": "2018-02-06T20:45:00.000Z", "rocket": "falconheavy", "launchpad": "5e9e4502f5090995de566f86", "success": True, "upcoming": False, "payloads": ["p5"], "crew": []},
    {"id": "l07", "flight_number": 80, "name": "Starlink v1.0 L1", "date_utc": "2019-11-11T14:56:00.000Z", "rocket": "falcon9", "launchpad": "5e9e4501f509094189566f88", "success": True, "upcoming": False, "payloads": ["p7"], "crew": []},
    {"id": "l08", "flight_number": 94, "name": "Demo-2", "date_utc": "2020-05-30T19:22:00.000Z", "rocket": "falcon9", "launchpad": "5e9e4502f5090995de566f86", "success": True, "upcoming": False, "payloads": ["p4"], "crew": ["c1", "c2"]},
    {"id": "l09", "flight_number": 120, "name": "Transporter-1", "date_utc": "2021-01-24T15:00:00.000Z", "rocket": "falcon9", "launchpad": "5e9e4501f509094189566f88", "success": True, "upcoming": False, "payloads": ["p6"], "crew": []},
    {"id": "l10", "flight_number": 160, "name": "Crew-4", "date_utc": "2022-04-27T07:52:00.000Z", "rocket": "falcon9", "launchpad": "5e9e4502f5090995de566f86", "success": True, "upcoming": False, "payloads": ["p4"], "crew": ["c1", "c2", "c3", "c4"]},
    {"id": "l11", "flight_number": 195, "name": "Starlink Group 5-1", "date_utc": "2023-01-19T15:43:00.000Z", "rocket": "falcon9", "launchpad": "5e9e4502f5090995de566f86", "success": True, "upcoming": False, "payloads": ["p7"], "crew": []},
    {"id": "l12", "flight_number": 220, "name": "IFT-2 Starship", "date_utc": "2023-11-18T13:02:00.000Z", "rocket": "starship", "launchpad": "5e9e4501f509094189566f88", "success": True, "upcoming": False, "payloads": ["p8"], "crew": []},
    {"id": "l13", "flight_number": 250, "name": "IFT-4 Starship", "date_utc": "2024-06-06T12:50:00.000Z", "rocket": "starship", "launchpad": "5e9e4501f509094189566f88", "success": True, "upcoming": False, "payloads": ["p8"], "crew": []},
    {"id": "l14", "flight_number": 275, "name": "Starlink Group 10-6", "date_utc": "2024-10-15T06:10:00.000Z", "rocket": "falcon9", "launchpad": "5e9e4502f509092b78566f87", "success": True, "upcoming": False, "payloads": ["p7"], "crew": []},
    {"id": "l15", "flight_number": 300, "name": "Crew-10", "date_utc": "2025-03-14T23:03:00.000Z", "rocket": "falcon9", "launchpad": "5e9e4502f5090995de566f86", "success": True, "upcoming": False, "payloads": ["p4"], "crew": ["c1", "c2", "c3", "c4"]},
    {"id": "l16", "flight_number": 325, "name": "Starlink Group 12-4", "date_utc": "2026-02-18T02:15:00.000Z", "rocket": "falcon9", "launchpad": "5e9e4502f509092b78566f87", "success": True, "upcoming": False, "payloads": ["p7"], "crew": []}
]


def obtener_json_seguro(ruta, reintentos=2):
    url = f"{BASE_API}{ruta}"
    ultimo_error = None
    for intento in range(1, reintentos + 1):
        try:
            resp = requests.get(url, headers=HEADERS, timeout=15)
            resp.raise_for_status()
            texto = (resp.text or "").strip()
            if not texto:
                raise ValueError(f"Respuesta vacia desde {ruta}")
            return resp.json()
        except Exception as exc:
            ultimo_error = exc
            if intento < reintentos:
                time.sleep(1)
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
    fuente_usada = "API externa de lanzamientos"
    try:
        rockets = obtener_json_seguro("/v4/rockets")
        launchpads = obtener_json_seguro("/v4/launchpads")
        payloads = obtener_json_seguro("/v4/payloads")
        launches = obtener_json_seguro("/v5/launches")
        payload_map = {
            p["id"]: {
                "mass_kg": float(p["mass_kg"]) if p.get("mass_kg") is not None else 0.0,
                "orbit": (p.get("orbit") or "DESCONOCIDA").strip().upper()
            }
            for p in payloads
        }
    except Exception as exc:
        print(f"[ETL] Fuente externa no disponible ({exc}). Usando catalogo historico de respaldo...", flush=True)
        fuente_usada = "Catalogo historico integrado"
        rockets = RESPALDO_COHETES
        launchpads = RESPALDO_PLATAFORMAS
        payload_map = RESPALDO_CARGAS
        launches = RESPALDO_LANZAMIENTOS

    valid_rockets = {r["id"] for r in rockets}
    valid_pads = {lp["id"] for lp in launchpads}
    rocket_cost_map = {r["id"]: int(r.get("cost_per_launch") or 0) for r in rockets}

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
            "fuente": fuente_usada,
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