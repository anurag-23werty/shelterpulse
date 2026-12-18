"""Coordinates DUSIB leaves blank (mostly winter tents).  OWNER: M1

Order of trust: manual (data/manual_coordinates.csv) > dusib > landmark. These shelters sit at a few well-known places,
so we look up each LANDMARK once on OSM Nominatim instead of the free-text names; accurate to a few hundred metres.
"""
import json
import re
from pipeline.fetch import FetchError
from shelterpulse.dusib import DELHI_LAT, DELHI_LON

# (pattern in the shelter name, queries to try in order). First match wins.
LANDMARKS = [
    (r"safdarjung.*sports injury|sports injury centre", ["Sports Injury Centre, Safdarjung Hospital", "Safdarjung Hospital"]),
    (r"subway at aiims|aiims", ["AIIMS metro station, New Delhi", "All India Institute of Medical Sciences, New Delhi"]),
    (r"rml hospital", ["Ram Manohar Lohia Hospital, New Delhi"]),
    (r"lady hardinge", ["Lady Hardinge Medical College, New Delhi"]),
    (r"lal bahadur shastri hospital", ["Lal Bahadur Shastri Hospital, Khichripur, Delhi", "Khichripur, Delhi"]),
    (r"chacha nehru hospital", ["Chacha Nehru Bal Chikitsalaya, Delhi", "Geeta Colony, Delhi"]),
    (r"bangla sahib", ["Gurudwara Bangla Sahib, New Delhi"]),
    (r"sarai kale khan", ["Sarai Kale Khan, Delhi"]),
    (r"nizamuddin", ["Hazrat Nizamuddin, New Delhi", "Nizamuddin, Delhi"]),
    (r"town hall chandni chowk", ["Town Hall, Chandni Chowk, Delhi", "Chandni Chowk, Delhi"]),
    (r"parda bagh", ["Parda Bagh, Daryaganj, Delhi", "Daryaganj, Delhi"]),
    (r"haj manzil", ["Haj Manzil, Asaf Ali Road, Delhi", "Asaf Ali Road, Delhi"]),
    (r"mori gate", ["Mori Gate, Delhi"]),
    (r"kalkaji", ["Kalkaji Mandir, Delhi"]),
    (r"nehru place", ["Nehru Place, Delhi"]),
    (r"okhla mandi|modi (flour|floor) mill", ["Okhla Mandi, Delhi", "Modi Mill, Okhla, Delhi", "Okhla railway station, Delhi"]),
    (r"lodhi road", ["Sai Baba Mandir, Lodhi Road, New Delhi", "Lodhi Road, New Delhi"]),
    (r"bikaji kama|hayat hotel", ["Hyatt Regency, New Delhi", "Bhikaji Cama Place, New Delhi"]),
    (r"auxilium", ["R K Puram Sector 12, New Delhi"]),
    (r"r\.? ?k\.? ?puram", ["R K Puram Sector 12, New Delhi"]),
    (r"shamshan|lalita park|geeta colony", ["Geeta Colony, Delhi"]),
    (r"dnd flyover|holiday inn", ["Holiday Inn, Mayur Vihar, Delhi", "Mayur Vihar Phase 1, Delhi"]),
    (r"mayur vihar|noida link|delhi police apartment", ["Mayur Vihar Phase 1 metro station, Delhi", "Mayur Vihar Phase 1, Delhi"]),
    (r"pandav nagar", ["Pandav Nagar, Delhi"]),
    (r"ganesh nagar", ["Ganesh Nagar, East Delhi, Delhi"]),
    (r"sector-?\s?3\b.*phase|dwarka,? sector-?\s?3", ["Dwarka Sector 3, Delhi"]),
    (r"sector 9, dwarka", ["Dwarka Sector 9, Delhi"]),
    (r"rohini avantika", ["Avantika, Rohini Sector 1, Delhi", "Rohini Sector 1, Delhi"]),
    (r"sector-?22 rohini", ["Rohini Sector 22, Delhi"]),
    (r"chatt?erpur", ["Chhatarpur, Delhi"]),
    (r"sant nagar", ["Sant Nagar, East of Kailash, Delhi"]),
    (r"sarai basti", ["Sarai Basti, Delhi", "Sarai Rohilla, Delhi"]),
]


OLD_YAMUNA_BRIDGE = "098"   # OSM does not know the bridge; DUSIB says these are "behind NS 98"


def neighbour(row, by_code):
    """The shelter a name refers to ("... near NS 662"), if its own coordinates are known."""
    m = re.search(r"\bNS (\d+)", row["name"])
    code = m.group(1).zfill(3) if m else OLD_YAMUNA_BRIDGE if "old yamuna bridge" in row["name"].lower() else None
    ref = by_code.get(code)
    return ref if ref and ref["geocode"] in ("dusib", "manual") else None


def lookup(fetcher, i):
    for j, q in enumerate(LANDMARKS[i][1]):
        f = fetcher.get("nominatim", re.sub(r"[^a-z0-9]+", "-", q.lower()).strip("-"), ext="json", max_age_h=float("inf"),
                        url="https://nominatim.openstreetmap.org/search",
                        params={"q": q, "format": "json", "limit": 1, "countrycodes": "in"})
        for hit in json.loads(f.text()):
            lat, lon = round(float(hit["lat"]), 6), round(float(hit["lon"]), 6)
            if DELHI_LAT[0] <= lat <= DELHI_LAT[1] and DELHI_LON[0] <= lon <= DELHI_LON[1]:
                return lat, lon
    return None


def fill(rows, fetcher, manual=()):
    """Set lat/lon/geocode on rows in place. Returns the landmarks that could not be looked up."""
    by_code, failed, found = {r["shelter_code"]: r for r in rows}, [], {}
    for m in manual:
        if m["shelter_code"] in by_code:
            by_code[m["shelter_code"]].update(lat=float(m["lat"]), lon=float(m["lon"]), geocode="manual")
    for r in rows:
        if r["geocode"] != "MISSING":
            continue
        ref = neighbour(r, by_code)
        if ref:
            r.update(lat=ref["lat"], lon=ref["lon"], geocode="landmark")
            continue
        i = next((i for i, (pat, _) in enumerate(LANDMARKS) if re.search(pat, r["name"], re.I)), None)
        if i is None:
            continue
        if i not in found:
            try:
                found[i] = lookup(fetcher, i)
            except FetchError as e:
                found[i] = None
                failed.append(str(e))
        if found[i]:
            r.update(lat=found[i][0], lon=found[i][1], geocode="landmark")
    return failed
