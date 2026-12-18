"""Extract layer: polite, retrying downloads into an immutable raw store.  OWNER: M1

Every response is saved unchanged as data/raw/<source>/<key>/<UTC time>_<sha12>.<ext> and logged in
data/raw/manifest.jsonl (url, time, status, sha256, bytes). Nothing downstream touches the network: parsing always
reads the raw store, so any result can be reproduced and a parser bug can be fixed without downloading again.
data/raw/ is git-ignored because DUSIB pages contain staff contact details.
"""
import datetime as dt
import hashlib
import json
import pathlib
import random
import threading
import time
from dataclasses import dataclass
from urllib.parse import urlsplit
import requests
from shelterpulse.config import USER_AGENT

ROOT = pathlib.Path(__file__).resolve().parents[1]


RAW = ROOT / "data" / "raw"
RETRY_STATUS = {408, 425, 429, 500, 502, 503, 504}
MAX_WAIT = 60.0


class FetchError(RuntimeError):
    """The download failed for good, or the response is not what the source promises."""


@dataclass(frozen=True)
class RawFile:
    path: pathlib.Path
    url: str
    fetched_at: str
    sha256: str
    from_cache: bool

    def text(self):
        return self.path.read_text(encoding="utf-8", errors="replace")


class Fetcher:
    def __init__(self, raw_dir=RAW, min_interval=1.0, retries=4, timeout=(10, 60), session=None,
                 sleep=time.sleep, clock=time.monotonic):
        self.raw, self.min_interval, self.retries, self.timeout = pathlib.Path(raw_dir), min_interval, retries, timeout
        self.session = session or requests.Session()
        self.session.headers.update({"User-Agent": USER_AGENT})
        self._sleep, self._clock, self._last, self._lock = sleep, clock, {}, threading.Lock()

    # ---- raw store ----
    def latest(self, source, key):
        """Newest stored copy whose bytes still match their checksum, or None."""
        for path in sorted((self.raw / source / key).glob("*_*.*"), reverse=True):
            stamp, sha = path.stem.split("_", 1)
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            if digest.startswith(sha):
                at = dt.datetime.strptime(stamp, "%Y%m%dT%H%M%SZ").replace(tzinfo=dt.timezone.utc)
                return RawFile(path, "", at.isoformat(), digest, True)
        return None

    def _store(self, source, key, ext, url, status, body):
        now = dt.datetime.now(dt.timezone.utc)
        sha = hashlib.sha256(body).hexdigest()
        path = self.raw / source / key / f"{now:%Y%m%dT%H%M%SZ}_{sha[:12]}.{ext}"
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".part")
        tmp.write_bytes(body)
        tmp.replace(path)      # a crash never leaves a half-written file that looks complete
        with self._lock, open(self.raw / "manifest.jsonl", "a") as f:
            f.write(json.dumps({"source": source, "key": key, "url": url, "fetched_at": now.isoformat(), "status": status,
                                "sha256": sha, "bytes": len(body), "path": str(path.relative_to(self.raw))}) + "\n")
        return RawFile(path, url, now.isoformat(), sha, False)

    # ---- network ----
    def _throttle(self, host):
        wait = self._last.get(host, float("-inf")) + self.min_interval - self._clock()
        if wait > 0:
            self._sleep(wait)
        self._last[host] = self._clock()

    def get(self, source, key, url, *, params=None, ext="html", expect=(), min_bytes=1, max_age_h=0.0):
        """Return a RawFile. Reuses a stored copy younger than `max_age_h` hours (inf = any age).

        `expect`: byte strings the body must contain; a login page or error page served with status 200 is rejected
        instead of being stored as if it were data.
        """
        cached = self.latest(source, key) if max_age_h else None
        if cached:
            age = dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(cached.fetched_at)
            if age.total_seconds() <= max_age_h * 3600:
                return cached
        problem = None
        for attempt in range(self.retries + 1):
            self._throttle(urlsplit(url).netloc)
            retry_after = None
            try:
                r = self.session.get(url, params=params, timeout=self.timeout)
                if r.status_code == 200:
                    missing = [e for e in expect if e not in r.content]
                    if len(r.content) >= min_bytes and not missing:
                        return self._store(source, key, ext, r.url, r.status_code, r.content)
                    problem = f"unexpected content ({len(r.content)} bytes, missing {missing})"
                else:
                    problem = f"HTTP {r.status_code}"
                    if r.status_code not in RETRY_STATUS:
                        break       # 403/404 will not fix themselves
                    after = r.headers.get("Retry-After", "")
                    retry_after = float(after) if after.isdigit() else None
            except requests.RequestException as e:
                problem = type(e).__name__
            if attempt < self.retries:
                self._sleep(min(MAX_WAIT, retry_after if retry_after is not None else 2 ** attempt + random.random()))
        raise FetchError(f"{source}/{key}: {problem} from {url}")
