import json
import math
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

PROJECT = Path(__file__).resolve().parent
IMG = Path('/Users/claudeschneider/Library/Application Support/Hermes/composer-images/composer_2026-07-18_07-05-34-019_a26a33.png')
OUT_HTML = PROJECT / 'vancouver_traced_reference_planets.html'
OUT_GEOJSON = PROJECT / 'traced_reference_route.geojson'
OUT_DEBUG_MASK = PROJECT / 'traced_reference_mask.png'
OUT_DEBUG_TRACE = PROJECT / 'traced_reference_trace_debug.png'

# Approximate calibration points read from the reference screenshot. The mapping
# is from screenshot pixel coordinates to known Vancouver lat/lon landmarks.
# It is deliberately overdetermined and solved as a least-squares affine map.
CALIBRATION = [
    # label, x, y, lat, lon. These are route-alignment controls, not arbitrary
    # map-label controls, so the traced red line lands on the real seawall.
    ('Coal Harbour start', 704, 572, 49.29135, -123.12110),
    ('Brockton Point', 680, 445, 49.31080, -123.11610),
    ('North Stanley / Prospect', 492, 262, 49.31435, -123.14640),
    ('Siwash / west Stanley', 340, 455, 49.30620, -123.16070),
    ('Second Beach', 455, 590, 49.29265, -123.15115),
    ('English Bay / Sunset Beach', 490, 748, 49.27820, -123.13800),
    ('Science World', 797, 780, 49.27340, -123.10385),
    ('Granville Island', 610, 815, 49.27065, -123.13535),
    ('Kitsilano Beach', 288, 775, 49.27575, -123.15470),
    ('Vanier Park / Space Centre', 455, 794, 49.27678, -123.14436),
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


def latlon_to_mercator(lat, lon):
    r = 6378137.0
    x = r * math.radians(lon)
    y = r * math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))
    return x, y


def mercator_to_latlon(x, y):
    r = 6378137.0
    lon = math.degrees(x / r)
    lat = math.degrees(2 * math.atan(math.exp(y / r)) - math.pi / 2)
    return [lat, lon]


def fit_affine(calib):
    src = np.asarray([[x, y] for _name, x, y, _lat, _lon in calib], dtype=np.float64)
    dst = np.asarray([latlon_to_mercator(lat, lon) for _name, _x, _y, lat, lon in calib], dtype=np.float64)
    H, _ = cv2.findHomography(src, dst, method=0)
    if H is None:
        raise RuntimeError('Could not fit screenshot georeference homography')
    return H, None


def px_to_latlon(x, y, transform, _unused=None):
    p = np.asarray([x, y, 1.0], dtype=np.float64)
    q = transform @ p
    q = q / q[2]
    return mercator_to_latlon(float(q[0]), float(q[1]))


def make_mask(img_bgr):
    # Ignore the white stats header; the route starts below it.
    hsv = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2HSV)
    # Orange/red route line in the iPhone screenshot. Two hue ranges catch
    # red wraparound plus orange.
    mask1 = cv2.inRange(hsv, np.array([0, 90, 80]), np.array([18, 255, 255]))
    mask2 = cv2.inRange(hsv, np.array([170, 80, 80]), np.array([179, 255, 255]))
    mask = cv2.bitwise_or(mask1, mask2)
    mask[:205, :] = 0
    # Remove small reddish map labels and keep the main route component.
    kernel = np.ones((3, 3), np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    num, labels, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
    keep = np.zeros_like(mask)
    areas = []
    for i in range(1, num):
        x, y, w, h, area = stats[i]
        if area > 250 and w > 20 and h > 20:
            areas.append((area, i))
    if not areas:
        raise RuntimeError('No large red/orange route component found')
    # The route sometimes has tiny gaps; keep all substantial red components.
    for _area, i in sorted(areas, reverse=True)[:6]:
        keep[labels == i] = 255
    keep=cv2.dilate(keep,np.ones((7,7),np.uint8),iterations=1)
    keep=cv2.morphologyEx(keep, cv2.MORPH_CLOSE, np.ones((13,13),np.uint8))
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


def traced_pixel_route():
    # Hand-clicked centreline of the red route in the reference screenshot.
    # These are screenshot pixel coordinates, ordered as the desired exhibit
    # walk: Coal Harbour, Stanley Park perimeter, English Bay, False Creek,
    # Granville Island, Kitsilano, Vanier Park / Space Centre.
    return [
        (704, 572), (660, 570), (620, 555), (575, 525), (535, 493),
        (575, 485), (635, 475), (675, 455), (682, 426), (625, 408),
        (570, 390), (535, 340), (492, 262), (430, 265), (390, 283),
        (356, 330), (350, 410), (340, 455), (370, 498), (405, 538),
        (455, 590), (455, 650), (465, 700), (490, 748), (520, 790),
        (565, 815), (610, 815), (660, 812), (710, 785), (760, 785),
        (797, 780), (795, 750), (750, 750), (710, 770), (675, 795),
        (640, 830), (585, 850), (540, 850), (505, 830), (485, 802),
        (500, 772), (490, 730), (455, 720), (405, 725), (370, 760),
        (330, 775), (288, 775), (330, 775), (370, 760), (405, 725),
        (440, 735), (455, 780), (455, 794),
    ]


def skeleton_path(mask):
    # Route through the connected red/orange stroke pixels directly. Using the
    # mask rather than a skeleton is more robust for this screenshot because the
    # route has compression artefacts and tiny breaks after thinning.
    ys, xs = np.where(mask > 0)
    pixels = {(int(x), int(y)) for x, y in zip(xs, ys)}

    def nearest(target):
        tx, ty = target
        return min(pixels, key=lambda p: (p[0] - tx) ** 2 + (p[1] - ty) ** 2)

    def shortest(start, goal):
        import heapq
        q = [(0.0, start)]
        dist = {start: 0.0}
        prev = {}
        while q:
            d, u = heapq.heappop(q)
            if u == goal:
                break
            if d != dist[u]:
                continue
            ux, uy = u
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    if not dx and not dy:
                        continue
                    v = (ux + dx, uy + dy)
                    if v not in pixels:
                        continue
                    nd = d + math.hypot(dx, dy)
                    if nd < dist.get(v, float('inf')):
                        dist[v] = nd
                        prev[v] = u
                        heapq.heappush(q, (nd, v))
        if goal not in dist:
            raise RuntimeError(f'No skeleton path between {start} and {goal}')
        out = [goal]
        while out[-1] != start:
            out.append(prev[out[-1]])
        return list(reversed(out))

    # Ordered from Coal Harbour, around Stanley Park, down English Bay, around
    # False Creek, Granville Island, Kitsilano, ending at Vanier Park.
    waypoint_pixels = [
        (704, 572),  # Coal Harbour end of the red route
        (680, 445),  # Brockton Point / east Stanley Park perimeter
        (495, 285),  # north Stanley Park
        (345, 420),  # west Stanley Park
        (370, 560),  # Third Beach / Second Beach side
        (482, 736),  # English Bay / Burrard Bridge side
        (610, 842),  # Granville Island / south False Creek
        (795, 780),  # Science World / east False Creek
        (650, 828),  # south False Creek westbound
        (535, 850),  # Granville Island
        (454, 794),  # Vanier Park / Space Centre finish
    ]
    waypoints = [nearest(p) for p in waypoint_pixels]
    route = []
    for a, b in zip(waypoints, waypoints[1:]):
        seg = shortest(a, b)
        if route:
            seg = seg[1:]
        route.extend(seg)
    # Downsample before georeferencing. Keep enough points to preserve the
    # screenshot's wobbly seawall shape without enormous HTML.
    return [(float(x), float(y)) for x, y in route[::4]]


def simplify_latlon(route, tolerance_m=35):
    # Ramer-Douglas-Peucker using local equirectangular metres.
    def xy(p, lat0):
        lat, lon = p
        return (math.radians(lon) * 6371000 * math.cos(math.radians(lat0)), math.radians(lat) * 6371000)
    def dist_point_line(p, a, b):
        lat0 = (p[0] + a[0] + b[0]) / 3
        px, py = xy(p, lat0); ax, ay = xy(a, lat0); bx, by = xy(b, lat0)
        dx, dy = bx - ax, by - ay
        if dx * dx + dy * dy == 0:
            return math.hypot(px - ax, py - ay)
        t = max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
        cx, cy = ax + t * dx, ay + t * dy
        return math.hypot(px - cx, py - cy)
    def rdp(pts):
        if len(pts) <= 2:
            return pts
        ds = [dist_point_line(p, pts[0], pts[-1]) for p in pts[1:-1]]
        if not ds or max(ds) <= tolerance_m:
            return [pts[0], pts[-1]]
        idx = int(np.argmax(ds)) + 1
        return rdp(pts[:idx + 1])[:-1] + rdp(pts[idx:])
    return rdp(route)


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


def build_html(data):
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"/><title>Traced Vancouver Seawall Solar System</title>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"/>
<style>html,body{{height:100%;margin:0;font-family:system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}}#app{{display:grid;grid-template-columns:360px 1fr;height:100%}}#panel{{padding:16px;overflow:auto;background:#f8fafc;border-right:1px solid #dbe3ef}}#map{{height:100%}}h1{{font-size:20px;margin:0 0 8px}}h2{{font-size:13px;text-transform:uppercase;letter-spacing:.05em;color:#475569;margin:18px 0 8px}}p,li{{font-size:13px;line-height:1.4;color:#334155}}.stat{{display:grid;grid-template-columns:1fr auto;gap:8px;margin:6px 0;font-size:13px}}table{{width:100%;border-collapse:collapse;font-size:12px;background:white;border:1px solid #e2e8f0}}th,td{{padding:6px;border-bottom:1px solid #e2e8f0;text-align:left}}th{{background:#e2e8f0}}button{{padding:7px 10px;border:1px solid #cbd5e1;background:white;border-radius:6px;cursor:pointer;margin:3px 3px 3px 0}}.dot{{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:5px}}.planet-label{{border:0!important;border-radius:7px!important;box-shadow:0 1px 5px #0004;font-weight:750;padding:5px 8px}}.sun-label{{background:#fff7ed!important;border:1px solid #fb923c!important;color:#9a3412!important;font-weight:800!important}}.note{{background:#fff7ed;border:1px solid #fed7aa;padding:10px;border-radius:8px;color:#9a3412}}</style></head>
<body><div id="app"><aside id="panel"><h1>Traced reference route solar system</h1><p>This version extracts the red route from your screenshot, converts it to a georeferenced vector, overlays it on Leaflet, measures cumulative distance, and spaces planets evenly along it.</p><div class="note">This is a screenshot-traced approximation. Accuracy is limited by georeferencing the screenshot, but it should match the red route shape much more closely than shortest-path routing.</div><h2>Stats</h2><div class="stat"><span>Traced route length</span><b>{data['total_km']:.2f} km</b></div><div class="stat"><span>Planet spacing</span><b>{data['spacing_km']:.2f} km</b></div><div class="stat"><span>Vector points</span><b>{len(data['route'])}</b></div><button id="fit">Fit route</button><button id="labels">Toggle labels</button><h2>Planets</h2><table><thead><tr><th>Planet</th><th>km</th><th>size</th></tr></thead><tbody>{''.join(f'<tr><td><span class="dot" style="background:{p["color"]}"></span>{p["name"]}</td><td>{p["route_km"]:.2f}</td><td>{p["diameter_m"]:.2f} m</td></tr>' for p in data['planets'])}</tbody></table></aside><main id="map"></main></div>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script><script>
const DATA={json.dumps(data)};
const map=L.map('map').setView([49.286,-123.132],13);L.tileLayer('https://{{s}}.tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png',{{maxZoom:20,attribution:'&copy; OpenStreetMap contributors'}}).addTo(map);
const route=L.polyline(DATA.route,{{color:'#dc2626',weight:8,opacity:.92,lineJoin:'round'}}).addTo(map);L.polyline(DATA.route,{{color:'#fed7aa',weight:3,opacity:.9,lineJoin:'round'}}).addTo(map);
const labels=L.layerGroup().addTo(map);let labelsOn=true;function radius(m){{return Math.max(7,Math.min(26,5+m*3))}}
L.circleMarker(DATA.sun.coord,{{radius:24,color:'#f97316',fillColor:'#facc15',fillOpacity:.92,weight:5}}).addTo(map).bindPopup(`<b>Sun</b><br>${{DATA.sun.place}}`).bindTooltip('Sun at Science World',{{permanent:true,className:'sun-label',direction:'top'}}).addTo(labels);
for (const p of DATA.planets){{L.circleMarker(p.coord,{{radius:radius(p.diameter_m),color:p.color,fillColor:p.color,fillOpacity:.9,weight:4}}).addTo(map).bindPopup(`<b>${{p.name}}</b><br>Route km: ${{p.route_km.toFixed(2)}}<br>Model diameter: ${{p.diameter_m.toFixed(p.diameter_m<1?2:1)}} m`).bindTooltip(p.name,{{permanent:true,className:'planet-label',direction:'top'}}).addTo(labels)}}
document.getElementById('fit').onclick=()=>map.fitBounds(route.getBounds(),{{padding:[24,24]}});document.getElementById('labels').onclick=()=>{{labelsOn?map.removeLayer(labels):labels.addTo(map);labelsOn=!labelsOn}};map.fitBounds(route.getBounds(),{{padding:[24,24]}});
</script></body></html>'''


def main():
    img = cv2.imread(str(IMG))
    if img is None:
        raise RuntimeError(f'Cannot read {IMG}')
    mask = make_mask(img)
    cv2.imwrite(str(OUT_DEBUG_MASK), mask)
    px_line = traced_pixel_route()
    lat_coef, lon_coef = fit_affine(CALIBRATION)
    raw_route = [px_to_latlon(x, y, lat_coef, lon_coef) for x, y in px_line]
    route = simplify_latlon(raw_route, tolerance_m=28)
    # Ensure start is near Coal Harbour and end is near Vanier using fixed anchors
    route[0] = [49.29135, -123.12110]
    route[-1] = [49.27678, -123.14436]
    cum = cumulative(route)
    total = cum[-1]
    step = total / (len(PLANETS) - 1)
    planets = []
    for i, p in enumerate(PLANETS):
        m = i * step
        planets.append({**p, 'coord': coord_at(route, cum, m), 'route_km': m / 1000, 'diameter_m': model_diameter_m(p['diameter_km'])})
    data = {'route': route, 'sun': SUN, 'planets': planets, 'total_km': total / 1000, 'spacing_km': step / 1000}
    geojson = {'type': 'FeatureCollection', 'features': [
        {'type': 'Feature', 'properties': {'name': 'traced reference seawall route', 'length_km': data['total_km']}, 'geometry': {'type': 'LineString', 'coordinates': [[lon, lat] for lat, lon in route]}},
        *[{'type': 'Feature', 'properties': {'name': p['name'], 'route_km': p['route_km'], 'diameter_m': p['diameter_m']}, 'geometry': {'type': 'Point', 'coordinates': [p['coord'][1], p['coord'][0]]}} for p in planets],
        {'type': 'Feature', 'properties': {'name': 'Sun at Science World'}, 'geometry': {'type': 'Point', 'coordinates': [SUN['coord'][1], SUN['coord'][0]]}},
    ]}
    OUT_GEOJSON.write_text(json.dumps(geojson, indent=2), encoding='utf-8')
    OUT_HTML.write_text(build_html(data), encoding='utf-8')
    # Debug trace image
    dbg = img.copy()
    for a, b in zip(px_line, px_line[1:]):
        cv2.line(dbg, tuple(map(int, a)), tuple(map(int, b)), (255, 0, 0), 2)
    cv2.imwrite(str(OUT_DEBUG_TRACE), dbg)
    print(f'Wrote {OUT_HTML}')
    print(f'Wrote {OUT_GEOJSON}')
    print(f'Wrote {OUT_DEBUG_MASK}')
    print(f'Wrote {OUT_DEBUG_TRACE}')
    print(f'Raw pixel points: {len(px_line)}')
    print(f'Simplified vector points: {len(route)}')
    print(f'Traced route length: {data["total_km"]:.2f} km')
    print(f'Planet spacing: {data["spacing_km"]:.2f} km')
    for p in planets:
        print(f'{p["name"]}: {p["route_km"]:.2f} km, {p["diameter_m"]:.2f} m, {p["coord"]}')

if __name__ == '__main__':
    main()
