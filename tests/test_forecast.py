import datetime as dt
import math
from shelterpulse import features, forecast_model, weather

NIGHT = dt.date(2026, 12, 18)
HIST = {(NIGHT - dt.timedelta(days=k)).isoformat(): v for k, v in {1: 30, 2: 28, 3: 26, 7: 20}.items()}


def test_features_use_calendar_lags_not_row_order():
    f = features.build(50, "women", HIST, NIGHT, 7.0, 9.0)
    assert list(f) == features.FEATURES
    assert (f["last_known"], f["lag_1"], f["lag_7"], f["nights_since"]) == (30, 30, 20, 1)
    assert f["temp_delta"] == -2 and f["purpose_women"] == 1 and f["purpose_general"] == 0


def test_tonight_never_leaks_and_gaps_are_marked():
    hist = {**HIST, NIGHT.isoformat(): 999}
    del hist["2026-12-17"]
    f = features.build(50, "general", hist, NIGHT, None, None)
    assert f["last_known"] == 28 and f["nights_since"] == 2
    assert math.isnan(f["lag_1"]) and math.isnan(f["min_app_temp"])


def test_no_recent_report_gives_no_features():
    assert features.build(50, "general", {"2026-12-01": 10}, NIGHT, 7.0, 7.0) is None


def test_free_beds_flip_quantiles_and_floor_at_zero():
    assert forecast_model.free_beds(50, (30.2, 40.0, 55.0)) == {"p10": 0, "p50": 10, "p90": 19}


def test_bundled_model_is_ordered_and_handles_missing_values():
    m = forecast_model.load()
    for hist in (HIST, {"2026-12-14": 12}):
        p = forecast_model.predict(m, features.build(50, "general", hist, NIGHT, None, None))
        assert 0 <= p[0] <= p[1] <= p[2]


def test_night_groups_evening_with_next_morning():
    start = dt.datetime(2026, 12, 18, 0)
    hours = [{"ts": (start + dt.timedelta(hours=i)).isoformat(), "app_temp": 10.0, "temp": 10, "wind": 1,
              "visibility": None, "precip": 0} for i in range(72)]
    hours[21]["app_temp"] = 3.0    # 21:00 UTC 18 Dec = 02:30 IST 19 Dec, still the night of the 18th
    n = weather.nightly(hours)
    assert n["2026-12-18"]["min_app_temp"] == 3.0 and n["2026-12-19"]["min_app_temp"] == 10.0
    assert weather.night_of(dt.datetime(2026, 12, 18, 21, tzinfo=dt.timezone.utc)) == NIGHT
