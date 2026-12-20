"""Merge daily CSV snapshots into docs/data/<sport>.json for the site."""
import csv, json, sys
from datetime import datetime, timezone
from pathlib import Path

from derive_games import derive
import share_pages

ROOT = Path(__file__).resolve().parent.parent


def write_json(dest, out):
    """Write JSON; generated_at only moves when the data does, so reruns don't create empty commits."""
    out["generated_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if dest.exists():
        old = json.loads(dest.read_text())
        if {k: v for k, v in old.items() if k != "generated_at"} == {k: v for k, v in out.items() if k != "generated_at"}:
            out["generated_at"] = old.get("generated_at", out["generated_at"])
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(out, separators=(",", ":")))


def build_games(sport):
    """docs/data/<sport>-games.json: per-team schedule/results, Quads, conference record, SOS."""
    if not (ROOT / "data" / "games" / sport / "games.csv").exists():
        return
    D = derive(sport)
    pack = lambda x: None if x is None else [x["date"], x["opp"], x["rank"], x["loc"], x["res"], x["ts"], x["os"], x["q"], x["conf"], x["venue"], x["raw"]]  # noqa: E731
    teams = {}
    for t, v in D["teams"].items():
        teams[t] = {k: v.get(k) for k in ("sos", "sos_nc", "sos_rem", "sos_rank", "conf_wl", "quads", "quad_loc")}
        teams[t]["home"] = D["home_loc"].get(t)   # [venue, city, state] of the main home arena
        teams[t]["best_win"], teams[t]["worst_loss"] = pack(v["best_win"]), pack(v["worst_loss"])
        teams[t]["games"] = [pack(x) for x in v["games"]]
    out = {"snapshot": D["snapshot"], "non_d1_rank": D["non_d1_rank"], "teams": teams}
    write_json(ROOT / "docs" / "data" / f"{sport}-games.json", out)
    print(f"{sport}: games json for {len(teams)} teams")


def build_colors():
    """docs/data/colors.json from data/team_colors.csv, with data/color_overrides.csv on top."""
    colors = {}
    for name in ("team_colors.csv", "color_overrides.csv"):
        f = ROOT / "data" / name
        if f.exists():
            with f.open(newline="") as fh:
                colors.update({r["school"]: r["color"].upper() for r in csv.DictReader(fh) if r.get("color")})
    if colors:
        dest = ROOT / "docs" / "data" / "colors.json"
        dest.write_text(json.dumps(colors, separators=(",", ":"), sort_keys=True))
        print(f"colors: {len(colors)} schools")


def build_rivalries(all_names):
    """docs/data/rivalries.json {team: [rival, ...]} (symmetric) from the hand-curated data/rivalries.csv."""
    f = ROOT / "data" / "rivalries.csv"
    if not f.exists():
        return
    riv, unknown = {}, set()
    with f.open(newline="") as fh:
        for r in csv.DictReader(fh):
            a, b = r["team_a"].strip(), r["team_b"].strip()
            for x in (a, b):
                if x not in all_names:
                    unknown.add(x)
            if a in all_names and b in all_names:
                riv.setdefault(a, []).append(b); riv.setdefault(b, []).append(a)
    (ROOT / "docs" / "data" / "rivalries.json").write_text(json.dumps(riv, separators=(",", ":"), sort_keys=True))
    print(f"rivalries: {sum(len(v) for v in riv.values()) // 2} pairs" + (f"; names not in NET: {sorted(unknown)}" if unknown else ""))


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
                    t = teams.setdefault(row["team"], {"conf": row["conf"], "ranks": {}, "records": {}, "quads": {}, "venues": {}})
                    t["conf"] = row["conf"]
                    t["ranks"][i] = int(row["rank"])
                    t["records"][i] = row["record"]
                    if row.get("q1") is not None:  # absent in pre-Quad snapshots
                        t["quads"][i] = [row["q1"], row["q2"], row["q3"], row["q4"]]
                        t["venues"][i] = [row["road"], row["neutral"], row["home"], row["non_d1"]]
        out = {
            "dates": dates,
            "teams": {
                name: {
                    "conf": t["conf"],
                    "ranks": [t["ranks"].get(i) for i in range(len(dates))],
                    "records": [t["records"].get(i) for i in range(len(dates))],
                    # [Q1, Q2, Q3, Q4] "W-L" strings per date; null before Quad collection began
                    "quads": [t["quads"].get(i) for i in range(len(dates))],
                    # [Road, Neutral, Home, Non-D1] "W-L" strings per date; null before collection began
                    "venues": [t["venues"].get(i) for i in range(len(dates))],
                }
                for name, t in sorted(teams.items())
            },
        }
        dest = ROOT / "docs" / "data" / f"{sport}.json"
        dest.parent.mkdir(parents=True, exist_ok=True)
        write_json(dest, out)
        print(f"{sport}: {len(dates)} snapshots, {len(teams)} teams")
        build_games(sport)
    build_colors()
    names = set()
    for sp in sports:
        f = ROOT / "docs" / "data" / f"{sp}.json"
        if f.exists():
            names |= set(json.loads(f.read_text())["teams"])
    build_rivalries(names)
    share_pages.build(sports)


if __name__ == "__main__":
    main(sys.argv[1:] or ["men"])
