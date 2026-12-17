"""Uses a hand-made fixture shaped like the real page. M1: add a fixture cut from the REAL page."""
import pathlib
from shelterpulse.dusib import parse_report, normalise_purpose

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
