"""Curated tables: validated together, then published together.  OWNER: M1"""
import csv
import io
import pathlib
import shutil
from shelterpulse.quality import has_private_data


def read(path):
    path = pathlib.Path(path)
    return list(csv.DictReader(open(path, newline=""))) if path.exists() else []


def to_csv(rows, fields):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=fields, extrasaction="ignore", lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def merge_history(old, new):
    """Upsert nights by (shelter, date). Returns (rows, revisions).

    DUSIB shows only the last 30 nights, so earlier nights live on here. A later submission replaces an earlier figure
    and the change is recorded. "Not reported" never erases a figure we already have.
    """
    table = {(r["shelter_code"], r["date"]): r for r in old}
    revisions = []
    for r in new:
        if r["night_occ"] in (None, ""):
            continue
        key = (r["shelter_code"], r["date"])
        cur = table.get(key)
        r = {k: "" if v is None else str(v) for k, v in r.items()}
        if cur:
            if not r["reported_at"] and cur["reported_at"]:
                continue        # the chart has no submission time: keep the better-documented figure
            if r["reported_at"] < cur["reported_at"]:
                continue
            if cur["night_occ"] != r["night_occ"]:
                revisions.append({"shelter_code": key[0], "date": key[1], "old": cur["night_occ"], "new": r["night_occ"],
                                  "reported_at": r["reported_at"]})
        table[key] = r
    return [table[k] for k in sorted(table)], revisions


class Publication:
    """Collects output files; `commit` writes all of them or none."""

    def __init__(self, target):
        self.target, self.files = pathlib.Path(target), {}

    def add(self, name, text):
        self.files[name] = text

    def private(self):
        return [n for n, t in self.files.items() if has_private_data(t)]

    def commit(self):
        stage = self.target / ".staging"
        if stage.exists():
            shutil.rmtree(stage)     # our own leftovers from an interrupted run
        for name, text in self.files.items():
            p = stage / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding="utf-8")
        for name in self.files:
            dest = self.target / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            (stage / name).replace(dest)
        shutil.rmtree(stage)
