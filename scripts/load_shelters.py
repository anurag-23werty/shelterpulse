"""Load static shelter fields (coordinates, purpose, ...) from data/shelters.csv into DynamoDB.  OWNER: M1
Run once after deploy:  SHELTERS_TABLE=<stack table name> python scripts/load_shelters.py
Never touches the live fields written by ingest_dusib / forecast_batch.
"""
import csv
import pathlib
import sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))
from shelterpulse.ddb import table, to_ddb  # noqa: E402

CSV = pathlib.Path(__file__).resolve().parents[1] / "data" / "shelters.csv"
TEXT = ("nsid", "name", "section", "purpose", "purpose_raw", "status", "district", "geocode")
NUMBERS = {"capacity": int, "lat": float, "lon": float}


def static_fields(row):
    out = {k: row[k] for k in TEXT if row.get(k)}
    out.update({k: cast(row[k]) for k, cast in NUMBERS.items() if row.get(k)})
    return out


def main():
    t, n = table("shelters"), 0
    for row in csv.DictReader(open(CSV)):
        item = static_fields(row)
        t.update_item(Key={"shelter_code": row["shelter_code"]},
                      UpdateExpression="SET " + ", ".join(f"#{k}=:{k}" for k in item),
                      ExpressionAttributeNames={f"#{k}": k for k in item},
                      ExpressionAttributeValues=to_ddb({f":{k}": v for k, v in item.items()}))
        n += 1
    print("loaded", n, "shelters")


if __name__ == "__main__":
    main()
