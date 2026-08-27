import json
import math
import xml.etree.ElementTree as ET
from pathlib import Path

GPX = Path('seawall.gpx')
OUT = Path('seawall_gpx_preview.html')
GEOJSON = Path('seawall_gpx_preview.geojson')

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


def parse_gpx(path):
    root = ET.parse(path).getroot()
    ns = {'g': root.tag.split('}')[0].strip('{')} if root.tag.startswith('{') else {}
    trkpts = root.findall('.//g:trkpt', ns) if ns else root.findall('.//trkpt')
    route = [[float(p.attrib['lat']), float(p.attrib['lon'])] for p in trkpts]
    waypts = root.findall('.//g:wpt', ns) if ns else root.findall('.//wpt')
    wpts = [[float(p.attrib['lat']), float(p.attrib['lon'])] for p in waypts]
    return route, wpts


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
    for i in range(1, len(cum)):
        if cum[i] >= target_m:
            span = cum[i] - cum[i - 1]
            t = 0 if span == 0 else (target_m - cum[i - 1]) / span
            a, b = route[i - 1], route[i]
            return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t]
    return route[-1]


def model_size(diameter_km):
    return diameter_km / SUN_DIAMETER_KM * SUN_MODEL_DIAMETER_M


def bbox(route):
    lats = [p[0] for p in route]
    lons = [p[1] for p in route]
    return {'south': min(lats), 'west': min(lons), 'north': max(lats), 'east': max(lons)}


def main():
    route, wpts = parse_gpx(GPX)
    if len(route) < 2:
        raise SystemExit('Need at least 2 track points')
    cum = cumulative(route)
    total_m = cum[-1]
    step = total_m / (len(PLANETS) - 1) if len(PLANETS) > 1 else 0
    planets = []
    for i, p in enumerate(PLANETS):
        m = i * step
        planets.append({**p, 'coord': coord_at(route, cum, m), 'route_km': m / 1000, 'diameter_m': model_size(p['diameter_km'])})
    data = {'route': route, 'waypoints': wpts, 'sun': SUN, 'planets': planets, 'total_km': total_m / 1000, 'spacing_km': step / 1000, 'bbox': bbox(route)}
    features = [
        {'type': 'Feature', 'properties': {'name': 'seawall.gpx track', 'length_km': data['total_km']}, 'geometry': {'type': 'LineString', 'coordinates': [[lon, lat] for lat, lon in route]}},
        *[{'type': 'Feature', 'properties': {'name': p['name'], 'route_km': p['route_km'], 'diameter_m': p['diameter_m']}, 'geometry': {'type': 'Point', 'coordinates': [p['coord'][1], p['coord'][0]]}} for p in planets],
        {'type': 'Feature', 'properties': {'name': 'Sun at Science World'}, 'geometry': {'type': 'Point', 'coordinates': [SUN['coord'][1], SUN['coord'][0]]}},
    ]
    GEOJSON.write_text(json.dumps({'type': 'FeatureCollection', 'features': features}, indent=2), encoding='utf-8')
    html = f'''<!doctype html><html><head><meta charset="utf-8"><title>seawall.gpx preview</title><meta name="viewport" content="width=device-width, initial-scale=1"><link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"><style>html,body{{height:100%;margin:0;font-family:system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}}#app{{display:grid;grid-template-columns:360px 1fr;height:100%}}#panel{{padding:16px;overflow:auto;background:#f8fafc;border-right:1px solid #dbe3ef}}#map{{height:100%}}h1{{font-size:20px;margin:0 0 8px}}h2{{font-size:13px;text-transform:uppercase;letter-spacing:.05em;color:#475569;margin:18px 0 8px}}p{{font-size:13px;line-height:1.4;color:#334155}}.stat{{display:grid;grid-template-columns:1fr auto;gap:8px;margin:6px 0;font-size:13px}}table{{width:100%;border-collapse:collapse;font-size:12px;background:white;border:1px solid #e2e8f0}}th,td{{padding:6px;border-bottom:1px solid #e2e8f0;text-align:left}}th{{background:#e2e8f0}}button{{padding:7px 10px;border:1px solid #cbd5e1;background:white;border-radius:6px;cursor:pointer;margin:3px 3px 3px 0}}.dot{{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:5px}}.planet-label{{border:0!important;border-radius:7px!important;box-shadow:0 1px 5px #0004;font-weight:750;padding:5px 8px}}.sun-label{{background:#fff7ed!important;border:1px solid #fb923c!important;color:#9a3412!important;font-weight:800!important}}.note{{background:#fff7ed;border:1px solid #fed7aa;padding:10px;border-radius:8px;color:#9a3412}}</style></head><body><div id="app"><aside id="panel"><h1>seawall.gpx preview</h1><p>Proof-of-concept rendering of your GPX track with planets evenly spaced along the current track.</p><div class="note">This GPX currently looks like a short Coal Harbour segment, not yet the full seawall loop.</div><h2>Stats</h2><div class="stat"><span>Track points</span><b>{len(route)}</b></div><div class="stat"><span>Waypoints</span><b>{len(wpts)}</b></div><div class="stat"><span>Length</span><b>{data['total_km']:.3f} km</b></div><div class="stat"><span>Planet spacing</span><b>{data['spacing_km']:.3f} km</b></div><button id="fit">Fit route</button><button id="labels">Toggle labels</button><h2>Planets</h2><table><thead><tr><th>Planet</th><th>km</th><th>size</th></tr></thead><tbody>{''.join(f'<tr><td><span class="dot" style="background:{p["color"]}"></span>{p["name"]}</td><td>{p["route_km"]:.3f}</td><td>{p["diameter_m"]:.2f} m</td></tr>' for p in planets)}</tbody></table></aside><main id="map"></main></div><script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script><script>const DATA={json.dumps(data)};const map=L.map('map').setView([49.29,-123.12],15);L.tileLayer('https://{{s}}.tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png',{{maxZoom:20,attribution:'&copy; OpenStreetMap contributors'}}).addTo(map);const route=L.polyline(DATA.route,{{color:'#dc2626',weight:7,opacity:.92,lineJoin:'round'}}).addTo(map);const labels=L.layerGroup().addTo(map);let labelsOn=true;function rad(m){{return Math.max(7,Math.min(26,5+m*3))}}L.circleMarker(DATA.sun.coord,{{radius:22,color:'#f97316',fillColor:'#facc15',fillOpacity:.9,weight:5}}).addTo(map).bindPopup(`<b>Sun</b><br>${{DATA.sun.place}}`).bindTooltip('Sun at Science World',{{permanent:true,className:'sun-label',direction:'top'}}).addTo(labels);for(const p of DATA.planets){{L.circleMarker(p.coord,{{radius:rad(p.diameter_m),color:p.color,fillColor:p.color,fillOpacity:.9,weight:4}}).addTo(map).bindPopup(`<b>${{p.name}}</b><br>Route km: ${{p.route_km.toFixed(3)}}<br>Model diameter: ${{p.diameter_m.toFixed(p.diameter_m<1?2:1)}} m`).bindTooltip(p.name,{{permanent:true,className:'planet-label',direction:'top'}}).addTo(labels)}}document.getElementById('fit').onclick=()=>map.fitBounds(route.getBounds(),{{padding:[24,24]}});document.getElementById('labels').onclick=()=>{{labelsOn?map.removeLayer(labels):labels.addTo(map);labelsOn=!labelsOn}};map.fitBounds(route.getBounds(),{{padding:[24,24]}});</script></body></html>'''
    OUT.write_text(html, encoding='utf-8')
    print(f'Wrote {OUT}')
    print(f'Wrote {GEOJSON}')
    print(f'Track points: {len(route)}')
    print(f'Waypoints: {len(wpts)}')
    print(f'Length km: {data["total_km"]:.6f}')
    print(f'Bounds: {data["bbox"]}')
    print('Start:', route[0])
    print('End:', route[-1])
    for p in planets:
        print(f'{p["name"]}: {p["route_km"]:.3f} km {p["coord"]}')

if __name__ == '__main__':
    main()
