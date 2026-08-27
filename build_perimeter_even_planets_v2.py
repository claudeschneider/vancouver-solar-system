import json
import math
from pathlib import Path

PROJECT = Path(__file__).resolve().parent
OUT = PROJECT / "vancouver_seawall_perimeter_even_planets_v2.html"

# V2 is intentionally hand traced from the waterfront perimeter rather than
# graph routed. The route is designed to match the red reference screenshot:
# Coal Harbour, perimeter of Stanley Park, English Bay, north False Creek,
# Science World, south False Creek, Granville Island, Kitsilano, Vanier Park.
ROUTE = [
    # Coal Harbour, just west of downtown
    [49.29135, -123.12110], [49.29270, -123.12140], [49.29415, -123.12115],
    [49.29610, -123.12020], [49.29825, -123.11870], [49.30065, -123.11690],
    [49.30310, -123.11540], [49.30620, -123.11390], [49.30910, -123.11415],
    [49.31095, -123.11625],

    # Stanley Park north side, around Brockton Point, Lions Gate, Prospect Point
    [49.31195, -123.11995], [49.31240, -123.12470], [49.31315, -123.13020],
    [49.31435, -123.13640], [49.31490, -123.14255], [49.31425, -123.14845],
    [49.31215, -123.15395], [49.30920, -123.15885],

    # Stanley Park west and south side, through Siwash / Third / Second Beach
    [49.30625, -123.16080], [49.30290, -123.16085], [49.29935, -123.15895],
    [49.29610, -123.15535], [49.29265, -123.15115], [49.28910, -123.14710],
    [49.28640, -123.14375],

    # English Bay and West End waterfront
    [49.28445, -123.14245], [49.28215, -123.14115], [49.27970, -123.13960],
    [49.27770, -123.13755], [49.27620, -123.13485], [49.27465, -123.13135],
    [49.27335, -123.12705], [49.27270, -123.12290], [49.27255, -123.11900],
    [49.27315, -123.11545], [49.27460, -123.11160], [49.27525, -123.10820],
    [49.27485, -123.10560], [49.27340, -123.10385],

    # Science World and south False Creek
    [49.27245, -123.10385], [49.27125, -123.10590], [49.27055, -123.10930],
    [49.26975, -123.11330], [49.26875, -123.11790], [49.26765, -123.12290],
    [49.26665, -123.12830], [49.26695, -123.13320], [49.26845, -123.13735],
    [49.27035, -123.14025],

    # Granville Island, Kitsilano waterfront, then back to the Space Centre
    [49.27055, -123.13525], [49.26985, -123.13975], [49.26925, -123.14430],
    [49.26875, -123.14850], [49.26950, -123.15185], [49.27155, -123.15425],
    [49.27435, -123.15485], [49.27610, -123.15225], [49.27695, -123.14820],
    [49.27678, -123.14436],
]

SUN = {"name": "Sun", "coord": [49.27340, -123.10385], "place": "Science World geodesic sphere"}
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

def cumulative(route):
    out = [0.0]
    for a, b in zip(route, route[1:]):
        out.append(out[-1] + haversine_m(a, b))
    return out

def coord_at(route, cum, m):
    if m <= 0:
        return route[0]
    if m >= cum[-1]:
        return route[-1]
    for i in range(1, len(cum)):
        if cum[i] >= m:
            span = cum[i] - cum[i - 1]
            t = 0 if span == 0 else (m - cum[i - 1]) / span
            a, b = route[i - 1], route[i]
            return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t]
    return route[-1]

def model_diameter_m(diameter_km):
    return diameter_km / SUN_DIAMETER_KM * SUN_MODEL_DIAMETER_M

def build_data():
    cum = cumulative(ROUTE)
    total = cum[-1]
    step = total / (len(PLANETS) - 1)
    planets = []
    for i, planet in enumerate(PLANETS):
        route_m = i * step
        planets.append({
            **planet,
            "coord": coord_at(ROUTE, cum, route_m),
            "route_km": route_m / 1000,
            "diameter_m": model_diameter_m(planet["diameter_km"]),
        })
    return {"route": ROUTE, "sun": SUN, "planets": planets, "total_km": total / 1000}

HTML = r'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>Vancouver Seawall Solar System Walk V2</title>
<meta name="viewport" content="width=device-width, initial-scale=1" />
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
<style>
html, body { height: 100%; margin: 0; font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; }
#app { display: grid; grid-template-columns: 350px 1fr; height: 100%; }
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
    <h1>Vancouver Seawall Solar System Walk V2</h1>
    <p>This iteration uses a hand-traced waterfront perimeter route, no draggable planning pins, and evenly spaced planets from Coal Harbour to Vanier Park.</p>
    <div class="note">Sun stays fixed at Science World. Planet sizes still use the 40 m Science World sphere scale.</div>
    <h2>Route</h2>
    <div class="stat"><span>Route length</span><b id="routeKm"></b></div>
    <div class="stat"><span>Planet spacing</span><b id="spacingKm"></b></div>
    <div class="stat"><span>Planet order</span><b>Coal Harbour to Vanier</b></div>
    <button id="fitBtn">Fit route</button>
    <button id="labelsBtn">Toggle labels</button>
    <h2>Planets</h2>
    <table class="table"><thead><tr><th>Planet</th><th>Route km</th><th>Model size</th></tr></thead><tbody id="rows"></tbody></table>
    <h2>Design choice</h2>
    <p>The astronomical distance scale is intentionally not used for positions. The walk is an exhibit cadence, with a new planet about every few kilometres.</p>
  </aside>
  <main id="map"></main>
</div>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<script>
const DATA = __DATA__;
const map = L.map('map').setView([49.286, -123.132], 13);
L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {maxZoom: 20, attribution: '&copy; OpenStreetMap contributors'}).addTo(map);
const route = L.polyline(DATA.route, {color: '#dc2626', weight: 8, opacity: .93, lineJoin: 'round'}).addTo(map);
L.polyline(DATA.route, {color: '#fed7aa', weight: 3, opacity: .9, lineJoin: 'round'}).addTo(map);
const markers = L.layerGroup().addTo(map);
const labels = L.layerGroup().addTo(map);
let labelsOn = true;
function markerRadius(m) { return Math.max(7, Math.min(26, 5 + m * 3)); }
L.circleMarker(DATA.sun.coord, {radius: 24, color: '#f97316', fillColor: '#facc15', fillOpacity: .92, weight: 5}).addTo(markers).bindPopup(`<b>Sun</b><br>${DATA.sun.place}`)
 .bindTooltip('Sun at Science World', {permanent: true, className: 'sun-label', direction: 'top'}).addTo(labels);
for (const p of DATA.planets) {
  L.circleMarker(p.coord, {radius: markerRadius(p.diameter_m), color: p.color, fillColor: p.color, fillOpacity: .9, weight: 4}).addTo(markers)
    .bindPopup(`<b>${p.name}</b><br>Route position: ${p.route_km.toFixed(2)} km<br>Model diameter: ${p.diameter_m.toFixed(p.diameter_m < 1 ? 2 : 1)} m`)
    .bindTooltip(p.name, {permanent: true, className: 'planet-label', direction: 'top'}).addTo(labels);
}
document.getElementById('routeKm').textContent = `${DATA.total_km.toFixed(2)} km`;
document.getElementById('spacingKm').textContent = `${(DATA.total_km / 7).toFixed(2)} km`;
document.getElementById('rows').innerHTML = DATA.planets.map(p => `<tr><td><span class="dot" style="background:${p.color}"></span>${p.name}</td><td>${p.route_km.toFixed(2)} km</td><td>${p.diameter_m.toFixed(p.diameter_m < 1 ? 2 : 1)} m</td></tr>`).join('');
document.getElementById('fitBtn').onclick = () => map.fitBounds(route.getBounds(), {padding: [22,22]});
document.getElementById('labelsBtn').onclick = () => { labelsOn ? map.removeLayer(labels) : labels.addTo(map); labelsOn = !labelsOn; };
map.fitBounds(route.getBounds(), {padding: [22,22]});
</script>
</body>
</html>
'''

def main():
    data = build_data()
    OUT.write_text(HTML.replace("__DATA__", json.dumps(data)), encoding="utf-8")
    print(f"Wrote {OUT}")
    print(f"Route length: {data['total_km']:.2f} km")
    print(f"Planet spacing: {data['total_km'] / 7:.2f} km")
    for p in data['planets']:
        print(f"{p['name']}: {p['route_km']:.2f} km, {p['diameter_m']:.2f} m, {p['coord']}")

if __name__ == "__main__":
    main()
