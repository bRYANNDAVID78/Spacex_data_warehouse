import os
from flask import Flask, jsonify, render_template_string, request
from psycopg2.extras import RealDictCursor
from etl_spacex import arranque_autonomo, ejecutar_etl, get_db_connection

app = Flask(__name__)

# Se ejecuta automaticamente al arrancar (tanto en local como con Gunicorn en la nube)
arranque_autonomo()

HTML_PANEL = """
<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <title>Data Warehouse SpaceX — Consola OLAP</title>
  <style>
    body { font-family: system-ui, sans-serif; background: #0f172a; color: #e2e8f0; max-width: 1080px; margin: 24px auto; padding: 0 16px; }
    h1 { color: #38bdf8; margin-bottom: 4px; }
    p.sub { color: #94a3b8; margin-top: 0; margin-bottom: 18px; }
    .bar { display: flex; gap: 10px; flex-wrap: wrap; margin-bottom: 16px; }
    button { background: #0284c7; color: #fff; border: none; padding: 10px 16px; border-radius: 6px; cursor: pointer; font-weight: 600; }
    button:hover { background: #0369a1; }
    button.sec { background: #0f766e; }
    button.sec:hover { background: #115e59; }
    textarea { width: 100%; height: 110px; background: #1e293b; color: #f8fafc; border: 1px solid #334155; border-radius: 6px; padding: 10px; font-family: monospace; font-size: 13px; }
    pre { background: #1e293b; padding: 14px; border-radius: 6px; overflow-x: auto; max-height: 440px; border: 1px solid #334155; font-size: 13px; }
  </style>
</head>
<body>
  <h1>Data Warehouse Espacial (PostgreSQL + API ETL)</h1>
  <p class="sub">Esquema Estrella alimentado en vivo con datos historicos reales de SpaceX API</p>
  <div class="bar">
    <button onclick="cargar('/api/estado')">Estado del DW</button>
    <button onclick="cargar('/api/olap/cubo-cohetes')">Cubo ROLLUP (Cohete x Decada)</button>
    <button onclick="cargar('/api/olap/orbitas')">Analitica por Orbita</button>
    <button onclick="cargar('/api/lanzamientos?limit=15')">Ultimos 15 Lanzamientos Reales</button>
    <button class="sec" onclick="sincronizar()">Re-sincronizar ETL desde API</button>
  </div>
  <textarea id="sql">SELECT nombre_cohete, decada, COUNT(*) AS vuelos, ROUND(SUM(masa_total_carga_kg), 2) AS kg_totales
FROM dw_spacex.vw_hechos_completos
GROUP BY ROLLUP(nombre_cohete, decada)
ORDER BY nombre_cohete NULLS LAST, decada NULLS LAST;</textarea>
  <div class="bar" style="margin-top:8px;">
    <button onclick="ejecutarSQL()">Ejecutar Consulta SQL (SELECT)</button>
  </div>
  <pre id="salida">Cargando estado del Data Warehouse...</pre>
  <script>
    const out = document.getElementById('salida');
    async function cargar(url) {
      out.textContent = 'Consultando ' + url + '...';
      const r = await fetch(url);
      out.textContent = JSON.stringify(await r.json(), null, 2);
    }
    async function sincronizar() {
      out.textContent = 'Extrayendo datos reales desde api.spacexdata.com...';
      const r = await fetch('/api/etl/sincronizar', { method: 'POST' });
      out.textContent = JSON.stringify(await r.json(), null, 2);
    }
    async function ejecutarSQL() {
      out.textContent = 'Ejecutando consulta en PostgreSQL...';
      const r = await fetch('/api/olap/sql', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ query: document.getElementById('sql').value })
      });
      out.textContent = JSON.stringify(await r.json(), null, 2);
    }
    cargar('/api/estado');
  </script>
</body>
</html>
"""


@app.get("/")
def panel_web():
    return render_template_string(HTML_PANEL)


@app.get("/api/estado")
def estado_dw():
    conn = get_db_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("""
                SELECT
                    (SELECT COUNT(*) FROM dw_spacex.fact_lanzamientos) AS total_hechos_lanzamientos,
                    (SELECT COUNT(*) FROM dw_spacex.dim_tiempo)        AS dim_tiempo_filas,
                    (SELECT COUNT(*) FROM dw_spacex.dim_cohete)        AS dim_cohete_filas,
                    (SELECT COUNT(*) FROM dw_spacex.dim_plataforma)    AS dim_plataforma_filas,
                    (SELECT COUNT(*) FROM dw_spacex.dim_orbita)        AS dim_orbita_filas;
            """)
            conteos = cur.fetchone()
        return jsonify({
            "estado": "activo",
            "motor": "PostgreSQL 16",
            "esquema": "dw_spacex",
            "tablas": conteos
        }), 200
    finally:
        conn.close()


@app.post("/api/etl/sincronizar")
def api_sincronizar():
    try:
        return jsonify(ejecutar_etl()), 200
    except Exception as exc:
        return jsonify({"status": "error", "detalle": str(exc)}), 500


@app.get("/api/olap/cubo-cohetes")
def api_cubo_cohetes():
    sql = """
        SELECT
            COALESCE(c.nombre_cohete, 'TOTAL FLOTA') AS cohete,
            COALESCE(t.decada, 'Todas las decadas')  AS decada,
            COUNT(f.lanzamiento_id)                  AS total_misiones,
            SUM(CASE WHEN f.fue_exitoso THEN 1 ELSE 0 END) AS exitosas,
            ROUND(SUM(f.masa_total_carga_kg), 2)     AS masa_total_kg,
            SUM(f.costo_estimado_usd)                AS inversion_usd
        FROM dw_spacex.fact_lanzamientos f
        JOIN dw_spacex.dim_cohete c ON f.cohete_id = c.cohete_id
        JOIN dw_spacex.dim_tiempo t ON f.tiempo_key = t.tiempo_key
        GROUP BY ROLLUP (c.nombre_cohete, t.decada)
        ORDER BY c.nombre_cohete NULLS LAST, t.decada NULLS LAST;
    """
    conn = get_db_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(sql)
            return jsonify({"cubo": cur.fetchall()}), 200
    finally:
        conn.close()


@app.get("/api/olap/orbitas")
def api_orbitas():
    sql = """
        SELECT
            o.orbita_key,
            o.descripcion_orbita,
            o.categoria_altitud,
            COUNT(f.lanzamiento_id) AS misiones,
            ROUND(100.0 * AVG(CASE WHEN f.fue_exitoso THEN 1.0 ELSE 0.0 END), 1) AS tasa_exito_pct,
            ROUND(AVG(f.masa_total_carga_kg), 2) AS masa_promedio_kg,
            ROUND(SUM(f.costo_estimado_usd)::numeric / NULLIF(SUM(f.masa_total_carga_kg), 0), 2) AS usd_por_kg
        FROM dw_spacex.fact_lanzamientos f
        JOIN dw_spacex.dim_orbita o ON f.orbita_key = o.orbita_key
        GROUP BY o.orbita_key, o.descripcion_orbita, o.categoria_altitud
        ORDER BY misiones DESC;
    """
    conn = get_db_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(sql)
            return jsonify({"orbitas": cur.fetchall()}), 200
    finally:
        conn.close()


@app.get("/api/lanzamientos")
def api_lanzamientos():
    limite = min(int(request.args.get("limit", 15)), 100)
    sql = """
        SELECT *
        FROM dw_spacex.vw_hechos_completos
        ORDER BY numero_vuelo DESC
        LIMIT %s;
    """
    conn = get_db_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(sql, (limite,))
            return jsonify({"lanzamientos": cur.fetchall()}), 200
    finally:
        conn.close()


@app.post("/api/olap/sql")
def api_sql_select():
    data = request.get_json(silent=True) or {}
    query = (data.get("query") or "").strip()
    upper = query.upper()
    prohibidas = ("DROP ", "DELETE ", "UPDATE ", "INSERT ", "ALTER ", "TRUNCATE ", "CREATE ")
    if not upper.startswith("SELECT") or any(p in upper for p in prohibidas):
        return jsonify({"error": "Solo se permiten consultas analiticas SELECT."}), 400

    conn = get_db_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(query)
            filas = cur.fetchall()
        return jsonify({"filas_devueltas": len(filas), "resultados": filas}), 200
    except Exception as exc:
        return jsonify({"error": str(exc)}), 400
    finally:
        conn.close()


if __name__ == "__main__":
    puerto = int(os.getenv("PORT", "5000"))
    app.run(host="0.0.0.0", port=puerto)