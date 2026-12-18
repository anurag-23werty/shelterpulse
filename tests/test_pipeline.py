"""Pipeline behaviour under bad input: no network, no real data touched."""
import datetime as dt
import pytest
import requests
from pipeline import store
from pipeline.fetch import Fetcher, FetchError
from pipeline.sources import geocode, occupancy, rescue, teams
from shelterpulse import quality


class Reply:
    def __init__(self, status=200, content=b"good page", headers=None):
        self.status_code, self.content, self.headers, self.url = status, content, headers or {}, "http://x/final"


class Session:
    def __init__(self, *replies):
        self.replies, self.calls, self.headers = list(replies), 0, {}

    def get(self, *a, **k):
        self.calls += 1
        r = self.replies.pop(0)
        if isinstance(r, Exception):
            raise r
        return r


def fetcher(tmp_path, *replies):
    waits = []
    f = Fetcher(tmp_path, session=Session(*replies), sleep=waits.append, clock=lambda: 0.0, retries=3)
    return f, waits


# ---- fetch ----
def test_retries_temporary_errors_and_honours_retry_after(tmp_path):
    f, waits = fetcher(tmp_path, Reply(503), requests.ConnectionError(), Reply(429, headers={"Retry-After": "7"}), Reply())
    assert f.get("s", "k", "http://x/").text() == "good page"
    assert f.session.calls == 4 and 7.0 in waits


def test_does_not_hammer_on_permanent_errors(tmp_path):
    f, _ = fetcher(tmp_path, Reply(404))
    with pytest.raises(FetchError, match="404"):
        f.get("s", "k", "http://x/")
    assert f.session.calls == 1


def test_error_page_with_status_200_is_not_stored(tmp_path):
    f, _ = fetcher(tmp_path, *[Reply(content=b"Site under maintenance")] * 4)
    with pytest.raises(FetchError, match="unexpected content"):
        f.get("s", "k", "http://x/", expect=(b"Capacity",))
    assert f.latest("s", "k") is None


def test_fresh_copy_is_reused_and_corrupt_copy_is_ignored(tmp_path):
    f, _ = fetcher(tmp_path, Reply(), Reply(content=b"new"))
    first = f.get("s", "k", "http://x/")
    assert f.get("s", "k", "http://x/", max_age_h=1).from_cache and f.session.calls == 1
    first.path.write_bytes(b"truncated")
    assert f.get("s", "k", "http://x/", max_age_h=1).text() == "new"


# ---- history merge ----
def night(n, at="", date="2026-12-10", src="report"):
    return {"shelter_code": "001", "date": date, "day_occ": 1, "night_occ": n, "capacity": 50, "reported_at": at, "src": src}


def test_merge_keeps_old_nights_records_revisions_and_is_idempotent():
    old, _ = store.merge_history([], [night(20, "2026-12-11T03"), night(5, "2026-11-02T03", "2026-11-01")])
    new = [night(24, "2026-12-12T03"), night(None, "2026-12-13T03")]
    merged, rev = store.merge_history(old, new)
    assert [r["night_occ"] for r in merged] == ["5", "24"] and (rev[0]["old"], rev[0]["new"]) == ("20", "24")
    assert store.merge_history(merged, new) == (merged, [])


def test_merge_prefers_figures_with_a_submission_time():
    old, _ = store.merge_history([], [night(20, "2026-12-11T03")])
    assert store.merge_history(old, [night(99, None, src="detail")])[0] == old
    assert store.merge_history(old, [night(7, "2026-12-10T01")])[0] == old      # older submission


def test_publication_is_all_or_nothing_and_flags_private_data(tmp_path):
    pub = store.Publication(tmp_path)
    pub.add("a.csv", "x\n1\n")
    pub.add("b.csv", "call 9876543210")
    assert pub.private() == ["b.csv"] and not (tmp_path / "a.csv").exists()
    pub.commit()
    assert (tmp_path / "a.csv").read_text() == "x\n1\n" and not (tmp_path / ".staging").exists()


# ---- rules ----
def test_implausible_rows_are_quarantined_with_a_reason():
    today = dt.date(2026, 12, 18)
    h = {"date": "2026-12-17", "night_occ": 60, "reported_at": None}
    assert quality.night_problem(h, 50, today) is None                                   # crowded, but real
    assert "implausible" in quality.night_problem({**h, "night_occ": 600}, 50, today)
    assert "future" in quality.night_problem({**h, "date": "2027-01-01"}, 50, today)
    good, bad = quality.split([{"n": 1}, {"n": -1}], lambda r: "negative" if r["n"] < 0 else None)
    assert good == [{"n": 1}] and bad == [{"n": -1, "reason": "negative"}]
    assert not quality.has_private_data("28.6708578,77.300312 2026-12-17T03:22:47") and quality.has_private_data("a.b@c.in")


# ---- rescue archive ----
def entry(date, shifted, occ="7,000"):
    return (f"Attended complaints : 12, Total person rescued on complaints : 3, Refused to shift : 2, Homeless not found : 01. "
            f"17 Rescue Teams of DUSIB have shifted {shifted} homeless since 20-11-2020. "
            f"Night Occupancy in DUSIB Shelters on {date} is {occ} ( 206 Night Shelters ). ")


def test_rescue_entries_are_parsed_or_rejected_never_lost():
    html = "<body>" + entry("03-12-2020", "1,200") + entry("02-12-2020", 1100) + entry("31-02-2021", 1300) + entry("01-12-2012", 9) + "</body>"
    rows, rejects = rescue.parse(html, "2020-21")
    assert [(r["date"], r["teams_shifted"], r["teams"], r["city_occupancy"]) for r in rows] == [
        ("2020-12-03", 1200, 17, 7000), ("2020-12-02", 1100, 17, 7000)]
    assert [r["reason"][:10] for r in rejects] == ["impossible", "date outsi"]


def test_rescue_typo_is_removed_and_gap_is_averaged():
    rows = [{"season": "s", "date": f"2020-12-0{i + 1}", "city_occupancy": 1, "shelters_open": 1, "teams": 17,
             **dict.fromkeys(rescue.CUMULATIVE, v)} for i, v in enumerate([100, 150, 2000, 250, 300])]    # 2000: typo for 200
    good, bad = rescue.clean(rows)
    assert [r["teams_shifted"] for r in bad] == [2000]
    assert [(r["teams_shifted"], r["nights_covered"]) for r in rescue.nightly(good)] == [(50, 1), (50, 2), (50, 1)]


# ---- geocoding / teams ----
def test_coordinate_trust_order():
    rows = [{"shelter_code": c, "name": n, "geocode": g, "lat": la, "lon": la and 77.2} for c, n, g, la in
            [("662", "A", "dusib", 28.5), ("700", "Tent near NS 662", "MISSING", None), ("701", "Nowhere", "MISSING", None)]]
    assert geocode.fill(rows, None, [{"shelter_code": "701", "lat": "28.7", "lon": "77.1"}]) == []
    assert [(r["lat"], r["geocode"]) for r in rows] == [(28.5, "dusib"), (28.5, "landmark"), (28.7, "manual")]


def test_team_base_is_capacity_weighted_and_cluster_1_is_not_cluster_10():
    s = [{"shelter_code": str(i), "lat": la, "lon": 77.0, "capacity": c, "group": g} for i, (la, c, g) in
         enumerate([(28.0, 10, "Cluster-1"), (29.0, 30, "Cluster-1"), (20.0, 99, "Cluster-10")])]
    t = {r["cluster"]: r for r in teams.table(s, {"0", "1", "2"})}
    assert t[1]["lat"] == 28.75 and t[10]["shelters"] == 1 and 8 not in t


def test_chart_from_another_day_is_not_used(tmp_path):
    """The chart has no dates; pairing it with a later report would shift every night."""
    import pathlib
    fx = pathlib.Path(__file__).parent / "fixtures"

    class Raw:
        def __init__(self, name, at):
            self.body, self.fetched_at = (fx / name).read_text(), at

        def text(self):
            return self.body
    from shelterpulse import dusib
    rep = Raw("report_real.html", "2026-12-18T15:00:00+00:00")
    rows = [r for r in dusib.parse_report(rep.text()) if r["shelter_code"] == "050"]
    n = {day: len(occupancy.transform(rep, rows, {"50": Raw("detail_real.html", f"2026-12-{day}T15:00:00+00:00")}, dt.date(2026, 12, 18))[1])
         for day in (18, 16)}
    assert n[18] == 30 + 7 and n[16] == 7
