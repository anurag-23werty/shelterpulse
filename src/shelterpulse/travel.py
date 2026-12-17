"""Travel time model. Swap for OSRM later without changing callers.  OWNER: M3"""
import math


def km(a, b):
    r = 6371.0
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def travel_min(a, b, speed_kmh=25.0, road_factor=1.4):
    return km(a, b) * road_factor / speed_kmh * 60.0
