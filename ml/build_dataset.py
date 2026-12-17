"""Build training table from data/history.csv + data/weather_daily.csv.  OWNER: M2"""
import pandas as pd

h = pd.read_csv("data/history.csv", parse_dates=["date"]).dropna(subset=["night_occ"])
s = pd.read_csv("data/shelters_geocoded.csv", dtype={"shelter_code": str})
w = pd.read_csv("data/weather_daily.csv", parse_dates=["date"])
h["shelter_code"] = h["shelter_code"].astype(str).str.zfill(3)
s["shelter_code"] = s["shelter_code"].astype(str).str.zfill(3)
wd = w.groupby("date", as_index=False)["min_app_temp"].mean()   # TODO: use nearest point per shelter

df = h.merge(s[["shelter_code", "purpose"]], on="shelter_code", how="left").merge(wd, on="date", how="left")
df = df.sort_values(["shelter_code", "date"])
g = df.groupby("shelter_code")["night_occ"]
df["lag_1"] = g.shift(1)
df["lag_7"] = g.shift(7)
df["roll_mean_7"] = g.transform(lambda x: x.shift(1).rolling(7, min_periods=3).mean())
df["roll_std_7"] = g.transform(lambda x: x.shift(1).rolling(7, min_periods=3).std())
df["temp_delta"] = df["min_app_temp"] - df.groupby("shelter_code")["min_app_temp"].shift(1)
df["dow"] = df["date"].dt.dayofweek
df["occ_rate_lag_1"] = df["lag_1"] / df["capacity"].clip(lower=1)
df = pd.get_dummies(df, columns=["purpose"], dtype=int)
df = df.dropna(subset=["lag_1", "roll_mean_7", "min_app_temp"])
df.to_csv("data/train.csv", index=False)
print(df.shape, "->", "data/train.csv")
