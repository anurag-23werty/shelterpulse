"""DUSIB Daily Rescue Report archives: six winters, hand-typed.  OWNER: M1

Each entry is a sentence with CUMULATIVE season totals plus the city-wide occupancy of one night. We parse field by
field (wording changed over the years), drop typing errors by requiring totals never to fall, then difference the
totals into nightly counts.
"""
import bisect
import datetime as dt
import re
from bs4 import BeautifulSoup

PAGE = "https://delhishelterboard.in/main/?page_id={}"
SEASONS = {"2016-17": 8321, "2017-18": 8322, "2018-19": 9363, "2019-20": 10331, "2020-21": 11479, "2021-22": 12305}
N = r"([\d,]+)"
FIELDS = {   # cumulative totals
    "complaints_attended": rf"Attended(?:\s+complaints?)?\s*:?\s*{N}",
    "complaints_rescued": rf"(?:Total\s+)?(?:persons?\s+)?rescued(?:\s+on\s+complaints?)?\s*:?\s*{N}",
    "complaints_refused": rf"Refused\s+to\s+shift\s*:?\s*{N}",
    "complaints_not_found": rf"Homeless\s+not\s+found\s*:?\s*{N}",
    "teams_shifted": rf"shifted\s+{N}\s*homeless",
}
TEAMS = re.compile(rf"{N}\s+Rescue\s+Teams?", re.I)
OCCUPANCY = re.compile(
    rf"Night\s+Occupancy\s+in\s+DUSIB\s+(?:Night\s+)?Shelters?\s+on\s+(\d{{1,2}})\s*[-./]\s*(\d{{1,2}})\s*[-./]\s*(\d{{2,4}})"
    rf"\s+(?:is|was)\s*:?\s*{N}\s*\(\s*{N}\s*(?:Night\s+)?Shelters?", re.I)
CUMULATIVE = list(FIELDS)


def _int(s):
    return int(s.replace(",", "")) if s and s.strip(",") else None


def parse(html, season):
    """(rows, rejects): every entry becomes one or the other, never silently nothing."""
    soup = BeautifulSoup(html, "html.parser")
    text = re.sub(r"\s+", " ", (soup.select_one(".entry, .post, #content, article") or soup).get_text(" ", strip=True))
    start_year = int(season[:4])
    lo, hi = dt.date(start_year, 10, 1), dt.date(start_year + 1, 4, 30)
    rows, rejects, pos = [], [], 0
    for m in OCCUPANCY.finditer(text):
        entry, pos = text[pos:m.end()], m.end()
        d, mo, y = (int(g) for g in m.group(1, 2, 3))
        row = {"season": season, "date": None, "city_occupancy": _int(m.group(4)), "shelters_open": _int(m.group(5))}
        for name, pattern in FIELDS.items():
            f = re.search(pattern, entry, re.I)
            row[name] = _int(f.group(1)) if f else None
        t = TEAMS.search(entry)
        row["teams"] = _int(t.group(1)) if t else None
        try:
            date = dt.date(y + 2000 if y < 100 else y, mo, d)
        except ValueError:
            rejects.append({**row, "reason": f"impossible date {m.group(1)}-{m.group(2)}-{m.group(3)}"})
            continue
        row["date"] = date.isoformat()
        if not lo <= date <= hi:
            rejects.append({**row, "reason": "date outside the season"})
        elif row["teams_shifted"] is None:
            rejects.append({**row, "reason": "no team total in entry"})
        else:
            rows.append(row)
    leftover = len(re.findall(r"Night\s+Occupancy\s+in", text, re.I)) - len(rows) - len(rejects)
    if leftover > 0:
        rejects.append({"season": season, "reason": f"{leftover} entries did not match the expected wording"})
    return rows, rejects


def longest_rising(values):
    """Indices of the longest non-decreasing subsequence: the points left once typing errors are removed."""
    tails, tail_i, prev = [], [], [None] * len(values)
    for i, v in enumerate(values):
        k = bisect.bisect_right(tails, v)
        prev[i] = tail_i[k - 1] if k else None
        if k == len(tails):
            tails.append(v), tail_i.append(i)
        else:
            tails[k], tail_i[k] = v, i
    keep, i = [], tail_i[-1] if tail_i else None
    while i is not None:
        keep.append(i)
        i = prev[i]
    return keep[::-1]


def clean(rows):
    """One row per date, cumulative totals that never fall. Returns (rows, rejects)."""
    by_date, rejects = {}, []
    for r in rows:      # pages list newest first, so the first copy of a date is the latest edit
        if r["date"] in by_date:
            if r != by_date[r["date"]]:
                rejects.append({**r, "reason": "second, different entry for the same date"})
        else:
            by_date[r["date"]] = r
    ordered = [by_date[d] for d in sorted(by_date)]
    keep = set(longest_rising([r["teams_shifted"] for r in ordered]))
    rejects += [{**r, "reason": "cumulative team total falls or spikes: typing error"}
                for i, r in enumerate(ordered) if i not in keep]
    return [r for i, r in enumerate(ordered) if i in keep], rejects


def nightly(rows):
    """Difference season totals into per-night counts. A gap of k nights is averaged and marked nights_covered = k."""
    out = []
    for a, b in zip(rows, rows[1:]):
        days = (dt.date.fromisoformat(b["date"]) - dt.date.fromisoformat(a["date"])).days
        row = {k: b[k] for k in ("season", "date", "city_occupancy", "shelters_open", "teams")}
        row["nights_covered"] = days
        for f in CUMULATIVE:
            diff = None if a[f] is None or b[f] is None else b[f] - a[f]
            row[f] = None if diff is None or diff < 0 else round(diff / days, 2)
        out.append(row)
    return out
