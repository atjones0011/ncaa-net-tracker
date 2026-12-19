"""Fetch current NET rankings and save a dated snapshot (skips if already saved)."""
import csv, re, sys
from datetime import date, datetime, timezone
from pathlib import Path

from ncaa_api import get

SPORTS = {
    "men": "basketball-men/d1/ncaa-mens-basketball-net-rankings",
    "women": "basketball-women/d1/ncaa-womens-basketball-net-rankings",
}
ROOT = Path(__file__).resolve().parent.parent
# CSV columns -> API fields. New columns are only ever appended, so older
# snapshots (which stop after "conf") stay readable.
COLUMNS = [
    ("rank", "Rank"), ("team", "School"), ("record", "Record"), ("conf", "Conf"),
    ("road", "Road"), ("neutral", "Neutral"), ("home", "Home"), ("non_d1", "Non-Div I"),
    ("prev", "Prev"), ("q1", "Quad 1"), ("q2", "Quad 2"), ("q3", "Quad 3"), ("q4", "Quad 4"),
]


def fetch(path):
    return get("/rankings/" + path)


def snapshot_date(updated):
    # "Through Games Dec. 11 2026" -> 2026-12-11
    m = re.search(r"([A-Za-z]{3})[a-z]*\.?\s+(\d{1,2}),?\s+(\d{4})", updated)
    if not m:
        raise ValueError(f"Cannot parse date from {updated!r}")
    return datetime.strptime(f"{m[1]} {m[2]} {m[3]}", "%b %d %Y").date().isoformat()


STALE_DAYS = 3   # in season, a newest snapshot older than this means the NCAA feed (or this job) has stalled


def in_season(today):
    return today.month in (11, 12, 1, 2, 3) or (today.month == 4 and today.day <= 15)


def check_fresh(sports):
    """Fail loudly if the newest saved snapshot is stale, so a silent upstream stall can't look like 'no change'."""
    today, problems = datetime.now(timezone.utc).date(), []
    if not in_season(today):
        return problems
    for sport in sports:
        files = sorted((ROOT / "data" / sport).glob("*.csv"))
        age = (today - date.fromisoformat(files[-1].stem)).days if files else None
        if age is None or age > STALE_DAYS:
            problems.append(f"{sport}: newest snapshot is {'missing' if age is None else f'{age} days old'}")
    return problems


def main(sports):
    for sport in sports:
        data = fetch(SPORTS[sport])
        snap = snapshot_date(data["updated"])
        out = ROOT / "data" / sport / f"{snap}.csv"
        if out.exists():
            print(f"{sport}: {snap} already saved, skipping")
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
        print(f"{sport}: saved {len(rows)} teams for {snap}")


if __name__ == "__main__":
    sports = sys.argv[1:] or ["men"]
    main(sports)
    if problems := check_fresh(sports):
        sys.exit("STALE DATA: " + "; ".join(problems))
