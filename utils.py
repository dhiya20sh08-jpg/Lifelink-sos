"""Helper functions: distance, nearest place, validation, time."""
import math
from datetime import datetime


def haversine(lat1, lon1, lat2, lon2):
    """Great-circle distance in kilometres between two GPS points."""
    r = 6371.0088
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def nearest(lat, lon, places):
    """Return (place, distance_km) for the closest place, or (None, None) if the list is empty."""
    best, best_d = None, None
    for p in places:
        d = haversine(lat, lon, p["lat"], p["lon"])
        if best_d is None or d < best_d:
            best, best_d = p, d
    return best, best_d


def valid_coords(lat, lon):
    return (
        math.isfinite(lat) and math.isfinite(lon)
        and -90 <= lat <= 90 and -180 <= lon <= 180
    )


def now_iso():
    return datetime.now().isoformat(timespec="seconds")


def parse_iso(text):
    return datetime.fromisoformat(text)
