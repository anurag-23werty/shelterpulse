"""DUSIB occupancy report + one detail page per shelter -> shelters and nightly head counts.  OWNER: M1"""
import datetime as dt
from pipeline.fetch import FetchError
from shelterpulse import dusib, quality
from shelterpulse.config import DUSIB_DETAIL_URL, DUSIB_REPORT_URL

SHELTER_FIELDS = ["shelter_code", "nsid", "name", "section", "capacity", "purpose", "purpose_raw", "status",
                  "type", "group", "district", "lat", "lon", "geocode"]
HISTORY_FIELDS = ["shelter_code", "date", "day_occ", "night_occ", "capacity", "reported_at", "src"]


def extract(fetcher, report_age_h, detail_age_h, log=print):
    report = fetcher.get("dusib_report", "occupancy", DUSIB_REPORT_URL, min_bytes=200_000,
                         expect=(b"ns-detail.php", b"Capacity"), max_age_h=report_age_h)
    rows = dusib.parse_report(report.text())
    rows.sort(key=lambda r: r["last_night_occ"] is None)     # shelters that are reporting first
    details, problems = {}, []
    for i, r in enumerate(rows):
        key = f"ns_{r['nsid']}"
        try:
            details[r["nsid"]] = fetcher.get("dusib_detail", key, DUSIB_DETAIL_URL.format(nsid=r["nsid"]),
                                             expect=(b"Details of Night Shelter",), max_age_h=detail_age_h)
        except FetchError as e:
            old = fetcher.latest("dusib_detail", key)        # an older page still has the static facts
            if old:
                details[r["nsid"]] = old
            problems.append(str(e))
        if (i + 1) % 100 == 0:
            log(f"  detail pages {i + 1}/{len(rows)}")
    return report, rows, details, problems


def transform(report, rows, details, today):
    """-> shelters, nights, quarantine, (chart figures that agree with the report, figures compared)"""
    shelters, nights, quarantine, agree, compared = [], [], [], 0, 0
    for r in rows:
        why = quality.shelter_problem(r)
        if why:
            quarantine.append({"table": "shelters", "key": r["shelter_code"], "reason": why})
            continue
        page = details.get(r["nsid"])
        # The chart ends on the last date of the report published at the same time. A page from another day is off by
        # that many nights, so its chart is used only when it was fetched on the same IST date as the report.
        same_day = page and quality.ist_today(_time(page)) == quality.ist_today(_time(report))
        d = dusib.parse_detail(page.text(), last_date=r["history"][-1]["date"] if same_day and r["history"] else None) if page else {}
        shelters.append({**{k: d.get(k) for k in SHELTER_FIELDS}, "shelter_code": r["shelter_code"], "nsid": r["nsid"],
                         "name": r["name"], "section": r["section"], "capacity": r["capacity"],
                         "purpose": d.get("purpose", "other"), "geocode": "dusib" if d.get("lat") else "MISSING"})
        live = {h["date"]: h for h in r["history"]}
        for h in d.get("history_30d", []):
            m = live.get(h["date"])
            if m and m["night_occ"] is not None and h["night_occ"] is not None:
                agree, compared = agree + (m["night_occ"] == h["night_occ"]), compared + 1
        found = [{**h, "reported_at": None, "src": "detail"} for h in d.get("history_30d", [])]
        found += [{**h, "src": "report"} for h in r["history"]]
        good, bad = quality.split([h for h in found if h["night_occ"] is not None],
                                  lambda h: quality.night_problem(h, r["capacity"], today))
        nights += [{"shelter_code": r["shelter_code"], "capacity": r["capacity"], **h} for h in good]
        quarantine += [{"table": "history", "key": f"{r['shelter_code']} {h['date']}", "reason": h["reason"]} for h in bad]
    return shelters, nights, quarantine, (agree, compared)


def _time(raw):
    return dt.datetime.fromisoformat(raw.fetched_at)
