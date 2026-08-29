#!/usr/bin/env python3
"""Sense HAT Dashboard - public web app for Render.
Receives sensor history from the Raspberry Pi (POST /api/sync),
serves the public dashboard (GET /) and history API (GET /api/history).
"""
import os
import threading
import time

from flask import Flask, jsonify, request, Response

app = Flask(__name__)

# Secret key shared with the Pi (set as env var API_KEY on Render)
API_KEY = os.environ.get("API_KEY", "cambia-esta-clave")

# In-memory history: list of {"t": epoch, "temp":.., "humidity":.., "pressure":..}
history = []
history_lock = threading.Lock()

# Latest photo (JPEG bytes + timestamp)
photo = {"bytes": None, "time": None}
photo_lock = threading.Lock()


@app.route("/")
def index():
    return HTML


@app.route("/api/history")
def api_history():
    with history_lock:
        return jsonify(list(history))


@app.route("/api/sync", methods=["POST"])
def api_sync():
    key = request.headers.get("X-API-Key", "")
    if key != API_KEY:
        return jsonify({"ok": False, "error": "unauthorized"}), 401
    data = request.get_json(silent=True)
    if not data or "readings" not in data:
        return jsonify({"ok": False, "error": "bad payload"}), 400
    readings = data["readings"]
    if not isinstance(readings, list):
        return jsonify({"ok": False, "error": "readings must be a list"}), 400
    # Keep only valid points
    clean = []
    for r in readings:
        try:
            clean.append({
                "t": int(r["t"]),
                "temp": round(float(r["temp"]), 2),
                "humidity": round(float(r["humidity"]), 2),
                "pressure": round(float(r["pressure"]), 2),
            })
        except (KeyError, TypeError, ValueError):
            continue
    with history_lock:
        history.clear()
        history.extend(clean)
    return jsonify({"ok": True, "points": len(clean)})


@app.route("/api/photo", methods=["POST"])
def api_photo():
    key = request.headers.get("X-API-Key", "")
    if key != API_KEY:
        return jsonify({"ok": False, "error": "unauthorized"}), 401
    data = request.get_data()
    if not data:
        return jsonify({"ok": False, "error": "empty body"}), 400
    with photo_lock:
        photo["bytes"] = data
        photo["time"] = int(time.time())
    return jsonify({"ok": True, "bytes": len(data)})


@app.route("/photo")
def serve_photo():
    with photo_lock:
        data = photo["bytes"]
    if data is None:
        return Response(
            b"<svg xmlns='http://www.w3.org/2000/svg' width='800' height='600'>"
            b"<rect width='100%' height='100%' fill='#1e293b'/>"
            b"<text x='50%' y='50%' fill='#64748b' font-family='sans-serif' font-size='28' "
            b"text-anchor='middle' dominant-baseline='middle'>Sin foto aun - esperando la proxima captura</text>"
            b"</svg>",
            mimetype="image/svg+xml",
        )
    return Response(data, mimetype="image/jpeg")


@app.route("/api/photo/status")
def photo_status():
    with photo_lock:
        return jsonify({"time": photo["time"], "bytes": len(photo["bytes"]) if photo["bytes"] else 0})


@app.route("/healthz")
def healthz():
    with photo_lock:
        has_photo = photo["bytes"] is not None
    return jsonify({"ok": True, "points": len(history), "photo": has_photo})


HTML = """<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Sense HAT Dashboard</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/chartjs-adapter-date-fns@3.0.0/dist/chartjs-adapter-date-fns.bundle.min.js"></script>
<style>
  * { margin:0; padding:0; box-sizing:border-box; }
  body { font-family:'Segoe UI',system-ui,sans-serif; background:#0f172a; color:#e2e8f0;
         min-height:100vh; padding:2rem 1rem; }
  .container { max-width:900px; margin:0 auto; }
  h1 { font-size:1.4rem; margin-bottom:1rem; color:#94a3b8; font-weight:500; letter-spacing:.05em; text-align:center; }
  .badge { text-align:center; color:#475569; font-size:.8rem; margin-bottom:2rem; }
  .section-title { font-size:1rem; color:#64748b; margin:2.5rem 0 1rem; text-transform:uppercase; letter-spacing:.1em; }
  .top-grid { display:flex; gap:1.5rem; align-items:stretch; flex-wrap:wrap; justify-content:center; }
  .top-grid .left { display:flex; flex-direction:column; gap:1rem; flex:1 1 320px; max-width:560px; }
  .cards { display:flex; gap:1.5rem; flex-wrap:wrap; justify-content:center; }
  .card { background:#1e293b; border-radius:1rem; padding:1.5rem 2rem; text-align:center;
          min-width:150px; box-shadow:0 4px 20px rgba(0,0,0,.4); flex:1 1 150px; }
  .card .label { font-size:.8rem; color:#94a3b8; text-transform:uppercase; letter-spacing:.1em; }
  .card .value { font-size:2.4rem; font-weight:700; margin-top:.5rem; }
  .card .unit { font-size:1rem; color:#94a3b8; font-weight:400; }
  #temp { color:#38bdf8; }
  #humidity { color:#34d399; }
  #pressure { color:#fbbf24; }
  .time { margin-top:1rem; color:#64748b; font-size:.9rem; text-align:center; }
  .error { margin-top:1rem; color:#f87171; display:none; text-align:center; }
  .camera-card { background:#1e293b; border-radius:1rem; padding:1rem; box-shadow:0 4px 20px rgba(0,0,0,.4);
                 flex:1 1 320px; min-width:280px; display:flex; flex-direction:column; }
  .camera-card .label { font-size:.8rem; color:#94a3b8; text-transform:uppercase; letter-spacing:.1em;
                        margin-bottom:.75rem; text-align:center; }
  .camera-card img { width:100%; border-radius:.5rem; display:block; }
  .camera-card .cap { color:#475569; font-size:.75rem; margin-top:.5rem; text-align:center; }
  .camera-card .cap span { color:#94a3b8; }
  .chart-card { background:#1e293b; border-radius:1rem; padding:1.25rem 1.5rem 1rem;
                margin-bottom:1.25rem; box-shadow:0 4px 20px rgba(0,0,0,.4); }
  .chart-head { display:flex; justify-content:space-between; align-items:baseline; margin-bottom:.5rem; }
  .chart-head .label { font-size:.8rem; color:#94a3b8; text-transform:uppercase; letter-spacing:.1em; }
  .chart-head .now { font-size:1.6rem; font-weight:700; }
  .chart-wrap { position:relative; height:180px; }
  .chart-note { color:#475569; font-size:.75rem; margin-top:.5rem; }
</style>
</head>
<body>
<div class="container">
  <h1>🌡️ Sense HAT — Raspberry Pi 5</h1>
  <div class="badge">Datos enviados desde la Raspberry Pi cada minuto</div>

  <div class="section-title">Estado actual</div>
  <div class="top-grid">
    <div class="left">
      <div class="cards">
        <div class="card">
          <div class="label">Temperatura</div>
          <div class="value"><span id="temp">--</span> <span class="unit">°C</span></div>
        </div>
        <div class="card">
          <div class="label">Humedad</div>
          <div class="value"><span id="humidity">--</span> <span class="unit">%</span></div>
        </div>
        <div class="card">
          <div class="label">Presión</div>
          <div class="value"><span id="pressure">--</span> <span class="unit">hPa</span></div>
        </div>
      </div>
      <div class="time">Última lectura: <span id="time">--</span></div>
      <div class="error" id="error"></div>
    </div>
    <div class="camera-card">
      <div class="label">📷 Vista del ambiente</div>
      <img id="cam-img" src="/photo" alt="Vista del ambiente">
      <div class="cap">Foto actualizada cada 10 min · <span id="cam-time">--</span></div>
    </div>
  </div>

  <div class="section-title">Histórico (últimas 24h)</div>

  <div class="chart-card">
    <div class="chart-head">
      <div class="label">Temperatura</div>
      <div class="now" style="color:#38bdf8"><span id="temp-now">--</span> °C</div>
    </div>
    <div class="chart-wrap"><canvas id="chart-temp"></canvas></div>
    <div class="chart-note">Cada 1 min · huecos = sin medición (apagón/desconexión)</div>
  </div>

  <div class="chart-card">
    <div class="chart-head">
      <div class="label">Humedad</div>
      <div class="now" style="color:#34d399"><span id="hum-now">--</span> %</div>
    </div>
    <div class="chart-wrap"><canvas id="chart-hum"></canvas></div>
    <div class="chart-note">Cada 1 min · huecos = sin medición (apagón/desconexión)</div>
  </div>

  <div class="chart-card">
    <div class="chart-head">
      <div class="label">Presión</div>
      <div class="now" style="color:#fbbf24"><span id="pres-now">--</span> hPa</div>
    </div>
    <div class="chart-wrap"><canvas id="chart-pres"></canvas></div>
    <div class="chart-note">Cada 1 min · huecos = sin medición (apagón/desconexión)</div>
  </div>
</div>

<script>
let charts = {};

function isGap(ctx) {
  if (!ctx.p0 || !ctx.p1 || !ctx.p0.parsed || !ctx.p1.parsed) return false;
  return (ctx.p1.parsed.x - ctx.p0.parsed.x) > 5 * 60 * 1000;
}

function makeChart(id, color) {
  const ctx = document.getElementById(id).getContext('2d');
  return new Chart(ctx, {
    type: 'line',
    data: { labels: [], datasets: [{
      data: [],
      borderColor: color,
      backgroundColor: color + '22',
      fill: true,
      borderWidth: 2,
      pointRadius: 0,
      tension: 0.3,
      segment: {
        borderColor: ctx => isGap(ctx) ? 'rgba(148,163,184,0.35)' : undefined,
        borderDash: ctx => isGap(ctx) ? [6, 4] : undefined
      }
    }]},
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: {
        x: {
          type: 'time',
          time: {
            unit: 'hour',
            tooltipFormat: 'dd/MM HH:mm',
            displayFormats: { hour: 'dd/MM HH:mm' }
          },
          ticks: { color: '#64748b', maxTicksLimit: 8, maxRotation: 0 },
          grid: { color: '#334155' }
        },
        y: { ticks: { color: '#64748b' }, grid: { color: '#334155' } }
      }
    }
  });
}

function fmtH(epoch) {
  const d = new Date(epoch * 1000);
  const dd = d.getDate().toString().padStart(2,'0');
  const mm = (d.getMonth()+1).toString().padStart(2,'0');
  return dd + '/' + mm + ' ' + d.getHours().toString().padStart(2,'0') + ':' + d.getMinutes().toString().padStart(2,'0');
}

async function loadHistory() {
  try {
    const r = await fetch('/api/history');
    const data = await r.json();
    charts.temp.data.datasets[0].data = data.map(p => ({ x: p.t * 1000, y: p.temp }));
    charts.temp.update();
    charts.hum.data.datasets[0].data = data.map(p => ({ x: p.t * 1000, y: p.humidity }));
    charts.hum.update();
    charts.pres.data.datasets[0].data = data.map(p => ({ x: p.t * 1000, y: p.pressure }));
    charts.pres.update();
    if (data.length) {
      const last = data[data.length - 1];
      document.getElementById('temp').textContent = last.temp.toFixed(1);
      document.getElementById('humidity').textContent = last.humidity.toFixed(1);
      document.getElementById('pressure').textContent = last.pressure.toFixed(1);
      document.getElementById('time').textContent = fmtH(last.t);
      document.getElementById('temp-now').textContent = last.temp.toFixed(1);
      document.getElementById('hum-now').textContent = last.humidity.toFixed(1);
      document.getElementById('pres-now').textContent = last.pressure.toFixed(1);
      const el = document.getElementById('temp');
      const t = last.temp;
      if (t <= 20) el.style.color = '#38bdf8';
      else if (t <= 30) el.style.color = '#34d399';
      else if (t <= 35) el.style.color = '#fbbf24';
      else el.style.color = '#f87171';
    }
  } catch(e) {}
}

window.addEventListener('DOMContentLoaded', () => {
  charts.temp = makeChart('chart-temp', '#38bdf8');
  charts.hum  = makeChart('chart-hum', '#34d399');
  charts.pres = makeChart('chart-pres', '#fbbf24');
  loadHistory();
  setInterval(loadHistory, 30000);
  refreshCamera();
  setInterval(refreshCamera, 60000);
});

async function refreshCamera() {
  try {
    const r = await fetch('/api/photo/status');
    const d = await r.json();
    if (d.time) {
      document.getElementById('cam-time').textContent = fmtH(d.time);
      // cache-bust so the browser re-fetches the new photo
      document.getElementById('cam-img').src = '/photo?t=' + d.time;
    }
  } catch(e) {}
}
</script>
</body>
</html>"""


if __name__ == "__main__":
    # Local dev only; on Render use gunicorn (see render.yaml / README)
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
