"""DUSIB occupancy report parsing.  OWNER: M1

Verified against the live site on 18 Dec 2026.

Main report (/occupancy-report/): one 18-column row per shelter = S.No, NS Code, Location, Capacity, then
  Day/Night pairs for the last 7 dates. Section header rows ("RCC BUILDING", "PORTA CABIN", ...) span all columns.
  Each number carries a tooltip "Reported by .. On dd/mm/yyyy At hh:mm:ss am" = when it was submitted.
  Figures for night D normally arrive on the morning of D+1. "NA" = not reported.
Detail page (ns-detail.php?nsid=N): static fields, coordinates in inline JS (the page swaps the names: `lng` holds
  the latitude), and a 30-slot chart of day/night head counts, oldest first, ending on the report's last date.

PRIVACY: both pages embed names, phone numbers and emails of staff. We never parse them, and `scrub_report`
removes them before anything is written to S3 or git.
"""
import datetime as dt
import re
from bs4 import BeautifulSoup

DATE_RE = re.compile(r"\b(\d{2}/\d{2}/\d{4})\b")
NSID_RE = re.compile(r"ns-detail\.php\?nsid=(\d+)")
CODE_RE = re.compile(r"^\d{1,4}$")
REPORTED_RE = re.compile(r"On\s+(\d{2}/\d{2}/\d{4})\s+At\s+(\d{2}:\d{2}:\d{2}\s*[ap]m)", re.I)
PHONE_RE = re.compile(r"(?<!\d)\d{10}(?!\d)")
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
COORD_RE = re.compile(r"var\s+(?:lat|lng)\s*=\s*\"?(-?\d+(?:\.\d+)?)")
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
DELHI_LAT, DELHI_LON = (28.35, 28.95), (76.80, 77.40)
HISTORY_DAYS = 30


def _num(s):
    s = (s or "").strip().replace(",", "")
    return int(s) if s.isdigit() else None


def _iso(d):  # 16/12/2026 -> 2026-12-16
    dd, mm, yy = d.split("/")
    return f"{yy}-{mm}-{dd}"


def _reported_at(cell):
    """UTC ISO time at which this figure was submitted, from the cell tooltip."""
    for el in cell.find_all(title=True):
        m = REPORTED_RE.search(el["title"])
        if m:
            t = dt.datetime.strptime(f"{m.group(1)} {m.group(2).replace(' ', '').upper()}", "%d/%m/%Y %I:%M:%S%p")
            return t.replace(tzinfo=IST).astimezone(dt.timezone.utc).isoformat()
    return None


def parse_report(html):
    """Return a list of shelter dicts with 7-day day/night history."""
    soup = BeautifulSoup(html, "html.parser")
    dates, section, out = [], None, []
    for tr in soup.find_all("tr"):
        # Direct children only: location cells contain a nested contact-details table.
        cells = tr.find_all("td", recursive=False)
        link = tr.find("a", href=NSID_RE)
        if not link:
            text = tr.get_text(" ", strip=True)
            found = list(dict.fromkeys(DATE_RE.findall(text)))
            if len(found) >= 3:
                dates = found
            elif len(cells) == 1 and int(cells[0].get("colspan", 1)) > 4 and text:
                section = text.upper()
            continue
        if len(cells) < 4 or not CODE_RE.match(cells[1].get_text(strip=True)):
            continue
        name_el = cells[2].find("a") or cells[2]
        history = []
        for k, d in enumerate(dates):
            pair = cells[4 + 2 * k: 6 + 2 * k]
            if len(pair) < 2:
                break
            history.append({"date": _iso(d), "day_occ": _num(pair[0].get_text()), "night_occ": _num(pair[1].get_text()),
                            "reported_at": _reported_at(pair[1])})
        reported = [h for h in history if h["night_occ"] is not None]
        out.append({
            "shelter_code": cells[1].get_text(strip=True).zfill(3),
            "nsid": NSID_RE.search(link["href"]).group(1),
            "name": re.sub(r"\s+", " ", name_el.get_text(" ", strip=True)),
            "section": section, "capacity": _num(cells[3].get_text()), "history": history,
            "last_night_occ": reported[-1]["night_occ"] if reported else None,
            "last_report_date": reported[-1]["date"] if reported else None,
            "last_reported_at": max((h["reported_at"] for h in reported if h["reported_at"]), default=None),
        })
    return out


def scrub_report(html):
    """Drop staff contact details from the main report but keep everything `parse_report` needs."""
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup.find_all(["script", "style"]):
        tag.decompose()
    for popup in soup.find_all("div", id=re.compile(r"^sp\d+$")):
        link = popup.find("a", href=NSID_RE)
        popup.clear()
        if link:
            popup.append(link)
    for el in soup.find_all(title=True):
        m = REPORTED_RE.search(el["title"])
        el["title"] = f"Reported {m.group(0)}" if m else ""
    return EMAIL_RE.sub("[removed]", PHONE_RE.sub("[removed]", str(soup)))


KEEP_FIELDS = {"NS Code": "shelter_code", "Status": "status", "Capacity": "capacity", "NS Name": "name",
               "Type": "type", "Group": "group", "Purpose": "purpose_raw", "Revenue Dist Name": "district"}


def _coords(html):
    nums = [float(x) for x in COORD_RE.findall(html)]
    lat = next((n for n in nums if DELHI_LAT[0] <= n <= DELHI_LAT[1]), None)
    lon = next((n for n in nums if DELHI_LON[0] <= n <= DELHI_LON[1]), None)
    return (lat, lon) if lat is not None and lon is not None else (None, None)


def parse_detail(html, last_date=None):
    """Static details, coordinates and, when `last_date` (ISO) is given, dated 30-day head counts."""
    soup = BeautifulSoup(html, "html.parser")
    info = {}
    for tr in soup.select("#tbns tr") or soup.find_all("tr"):
        tds = [td.get_text(" ", strip=True) for td in tr.find_all("td", recursive=False)]
        if len(tds) >= 2 and tds[0] in KEEP_FIELDS:
            info[KEEP_FIELDS[tds[0]]] = tds[1]
    info["capacity"] = _num(info.get("capacity"))
    info["purpose"] = normalise_purpose(info.get("purpose_raw"))
    info["lat"], info["lon"] = _coords(html)
    info["history_30d"] = _extract_30d(soup, last_date) if last_date else []
    return info


def _extract_30d(soup, last_date):
    day = [_num(e["title"][3:]) for e in soup.find_all("td", title=re.compile(r"^Day\b"))]
    night = [_num(e["title"][5:]) for e in soup.find_all("td", title=re.compile(r"^Night\b"))]
    if len(day) != HISTORY_DAYS or len(night) != HISTORY_DAYS:
        return []  # chart layout changed: dates could no longer be trusted
    end = dt.date.fromisoformat(last_date)
    return [{"date": (end - dt.timedelta(days=HISTORY_DAYS - 1 - i)).isoformat(), "day_occ": d, "night_occ": n}
            for i, (d, n) in enumerate(zip(day, night))]


def normalise_purpose(p):
    p = (p or "").lower()
    if "drug" in p or "handicap" in p or "recover" in p or "patient" in p or "medical" in p:
        return "other"      # specialist facilities, not open to general intake
    if "famil" in p:
        return "family"
    if "women" in p or "female" in p or "ladies" in p:
        return "women"
    if "child" in p or "boy" in p or "girl" in p:
        return "children"
    if "general" in p or "men" in p or "male" in p:
        return "general"
    return "other"
