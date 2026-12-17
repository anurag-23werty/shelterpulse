"""DUSIB occupancy report parsing.  OWNER: M1

Main report: https://www.delhishelterboard.in/occupancy-report/
  Sections "RCC BUILDING" and "PORTA CABIN". Columns: S.No, NS Code, Location, Capacity,
  then Day/Night pairs for the last 7 dates. Each row links to ns-detail.php?nsid=N.
Detail page: ns-detail.php?nsid=N  (NS Code, Status, Capacity, NS Name, Type, Group, Purpose,
  last 30 days percentage night occupancy, Google Map link).

TODO(M1): verify every selector against the live HTML and adjust. Tests in tests/test_dusib_parser.py.
We never store agency / caretaker contact fields.
"""
import re
from bs4 import BeautifulSoup

DATE_RE = re.compile(r"\b(\d{2}/\d{2}/\d{4})\b")
NSID_RE = re.compile(r"ns-detail\.php\?nsid=(\d+)")
CODE_RE = re.compile(r"^\d{1,4}$")
LATLON_RE = re.compile(r"(-?\d{1,2}\.\d{3,})\s*,\s*(-?\d{2,3}\.\d{3,})")
SECTIONS = ("RCC BUILDING", "PORTA CABIN", "TENT")


def _num(s):
    s = (s or "").strip().replace(",", "")
    return int(s) if s.isdigit() else None


def _iso(d):  # 16/12/2026 -> 2026-12-16
    dd, mm, yy = d.split("/")
    return f"{yy}-{mm}-{dd}"


def parse_report(html):
    """Return a list of shelter dicts with 7-day day/night history."""
    soup = BeautifulSoup(html, "html.parser")
    dates, section, out = [], None, []
    for tr in soup.find_all("tr"):
        text = tr.get_text(" ", strip=True)
        up = text.upper()
        for s in SECTIONS:
            if s in up and len(text) < 80:
                section = s
        found = DATE_RE.findall(text)
        if len(found) >= 3 and not tr.find("a", href=NSID_RE):
            # header row with the date columns (keep unique, in order)
            seen = []
            for d in found:
                if d not in seen:
                    seen.append(d)
            dates = seen
            continue
        link = tr.find("a", href=NSID_RE)
        cells = [td.get_text(" ", strip=True) for td in tr.find_all("td")]
        if not link or len(cells) < 4:
            continue
        nsid = NSID_RE.search(link["href"]).group(1)
        code_idx = next((i for i, c in enumerate(cells[:3]) if CODE_RE.match(c) and i > 0), 1)
        code = cells[code_idx].zfill(3)
        name = cells[code_idx + 1]
        capacity = _num(cells[code_idx + 2])
        nums = [_num(c) for c in cells[code_idx + 3:]]
        nums = [n for n, c in zip(nums, cells[code_idx + 3:]) if c == "" or n is not None or c.upper() in ("NA", "-")]
        history = []
        for k, d in enumerate(dates):
            day = nums[2 * k] if 2 * k < len(nums) else None
            night = nums[2 * k + 1] if 2 * k + 1 < len(nums) else None
            history.append({"date": _iso(d), "day_occ": day, "night_occ": night})
        reported = [h for h in history if h["night_occ"] is not None]
        out.append({
            "shelter_code": code, "nsid": nsid, "name": name, "section": section,
            "capacity": capacity, "history": history,
            "last_night_occ": reported[-1]["night_occ"] if reported else None,
            "last_report_date": reported[-1]["date"] if reported else None,
        })
    return out


KEEP_FIELDS = {"NS Code": "shelter_code", "Status": "status", "Capacity": "capacity",
               "NS Name": "name", "Type": "type", "Group": "group", "Purpose": "purpose"}


def parse_detail(html):
    """Static details + coordinates (if present) + 30-day % night occupancy."""
    soup = BeautifulSoup(html, "html.parser")
    info = {}
    for tr in soup.find_all("tr"):
        tds = [td.get_text(" ", strip=True) for td in tr.find_all(["td", "th"])]
        if len(tds) >= 2 and tds[0] in KEEP_FIELDS:
            info[KEEP_FIELDS[tds[0]]] = tds[1]
    if "capacity" in info:
        info["capacity"] = _num(info["capacity"])
    if "purpose" in info:
        info["purpose"] = normalise_purpose(info["purpose"])
    for a in soup.find_all("a", href=True):
        if "google" in a["href"] and "map" in a["href"].lower():
            m = LATLON_RE.search(a["href"])
            if m:
                info["lat"], info["lon"] = float(m.group(1)), float(m.group(2))
    # TODO(M1): the 30-day chart. Find where the values live (inline JS array or table cells)
    # and return [{"date": "2026-11-17", "night_pct": 20}, ...]
    info["history_30d_pct"] = _extract_30d(soup)
    return info


def _extract_30d(soup):
    for script in soup.find_all("script"):
        txt = script.string or ""
        m = re.search(r"data\s*:\s*\[([0-9.,\s]+)\]", txt)
        if m:
            return [float(x) for x in m.group(1).split(",") if x.strip()]
    return []


def normalise_purpose(p):
    p = (p or "").lower()
    if "women" in p or "female" in p:
        return "women"
    if "famil" in p:
        return "family"
    if "child" in p or "boy" in p or "girl" in p:
        return "children"
    if "general" in p or "men" in p or "male" in p:
        return "general"
    return "other"
