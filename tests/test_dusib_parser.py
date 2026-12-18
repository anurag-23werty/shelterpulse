"""Uses a hand-made fixture shaped like the real page. M1: add a fixture cut from the REAL page."""
import pathlib
from shelterpulse.dusib import parse_detail, parse_report, normalise_purpose, scrub_report

HTML = (pathlib.Path(__file__).parent / "fixtures" / "report_sample.html").read_text()


def test_parses_rows_and_sections():
    rows = parse_report(HTML)
    assert [r["shelter_code"] for r in rows] == ["001", "050", "301"]
    assert rows[0]["section"] == "RCC BUILDING" and rows[2]["section"] == "PORTA CABIN"
    assert rows[1]["nsid"] == "50" and rows[1]["capacity"] == 110


def test_history_and_latest_night():
    r = parse_report(HTML)[0]
    assert [h["date"] for h in r["history"]] == ["2026-12-10", "2026-12-11", "2026-12-12"]
    assert r["last_night_occ"] == 25 and r["last_report_date"] == "2026-12-12"


def test_purpose_normalisation():
    assert normalise_purpose("General") == "general"
    assert normalise_purpose("Women") == "women"
    assert normalise_purpose("Family") == "family"


# ---- cut from the live pages of 18 Dec 2026, staff contact details removed ----
FIX = pathlib.Path(__file__).parent / "fixtures"


def test_real_report_rows():
    rows = {r["shelter_code"]: r for r in parse_report((FIX / "report_real.html").read_text())}
    assert set(rows) == {"001", "050", "243"}
    r = rows["050"]
    assert (r["section"], r["capacity"], r["last_night_occ"], r["last_report_date"]) == ("RCC BUILDING", 110, 27, "2026-12-17")
    assert len(r["history"]) == 7 and r["last_reported_at"].startswith("2026-12-1")
    assert rows["243"]["last_night_occ"] is None and rows["243"]["last_reported_at"] is None   # all NA


def test_real_detail_has_coordinates_and_dated_history():
    d = parse_detail((FIX / "detail_real.html").read_text(), last_date="2026-12-17")
    assert 28.6 < d["lat"] < 28.7 and 77.2 < d["lon"] < 77.4      # the page swaps its variable names
    assert d["purpose"] == "general" and d["district"] == "Shahdara"
    assert len(d["history_30d"]) == 30
    assert d["history_30d"][-1] == {"date": "2026-12-17", "day_occ": 12, "night_occ": 27}


def test_scrub_removes_contacts_but_parses_the_same():
    html = ('<table><tr><td>1</td><td>007</td><td><a href="#">Place</a><div id="sp7"><td>Sh. Somebody</td>9876543210 a@b.in'
            '<a href="ns-detail.php?nsid=7">more</a></div></td><td>50</td></tr></table>')
    clean = scrub_report(html)
    assert "9876543210" not in clean and "a@b.in" not in clean and "Somebody" not in clean
    assert parse_report(clean)[0]["nsid"] == "7" and parse_report(clean)[0]["name"] == "Place"


def test_specialist_facilities_are_not_general():
    assert normalise_purpose("Drug Addicts (Women)") == "other"
    assert normalise_purpose("Handicapped") == "other"
