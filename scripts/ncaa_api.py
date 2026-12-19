"""Shared client for the ncaa-api service (https://github.com/henrygd/ncaa-api).

Base URLs are tried in order: $NCAA_API (a local/self-hosted instance, e.g. the container the workflow starts),
then the public demo server. The public server allows ~3 requests/second per IP, so calls to it are spaced out;
a local instance isn't throttled. If a base fails three whole requests in a row it is skipped for the rest of the
run, so a dead local instance costs seconds, not minutes.
"""
import json, os, sys, time, urllib.request
from collections import Counter

PUBLIC = "https://ncaa-api.henrygd.me"
BASES = [b.rstrip("/") for b in (os.environ.get("NCAA_API"), PUBLIC) if b]
PUBLIC_PAUSE = 0.4
_failed = Counter()   # consecutive failed requests per base
_announced = False


def get(path, timeout=60):
    """GET <base><path> and return parsed JSON. Raises RuntimeError if every base fails."""
    global _announced
    last = None
    for base in BASES:
        if _failed[base] >= 3:
            continue
        for attempt in range(3):
            try:
                req = urllib.request.Request(base + path, headers={"User-Agent": "ncaa-net-tracker"})
                with urllib.request.urlopen(req, timeout=timeout) as r:
                    data = json.load(r)
                _failed[base] = 0
                if not _announced:
                    print(f"ncaa-api base: {base}", flush=True); _announced = True
                if base == PUBLIC:
                    time.sleep(PUBLIC_PAUSE)
                return data
            except Exception as e:  # noqa: BLE001 - retry any network/parse error
                last = e
                time.sleep(1.5 * (attempt + 1) if base == PUBLIC else 0.5)
        _failed[base] += 1
        if _failed[base] == 3:
            print(f"WARN: giving up on {base} for this run (last error: {last})", file=sys.stderr, flush=True)
            _announced = False
    raise RuntimeError(f"{path}: {last}")
