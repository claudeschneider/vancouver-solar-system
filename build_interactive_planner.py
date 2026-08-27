import json
import math
import urllib.request
from pathlib import Path

PROJECT = Path(__file__).resolve().parent
OUT = PROJECT / "vancouver_solar_system_planner.html"

OVERPASS_ENDPOINTS = [
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass-api.de/api/interpreter",
]
# Split into smaller boxes so Overpass does not time out. We fetch all foot,
# cycle, path, and pedestrian geometries, then keep only the ones close to our
# coarse waterfront route.
BBOXES = [
    "49.285,-123.175,49.322,-123.105",  # Stanley Park
    "49.270,-123.145,49.292,-123.095",  # Coal Harbour, English Bay, False Creek north
    "49.260,-123.160,49.276,-123.100",  # False Creek south
    "49.268,-123.180,49.282,-123.130",  # Kitsilano and Vanier
]


def fetch_overpass():
    by_id = {}
    for box_index, bbox in enumerate(BBOXES):
        query = f'''[out:json][timeout:60];
way["highway"~"footway|cycleway|path|pedestrian"]({bbox});
out tags geom;'''
        last_error = None
        for endpoint in OVERPASS_ENDPOINTS:
            try:
                req = urllib.request.Request(
                    endpoint,
                    data=query.encode("utf-8"),
                    headers={"User-Agent": "Hermes Vancouver solar system planner"},
                )
                with urllib.request.urlopen(req, timeout=90) as r:
                    data = json.load(r)
                break
            except Exception as exc:
                last_error = exc
        else:
            raise RuntimeError(f"All Overpass endpoints failed for bbox {bbox}: {last_error}")
        for el in data.get("elements", []):
            geom = el.get("geometry") or []
            if len(geom) < 2:
                continue
            tags = el.get("tags", {})
            coords = [[pt["lat"], pt["lon"]] for pt in geom]
            name = tags.get("name", "unnamed")
            # Keep the path graph focused: include named Seawall and Seaside
            # ways anywhere in the area, plus unnamed paths close to the rough
            # waterfront route pins.
            keep_by_name = any(token in name.lower() for token in ["seawall", "seaside", "false creek", "kitsilano", "vanier", "english bay", "science world"])
            keep_by_corridor = box_index == 0 or min_distance_to_route_m(coords) <= 180
            if keep_by_name or keep_by_corridor:
                by_id[el.get("id")] = {
                    "id": el.get("id"),
                    "name": name,
                    "highway": tags.get("highway", ""),
                    "coords": coords,
                }
    return list(by_id.values())


def haversine_m(a, b):
    lat1, lon1 = map(math.radians, a)
    lat2, lon2 = map(math.radians, b)
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    x = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 6371000 * 2 * math.asin(math.sqrt(x))


DEFAULT_PINS = [
    {"name": "Coal Harbour start", "coord": [49.29110, -123.11930]},
    {"name": "Brockton Point", "coord": [49.31095, -123.11615]},
    {"name": "Prospect Point", "coord": [49.31385, -123.14680]},
    {"name": "Siwash Rock", "coord": [49.30855, -123.15920]},
    {"name": "Third Beach", "coord": [49.30210, -123.15745]},
    {"name": "English Bay", "coord": [49.28625, -123.14265]},
    {"name": "Sunset Beach", "coord": [49.27815, -123.13705]},
    {"name": "George Wainborn Park", "coord": [49.27318, -123.12928]},
    {"name": "Coopers Park", "coord": [49.27438, -123.11616]},
    {"name": "Science World Sun", "coord": [49.27338, -123.10384]},
    {"name": "Olympic Village", "coord": [49.27083, -123.10638]},
    {"name": "Cambie Bridge south", "coord": [49.26880, -123.11580]},
    {"name": "Granville Island", "coord": [49.27055, -123.13525]},
    {"name": "Kitsilano Beach", "coord": [49.27578, -123.15462]},
    {"name": "Vanier Park Space Centre finish", "coord": [49.27678, -123.14436]},
]

def latlon_to_xy_m(point, origin_lat):
    lat, lon = point
    return (
        math.radians(lon) * 6371000 * math.cos(math.radians(origin_lat)),
        math.radians(lat) * 6371000,
    )


def point_segment_distance_m(point, a, b):
    origin_lat = (point[0] + a[0] + b[0]) / 3
    px, py = latlon_to_xy_m(point, origin_lat)
    ax, ay = latlon_to_xy_m(a, origin_lat)
    bx, by = latlon_to_xy_m(b, origin_lat)
    dx, dy = bx - ax, by - ay
    denom = dx * dx + dy * dy
    if denom == 0:
        return math.hypot(px - ax, py - ay)
    t = max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / denom))
    cx, cy = ax + t * dx, ay + t * dy
    return math.hypot(px - cx, py - cy)


def min_distance_to_route_m(coords):
    route = [pin["coord"] for pin in DEFAULT_PINS]
    best = float("inf")
    sample = coords[:: max(1, len(coords) // 12)]
    if coords[-1] not in sample:
        sample.append(coords[-1])
    for point in sample:
        for a, b in zip(route, route[1:]):
            best = min(best, point_segment_distance_m(point, a, b))
            if best <= 180:
                return best
    return best


PLANETS = [
    {"name": "Mercury", "au": 0.387, "diameterKm": 4879, "color": "#9ca3af"},
    {"name": "Venus", "au": 0.723, "diameterKm": 12104, "color": "#facc15"},
    {"name": "Earth", "au": 1.000, "diameterKm": 12742, "color": "#2563eb"},
    {"name": "Mars", "au": 1.524, "diameterKm": 6779, "color": "#dc2626"},
    {"name": "Jupiter", "au": 5.203, "diameterKm": 139820, "color": "#b45309"},
    {"name": "Saturn", "au": 9.537, "diameterKm": 116460, "color": "#eab308"},
    {"name": "Uranus", "au": 19.191, "diameterKm": 50724, "color": "#67e8f9"},
    {"name": "Neptune", "au": 30.070, "diameterKm": 49244, "color": "#1d4ed8"},
]

HTML = r'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>Vancouver Solar System Seawall Planner</title>
<meta name="viewport" content="width=device-width, initial-scale=1" />
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
<style>
html, body { height: 100%; margin: 0; font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; }
#app { display: grid; grid-template-columns: 390px 1fr; height: 100%; }
#panel { padding: 16px; overflow: auto; border-right: 1px solid #ddd; background: #f8fafc; }
#map { height: 100%; }
h1 { margin: 0 0 8px; font-size: 20px; }
h2 { margin: 18px 0 8px; font-size: 14px; text-transform: uppercase; color: #475569; letter-spacing: .04em; }
label { display: block; font-size: 13px; margin: 10px 0 4px; color: #334155; }
input[type=range] { width: 100%; }
input[type=number], select { width: 100%; box-sizing: border-box; padding: 6px; }
button { padding: 7px 10px; border: 1px solid #cbd5e1; background: white; border-radius: 6px; cursor: pointer; margin: 3px 3px 3px 0; }
button:hover { background: #e2e8f0; }
.small { color: #64748b; font-size: 12px; line-height: 1.35; }
.stat { display: grid; grid-template-columns: 1fr auto; gap: 8px; font-size: 13px; margin: 3px 0; }
.good { color: #047857; }
.warn { color: #b45309; }
.bad { color: #b91c1c; }
.planet-table { width: 100%; border-collapse: collapse; font-size: 12px; background: white; }
.planet-table th, .planet-table td { border-bottom: 1px solid #e2e8f0; padding: 5px; text-align: left; vertical-align: top; }
.planet-table th { background: #e2e8f0; position: sticky; top: 0; }
.pin-list { font-size: 12px; background: white; border: 1px solid #e2e8f0; padding: 8px; border-radius: 6px; }
.legend-dot { display:inline-block; width:10px; height:10px; border-radius:50%; margin-right:5px; }
.leaflet-tooltip.planet-label { border: 0; box-shadow: 0 1px 4px #0003; font-weight: 700; }
</style>
</head>
<body>
<div id="app">
  <aside id="panel">
    <h1>Vancouver Solar System Seawall Planner</h1>
    <p class="small">Drag the numbered route pins to reshape the route. The blue line snaps through named OSM Seawall and Seaside Greenway paths where the graph connects. The thin grey lines are the underlying OSM path segments used for snapping.</p>

    <h2>Planet placement</h2>
    <label>Scale mode</label>
    <select id="scaleMode">
      <option value="real40">True scale, Science World sphere = 40 m Sun</option>
      <option value="fitJupiter">Fit Jupiter exactly to the available route</option>
      <option value="fitNeptune">Fit Neptune exactly to the available route</option>
    </select>
    <label>Sun position along route: <b id="sunKmLabel"></b></label>
    <input id="sunKm" type="range" min="0" max="25" value="0" step="0.01" />
    <label>Place planets</label>
    <select id="direction">
      <option value="backward">Backward from Sun toward earlier route pins</option>
      <option value="forward">Forward from Sun toward later route pins</option>
    </select>
    <div>
      <button id="scienceWorldBtn">Put Sun at Science World pin</button>
      <button id="coalBtn">Sun at Coal Harbour</button>
      <button id="reverseBtn">Reverse route order</button>
    </div>

    <h2>Route stats</h2>
    <div class="stat"><span>Snapped route length</span><b id="routeLen">...</b></div>
    <div class="stat"><span>Graph segments loaded</span><b id="wayCount">...</b></div>
    <div class="stat"><span>Route status</span><b id="routeStatus">...</b></div>

    <h2>Route pins</h2>
    <div class="pin-list" id="pinList"></div>
    <div>
      <button id="addPinBtn">Add pin at map centre</button>
      <button id="exportBtn">Export JSON</button>
    </div>
    <textarea id="exportBox" style="width:100%;height:120px;margin-top:8px;display:none;"></textarea>

    <h2>Planets</h2>
    <table class="planet-table">
      <thead><tr><th>Planet</th><th>Route km</th><th>Diameter</th><th>Status</th></tr></thead>
      <tbody id="planetRows"></tbody>
    </table>
  </aside>
  <main id="map"></main>
</div>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<script>
const OSM_WAYS = __OSM_WAYS__;
let pins = __DEFAULT_PINS__;
const PLANETS = __PLANETS__;
const SUN_DIAMETER_M = 40;
const SUN_DIAMETER_KM_REAL = 1392700;
const AU_KM = 149597870.7;

const map = L.map('map').setView([49.286, -123.134], 13);
L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
  maxZoom: 20,
  attribution: '&copy; OpenStreetMap contributors'
}).addTo(map);

let wayLayer = L.layerGroup().addTo(map);
let pinLayer = L.layerGroup().addTo(map);
let planetLayer = L.layerGroup().addTo(map);
let routeLine = null;
let fallbackLine = null;
let graph = null;
let routeCoords = [];
let cumulative = [];
let pinMarkers = [];

function hav(a, b) {
  const R = 6371000;
  const lat1 = a[0] * Math.PI / 180, lat2 = b[0] * Math.PI / 180;
  const dlat = lat2 - lat1, dlon = (b[1] - a[1]) * Math.PI / 180;
  const x = Math.sin(dlat/2)**2 + Math.cos(lat1)*Math.cos(lat2)*Math.sin(dlon/2)**2;
  return R * 2 * Math.asin(Math.sqrt(x));
}
function key(c) { return c[0].toFixed(6) + ',' + c[1].toFixed(6); }
function buildGraph() {
  const nodes = new Map();
  const adj = new Map();
  function ensure(c) {
    const k = key(c);
    if (!nodes.has(k)) nodes.set(k, c);
    if (!adj.has(k)) adj.set(k, []);
    return k;
  }
  for (const way of OSM_WAYS) {
    for (let i = 0; i < way.coords.length - 1; i++) {
      const a = way.coords[i], b = way.coords[i+1];
      const ka = ensure(a), kb = ensure(b), d = hav(a,b);
      adj.get(ka).push([kb,d]); adj.get(kb).push([ka,d]);
    }
  }
  // OSM often stores the walking and cycling seawall as many tiny ways whose
  // endpoints are a few metres apart instead of exactly identical. Add short
  // connector edges so the graph can route continuously through those joins.
  const entries = [...nodes.entries()];
  const cell = 0.00025;
  const grid = new Map();
  function cellKey(c) { return `${Math.floor(c[0]/cell)},${Math.floor(c[1]/cell)}`; }
  for (const [k,c] of entries) {
    const ck = cellKey(c);
    if (!grid.has(ck)) grid.set(ck, []);
    grid.get(ck).push([k,c]);
  }
  for (const [k,c] of entries) {
    const cx = Math.floor(c[0]/cell), cy = Math.floor(c[1]/cell);
    for (let dx=-1; dx<=1; dx++) for (let dy=-1; dy<=1; dy++) {
      for (const [k2,c2] of (grid.get(`${cx+dx},${cy+dy}`) || [])) {
        if (k2 <= k) continue;
        const d = hav(c,c2);
        if (d > 0 && d <= 120) { adj.get(k).push([k2,d]); adj.get(k2).push([k,d]); }
      }
    }
  }
  return {nodes, adj};
}
function nearestNode(coord) {
  let best = null, bestD = Infinity;
  for (const [k, c] of graph.nodes) {
    const d = hav(coord, c);
    if (d < bestD) { bestD = d; best = k; }
  }
  return {key: best, dist: bestD};
}
function shortestPath(start, goal) {
  if (start === goal) return [start];
  const dist = new Map([[start, 0]]), prev = new Map(), seen = new Set();
  const q = [[0, start]];
  while (q.length) {
    q.sort((a,b) => b[0] - a[0]);
    const [d,u] = q.pop();
    if (seen.has(u)) continue;
    seen.add(u);
    if (u === goal) break;
    for (const [v,w] of (graph.adj.get(u) || [])) {
      const nd = d + w;
      if (nd < (dist.get(v) ?? Infinity)) {
        dist.set(v, nd); prev.set(v, u); q.push([nd, v]);
      }
    }
  }
  if (!prev.has(goal) && start !== goal) return null;
  const path = [goal];
  let u = goal;
  while (u !== start) { u = prev.get(u); path.push(u); if (!u) return null; }
  return path.reverse();
}
function computeRoute() {
  if (!graph) graph = buildGraph();
  let coords = [], fallbackSegments = [], misses = 0;
  for (let i = 0; i < pins.length - 1; i++) {
    const a = nearestNode(pins[i].coord), b = nearestNode(pins[i+1].coord);
    const p = shortestPath(a.key, b.key);
    if (!p || a.dist > 800 || b.dist > 800) {
      misses++;
      fallbackSegments.push([pins[i].coord, pins[i+1].coord]);
      if (coords.length === 0) coords.push(pins[i].coord);
      coords.push(pins[i+1].coord);
    } else {
      const seg = p.map(k => graph.nodes.get(k));
      if (coords.length && seg.length && key(coords[coords.length-1]) === key(seg[0])) seg.shift();
      coords = coords.concat(seg);
    }
  }
  routeCoords = coords;
  cumulative = [0];
  for (let i = 1; i < routeCoords.length; i++) cumulative.push(cumulative[i-1] + hav(routeCoords[i-1], routeCoords[i]));
  return {misses, fallbackSegments};
}
function coordAt(m) {
  if (!routeCoords.length) return null;
  if (m < 0) return null;
  if (m === 0) return routeCoords[0];
  const total = cumulative[cumulative.length-1];
  if (m > total) return null;
  let lo = 0, hi = cumulative.length - 1;
  while (lo < hi) { const mid = Math.floor((lo + hi) / 2); if (cumulative[mid] < m) lo = mid + 1; else hi = mid; }
  const i = Math.max(1, lo);
  const a = routeCoords[i-1], b = routeCoords[i];
  const span = cumulative[i] - cumulative[i-1] || 1;
  const t = (m - cumulative[i-1]) / span;
  return [a[0] + (b[0]-a[0])*t, a[1] + (b[1]-a[1])*t];
}
function distanceKmForPlanet(p, totalKm) {
  const mode = document.getElementById('scaleMode').value;
  if (mode === 'fitNeptune') return totalKm * p.au / 30.07;
  if (mode === 'fitJupiter') return totalKm * p.au / 5.203;
  const scale = (SUN_DIAMETER_KM_REAL * 1000) / SUN_DIAMETER_M;
  return (p.au * AU_KM * 1000) / scale / 1000;
}
function diameterM(p) {
  const scale = (SUN_DIAMETER_KM_REAL * 1000) / SUN_DIAMETER_M;
  return (p.diameterKm * 1000) / scale;
}
function update() {
  pinLayer.clearLayers(); planetLayer.clearLayers();
  if (routeLine) map.removeLayer(routeLine);
  if (fallbackLine) map.removeLayer(fallbackLine);
  pinMarkers = [];
  pins.forEach((p, i) => {
    const marker = L.marker(p.coord, {draggable: true}).addTo(pinLayer).bindTooltip(`${i+1}. ${p.name}`, {permanent: false});
    marker.on('dragend', e => { pins[i].coord = [e.target.getLatLng().lat, e.target.getLatLng().lng]; update(); });
    pinMarkers.push(marker);
  });
  const res = computeRoute();
  routeLine = L.polyline(routeCoords, {color: '#2563eb', weight: 6, opacity: .85}).addTo(map);
  fallbackLine = L.polyline(res.fallbackSegments, {color: '#ef4444', weight: 3, dashArray: '6,8'}).addTo(map);
  const totalM = cumulative[cumulative.length-1] || 0;
  const totalKm = totalM / 1000;
  const sunSlider = document.getElementById('sunKm');
  sunSlider.max = Math.max(0.01, totalKm).toFixed(2);
  if (parseFloat(sunSlider.value) > totalKm) sunSlider.value = totalKm.toFixed(2);
  const sunM = parseFloat(sunSlider.value) * 1000;
  document.getElementById('sunKmLabel').textContent = `${(sunM/1000).toFixed(2)} km`;
  document.getElementById('routeLen').textContent = `${totalKm.toFixed(2)} km`;
  document.getElementById('wayCount').textContent = OSM_WAYS.length;
  document.getElementById('routeStatus').innerHTML = res.misses ? `<span class="warn">${res.misses} segment(s) fell back to straight lines</span>` : '<span class="good">all pinned segments snapped</span>';

  const sunCoord = coordAt(sunM);
  if (sunCoord) {
    L.circleMarker(sunCoord, {radius: 18, color: '#f97316', fillColor: '#facc15', fillOpacity: .9, weight: 4})
      .addTo(planetLayer).bindTooltip('Sun, Science World sphere anchor', {permanent: true, className: 'planet-label'});
  }
  const rows = [];
  const dir = document.getElementById('direction').value === 'forward' ? 1 : -1;
  for (const p of PLANETS) {
    const dKm = distanceKmForPlanet(p, totalKm);
    const atM = sunM + dir * dKm * 1000;
    const c = coordAt(atM);
    let status = 'on route';
    if (!c) status = atM < 0 ? 'before route start' : 'beyond route end';
    if (c) {
      const radius = Math.max(5, Math.min(20, diameterM(p) * 2.5));
      L.circleMarker(c, {radius, color: p.color, fillColor: p.color, fillOpacity: .85, weight: 3})
        .addTo(planetLayer).bindTooltip(`${p.name} (${dKm.toFixed(2)} km from Sun)`, {permanent: true, className: 'planet-label'});
    }
    rows.push(`<tr><td><span class="legend-dot" style="background:${p.color}"></span>${p.name}</td><td>${(atM/1000).toFixed(2)}<br><span class="small">${dKm.toFixed(2)} km from Sun</span></td><td>${diameterM(p).toFixed(diameterM(p)<1?2:1)} m</td><td class="${c?'good':'bad'}">${status}</td></tr>`);
  }
  document.getElementById('planetRows').innerHTML = rows.join('');
  document.getElementById('pinList').innerHTML = pins.map((p,i) => `<div><b>${i+1}</b>. ${p.name}<br><span class="small">${p.coord[0].toFixed(5)}, ${p.coord[1].toFixed(5)}</span></div>`).join('<hr>');
}
function drawWays() {
  wayLayer.clearLayers();
  for (const way of OSM_WAYS) L.polyline(way.coords, {color:'#64748b', weight:2, opacity:.25}).addTo(wayLayer).bindTooltip(way.name);
}

document.getElementById('sunKm').addEventListener('input', update);
document.getElementById('scaleMode').addEventListener('change', update);
document.getElementById('direction').addEventListener('change', update);
document.getElementById('reverseBtn').onclick = () => { pins.reverse(); update(); };
document.getElementById('coalBtn').onclick = () => { document.getElementById('sunKm').value = 0; update(); };
document.getElementById('scienceWorldBtn').onclick = () => {
  const idx = pins.findIndex(p => p.name.toLowerCase().includes('science world'));
  if (idx < 0) return;
  let best = 0, bestD = Infinity;
  for (let i = 0; i < routeCoords.length; i++) {
    const d = hav(pins[idx].coord, routeCoords[i]);
    if (d < bestD) { bestD = d; best = cumulative[i]; }
  }
  document.getElementById('sunKm').value = (best/1000).toFixed(2); update();
};
document.getElementById('addPinBtn').onclick = () => { const c = map.getCenter(); pins.push({name:'Custom pin', coord:[c.lat, c.lng]}); update(); };
document.getElementById('exportBtn').onclick = () => {
  const box = document.getElementById('exportBox'); box.style.display = 'block';
  box.value = JSON.stringify({pins, sunKm: parseFloat(document.getElementById('sunKm').value), direction: document.getElementById('direction').value, scaleMode: document.getElementById('scaleMode').value}, null, 2);
};

drawWays(); update();
setTimeout(() => { document.getElementById('scienceWorldBtn').click(); map.fitBounds(routeLine.getBounds(), {padding:[20,20]}); }, 200);
</script>
</body>
</html>
'''


def main():
    ways = fetch_overpass()
    html = HTML.replace("__OSM_WAYS__", json.dumps(ways, separators=(",", ":")))
    html = html.replace("__DEFAULT_PINS__", json.dumps(DEFAULT_PINS, separators=(",", ":")))
    html = html.replace("__PLANETS__", json.dumps(PLANETS, separators=(",", ":")))
    OUT.write_text(html, encoding="utf-8")
    print(f"Wrote {OUT}")
    print(f"Embedded {len(ways)} OSM ways")
    print(f"Size {OUT.stat().st_size} bytes")

if __name__ == "__main__":
    main()
