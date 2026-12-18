"""ShelterPulse data pipeline.  OWNER: M1

  python -m pipeline run                refresh everything, validate, publish to data/
  python -m pipeline run --offline      rebuild from the raw store, no network
  python -m pipeline publish --bucket B copy the published tables to s3://B/datasets/

extract (raw store) -> parse -> validate / quarantine -> merge -> checks -> publish (all files or none)
Outputs in data/: shelters.csv history.csv weather_daily.csv rescue_daily.csv teams.csv demo_snapshot.html
                  quarantine.csv history_revisions.csv quality_report.json
Exit code 1 and no files changed if any check marked FAIL does not hold.
"""
import argparse
import concurrent.futures as cf
import datetime as dt
import json
import sys
from pipeline import store
from pipeline.fetch import RAW, ROOT, FetchError, Fetcher
from pipeline.sources import geocode, occupancy, rescue, teams, weather
from shelterpulse import dusib, quality

DATA = ROOT / "data"
ANY_AGE = float("inf")
WEATHER_FIELDS = ["date", "point", "min_app_temp", "min_temp", "max_wind", "min_visibility", "precip"]
RESCUE_FIELDS = ["season", "date", "nights_covered", "teams_shifted", "complaints_attended", "complaints_rescued",
                 "complaints_refused", "complaints_not_found", "teams", "shelters_open", "city_occupancy",
                 "min_app_temp", "min_temp", "precip", "hourly_app_temp"]      # 22:00 to 08:00 IST, "|" separated


class Offline(Fetcher):
    def get(self, source, key, url, **kw):
        f = self.latest(source, key)
        if not f:
            raise FetchError(f"{source}/{key}: not in the raw store")
        return f


class Checks:
    def __init__(self):
        self.results = []

    def add(self, level, name, ok, detail):
        self.results.append({"check": name, "result": "pass" if ok else level, "detail": detail})

    def failed(self):
        return [r for r in self.results if r["result"] == "FAIL"]


def rescue_table(fetcher):
    rows, rejects = [], []
    for season, page in rescue.SEASONS.items():
        html = fetcher.get("rescue_archive", season, rescue.PAGE.format(page), expect=(b"Night Occupancy",), max_age_h=ANY_AGE).text()
        parsed, bad = rescue.parse(html, season)
        good, bad2 = rescue.clean(parsed)
        nights, hourly = weather.winter(fetcher, season)
        for r in rescue.nightly(good):
            rows.append({**r, **{k: nights.get(r["date"], {}).get(k) for k in ("min_app_temp", "min_temp", "precip")},
                         "hourly_app_temp": "|".join(str(t) for t in hourly.get(r["date"], []))})
        rejects += bad + bad2
    return rows, rejects


def run(fetcher, data=DATA, report_age_h=0.0, detail_age_h=20.0, weather_age_h=3.0, log=print):
    started, today, checks = dt.datetime.now(dt.timezone.utc), quality.ist_today(), Checks()
    # one thread per website: each site still sees one polite request at a time
    with cf.ThreadPoolExecutor(3) as pool:
        wx = pool.submit(weather.recent, fetcher, weather_age_h)
        dusib_job = pool.submit(lambda: (occupancy.extract(fetcher, report_age_h, detail_age_h, log), rescue_table(fetcher)))
        wx_rows = wx.result()
        (report, rows, details, problems), (rescue_rows, rescue_rejects) = dusib_job.result()
    as_of = quality.ist_today(dt.datetime.fromisoformat(report.fetched_at))
    shelters, nights, quarantine, (agree, compared) = occupancy.transform(report, rows, details, as_of)
    geo_failed = geocode.fill(shelters, fetcher, store.read(data / "manual_coordinates.csv"))
    quarantine += [{"table": "rescue_daily", "key": r.get("date") or r["season"], "reason": r["reason"]} for r in rescue_rejects]

    before = store.read(data / "history.csv")
    history, revisions = store.merge_history(before, nights)
    last = max((n["date"] for n in nights), default="")
    active = {n["shelter_code"] for n in nights if n["date"] >= (dt.date.fromisoformat(last) - dt.timedelta(days=6)).isoformat()} if last else set()
    last_night = sum(n["date"] == last and n["src"] == "report" for n in nights)
    prev_shelters = len(store.read(data / "shelters.csv"))
    located = sum(s["shelter_code"] in active and s["geocode"] != "MISSING" for s in shelters)

    c = checks.add
    c("FAIL", "shelter list is complete", len(shelters) >= max(100, 0.8 * prev_shelters), f"{len(shelters)} shelters, {prev_shelters} last run")
    c("FAIL", "shelter codes are unique", len({s["shelter_code"] for s in shelters}) == len(shelters), f"{len(shelters)} rows")
    c("FAIL", "detail pages available", len(problems) <= 0.05 * len(rows), f"{len(problems)} of {len(rows)} could not be refreshed")
    c("FAIL", "30-day chart dates line up with the 7-day report", compared == 0 or agree >= 0.98 * compared, f"{agree} of {compared} figures equal")
    c("FAIL", "history never shrinks", len(history) >= len(before), f"{len(before)} -> {len(history)} nights, {len(revisions)} revised")
    c("FAIL", "few rows quarantined", len(quarantine) <= 0.02 * (len(nights) + len(rescue_rows)), f"{len(quarantine)} rows")
    c("FAIL", "rescue archive parsed", len(rescue_rows) >= 700, f"{len(rescue_rows)} nights in {len(rescue.SEASONS)} winters")
    c("FAIL", "weather covers every district", len({w["point"] for w in wx_rows}) == 11, f"{len(wx_rows)} district-nights")
    c("warn", "report is fresh", last >= (as_of - dt.timedelta(days=2)).isoformat(), f"last night reported: {last}, page fetched {as_of}")
    c("warn", "most active shelters reported last night", last_night >= 0.8 * len(active), f"{last_night} of {len(active)}")
    c("warn", "active shelters have coordinates", located == len(active), f"{located} of {len(active)}; {len(geo_failed)} lookups failed")
    c("warn", "history has no missing nights", *_gaps(history))

    team_rows = teams.table(shelters, active)
    lost = sorted(set(teams.CLUSTERS) - {t["cluster"] for t in team_rows})
    c("FAIL", "rescue teams can be located", len(team_rows) >= 12, f"{len(team_rows)} of {len(teams.CLUSTERS)}")
    c("warn", "every listed cluster still has shelters", not lost, f"no active shelters this winter in clusters {lost}")

    pub = store.Publication(data)
    pub.add("shelters.csv", store.to_csv(sorted(shelters, key=lambda s: s["shelter_code"]), occupancy.SHELTER_FIELDS))
    pub.add("history.csv", store.to_csv(history, occupancy.HISTORY_FIELDS))
    pub.add("weather_daily.csv", store.to_csv(wx_rows, WEATHER_FIELDS))
    pub.add("rescue_daily.csv", store.to_csv(rescue_rows, RESCUE_FIELDS))
    pub.add("teams.csv", store.to_csv(team_rows, teams.FIELDS))
    pub.add("quarantine.csv", store.to_csv(quarantine, ["table", "key", "reason"]))
    pub.add("history_revisions.csv", store.to_csv(store.read(data / "history_revisions.csv") + revisions,
                                                  ["shelter_code", "date", "old", "new", "reported_at"]))
    pub.add("demo_snapshot.html", dusib.scrub_report(report.text()))
    c("FAIL", "no phone numbers or emails in any output", not pub.private(), ", ".join(pub.private()) or f"{len(pub.files)} files scanned")

    failed = checks.failed()
    summary = {"run_at": started.isoformat(timespec="seconds"), "source_fetched_at": report.fetched_at, "source_sha256": report.sha256,
               "published": not failed, "rows": {"shelters": len(shelters), "active_shelters": len(active), "history": len(history),
                                                 "rescue_daily": len(rescue_rows), "quarantined": len(quarantine)},
               "checks": checks.results, "fetch_problems": problems + geo_failed}
    text = json.dumps(summary, indent=2) + "\n"
    for r in checks.results:
        log(f"  [{r['result']:4}] {r['check']}: {r['detail']}")
    if failed:
        (data / "raw").mkdir(parents=True, exist_ok=True)
        (data / "raw" / "failed_run.json").write_text(text)
        log("NOT published: data/ is unchanged. Details: data/raw/failed_run.json")
    else:
        pub.add("quality_report.json", text)
        pub.commit()
        log(f"published {len(pub.files)} files to {data}")
    return summary


def _gaps(history):
    dates = sorted({h["date"] for h in history})
    if not dates:
        return False, "no history"
    span = (dt.date.fromisoformat(dates[-1]) - dt.date.fromisoformat(dates[0])).days + 1
    return span == len(dates), f"{dates[0]} to {dates[-1]}, {span - len(dates)} missing"


def publish(bucket):
    import boto3
    report = json.loads((DATA / "quality_report.json").read_text())
    s3, stamp = boto3.client("s3"), report["run_at"][:10]
    files = [p for p in sorted(DATA.iterdir()) if p.is_file() and p.suffix in (".csv", ".json")]
    for p in files:
        for key in (f"datasets/{p.name}", f"datasets/history/{stamp}/{p.name}"):
            s3.upload_file(str(p), bucket, key)
    s3.upload_file(str(DATA / "demo_snapshot.html"), bucket, "replay/demo_snapshot.html")
    print(f"uploaded {len(files) + 1} files to s3://{bucket}")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--offline", action="store_true")
    u = sub.add_parser("publish")
    u.add_argument("--bucket", required=True)
    a = p.parse_args()
    if a.cmd == "publish":
        publish(a.bucket)
    else:
        sys.exit(0 if run((Offline if a.offline else Fetcher)(RAW))["published"] else 1)
