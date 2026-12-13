"""Fetch current NET rankings and save a dated snapshot (skips if already saved)."""
import csv, json, re, sys, urllib.request
from datetime import datetime
from pathlib import Path

SPORTS = {
    "men": "basketball-men/d1/ncaa-mens-basketball-net-rankings",
    "women": "basketball-women/d1/ncaa-womens-basketball-net-rankings",
}
API = "https://ncaa-api.henrygd.me/rankings/"
ROOT = Path(__file__).resolve().parent.parent
# CSV columns -> API fields. New columns are only ever appended, so older
# snapshots (which stop after "conf") stay readable.
COLUMNS = [
    ("rank", "Rank"), ("team", "School"), ("record", "Record"), ("conf", "Conf"),
    ("road", "Road"), ("neutral", "Neutral"), ("home", "Home"), ("non_d1", "Non-Div I"),
    ("prev", "Prev"), ("q1", "Quad 1"), ("q2", "Quad 2"), ("q3", "Quad 3"), ("q4", "Quad 4"),
]


def fetch(path):
    req = urllib.request.Request(API + path, headers={"User-Agent": "ncaa-net-tracker"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def snapshot_date(updated):
    # "Through Games Dec. 11 2026" -> 2026-12-11
    m = re.search(r"([A-Za-z]{3})[a-z]*\.?\s+(\d{1,2}),?\s+(\d{4})", updated)
    if not m:
        raise ValueError(f"Cannot parse date from {updated!r}")
    return datetime.strptime(f"{m[1]} {m[2]} {m[3]}", "%b %d %Y").date().isoformat()


def main(sports):
    for sport in sports:
        data = fetch(SPORTS[sport])
        date = snapshot_date(data["updated"])
        out = ROOT / "data" / sport / f"{date}.csv"
        if out.exists():
            print(f"{sport}: {date} already saved, skipping")
            continue
        rows = data["data"]
        if len(rows) < 300:  # sanity check: ~360 D1 teams
            sys.exit(f"{sport}: only {len(rows)} rows, refusing to save")
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow([c for c, _ in COLUMNS])
            for r in rows:
                w.writerow([r.get(k, "") for _, k in COLUMNS])
        print(f"{sport}: saved {len(rows)} teams for {date}")


if __name__ == "__main__":
    main(sys.argv[1:] or ["men"])
