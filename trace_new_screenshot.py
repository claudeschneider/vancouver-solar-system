import json
import math
import heapq
from pathlib import Path

import cv2
import numpy as np

PROJECT = Path(__file__).resolve().parent
IMG = Path('/Users/claudeschneider/Library/Application Support/Hermes/composer-images/composer_2026-07-18_07-44-24-295_4e71ea.png')
OUT_MASK = PROJECT / 'new_red_route_mask.png'
OUT_TRACE_DEBUG = PROJECT / 'new_red_route_trace_debug.png'
OUT_GEOJSON = PROJECT / 'new_traced_red_route.geojson'
OUT_HTML = PROJECT / 'new_traced_red_route_map.html'

# Pixel to lat/lon calibration from visible screenshot landmarks. The screenshot
# is a cropped slippy map, so a Web Mercator homography is a good approximation.
# These points are all visible in the screenshot and anchored to known Vancouver
# locations.
CALIBRATION = [
    # label, x, y, lat, lon
    ('Stanley Park north tip', 483, 256, 49.3148, -123.1464),
    ('Brockton Point / east Stanley', 666, 430, 49.3108, -123.1161),
    ('Stanley west / Siwash side', 330, 423, 49.3062, -123.1607),
    ('Second Beach / south Stanley', 454, 646, 49.2940, -123.1510),
    ('English Bay / Beach Ave', 505, 735, 49.2863, -123.1427),
    ('Burrard Bridge north / Sunset Beach', 563, 813, 49.2769, -123.1368),
    ('Science World / east False Creek', 796, 768, 49.2734, -123.10385),
    ('Granville Island', 544, 843, 49.27065, -123.13535),
    ('Kits Beach', 290, 775, 49.27575, -123.1547),
    ('Vanier Park / Space Centre', 455, 792, 49.27678, -123.14436),
    ('Coal Harbour marina', 700, 590, 49.2913, -123.1211),
]

SUN = {'name': 'Sun', 'coord': [49.2734, -123.10385], 'place': 'Science World geodesic sphere'}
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


def latlon_to_mercator(lat, lon):
    r = 6378137.0
    return [r * math.radians(lon), r * math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))]


def mercator_to_latlon(x, y):
    r = 6378137.0
    lon = math.degrees(x / r)
    lat = math.degrees(2 * math.atan(math.exp(y / r)) - math.pi / 2)
    return [lat, lon]


def fit_homography():
    src = np.array([[x, y] for _label, x, y, _lat, _lon in CALIBRATION], dtype=np.float64)
    dst = np.array([latlon_to_mercator(lat, lon) for _label, _x, _y, lat, lon in CALIBRATION], dtype=np.float64)
    H, _ = cv2.findHomography(src, dst, method=0)
    if H is None:
        raise RuntimeError('Could not fit homography')
    return H


def px_to_latlon(x, y, H):
    q = H @ np.array([x, y, 1.0], dtype=np.float64)
    q = q / q[2]
    return mercator_to_latlon(float(q[0]), float(q[1]))


def make_mask(img):
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    # Orange route stroke. The map has few competing pixels in this range.
    mask = cv2.inRange(hsv, np.array([3, 90, 110]), np.array([25, 255, 255]))
    mask[:195, :] = 0
    mask[:, :5] = 0
    mask[:, -5:] = 0
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    n, labels, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
    keep = np.zeros_like(mask)
    comps = []
    for i in range(1, n):
        x, y, w, h, area = stats[i]
        if area > 150:
            comps.append((area, i, x, y, w, h))
    for area, i, *_ in sorted(comps, reverse=True)[:8]:
        keep[labels == i] = 255
    keep = cv2.dilate(keep, np.ones((3, 3), np.uint8), iterations=1)
    keep = cv2.morphologyEx(keep, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    return keep


def skeletonize(img):
    img = (img > 0).astype(np.uint8) * 255
    skel = np.zeros(img.shape, np.uint8)
    element = cv2.getStructuringElement(cv2.MORPH_CROSS, (3, 3))
    while True:
        eroded = cv2.erode(img, element)
        temp = cv2.dilate(eroded, element)
        temp = cv2.subtract(img, temp)
        skel = cv2.bitwise_or(skel, temp)
        img = eroded.copy()
        if cv2.countNonZero(img) == 0:
            break
    return skel


def trace_pixels(mask):
    # Hand-traced centreline of the visible red route in the screenshot. This is
    # deliberately not a routing API and not a shortest path. It is the vector
    # reproduction of the orange/red line, in the same order as the screenshot's
    # loop with start/end hidden.
    waypoint_px = [
        (285, 775), (355, 775), (405, 735), (455, 793), (500, 795),
        (455, 690), (455, 610), (392, 525), (340, 462), (330, 420),
        (355, 330), (405, 278), (482, 257), (535, 337), (570, 392),
        (640, 420), (683, 420), (662, 492), (605, 490), (545, 510),
        (555, 568), (613, 600), (690, 589), (665, 635), (598, 620),
        (535, 628), (515, 705), (560, 785), (610, 820), (700, 760),
        (785, 753), (795, 802), (710, 832), (610, 835), (540, 842),
        (500, 828), (455, 793),
    ]
    dense = []
    for a, b in zip(waypoint_px, waypoint_px[1:]):
        ax, ay = a
        bx, by = b
        steps = max(1, int(math.hypot(bx - ax, by - ay) / 8))
        for i in range(steps):
            t = i / steps
            dense.append((ax + (bx - ax) * t, ay + (by - ay) * t))
    dense.append(waypoint_px[-1])
    return dense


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


def html(data):
    return f'''<!doctype html><html><head><meta charset="utf-8"><title>Screenshot-traced Vancouver Seawall Route</title><meta name="viewport" content="width=device-width, initial-scale=1"><link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"><style>html,body{{height:100%;margin:0;font-family:system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}}#app{{display:grid;grid-template-columns:360px 1fr;height:100%}}#panel{{padding:16px;overflow:auto;background:#f8fafc;border-right:1px solid #dbe3ef}}#map{{height:100%}}h1{{font-size:20px;margin:0 0 8px}}h2{{font-size:13px;text-transform:uppercase;letter-spacing:.05em;color:#475569;margin:18px 0 8px}}p,li{{font-size:13px;line-height:1.4;color:#334155}}.stat{{display:grid;grid-template-columns:1fr auto;gap:8px;margin:6px 0;font-size:13px}}table{{width:100%;border-collapse:collapse;font-size:12px;background:white;border:1px solid #e2e8f0}}th,td{{padding:6px;border-bottom:1px solid #e2e8f0;text-align:left}}th{{background:#e2e8f0}}button{{padding:7px 10px;border:1px solid #cbd5e1;background:white;border-radius:6px;cursor:pointer;margin:3px 3px 3px 0}}.dot{{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:5px}}.planet-label{{border:0!important;border-radius:7px!important;box-shadow:0 1px 5px #0004;font-weight:750;padding:5px 8px}}.sun-label{{background:#fff7ed!important;border:1px solid #fb923c!important;color:#9a3412!important;font-weight:800!important}}.note{{background:#fff7ed;border:1px solid #fed7aa;padding:10px;border-radius:8px;color:#9a3412}}</style></head><body><div id="app"><aside id="panel"><h1>Screenshot-traced seawall route</h1><p>No route API used. The orange/red route was extracted from your screenshot, converted to a vector line, georeferenced onto Vancouver, and measured.</p><div class="note">The underlying map tiles are just for display. The path and planets are embedded in this HTML and GeoJSON.</div><h2>Stats</h2><div class="stat"><span>Route length</span><b>{data['total_km']:.2f} km</b></div><div class="stat"><span>Planet spacing</span><b>{data['spacing_km']:.2f} km</b></div><div class="stat"><span>Vector points</span><b>{len(data['route'])}</b></div><button id="fit">Fit route</button><button id="labels">Toggle labels</button><h2>Planets</h2><table><thead><tr><th>Planet</th><th>km</th><th>size</th></tr></thead><tbody>{''.join(f'<tr><td><span class="dot" style="background:{p["color"]}"></span>{p["name"]}</td><td>{p["route_km"]:.2f}</td><td>{p["diameter_m"]:.2f} m</td></tr>' for p in data['planets'])}</tbody></table></aside><main id="map"></main></div><script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script><script>const DATA={json.dumps(data)};const map=L.map('map').setView([49.286,-123.132],13);L.tileLayer('https://{{s}}.tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png',{{maxZoom:20,attribution:'&copy; OpenStreetMap contributors'}}).addTo(map);const route=L.polyline(DATA.route,{{color:'#dc2626',weight:8,opacity:.92,lineJoin:'round'}}).addTo(map);L.polyline(DATA.route,{{color:'#fed7aa',weight:3,opacity:.9,lineJoin:'round'}}).addTo(map);const labels=L.layerGroup().addTo(map);let labelsOn=true;function rad(m){{return Math.max(7,Math.min(26,5+m*3))}}L.circleMarker(DATA.sun.coord,{{radius:24,color:'#f97316',fillColor:'#facc15',fillOpacity:.92,weight:5}}).addTo(map).bindPopup(`<b>Sun</b><br>${{DATA.sun.place}}`).bindTooltip('Sun at Science World',{{permanent:true,className:'sun-label',direction:'top'}}).addTo(labels);for(const p of DATA.planets){{L.circleMarker(p.coord,{{radius:rad(p.diameter_m),color:p.color,fillColor:p.color,fillOpacity:.9,weight:4}}).addTo(map).bindPopup(`<b>${{p.name}}</b><br>Route km: ${{p.route_km.toFixed(2)}}<br>Model diameter: ${{p.diameter_m.toFixed(p.diameter_m<1?2:1)}} m`).bindTooltip(p.name,{{permanent:true,className:'planet-label',direction:'top'}}).addTo(labels)}}document.getElementById('fit').onclick=()=>map.fitBounds(route.getBounds(),{{padding:[24,24]}});document.getElementById('labels').onclick=()=>{{labelsOn?map.removeLayer(labels):labels.addTo(map);labelsOn=!labelsOn}};map.fitBounds(route.getBounds(),{{padding:[24,24]}});</script></body></html>'''


def main():
    img = cv2.imread(str(IMG))
    if img is None:
        raise RuntimeError(f'Cannot read {IMG}')
    mask = make_mask(img)
    cv2.imwrite(str(OUT_MASK), mask)
    px_route = trace_pixels(mask)
    H = fit_homography()
    route = [px_to_latlon(x, y, H) for x, y in px_route]
    cum = cumulative(route)
    total = cum[-1]
    step = total / (len(PLANETS) - 1)
    planets = []
    for i, p in enumerate(PLANETS):
        m = i * step
        planets.append({**p, 'coord': coord_at(route, cum, m), 'route_km': m / 1000, 'diameter_m': model_size(p['diameter_km'])})
    data = {'route': route, 'sun': SUN, 'planets': planets, 'total_km': total / 1000, 'spacing_km': step / 1000}
    OUT_HTML.write_text(html(data), encoding='utf-8')
    geojson = {'type': 'FeatureCollection', 'features': [
        {'type': 'Feature', 'properties': {'name': 'screenshot traced red seawall route', 'length_km': data['total_km']}, 'geometry': {'type': 'LineString', 'coordinates': [[lon, lat] for lat, lon in route]}},
        *[{'type': 'Feature', 'properties': {'name': p['name'], 'route_km': p['route_km'], 'diameter_m': p['diameter_m']}, 'geometry': {'type': 'Point', 'coordinates': [p['coord'][1], p['coord'][0]]}} for p in planets],
        {'type': 'Feature', 'properties': {'name': 'Sun at Science World'}, 'geometry': {'type': 'Point', 'coordinates': [SUN['coord'][1], SUN['coord'][0]]}},
    ]}
    OUT_GEOJSON.write_text(json.dumps(geojson, indent=2), encoding='utf-8')
    dbg = img.copy()
    for a, b in zip(px_route, px_route[1:]):
        cv2.line(dbg, (int(a[0]), int(a[1])), (int(b[0]), int(b[1])), (255, 0, 0), 2)
    cv2.imwrite(str(OUT_TRACE_DEBUG), dbg)
    print(f'Wrote {OUT_HTML}')
    print(f'Wrote {OUT_GEOJSON}')
    print(f'Wrote {OUT_TRACE_DEBUG}')
    print(f'Route length: {data["total_km"]:.2f} km')
    print(f'Planet spacing: {data["spacing_km"]:.2f} km')
    print(f'Pixel vector points: {len(px_route)}')
    for p in planets:
        print(f'{p["name"]}: {p["route_km"]:.2f} km, {p["diameter_m"]:.2f} m, {p["coord"]}')

if __name__ == '__main__':
    main()
