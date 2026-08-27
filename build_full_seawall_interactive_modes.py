import json
import math
import xml.etree.ElementTree as ET
from pathlib import Path

GPX = Path('full_seawall.gpx')
OUT = Path('full_seawall_planet_walk.html')
GEOJSON = Path('full_seawall_planet_walk.geojson')

SUN_MODEL_DIAMETER_M = 40
SUN_DIAMETER_KM = 1_392_700
SUN = {'name': 'Sun', 'coord': [49.27340, -123.10385], 'place': 'Science World geodesic sphere'}
PLANETS = [
    {'name': 'Mercury', 'diameter_km': 4879, 'orbit_million_km': 57.9, 'color': '#9ca3af'},
    {'name': 'Venus', 'diameter_km': 12104, 'orbit_million_km': 108.2, 'color': '#facc15'},
    {'name': 'Earth', 'diameter_km': 12742, 'orbit_million_km': 149.6, 'color': '#2563eb'},
    {'name': 'Mars', 'diameter_km': 6779, 'orbit_million_km': 227.9, 'color': '#dc2626'},
    {'name': 'Jupiter', 'diameter_km': 139820, 'orbit_million_km': 778.5, 'color': '#b45309'},
    {'name': 'Saturn', 'diameter_km': 116460, 'orbit_million_km': 1432.0, 'color': '#eab308'},
    {'name': 'Uranus', 'diameter_km': 50724, 'orbit_million_km': 2867.0, 'color': '#67e8f9'},
    {'name': 'Neptune', 'diameter_km': 49244, 'orbit_million_km': 4515.0, 'color': '#1d4ed8'},
]
LAST_OPTIONS = ['Jupiter', 'Saturn', 'Uranus', 'Neptune']


def haversine_m(a, b):
    lat1, lon1 = map(math.radians, a)
    lat2, lon2 = map(math.radians, b)
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    x = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 6371000 * 2 * math.asin(math.sqrt(x))


def parse_gpx(path):
    root = ET.parse(path).getroot()
    ns = {'g': root.tag.split('}')[0].strip('{')} if root.tag.startswith('{') else {}
    trkpts = root.findall('.//g:trkpt', ns) if ns else root.findall('.//trkpt')
    return [[float(p.attrib['lat']), float(p.attrib['lon'])] for p in trkpts]


def cumulative(route):
    out = [0.0]
    for a, b in zip(route, route[1:]):
        out.append(out[-1] + haversine_m(a, b))
    return out


def coord_at(route, cum, target_m):
    if target_m <= 0:
        return route[0]
    if target_m >= cum[-1]:
        return route[-1]
    lo, hi = 0, len(cum) - 1
    while lo < hi:
        mid = (lo + hi) // 2
        if cum[mid] < target_m:
            lo = mid + 1
        else:
            hi = mid
    i = lo
    span = cum[i] - cum[i - 1]
    t = 0 if span == 0 else (target_m - cum[i - 1]) / span
    a, b = route[i - 1], route[i]
    return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t]


def model_size_m(diameter_km):
    return diameter_km / SUN_DIAMETER_KM * SUN_MODEL_DIAMETER_M


def model_orbit_km(orbit_million_km):
    return orbit_million_km * 1_000_000 / SUN_DIAMETER_KM * SUN_MODEL_DIAMETER_M / 1000


def nearest(route, point):
    cum = cumulative(route)
    return min((haversine_m(point, p), i, cum[i], p) for i, p in enumerate(route))


def build_data():
    route = parse_gpx(GPX)
    cum = cumulative(route)
    total_km = cum[-1] / 1000
    enriched = []
    for planet in PLANETS:
        enriched.append({
            **planet,
            'diameter_m': model_size_m(planet['diameter_km']),
            'true_model_orbit_km': model_orbit_km(planet['orbit_million_km']),
        })
    science_hit = nearest(route, SUN['coord'])
    return {
        'route': route,
        'cum_km': [x / 1000 for x in cum],
        'total_km': total_km,
        'start': route[0],
        'end': route[-1],
        'sun': SUN,
        'planets': enriched,
        'last_options': LAST_OPTIONS,
        'science_world_route_km': science_hit[2] / 1000,
        'science_world_distance_m': science_hit[0],
        'track_points': len(route),
    }


def write_geojson(data):
    features = [
        {'type': 'Feature', 'properties': {'name': 'full seawall GPX track', 'length_km': data['total_km']}, 'geometry': {'type': 'LineString', 'coordinates': [[lon, lat] for lat, lon in data['route']]}},
        {'type': 'Feature', 'properties': {'name': 'Sun at Science World'}, 'geometry': {'type': 'Point', 'coordinates': [SUN['coord'][1], SUN['coord'][0]]}},
    ]
    GEOJSON.write_text(json.dumps({'type': 'FeatureCollection', 'features': features}, indent=2), encoding='utf-8')


def write_html(data):
    html = f'''<!doctype html>
<html>
<head>
<meta charset="utf-8">
<title>Full Seawall Solar System Walk</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
<style>
html,body{{height:100%;margin:0;font-family:system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}}
#app{{display:grid;grid-template-columns:410px 1fr;height:100%}}
#panel{{padding:16px;overflow:auto;background:#f8fafc;border-right:1px solid #dbe3ef}}
#map{{height:100%}}
h1{{font-size:20px;margin:0 0 8px}}
h2{{font-size:13px;text-transform:uppercase;letter-spacing:.05em;color:#475569;margin:18px 0 8px}}
p,label,li{{font-size:13px;line-height:1.4;color:#334155}}
.stat{{display:grid;grid-template-columns:1fr auto;gap:8px;margin:6px 0;font-size:13px}}
table{{width:100%;border-collapse:collapse;font-size:12px;background:white;border:1px solid #e2e8f0}}
th,td{{padding:6px;border-bottom:1px solid #e2e8f0;text-align:left}}
th{{background:#e2e8f0}}
button,select{{padding:7px 10px;border:1px solid #cbd5e1;background:white;border-radius:6px;margin:3px 3px 3px 0}}
select{{width:100%;margin-bottom:8px}}
.control-box{{background:white;border:1px solid #dbe3ef;border-radius:10px;padding:10px;margin:12px 0}}
.radio-row{{display:flex;gap:8px;align-items:flex-start;margin:6px 0}}
.radio-row input{{margin-top:3px}}
.dot{{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:5px}}
.planet-label{{border:0!important;border-radius:7px!important;box-shadow:0 1px 5px #0004;font-weight:750;padding:5px 8px}}
.sun-label{{background:#fff7ed!important;border:1px solid #fb923c!important;color:#9a3412!important;font-weight:800!important}}
.note{{background:#ecfeff;border:1px solid #67e8f9;padding:10px;border-radius:8px;color:#155e75}}
.warn{{background:#fff7ed;border:1px solid #fed7aa;padding:10px;border-radius:8px;color:#9a3412}}
.small{{font-size:12px;color:#64748b}}
</style>
</head>
<body>
<div id="app">
<aside id="panel">
<h1>Full seawall planet walk</h1>
<p>Generated from <code>full_seawall.gpx</code>. Planet sizes are always scaled to the 40 m Science World geodesic sphere.</p>
<div class="note">Route starts at Canada Place, follows the seawall, passes Science World, and ends near Vanier Park / H.R. MacMillan Space Centre.</div>
<div class="control-box">
<h2>Placement mode</h2>
<label class="radio-row"><input type="radio" name="mode" value="even" checked><span><b>Even spacing</b><br><span class="small">Canada Place is the Sun/start plaque. Planets from Mercury to the selected final planet are spread evenly after it, ending at Vanier.</span></span></label>
<label class="radio-row"><input type="radio" name="mode" value="scaled"><span><b>Proportional orbit spacing</b><br><span class="small">Distances follow the real planet orbit ratios. The selected final planet is fitted to the end of this 21.77 km route.</span></span></label>
<label class="radio-row"><input type="radio" name="mode" value="true"><span><b>True 40 m Sun scale</b><br><span class="small">Planets use their actual scaled orbit distance from Canada Place. This does not force the final planet to fit on the route.</span></span></label>
<label for="lastPlanet"><b>Last planet at Vanier / Space Centre</b></label>
<select id="lastPlanet">
<option>Jupiter</option>
<option>Saturn</option>
<option>Uranus</option>
<option selected>Neptune</option>
</select>
<div id="modeNote" class="warn"></div>
</div>
<h2>Stats</h2>
<div class="stat"><span>Track points</span><b>{data['track_points']}</b></div>
<div class="stat"><span>Route length</span><b>{data['total_km']:.2f} km</b></div>
<div class="stat"><span>Science World route km</span><b>{data['science_world_route_km']:.2f} km</b></div>
<div class="stat"><span>Science World offset</span><b>{data['science_world_distance_m']:.0f} m</b></div>
<div class="stat"><span>Displayed planet count</span><b id="planetCount"></b></div>
<div class="stat"><span>Displayed spacing</span><b id="spacingStat"></b></div>
<button id="fit">Fit route</button><button id="labels">Toggle labels</button>
<h2>Planets</h2>
<table><thead><tr><th>Planet</th><th>km</th><th>size</th><th>true 40 m orbit</th></tr></thead><tbody id="planetRows"></tbody></table>
</aside>
<main id="map"></main>
</div>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<script>
const DATA = {json.dumps(data)};
const map = L.map('map').setView([49.286,-123.132],13);
L.tileLayer('https://{{s}}.tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png', {{maxZoom:20, attribution:'&copy; OpenStreetMap contributors'}}).addTo(map);
const route = L.polyline(DATA.route, {{color:'#dc2626', weight:7, opacity:.92, lineJoin:'round'}}).addTo(map);
L.polyline(DATA.route, {{color:'#fed7aa', weight:3, opacity:.85, lineJoin:'round'}}).addTo(map);
const markers = L.layerGroup().addTo(map);
let labelsOn = true;

function coordAtKm(targetKm) {{
  if (targetKm <= 0) return DATA.route[0];
  if (targetKm >= DATA.total_km) return DATA.route[DATA.route.length - 1];
  let lo = 0, hi = DATA.cum_km.length - 1;
  while (lo < hi) {{
    const mid = Math.floor((lo + hi) / 2);
    if (DATA.cum_km[mid] < targetKm) lo = mid + 1; else hi = mid;
  }}
  const i = lo;
  const span = DATA.cum_km[i] - DATA.cum_km[i - 1];
  const t = span === 0 ? 0 : (targetKm - DATA.cum_km[i - 1]) / span;
  const a = DATA.route[i - 1], b = DATA.route[i];
  return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t];
}}

function visiblePlanets() {{
  const last = document.getElementById('lastPlanet').value;
  const idx = DATA.planets.findIndex(p => p.name === last);
  return DATA.planets.slice(0, idx + 1);
}}

function placements() {{
  const mode = document.querySelector('input[name="mode"]:checked').value;
  const planets = visiblePlanets();
  const last = planets[planets.length - 1];
  let placed;
  if (mode === 'even') {{
    const step = DATA.total_km / Math.max(1, planets.length);
    placed = planets.map((p, i) => ({{...p, route_km: (i + 1) * step, coord: coordAtKm((i + 1) * step)}}));
    document.getElementById('spacingStat').textContent = step.toFixed(2) + ' km';
    document.getElementById('modeNote').innerHTML = 'Even mode is best for a public walk: Canada Place is the Sun/start plaque, then every displayed planet gets a regular encounter along the seawall. Mercury is not placed at Canada Place.';
  }} else if (mode === 'scaled') {{
    const fit = DATA.total_km / last.true_model_orbit_km;
    placed = planets.map(p => {{
      const km = p.true_model_orbit_km * fit;
      return {{...p, route_km: km, coord: coordAtKm(km)}};
    }});
    document.getElementById('spacingStat').textContent = 'orbit ratios';
    const scaleText = last.name === 'Jupiter'
      ? 'Jupiter at the route end is very close to the true 40 m Sun scale.'
      : 'This preserves orbit ratios, but compresses true 40 m Sun distances so ' + last.name + ' fits at Vanier.';
    document.getElementById('modeNote').innerHTML = scaleText + '<br>True 40 m Sun orbit distance for ' + last.name + ': ' + last.true_model_orbit_km.toFixed(1) + ' km. Route length: ' + DATA.total_km.toFixed(1) + ' km.';
  }} else {{
    placed = planets.map(p => {{
      const km = p.true_model_orbit_km;
      return {{...p, route_km: km, coord: coordAtKm(km), off_route: km > DATA.total_km}};
    }});
    const offRoute = placed.filter(p => p.off_route).map(p => p.name);
    document.getElementById('spacingStat').textContent = 'true 40 m Sun scale';
    const lastText = last.true_model_orbit_km > DATA.total_km
      ? last.name + ' is ' + (last.true_model_orbit_km - DATA.total_km).toFixed(2) + ' km beyond Vanier.'
      : last.name + ' fits on this route.';
    const offText = offRoute.length
      ? '<br>Off-route planets are pinned at the route end and marked in the table: ' + offRoute.join(', ') + '.'
      : '';
    document.getElementById('modeNote').innerHTML = 'True mode uses the literal Science World 40 m Sun scale. ' + lastText + offText;
  }}
  return placed;
}}

function radiusForPlanet(p) {{
  return Math.max(7, Math.min(28, 5 + p.diameter_m * 3));
}}

function render() {{
  const ps = placements();
  markers.clearLayers();
  L.circleMarker(DATA.start, {{radius:8, color:'#16a34a', fillColor:'#22c55e', fillOpacity:.9, weight:3}})
    .bindTooltip('Start: Canada Place', {{permanent:true, direction:'right'}}).addTo(markers);
  L.circleMarker(DATA.end, {{radius:8, color:'#111827', fillColor:'#f8fafc', fillOpacity:.9, weight:3}})
    .bindTooltip('End: Vanier / Space Centre', {{permanent:true, direction:'left'}}).addTo(markers);
  L.circleMarker(DATA.sun.coord, {{radius:24, color:'#f97316', fillColor:'#facc15', fillOpacity:.9, weight:5}})
    .bindPopup('<b>Sun</b><br>' + DATA.sun.place + '<br>Nearest route distance: ' + DATA.science_world_distance_m.toFixed(0) + ' m')
    .bindTooltip('Sun at Science World', {{permanent:true, className:'sun-label', direction:'top'}}).addTo(markers);
  for (const p of ps) {{
    const label = p.off_route ? p.name + ' beyond route' : p.name;
    const markerColor = p.off_route ? '#111827' : p.color;
    L.circleMarker(p.coord, {{radius:radiusForPlanet(p), color:markerColor, fillColor:p.color, fillOpacity:p.off_route ? .45 : .9, weight:p.off_route ? 6 : 4, dashArray:p.off_route ? '4 4' : null}})
      .bindPopup('<b>' + p.name + '</b><br>Route km: ' + p.route_km.toFixed(2) + (p.off_route ? '<br><b>' + (p.route_km - DATA.total_km).toFixed(2) + ' km beyond route end</b>' : '') + '<br>Model diameter: ' + p.diameter_m.toFixed(p.diameter_m < 1 ? 2 : 1) + ' m<br>True 40 m Sun orbit: ' + p.true_model_orbit_km.toFixed(2) + ' km')
      .bindTooltip(label, {{permanent:true, className:'planet-label', direction:'top'}}).addTo(markers);
  }}
  document.getElementById('planetCount').textContent = ps.length;
  const placedByName = new Map(ps.map(p => [p.name, p]));
  document.getElementById('planetRows').innerHTML = DATA.planets.map(base => {{
    const p = placedByName.get(base.name);
    const rowPlanet = p || base;
    const status = !p ? ' <span class="small">not on map</span>' : (p.off_route ? ' <span class="small">beyond route</span>' : '');
    const routeKm = p ? p.route_km.toFixed(2) : 'not mapped';
    return '<tr><td><span class="dot" style="background:' + rowPlanet.color + '"></span>' + rowPlanet.name + status + '</td><td>' + routeKm + '</td><td>' + rowPlanet.diameter_m.toFixed(2) + ' m</td><td>' + rowPlanet.true_model_orbit_km.toFixed(2) + ' km</td></tr>';
  }}).join('');
  if (!labelsOn) map.removeLayer(markers);
}}

document.querySelectorAll('input[name="mode"]').forEach(el => el.addEventListener('change', render));
document.getElementById('lastPlanet').addEventListener('change', render);
document.getElementById('fit').onclick = () => map.fitBounds(route.getBounds(), {{padding:[24,24]}});
document.getElementById('labels').onclick = () => {{ labelsOn ? map.removeLayer(markers) : markers.addTo(map); labelsOn = !labelsOn; }};
render();
map.fitBounds(route.getBounds(), {{padding:[24,24]}});
</script>
</body>
</html>'''
    OUT.write_text(html, encoding='utf-8')


def main():
    data = build_data()
    write_geojson(data)
    write_html(data)
    print(f'Wrote {OUT}')
    print(f'Wrote {GEOJSON}')
    print(f'Route length: {data["total_km"]:.3f} km')
    print(f'Science World nearest route km: {data["science_world_route_km"]:.3f}')
    for p in data['planets']:
        print(f'{p["name"]}: diameter {p["diameter_m"]:.2f} m, true model orbit {p["true_model_orbit_km"]:.2f} km')

if __name__ == '__main__':
    main()
