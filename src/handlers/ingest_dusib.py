"""Scheduled every 30 min: fetch DUSIB report -> S3 raw + DynamoDB.  OWNER: M1"""
import datetime as dt
import os
import pathlib
import boto3
import requests
from shelterpulse import dusib
from shelterpulse.config import DUSIB_REPORT_URL, RAW_BUCKET, USER_AGENT
from shelterpulse.ddb import table, to_ddb

s3 = boto3.client("s3")


def fetch_html():
    if os.environ.get("DUSIB_REPLAY") == "true":
        return pathlib.Path(__file__).resolve().parents[2].joinpath("data/demo_snapshot.html").read_text()
    r = requests.get(DUSIB_REPORT_URL, headers={"User-Agent": USER_AGENT}, timeout=60)
    r.raise_for_status()
    return r.text


def handler(event, context):
    now = dt.datetime.now(dt.timezone.utc)
    html = fetch_html()
    s3.put_object(Bucket=RAW_BUCKET, Key=now.strftime("raw/dusib/%Y/%m/%d/%H%M.html"), Body=html.encode())
    rows = dusib.parse_report(html)
    ts = now.isoformat()
    shelters, snaps = table("shelters"), table("snapshots")
    with snaps.batch_writer() as bw:
        for r in rows:
            bw.put_item(Item=to_ddb({"shelter_code": r["shelter_code"], "ts": ts,
                                     "last_night_occ": r["last_night_occ"],
                                     "last_report_date": r["last_report_date"], "history": r["history"]}))
    for r in rows:
        shelters.update_item(
            Key={"shelter_code": r["shelter_code"]},
            UpdateExpression=("SET nsid=:i, #n=:n, #s=:sec, capacity=:c, last_night_occ=:o, "
                              "last_report_date=:d, last_seen=:t, history_7d=:h"),
            ExpressionAttributeNames={"#n": "name", "#s": "section"},
            ExpressionAttributeValues=to_ddb({":i": r["nsid"], ":n": r["name"], ":sec": r["section"],
                                              ":c": r["capacity"], ":o": r["last_night_occ"],
                                              ":d": r["last_report_date"], ":t": ts, ":h": r["history"]}))
    return {"shelters": len(rows), "ts": ts}
