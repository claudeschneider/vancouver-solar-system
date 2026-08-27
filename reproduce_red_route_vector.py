import json
import math
from pathlib import Path

PROJECT = Path(__file__).resolve().parent
OUT_HTML = PROJECT / 'vancouver_red_screenshot_reproduced_vector.html'
OUT_GEOJSON = PROJECT / 'vancouver_red_screenshot_reproduced_vector.geojson'

# Vector reproduction of the red screenshot route, expressed directly in
# Vancouver lat/lon. This avoids route APIs and avoids trying to treat the phone
# screenshot as a precise GIS image. The points trace the same visual route:
# Kitsilano hidden start, Vanier, English Bay, Stanley Park perimeter,
# Coal Harbour, north False Creek, Science World, south False Creek,
# Granville Island, and back toward Kits.
ROUTE = [
    # Hidden west/Kits start and Kitsilano waterfront
    [49.27555, -123.16400], [49.27555, -123.16050], [49.27575, -123.15650],
    [49.27615, -123.15300], [49.27660, -123.14950], [49.27680, -123.14436],
    [49.27710, -123.14150], [49.27820, -123.13800],

    # English Bay, then Stanley Park south and west perimeter
    [49.28010, -123.13970], [49.28250, -123.14120], [49.28620, -123.14270],
    [49.28900, -123.14660], [49.29270, -123.15120], [49.29610, -123.15530],
    [49.29930, -123.15890], [49.30280, -123.16090], [49.30610, -123.16070],
    [49.30920, -123.15880], [49.31215, -123.15395], [49.31420, -123.14850],
    [49.31480, -123.14270], [49.31435, -123.13640], [49.31315, -123.13020],
    [49.31225, -123.12470], [49.31100, -123.11620],

    # Brockton Point and Coal Harbour, then the West End waterfront. Keep this
    # on the shoreline, not diagonally through downtown.
    [49.30920, -123.11415], [49.30620, -123.11390], [49.30310, -123.11540],
    [49.30065, -123.11690], [49.29825, -123.11870], [49.29610, -123.12020],
    [49.29350, -123.12120], [49.29135, -123.12110], [49.28950, -123.12550],
    [49.28720, -123.13200], [49.28500, -123.13900], [49.28260, -123.14100],
    [49.28010, -123.13970], [49.27780, -123.13760],
    [49.27570, -123.13420], [49.27420, -123.13040], [49.27320, -123.12640],
    [49.27260, -123.12260], [49.27270, -123.11880], [49.27340, -123.11520],
    [49.27455, -123.11180], [49.27520, -123.10840], [49.27485, -123.10570],
    [49.27340, -123.10385],

    # East False Creek and south False Creek return
    [49.27230, -123.10360], [49.27090, -123.10590], [49.27020, -123.10940],
    [49.26940, -123.11380], [49.26850, -123.11850], [49.26760, -123.12340],
    [49.26670, -123.12870], [49.26700, -123.13340], [49.26860, -123.13750],
    [49.27055, -123.13535],

    # Granville Island, Vanier, Kits return, matching the screenshot's bottom loop
    [49.26980, -123.13950], [49.26910, -123.14450], [49.26880, -123.14840],
    [49.26970, -123.15180], [49.27170, -123.15420], [49.27420, -123.15490],
    [49.27575, -123.15650], [49.27555, -123.16050], [49.27555, -123.16400],
]

SUN = {'name': 'Sun', 'coord': [49.27340, -123.10385], 'place': 'Science World geodesic sphere'}
PLANETS = [
    {'name': 'Mercury', 'diameter_km': 4879, 'color': '#9ca3af'},
    {'name': 'Venus', 'diameter_km': 12104, 'color': '#facc15'},
    {'name': 'Earth', 'diameter_km': 12742, 'color': '#2563eb'},
    {'name': 'Mars', 'diameter_km': 6779, 'color': '#dc2626'},
    {'name': 'Jupiter', 'diameter_km': 139820, 'color': '#b45309'},
    {'name': 'Saturn', 'diameter_km': 116460, 'color': '#eab308'},
    {'name': 'Uranus', 'diameter_km': 50724, 'color': '#67e8f9'},
    {'name': 'Neptune', 'diameter_km': 49244, 'color': '#1d4ed8'},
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


def model_size(diameter_km):
    return diameter_km / SUN_DIAMETER_KM * SUN_MODEL_DIAMETER_M


def build_data():
    cum = cumulative(ROUTE)
    total = cum[-1]
    step = total / (len(PLANETS) - 1)
    planets = []
    for i, p in enumerate(PLANETS):
        m = i * step
        planets.append({**p, 'coord': coord_at(ROUTE, cum, m), 'route_km': m / 1000, 'diameter_m': model_size(p['diameter_km'])})
    return {'route': ROUTE, 'sun': SUN, 'planets': planets, 'total_km': total / 1000, 'spacing_km': step / 1000}


def write_outputs(data):
    geojson = {'type': 'FeatureCollection', 'features': [
        {'type': 'Feature', 'properties': {'name': 'red screenshot route reproduced as vector', 'length_km': data['total_km']}, 'geometry': {'type': 'LineString', 'coordinates': [[lon, lat] for lat, lon in data['route']]}},
        *[{'type': 'Feature', 'properties': {'name': p['name'], 'route_km': p['route_km'], 'diameter_m': p['diameter_m']}, 'geometry': {'type': 'Point', 'coordinates': [p['coord'][1], p['coord'][0]]}} for p in data['planets']],
        {'type': 'Feature', 'properties': {'name': 'Sun at Science World'}, 'geometry': {'type': 'Point', 'coordinates': [SUN['coord'][1], SUN['coord'][0]]}},
    ]}
    OUT_GEOJSON.write_text(json.dumps(geojson, indent=2), encoding='utf-8')
    html = f'''<!doctype html><html><head><meta charset="utf-8"><title>Vancouver red screenshot route as vector</title><meta name="viewport" content="width=device-width, initial-scale=1"><link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"><style>html,body{{height:100%;margin:0;font-family:system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}}#app{{display:grid;grid-template-columns:360px 1fr;height:100%}}#panel{{padding:16px;overflow:auto;background:#f8fafc;border-right:1px solid #dbe3ef}}#map{{height:100%}}h1{{font-size:20px;margin:0 0 8px}}h2{{font-size:13px;text-transform:uppercase;letter-spacing:.05em;color:#475569;margin:18px 0 8px}}p{{font-size:13px;line-height:1.4;color:#334155}}.stat{{display:grid;grid-template-columns:1fr auto;gap:8px;margin:6px 0;font-size:13px}}table{{width:100%;border-collapse:collapse;font-size:12px;background:white;border:1px solid #e2e8f0}}th,td{{padding:6px;border-bottom:1px solid #e2e8f0;text-align:left}}th{{background:#e2e8f0}}button{{padding:7px 10px;border:1px solid #cbd5e1;background:white;border-radius:6px;cursor:pointer;margin:3px 3px 3px 0}}.dot{{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:5px}}.planet-label{{border:0!important;border-radius:7px!important;box-shadow:0 1px 5px #0004;font-weight:750;padding:5px 8px}}.sun-label{{background:#fff7ed!important;border:1px solid #fb923c!important;color:#9a3412!important;font-weight:800!important}}.note{{background:#fff7ed;border:1px solid #fed7aa;padding:10px;border-radius:8px;color:#9a3412}}</style></head><body><div id="app"><aside id="panel"><h1>Red screenshot route as vector</h1><p>This reproduces the red route shape as an embedded Vancouver vector path. No routing API or Overpass call is used.</p><div class="note">This is the version to judge visually against the screenshot: it follows the perimeter route rather than crossing Lions Gate or cutting through Stanley Park.</div><h2>Stats</h2><div class="stat"><span>Route length</span><b>{data['total_km']:.2f} km</b></div><div class="stat"><span>Reference screenshot</span><b>16.95 mi / 27.28 km</b></div><div class="stat"><span>Planet spacing</span><b>{data['spacing_km']:.2f} km</b></div><button id="fit">Fit route</button><button id="labels">Toggle labels</button><h2>Planets</h2><table><thead><tr><th>Planet</th><th>km</th><th>size</th></tr></thead><tbody>{''.join(f'<tr><td><span class="dot" style="background:{p["color"]}"></span>{p["name"]}</td><td>{p["route_km"]:.2f}</td><td>{p["diameter_m"]:.2f} m</td></tr>' for p in data['planets'])}</tbody></table></aside><main id="map"></main></div><script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script><script>const DATA={json.dumps(data)};const map=L.map('map').setView([49.286,-123.132],13);L.tileLayer('https://{{s}}.tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png',{{maxZoom:20,attribution:'&copy; OpenStreetMap contributors'}}).addTo(map);const route=L.polyline(DATA.route,{{color:'#dc2626',weight:8,opacity:.92,lineJoin:'round'}}).addTo(map);L.polyline(DATA.route,{{color:'#fed7aa',weight:3,opacity:.9,lineJoin:'round'}}).addTo(map);const labels=L.layerGroup().addTo(map);let labelsOn=true;function rad(m){{return Math.max(7,Math.min(26,5+m*3))}}L.circleMarker(DATA.sun.coord,{{radius:24,color:'#f97316',fillColor:'#facc15',fillOpacity:.92,weight:5}}).addTo(map).bindPopup(`<b>Sun</b><br>${{DATA.sun.place}}`).bindTooltip('Sun at Science World',{{permanent:true,className:'sun-label',direction:'top'}}).addTo(labels);for(const p of DATA.planets){{L.circleMarker(p.coord,{{radius:rad(p.diameter_m),color:p.color,fillColor:p.color,fillOpacity:.9,weight:4}}).addTo(map).bindPopup(`<b>${{p.name}}</b><br>Route km: ${{p.route_km.toFixed(2)}}<br>Model diameter: ${{p.diameter_m.toFixed(p.diameter_m<1?2:1)}} m`).bindTooltip(p.name,{{permanent:true,className:'planet-label',direction:'top'}}).addTo(labels)}}document.getElementById('fit').onclick=()=>map.fitBounds(route.getBounds(),{{padding:[24,24]}});document.getElementById('labels').onclick=()=>{{labelsOn?map.removeLayer(labels):labels.addTo(map);labelsOn=!labelsOn}};map.fitBounds(route.getBounds(),{{padding:[24,24]}});</script></body></html>'''
    OUT_HTML.write_text(html, encoding='utf-8')


def main():
    data = build_data()
    write_outputs(data)
    print(f'Wrote {OUT_HTML}')
    print(f'Wrote {OUT_GEOJSON}')
    print(f'Route length: {data["total_km"]:.2f} km')
    print(f'Planet spacing: {data["spacing_km"]:.2f} km')
    for p in data['planets']:
        print(f'{p["name"]}: {p["route_km"]:.2f} km, {p["diameter_m"]:.2f} m, {p["coord"]}')

if __name__ == '__main__':
    main()
