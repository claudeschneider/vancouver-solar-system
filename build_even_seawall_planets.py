import json
import math
from pathlib import Path

PROJECT = Path(__file__).resolve().parent
OUT = PROJECT / "vancouver_seawall_even_planets.html"

# Hand-curated perimeter route based on the public seawall shape, not shortest
# path routing. This intentionally avoids the earlier graph artefacts that cut
# through Stanley Park or crossed Lions Gate Bridge.
ROUTE = [
    # Coal Harbour and Stanley Park east side
    [49.29120, -123.11920], [49.29325, -123.12135], [49.29560, -123.12405],
    [49.29795, -123.12635], [49.30010, -123.12895], [49.30210, -123.13115],
    [49.30515, -123.12820], [49.30785, -123.12320], [49.31065, -123.11900],
    [49.31155, -123.11620], [49.31070, -123.11405], [49.30880, -123.11310],
    [49.30625, -123.11395], [49.30345, -123.11685], [49.30095, -123.11955],
    [49.29995, -123.12295], [49.30070, -123.12780],
    # North and west Stanley Park perimeter
    [49.30370, -123.13060], [49.30660, -123.13270], [49.30980, -123.13605],
    [49.31255, -123.14100], [49.31370, -123.14630], [49.31320, -123.15140],
    [49.31155, -123.15545], [49.30915, -123.15875], [49.30615, -123.16085],
    [49.30295, -123.16095], [49.30015, -123.15960], [49.29755, -123.15675],
    [49.29500, -123.15400], [49.29235, -123.15100], [49.28965, -123.14795],
    # English Bay and West End shoreline
    [49.28720, -123.14520], [49.28515, -123.14280], [49.28285, -123.14120],
    [49.28055, -123.14025], [49.27830, -123.13800], [49.27680, -123.13530],
    [49.27530, -123.13250], [49.27375, -123.12960], [49.27270, -123.12620],
    [49.27200, -123.12270], [49.27210, -123.11920], [49.27310, -123.11565],
    [49.27435, -123.11215], [49.27525, -123.10855], [49.27465, -123.10535],
    [49.27335, -123.10385],
    # False Creek south side via Olympic Village, Granville Island, Kitsilano
    [49.27170, -123.10465], [49.27065, -123.10740], [49.26970, -123.11165],
    [49.26865, -123.11630], [49.26735, -123.12115], [49.26645, -123.12645],
    [49.26685, -123.13140], [49.26820, -123.13580], [49.27035, -123.13875],
    [49.26935, -123.14280], [49.26755, -123.14695], [49.26755, -123.15140],
    [49.26930, -123.15475], [49.27225, -123.15555], [49.27485, -123.15485],
    [49.27645, -123.15195], [49.27685, -123.14835], [49.27680, -123.14435],
]

SUN = {"name": "Sun", "coord": [49.27335, -123.10385], "place": "Science World geodesic sphere"}

PLANETS = [
    {"name": "Mercury", "diameter_km": 4879, "color": "#9ca3af"},
    {"name": "Venus", "diameter_km": 12104, "color": "#facc15"},
    {"name": "Earth", "diameter_km": 12742, "color": "#2563eb"},
    {"name": "Mars", "diameter_km": 6779, "color": "#dc2626"},
    {"name": "Jupiter", "diameter_km": 139820, "color": "#b45309"},
    {"name": "Saturn", "diameter_km": 116460, "color": "#eab308"},
    {"name": "Uranus", "diameter_km": 50724, "color": "#67e8f9"},
    {"name": "Neptune", "diameter_km": 49244, "color": "#1d4ed8"},
]

SUN_DIAMETER_KM = 1392700
SUN_MODEL_DIAMETER_M = 40


def haversine_m(a, b):
    lat1, lon1 = map(math.radians, a)
    lat2, lon2 = map(math.radians, b)
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    x = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 6371000 * 2 * math.asin(math.sqrt(x))


def cumulative_distances(route):
    d = [0.0]
    for a, b in zip(route, route[1:]):
        d.append(d[-1] + haversine_m(a, b))
    return d


def coord_at(route, cum, target_m):
    if target_m <= 0:
        return route[0]
    if target_m >= cum[-1]:
        return route[-1]
    for i in range(1, len(cum)):
        if cum[i] >= target_m:
            span = cum[i] - cum[i - 1]
            t = 0 if span == 0 else (target_m - cum[i - 1]) / span
            a, b = route[i - 1], route[i]
            return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t]
    return route[-1]


def planet_diameter_m(diameter_km):
    return diameter_km / SUN_DIAMETER_KM * SUN_MODEL_DIAMETER_M


def build_data():
    cum = cumulative_distances(ROUTE)
    total = cum[-1]
    step = total / (len(PLANETS) - 1)
    planets = []
    for i, p in enumerate(PLANETS):
        dist = i * step
        planets.append({
            **p,
            "coord": coord_at(ROUTE, cum, dist),
            "route_km": dist / 1000,
            "diameter_m": planet_diameter_m(p["diameter_km"]),
        })
    return {"route": ROUTE, "sun": SUN, "planets": planets, "total_km": total / 1000}


HTML = r'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>Vancouver Seawall Solar System Walk</title>
<meta name="viewport" content="width=device-width, initial-scale=1" />
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
<style>
html, body { height: 100%; margin: 0; font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; }
#app { display: grid; grid-template-columns: 360px 1fr; height: 100%; }
#panel { padding: 16px; overflow: auto; background: #f8fafc; border-right: 1px solid #dbe3ef; }
#map { height: 100%; }
h1 { font-size: 20px; margin: 0 0 8px; line-height: 1.15; }
h2 { font-size: 13px; text-transform: uppercase; letter-spacing: .05em; color: #475569; margin: 20px 0 8px; }
p, li { font-size: 13px; line-height: 1.4; color: #334155; }
.stat { display: grid; grid-template-columns: 1fr auto; gap: 8px; margin: 6px 0; font-size: 13px; }
.stat b { color: #0f172a; }
.table { width: 100%; border-collapse: collapse; font-size: 12px; background: white; border: 1px solid #e2e8f0; }
.table th, .table td { padding: 6px; border-bottom: 1px solid #e2e8f0; text-align: left; vertical-align: top; }
.table th { background: #e2e8f0; }
button { padding: 7px 10px; border: 1px solid #cbd5e1; background: white; border-radius: 6px; cursor: pointer; margin: 3px 3px 3px 0; }
button:hover { background: #e2e8f0; }
.dot { display: inline-block; width: 10px; height: 10px; border-radius: 999px; margin-right: 5px; }
.leaflet-tooltip.planet-label { border: 0; border-radius: 7px; box-shadow: 0 1px 5px #0004; font-weight: 750; padding: 5px 8px; }
.leaflet-tooltip.sun-label { background: #fff7ed; border: 1px solid #fb923c; color: #9a3412; box-shadow: 0 1px 5px #0004; font-weight: 800; }
.note { background: #fff7ed; border: 1px solid #fed7aa; padding: 10px; border-radius: 8px; color: #9a3412; }
</style>
</head>
<body>
<div id="app">
  <aside id="panel">
    <h1>Vancouver Seawall Solar System Walk</h1>
    <p>This version removes the distracting route-edit pins. The route is a curated perimeter trace intended to match the actual walkable seawall shape from the reference screenshot.</p>
    <div class="note">Planet spacing is deliberately even along the walk. Sizes still use Science World as a 40 m Sun.</div>

    <h2>Route</h2>
    <div class="stat"><span>Coal Harbour to Vanier Park</span><b id="routeKm"></b></div>
    <div class="stat"><span>Sun anchor</span><b>Science World</b></div>
    <div class="stat"><span>Planet spacing</span><b id="spacingKm"></b></div>
    <button id="fitBtn">Fit route</button>
    <button id="labelsBtn">Toggle labels</button>

    <h2>Planets</h2>
    <table class="table">
      <thead><tr><th>Planet</th><th>Route km</th><th>Model size</th></tr></thead>
      <tbody id="planetRows"></tbody>
    </table>

    <h2>Notes</h2>
    <ul>
      <li>Sun is fixed at Science World because the sphere is the physical Sun.</li>
      <li>Mercury starts at Coal Harbour and Neptune finishes at Vanier Park / H.R. MacMillan Space Centre.</li>
      <li>This map prioritizes pleasant discovery cadence over astronomical distance scale.</li>
    </ul>
  </aside>
  <main id="map"></main>
</div>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<script>
const DATA = __DATA__;
const map = L.map('map').setView([49.286, -123.132], 13);
L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
  maxZoom: 20,
  attribution: '&copy; OpenStreetMap contributors'
}).addTo(map);

const route = L.polyline(DATA.route, {color: '#ea580c', weight: 7, opacity: 0.92, lineJoin: 'round'}).addTo(map);
L.polyline(DATA.route, {color: '#fff7ed', weight: 3, opacity: 0.95, lineJoin: 'round'}).addTo(map);

const labelLayer = L.layerGroup().addTo(map);
const markerLayer = L.layerGroup().addTo(map);
let labelsVisible = true;

function sizeRadius(diameterM) {
  return Math.max(7, Math.min(24, 5 + diameterM * 3));
}

const sun = L.circleMarker(DATA.sun.coord, {
  radius: 23,
  color: '#f97316',
  fillColor: '#facc15',
  fillOpacity: 0.92,
  weight: 5
}).addTo(markerLayer).bindPopup(`<b>Sun</b><br>${DATA.sun.place}<br>Physical anchor, not part of even planet order.`);
sun.bindTooltip('Sun at Science World', {permanent: true, className: 'sun-label', direction: 'top'}).addTo(labelLayer);

for (const p of DATA.planets) {
  const marker = L.circleMarker(p.coord, {
    radius: sizeRadius(p.diameter_m),
    color: p.color,
    fillColor: p.color,
    fillOpacity: 0.9,
    weight: 4
  }).addTo(markerLayer);
  marker.bindPopup(`<b>${p.name}</b><br>Route position: ${p.route_km.toFixed(2)} km<br>Model diameter: ${p.diameter_m.toFixed(p.diameter_m < 1 ? 2 : 1)} m`);
  marker.bindTooltip(`${p.name}`, {permanent: true, className: 'planet-label', direction: 'top'}).addTo(labelLayer);
}

document.getElementById('routeKm').textContent = `${DATA.total_km.toFixed(2)} km`;
document.getElementById('spacingKm').textContent = `${(DATA.total_km / 7).toFixed(2)} km`;
document.getElementById('planetRows').innerHTML = DATA.planets.map(p => `
<tr>
  <td><span class="dot" style="background:${p.color}"></span>${p.name}</td>
  <td>${p.route_km.toFixed(2)} km</td>
  <td>${p.diameter_m.toFixed(p.diameter_m < 1 ? 2 : 1)} m</td>
</tr>`).join('');

document.getElementById('fitBtn').onclick = () => map.fitBounds(route.getBounds(), {padding: [24, 24]});
document.getElementById('labelsBtn').onclick = () => {
  if (labelsVisible) { map.removeLayer(labelLayer); labelsVisible = false; }
  else { labelLayer.addTo(map); labelsVisible = true; }
};
map.fitBounds(route.getBounds(), {padding: [24, 24]});
</script>
</body>
</html>
'''


def main():
    data = build_data()
    OUT.write_text(HTML.replace("__DATA__", json.dumps(data)), encoding="utf-8")
    print(f"Wrote {OUT}")
    print(f"Route length: {data['total_km']:.2f} km")
    print(f"Even planet spacing: {data['total_km'] / 7:.2f} km")
    for p in data["planets"]:
        print(f"{p['name']}: {p['route_km']:.2f} km, {p['diameter_m']:.2f} m, {p['coord']}")

if __name__ == "__main__":
    main()
