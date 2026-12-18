"""data/history.csv + shelters.csv + weather_daily.csv -> data/train.csv.  OWNER: M2

One row per shelter-night (gap = 0), plus copies with the latest 1-3 reports hidden (gap = 1..3). Missed reports are
rare in the history but are exactly when a forecast matters, so the model gets to practise on them.
"""
import datetime as dt
import pathlib
import sys
import pandas as pd
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))
from shelterpulse import features, weather  # noqa: E402

MAX_GAP = 3
DATA = pathlib.Path(__file__).resolve().parents[1] / "data"


def build(history, shelters, wx):
    temps = {(r.point, r.date): r.min_app_temp for r in wx.itertuples()}
    info = shelters.set_index("shelter_code")
    rows = []
    for code, g in history.groupby("shelter_code"):
        s = info.loc[code]
        point = weather.nearest_point(s.lat, s.lon) if pd.notna(s.lat) else "central"
        occ = {d: int(n) for d, n in zip(g["date"], g["night_occ"])}
        for date, actual in occ.items():
            night = dt.date.fromisoformat(date)
            prev = (night - dt.timedelta(days=1)).isoformat()
            seen = None
            for gap in range(MAX_GAP + 1):
                cutoff = (night - dt.timedelta(days=gap)).isoformat()
                f = features.build(s.capacity, s.purpose, {d: n for d, n in occ.items() if d < cutoff}, night,
                                   temps.get((point, date)), temps.get((point, prev)))
                if f and f["nights_since"] != seen:    # skip if hiding this night changed nothing
                    seen = f["nights_since"]
                    rows.append({"shelter_code": code, "date": date, "gap": gap, "night_occ": actual, **f})
    return pd.DataFrame(rows)


if __name__ == "__main__":
    code = {"shelter_code": str}
    df = build(pd.read_csv(DATA / "history.csv", dtype=code), pd.read_csv(DATA / "shelters.csv", dtype=code),
               pd.read_csv(DATA / "weather_daily.csv"))
    df.to_csv(DATA / "train.csv", index=False)
    print(df.shape, "real rows:", (df.gap == 0).sum(), "shelters:", df.shelter_code.nunique(), "nights:", df.date.min(), "->", df.date.max())
