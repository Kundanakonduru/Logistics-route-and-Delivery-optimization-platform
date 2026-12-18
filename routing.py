import json
import math
import time
import urllib.parse
import urllib.request

SPEED_KMH = 30


def distance_km(a, b):
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = (math.sin((lat2 - lat1) / 2) ** 2
         + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2)
    return 12742 * math.asin(math.sqrt(h))


def route_length(start, points, order):
    path = [start] + [points[i] for i in order] + [start]
    return sum(distance_km(x, y) for x, y in zip(path, path[1:]))


def best_order(start, points):
    """Nearest neighbour, then 2-opt improvement (a heuristic, not proven optimal)."""
    left, order, here = list(range(len(points))), [], start
    while left:
        nearest = min(left, key=lambda i: distance_km(here, points[i]))
        left.remove(nearest)
        order.append(nearest)
        here = points[nearest]
    improved = True
    while improved:
        improved = False
        for i in range(len(order) - 1):
            for j in range(i + 2, len(order) + 1):
                new = order[:i] + order[i:j][::-1] + order[j:]
                if route_length(start, points, new) < route_length(start, points, order) - 1e-9:
                    order, improved = new, True
    return order


def geocode(address):
    """Return (lat, lon) from OpenStreetMap Nominatim, or None."""
    url = "https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode(
        {"q": address, "format": "json", "limit": 1})
    request = urllib.request.Request(url, headers={"User-Agent": "LogiRoute student project"})
    time.sleep(1)  # Nominatim allows at most one request per second
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            found = json.load(response)
    except (OSError, ValueError):
        return None
    return (float(found[0]["lat"]), float(found[0]["lon"])) if found else None
