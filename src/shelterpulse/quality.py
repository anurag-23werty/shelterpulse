"""Data rules shared by the batch pipeline and the ingest Lambda.  OWNER: M1
Row rules return a reason to quarantine the row, or None. Pure functions, no I/O.
"""
import datetime as dt
import re

MAX_CAPACITY = 2000
MAX_CROWDING = 3.0      # occupancy above 3x capacity is a typing error, not crowding
PRIVATE = re.compile(r"(?<![\d.])(?:\+?91[-\s]?)?[6-9]\d{9}(?![\d])|[\w.+-]+@[\w-]+\.\w{2,}")


def shelter_problem(s):
    if not re.fullmatch(r"\d{3,4}", s.get("shelter_code") or ""):
        return "bad shelter code"
    if not s.get("name"):
        return "no name"
    cap = s.get("capacity")
    if cap is not None and not 0 <= cap <= MAX_CAPACITY:
        return f"implausible capacity {cap}"
    return None


def night_problem(h, capacity, today):
    """h: {date, day_occ, night_occ, reported_at}"""
    if h["date"] > today.isoformat():
        return "date in the future"
    if h.get("reported_at") and h["reported_at"][:10] < h["date"]:
        return "submitted before the night it describes"
    n = h["night_occ"]
    if n is not None and capacity and n > max(MAX_CROWDING * capacity, capacity + 20):
        return f"occupancy {n} implausible for capacity {capacity}"
    return None


def has_private_data(text):
    return bool(PRIVATE.search(text))


def split(rows, problem):
    """(good rows, quarantined rows with a `reason`)"""
    good, bad = [], []
    for r in rows:
        why = problem(r)
        if why:
            bad.append({**r, "reason": why})
        else:
            good.append(r)
    return good, bad


def ist_today(now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    return now.astimezone(dt.timezone(dt.timedelta(hours=5, minutes=30))).date()
