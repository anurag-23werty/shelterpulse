"""ingest_dusib -> load_shelters -> forecast_batch against an in-memory DynamoDB/S3 (moto)."""
import importlib
import pathlib
import sys
import boto3
import pytest
moto = pytest.importorskip("moto")
ROOT = pathlib.Path(__file__).resolve().parents[1]
REGION = "ap-south-1"


@pytest.fixture
def aws(monkeypatch):
    for k, v in {"AWS_DEFAULT_REGION": REGION, "AWS_ACCESS_KEY_ID": "x", "AWS_SECRET_ACCESS_KEY": "x",
                 "DUSIB_REPLAY": "true", "RAW_BUCKET": "shelterpulse-raw"}.items():
        monkeypatch.setenv(k, v)
    with moto.mock_aws():
        ddb = boto3.resource("dynamodb", region_name=REGION)
        for name, keys in {"Shelters": ["shelter_code"], "Snapshots": ["shelter_code", "ts"], "Weather": ["point"]}.items():
            ddb.create_table(TableName=name, BillingMode="PAY_PER_REQUEST",
                             AttributeDefinitions=[{"AttributeName": k, "AttributeType": "S"} for k in keys],
                             KeySchema=[{"AttributeName": k, "KeyType": t} for k, t in zip(keys, ("HASH", "RANGE"))])
        s3 = boto3.client("s3", region_name=REGION)
        s3.create_bucket(Bucket="shelterpulse-raw", CreateBucketConfiguration={"LocationConstraint": REGION})
        s3.put_object(Bucket="shelterpulse-raw", Key="replay/demo_snapshot.html",
                      Body=(ROOT / "tests/fixtures/report_real.html").read_bytes())
        from shelterpulse import ddb as helpers
        monkeypatch.setattr(helpers, "_ddb", ddb)
        yield ddb, s3


def test_pipeline_fills_shelters(aws, monkeypatch):
    ddb, s3 = aws
    from handlers import forecast_batch, ingest_dusib
    monkeypatch.setattr(ingest_dusib, "RAW_BUCKET", "shelterpulse-raw")
    monkeypatch.setattr(ingest_dusib, "MIN_SHELTERS", 3)
    sys.path.insert(0, str(ROOT / "scripts"))
    assert ingest_dusib.handler({}, None)["shelters"] == 3
    importlib.import_module("load_shelters").main()

    class Clock(forecast_batch.dt.datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 12, 18, 16, 0, tzinfo=tz)      # 21:30 IST, the evening of the fixture
    monkeypatch.setattr(forecast_batch.dt, "datetime", Clock)
    out = forecast_batch.handler({}, None)
    assert out["model"] == "local" and out["night"] == "2026-12-18" and out["forecasted"] == 2

    s = ddb.Table("Shelters").get_item(Key={"shelter_code": "050"})["Item"]
    assert s["purpose"] == "general" and float(s["lat"]) > 28 and s["last_night_occ"] == 27    # static + live fields coexist
    fc = s["forecast"]
    assert fc["basis"] == "model" and 60 < fc["p10"] <= fc["p50"] <= fc["p90"] <= 110
    assert 0 < s["stale_hours"] < 48
    silent = ddb.Table("Shelters").get_item(Key={"shelter_code": "243"})["Item"]
    assert silent["forecast"]["p10"] == 0 and silent["forecast"]["basis"] == "no_recent_report"


def test_broken_page_keeps_last_good_data(aws, monkeypatch):
    from handlers import ingest_dusib
    monkeypatch.setattr(ingest_dusib, "RAW_BUCKET", "shelterpulse-raw")
    with pytest.raises(RuntimeError):
        ingest_dusib.handler({}, None)     # 3 rows < MIN_SHELTERS
