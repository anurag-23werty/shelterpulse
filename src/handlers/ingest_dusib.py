"""Scheduled every 30 min: fetch DUSIB report -> S3 raw + DynamoDB.  OWNER: M1
DUSIB_REPLAY=true reads s3://$RAW_BUCKET/replay/demo_snapshot.html instead of the live site.
"""
import datetime as dt
import os
import boto3
import requests
from shelterpulse import dusib
from shelterpulse.config import DUSIB_REPORT_URL, RAW_BUCKET, USER_AGENT
from shelterpulse.ddb import table, to_ddb

REPLAY_KEY = "replay/demo_snapshot.html"
MIN_SHELTERS = 100   # fewer rows than this means the page changed or broke: keep the last good data


def fetch_html(s3):
    if os.environ.get("DUSIB_REPLAY", "").lower() == "true":
        return s3.get_object(Bucket=RAW_BUCKET, Key=REPLAY_KEY)["Body"].read().decode()
    r = requests.get(DUSIB_REPORT_URL, headers={"User-Agent": USER_AGENT}, timeout=45)
    r.raise_for_status()
    return r.text


def handler(event, context):
    s3 = boto3.client("s3")
    now = dt.datetime.now(dt.timezone.utc)
    html = fetch_html(s3)
    rows = dusib.parse_report(html)
    if len(rows) < MIN_SHELTERS:
        raise RuntimeError(f"parsed only {len(rows)} shelters; DUSIB page layout may have changed")
    # The page embeds staff phone numbers, so only the scrubbed copy is stored.
    s3.put_object(Bucket=RAW_BUCKET, Key=now.strftime("raw/dusib/%Y/%m/%d/%H%M.html"),
                  Body=dusib.scrub_report(html).encode())
    ts = now.isoformat()
    shelters, snaps = table("shelters"), table("snapshots")
    with snaps.batch_writer() as bw:
        for r in rows:
            bw.put_item(Item=to_ddb({"shelter_code": r["shelter_code"], "ts": ts,
                                     **{k: r[k] for k in ("last_night_occ", "last_report_date", "last_reported_at", "history")}}))
    for r in rows:
        shelters.update_item(
            Key={"shelter_code": r["shelter_code"]},
            UpdateExpression=("SET nsid=:i, #n=:n, #s=:sec, #c=:c, last_night_occ=:o, last_report_date=:d, "
                              "last_reported_at=:ra, last_seen=:t, history_7d=:h"),
            ExpressionAttributeNames={"#n": "name", "#s": "section", "#c": "capacity"},
            ExpressionAttributeValues=to_ddb({":i": r["nsid"], ":n": r["name"], ":sec": r["section"],
                                              ":c": r["capacity"], ":o": r["last_night_occ"],
                                              ":d": r["last_report_date"], ":ra": r["last_reported_at"],
                                              ":t": ts, ":h": r["history"]}))
    return {"shelters": len(rows), "ts": ts}
