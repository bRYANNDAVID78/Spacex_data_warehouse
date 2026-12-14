import os
from flask import Flask, jsonify, render_template_string, request
from psycopg2.extras import RealDictCursor
from etl_spacex import arranque_autonomo, ejecutar_etl, get_db_connection

app = Flask(__name__)

# Se ejecuta automaticamente al arrancar en local o en la nube
arranque_autonomo()

HTML_PANEL = """
<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Datawarehouse Espacial</title>
  <style>
    :root {
      --guinda-ipn: #6C1D45;
      --guinda-oscuro: #4A112E;
      --azul-escom: #0077C8;
      --cian-escom: #00A8E8;
      --fondo: #F4F7FA;
      --tarjeta: #FFFFFF;
      --texto: #1E293B;
      --suave: #64748B;
      --borde: #DCE5EE;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: "Segoe UI", system-ui, -apple-system, sans-serif;
      background: var(--fondo);
      color: var(--texto);
    }
    .encabezado {
      background: linear-gradient(120deg, var(--guinda-oscuro) 0%, var(--guinda-ipn) 55%, var(--azul-escom) 100%);
      color: #FFFFFF;
      padding: 28px 20px;
      border-bottom: 4px solid var(--cian-escom);
    }
    .encabezado-interno {
      max-width: 1120px;
      margin: 0 auto;
    }
    .encabezado h1 {
      margin: 0 0 6px 0;
      font-size: clamp(1.6rem, 3.5vw, 2.3rem);
      font-weight: 800;
      letter-spacing: 0.3px;
    }
    .encabezado p {
      margin: 0;
      font-size: 1rem;
      color: #E2F1FF;
    }
    .contenedor {
      max-width: 1120px;
      margin: 24px auto 48px auto;
      padding: 0 16px;
    }
    .barra-acciones {
      display: flex;
      gap: 10px;
      flex-wrap: wrap;
      margin-bottom: 20px;
    }
    button {
      background: var(--azul-escom);
      color: #FFFFFF;
      border: none;
      padding: 11px 16px;
      border-radius: 8px;
      cursor: pointer;
      font-size: 0.95rem;
      font-weight: 600;
      box-shadow: 0 2px 6px rgba(0, 119, 200, 0.2);
      transition: transform 0.12s ease, background 0.15s ease;
    }
    button:hover {
      background: #005FA3;
      transform: translateY(-1px);
    }
    button.actualizar {
      background: var(--guinda-ipn);
      box-shadow: 0 2px 6px rgba(108, 29, 69, 0.25);
    }
    button.actualizar:hover {
      background: var(--guinda-oscuro);
    }
    .tarjetas-resumen {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
      gap: 14px;
      margin-bottom: 22px;
    }
    .tarjeta {
      background: var(--tarjeta);
      border: 1px solid var(--borde);
      border-top: 4px solid var(--guinda-ipn);
      border-radius: 10px;
      padding: 16px;
      box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
    }
    .tarjeta:nth-child(even) {
      border-top-color: var(--azul-escom);
    }
    .tarjeta .etiqueta {
      font-size: 0.85rem;
      color: var(--suave);
      font-weight: 600;
      margin-bottom: 6px;
    }
    .tarjeta .valor {
      font-size: 1.75rem;
      font-weight: 800;
      color: var(--guinda-oscuro);
    }
    .tarjeta:nth-child(even) .valor {
      color: var(--azul-escom);
    }
    .panel-resultados {
      background: var(--tarjeta);
      border: 1px solid var(--borde);
      border-radius: 10px;
      padding: 18px;
      box-shadow: 0 2px 10px rgba(15, 23, 42, 0.05);
      overflow-x: auto;
    }
    .panel-titulo {
      margin: 0 0 14px 0;
      font-size: 1.15rem;
      font-weight: 700;
      color: var(--guinda-ipn);
      border-left: 4px solid var(--cian-escom);
      padding-left: 10px;
    }
    .mensaje-estado {
      padding: 14px;
      border-radius: 8px;
      background: #EEF6FC;
      color: #0F3D5E;
      font-weight: 500;
    }
    table {
      width: 100%;
      border-collapse: collapse;
      font-size: 0.92rem;
    }
    th {
      background: var(--guinda-ipn);
      color: #FFFFFF;
      text-align: left;
      padding: 11px 12px;
      font-weight: 600;
      white-space: nowrap;
    }
    td {
      padding: 10px 12px;
      border-bottom: 1px solid #E2E8F0;
    }
    tr:nth-child(even) td {
      background: #F8FAFC;
    }
    tr:hover td {
      background: #EAF4FC;
    }
    .badge-ok {
      display: inline-block;
      padding: 3px 9px;
      border-radius: 999px;
      font-size: 0.8rem;
      font-weight: 700;
      background: #DCFCE7;
      color: #166534;
    }
    .badge-no {
      display: inline-block;
      padding: 3px 9px;
      border-radius: 999px;
      font-size: 0.8rem;
      font-weight: 700;
      background: #FEE2E2;
      color: #991B1B;
    }
    .badge-pend {
      display: inline-block;
      padding: 3px 9px;
      border-radius: 999px;
      font-size: 0.8rem;
      font-weight: 700;
      background: #E0F2FE;
      color: #075985;
    }
  </style>
</head>
<body>
  <header class="encabezado">
    <div class="encabezado-interno">
      <h1>Datawarehouse Espacial</h1>
      <p>Consulta historica de misiones espaciales, cohetes, cargas utiles, orbitas y resultados</p>
    </div>
  </header>

  <main class="contenedor">
    <div class="barra-acciones">
      <button onclick="verLanzamientos()">Ultimas Misiones</button>
      <button onclick="verResumenCohetes()">Resumen por Cohete y Decada</button>
      <button onclick="verResumenOrbitas()">Rendimiento por Orbita</button>
      <button class="actualizar" onclick="actualizarDatos()">Actualizar Datos de Misiones</button>
    </div>

    <section class="tarjetas-resumen" id="tarjetas">
      <div class="tarjeta"><div class="etiqueta">Misiones Registradas</div><div class="valor" id="misiones-count">-</div></div>
      <div class="tarjeta"><div class="etiqueta">Modelos de Cohetes</div><div class="valor" id="cohetes-count">-</div></div>
      <div class="tarjeta"><div class="etiqueta">Sitios de Lanzamiento</div><div class="valor" id="sitios-count">-</div></div>
      <div class="tarjeta"><div class="etiqueta">Tipos de Orbita</div><div class="valor" id="orbitas-count">-</div></div>
    </section>

    <section class="panel-resultados">
      <h2 class="panel-titulo" id="titulo-seccion">Ultimas Misiones</h2>
      <div id="contenido-tabla" class="mensaje-estado">Cargando informacion espacial...</div>
    </section>
  </main>

  <script>
    const tarjetasCont = document.getElementById('tarjetas');
    const tituloSec = document.getElementById('titulo-seccion');
    const contenidoTabla = document.getElementById('contenido-tabla');

    function fmtNum(n) {
      if (n === null || n === undefined || n === '') return '0';
      const num = Number(n);
      return Number.isNaN(num) ? String(n) : num.toLocaleString('es-MX');
    }

    function fmtExito(val) {
      if (val === true) return '<span class="badge-ok">Exitosa</span>';
      if (val === false) return '<span class="badge-no">No exitosa</span>';
      return '<span class="badge-pend">Sin registro</span>';
    }

    function renderTabla(encabezados, filas) {
      if (!filas || filas.length === 0) {
        contenidoTabla.innerHTML = '<div class="mensaje-estado">Aun no hay datos cargados. Pulsa "Actualizar Datos de Misiones".</div>';
        return;
      }
      let html = '<table><thead><tr>';
      encabezados.forEach(h => { html += `<th>${h}</th>`; });
      html += '</tr></thead><tbody>';
      filas.forEach(row => {
        html += '<tr>';
        row.forEach(celda => { html += `<td>${celda}</td>`; });
        html += '</tr>';
      });
      html += '</tbody></table>';
      contenidoTabla.innerHTML = html;
    }

    async function cargarResumenGeneral() {
      try {
        const res = await fetch('/api/estado');
        const data = await res.json();
        const t = data.tablas || {};
        document.getElementById('misiones-count').textContent = fmtNum(t.total_hechos_lanzamientos);
        document.getElementById('cohetes-count').textContent = fmtNum(t.dim_cohete_filas);
        document.getElementById('sitios-count').textContent = fmtNum(t.dim_plataforma_filas);
        document.getElementById('orbitas-count').textContent = fmtNum(t.dim_orbita_filas);
      } catch (e) {
        console.error(e);
      }
    }

    async function verLanzamientos() {
      tituloSec.textContent = 'Ultimas Misiones';
      contenidoTabla.innerHTML = '<div class="mensaje-estado">Consultando misiones...</div>';
      const res = await fetch('/api/lanzamientos?limit=20');
      const data = await res.json();
      const filas = (data.lanzamientos || []).map(m => [
        `#${fmtNum(m.numero_vuelo)}`,
        `<strong>${m.nombre_mision}</strong>`,
        m.fecha,
        m.nombre_cohete,
        m.orbita,
        m.plataforma,
        `${fmtNum(m.masa_total_carga_kg)} kg`,
        fmtExito(m.fue_exitoso)
      ]);
      renderTabla(['Vuelo', 'Mision', 'Fecha', 'Cohete', 'Orbita', 'Sitio', 'Carga Util', 'Resultado'], filas);
    }

    async function verResumenCohetes() {
      tituloSec.textContent = 'Resumen por Cohete y Decada';
      contenidoTabla.innerHTML = '<div class="mensaje-estado">Calculando resumen por cohete...</div>';
      const res = await fetch('/api/olap/cubo-cohetes');
      const data = await res.json();
      const filas = (data.cubo || []).map(c => [
        `<strong>${c.cohete}</strong>`,
        c.decada,
        fmtNum(c.total_misiones),
        fmtNum(c.exitosas),
        `${fmtNum(c.masa_total_kg)} kg`,
        `$${fmtNum(c.inversion_usd)} USD`
      ]);
      renderTabla(['Cohete', 'Decada', 'Misiones', 'Exitosas', 'Carga Acumulada', 'Costo Estimado'], filas);
    }

    async function verResumenOrbitas() {
      tituloSec.textContent = 'Rendimiento por Orbita';
      contenidoTabla.innerHTML = '<div class="mensaje-estado">Calculando rendimiento por orbita...</div>';
      const res = await fetch('/api/olap/orbitas');
      const data = await res.json();
      const filas = (data.orbitas || []).map(o => [
        `<strong>${o.orbita_key}</strong>`,
        o.descripcion_orbita,
        o.categoria_altitud,
        fmtNum(o.misiones),
        `${fmtNum(o.tasa_exito_pct)}%`,
        `${fmtNum(o.masa_promedio_kg)} kg`,
        `$${fmtNum(o.usd_por_kg)} / kg`
      ]);
      renderTabla(['Orbita', 'Descripcion', 'Altitud', 'Misiones', 'Exito', 'Carga Promedio', 'Costo por Kg'], filas);
    }

    async function actualizarDatos() {
      tituloSec.textContent = 'Actualizando Datos de Misiones';
      contenidoTabla.innerHTML = '<div class="mensaje-estado">Sincronizando informacion historica de misiones... espera unos segundos.</div>';
      const res = await fetch('/api/etl/sincronizar', { method: 'POST' });
      const info = await res.json();
      await cargarResumenGeneral();
      await verLanzamientos();
      if (info && info.lanzamientos_reales_cargados !== undefined) {
        contenidoTabla.insertAdjacentHTML(
          'afterbegin',
          `<div class="mensaje-estado" style="margin-bottom:12px;">Listo: se sincronizaron ${fmtNum(info.lanzamientos_reales_cargados)} misiones.</div>`
        );
      }
    }

    cargarResumenGeneral();
    verLanzamientos();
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
            COALESCE(c.nombre_cohete, 'TOTAL GENERAL') AS cohete,
            COALESCE(t.decada, 'Todas las decadas')    AS decada,
            COUNT(f.lanzamiento_id)                    AS total_misiones,
            SUM(CASE WHEN f.fue_exitoso THEN 1 ELSE 0 END) AS exitosas,
            ROUND(SUM(f.masa_total_carga_kg), 2)       AS masa_total_kg,
            SUM(f.costo_estimado_usd)                  AS inversion_usd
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
    limite = min(int(request.args.get("limit", 20)), 100)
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


if __name__ == "__main__":
    puerto = int(os.getenv("PORT", "5000"))
    app.run(host="0.0.0.0", port=puerto)