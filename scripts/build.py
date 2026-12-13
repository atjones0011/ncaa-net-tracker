"""Merge daily CSV snapshots into docs/data/<sport>.json for the site."""
import csv, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main(sports):
    for sport in sports:
        files = sorted((ROOT / "data" / sport).glob("*.csv"))
        if not files:
            continue
        dates, teams = [], {}
        for i, f in enumerate(files):
            dates.append(f.stem)
            with f.open() as fh:
                for row in csv.DictReader(fh):
                    t = teams.setdefault(row["team"], {"conf": row["conf"], "ranks": {}, "quads": {}})
                    t["conf"] = row["conf"]
                    t["ranks"][i] = int(row["rank"])
                    if row.get("q1") is not None:  # absent in pre-Quad snapshots
                        t["quads"][i] = [row["q1"], row["q2"], row["q3"], row["q4"]]
        out = {
            "dates": dates,
            "teams": {
                name: {
                    "conf": t["conf"],
                    "ranks": [t["ranks"].get(i) for i in range(len(dates))],
                    # [Q1, Q2, Q3, Q4] "W-L" strings per date; null before Quad collection began
                    "quads": [t["quads"].get(i) for i in range(len(dates))],
                }
                for name, t in sorted(teams.items())
            },
        }
        dest = ROOT / "docs" / "data" / f"{sport}.json"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(json.dumps(out, separators=(",", ":")))
        print(f"{sport}: {len(dates)} snapshots, {len(teams)} teams")


if __name__ == "__main__":
    main(sys.argv[1:] or ["men"])
