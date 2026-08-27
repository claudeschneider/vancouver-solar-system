import folium
from folium import plugins

# 1. Initialize the Map centered around Vancouver's False Creek / Stanley Park area
m = folium.Map(location=[49.2850, -123.1250], zoom_start=13, control_scale=True)

# 2. Approximate coordinates along the 22 km seawall route 
# (From Coal Harbour -> Stanley Park -> English Bay -> False Creek -> Granville Island)
seawall_coords = [
    [49.2895, -123.1166],  # 0.0 km - Coal Harbour (The Sun)
    [49.2995, -123.1235],  # ~1.5 km - Stanley Park Entrance
    [49.3142, -123.1411],  # ~4.0 km - Brockton Point
    [49.3140, -123.1585],  # ~6.0 km - Prospect Point
    [49.3020, -123.1565],  # ~8.0 km - Third Beach
    [49.2870, -123.1435],  # ~10.0 km - Second Beach / English Bay Beach
    [49.2745, -123.1325],  # ~12.5 km - Sunset Beach / Burrard Bridge
    [49.2710, -123.1185],  # ~14.5 km - Science World (False Creek East)
    [49.2690, -123.1235],  # ~17.5 km - Cambie Bridge area
    [49.2705, -123.1365],  # ~20.5 km - Near H.R. MacMillan Space Centre / Vanier Park
    [49.2703, -123.1350]   # 22.0 km - Granville Island Terminus
]

# Draw the seawall path on the map
folium.PolyLine(seawall_coords, color="blue", weight=4, opacity=0.6, tooltip="Vancouver Seawall Path").add_to(m)

# 3. Define the Planet Data 
# Scaled linearly along the 22 km total path (1 AU real distance maps onto the scale)
planets = [
    {"name": "The Sun", "dist_km": 0.0, "coord": [49.2895, -123.1166], "color": "orange", "radius": 15, "desc": "Starting Point (Coal Harbour). Real scale: 40m wide!"},
    {"name": "Mercury", "dist_km": 0.29, "coord": [49.2915, -123.1175], "color": "gray", "radius": 4, "desc": "0.29 km from Sun"},
    {"name": "Venus", "dist_km": 0.54, "coord": [49.2935, -123.1185], "color": "yellow", "radius": 6, "desc": "0.54 km from Sun"},
    {"name": "Earth", "dist_km": 0.73, "coord": [49.2952, -123.1195], "color": "blue", "radius": 6, "desc": "0.73 km from Sun. Proportionate size: ~37 cm"},
    {"name": "Mars", "dist_km": 1.12, "coord": [49.2975, -123.1215], "color": "red", "radius": 5, "desc": "1.12 km from Sun (Near Stanley Park entrance)"},
    {"name": "Jupiter", "dist_km": 3.80, "coord": [49.3135, -123.1385], "color": "brown", "radius": 12, "desc": "3.80 km from Sun (Near Brockton Point). Proportionate size: 4 meters!"},
    {"name": "Saturn", "dist_km": 6.98, "coord": [49.3090, -123.1590], "color": "beige", "radius": 10, "desc": "6.98 km from Sun (Backside of Stanley Park)"},
    {"name": "Uranus", "dist_km": 14.05, "coord": [49.2715, -123.1225], "color": "lightblue", "radius": 8, "desc": "14.05 km from Sun (Entering False Creek near Science World)"},
    {"name": "Neptune", "dist_km": 22.00, "coord": [49.2703, -123.1350], "color": "darkblue", "radius": 8, "desc": "22.00 km from Sun (Granville Island / Space Centre finishing line)"}
]

# 4. Add Planets to the Map
for p in planets:
    folium.CircleMarker(
        location=p["coord"],
        radius=p["radius"],
        popup=f"<b>{p['name']}</b><br>{p['desc']}",
        tooltip=p["name"],
        color=p["color"],
        fill=True,
        fill_color=p["color"],
        fill_opacity=0.8
    ).add_to(m)

# 5. Save map to an HTML file
output_file = "vancouver_planet_walk.html"
m.save(output_file)
print(f"Success! Map saved as '{output_file}'. Open this file in any web browser to view your mockup.")