"""Collect the game ledger (schedule + results) from the NCAA scoreboard into data/games/<sport>/games.csv.

Usage: python scripts/games.py men women [--from YYYY-MM-DD] [--to YYYY-MM-DD] [--full]

- One scoreboard request per date. Past dates are re-scanned for the last few days and all future dates are
  re-scanned each run, so schedule changes and final scores are picked up.
- Venue (needed to infer neutral sites) comes from /game/<id>, one request each. It is only fetched for games
  between two D1 schools (names matched against the latest NET snapshot plus data/team_aliases.csv), and for
  upcoming games only inside a 21-day window. Games vs non-D1 opponents never need it.
- Requests go through scripts/ncaa_api.py (local instance via $NCAA_API first, public server as fallback).
- Dates within NEAR_DAYS of today are scanned every run; the rest of the season only on Sundays (UTC) or with
  --full, since far-future schedules rarely change.
"""
import csv, sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from ncaa_api import get

ROOT = Path(__file__).resolve().parent.parent
SPORTS = {"men": "basketball-men", "women": "basketball-women"}
SEASON_START = date(2026, 11, 1)
SEASON_END = date(2027, 3, 15)   # regular season + conference tournaments
RESCAN_DAYS = 3                  # re-read this many past days for score corrections
DETAIL_WINDOW = 21               # days ahead to fetch venues for upcoming games
RECHECK_DAYS = 3                 # retry interval for upcoming games that had no venue
FIELDS = ["game_id", "date", "state", "away", "home", "away_seo", "home_seo",
          "away_score", "home_score", "start_epoch", "venue", "city", "st", "vchecked"]
NEAR_DAYS = 35                   # scanned every run; later dates only weekly (or with --full)


def clean(name):
    return " ".join((name or "").split())


def load_aliases():
    p = ROOT / "data" / "team_aliases.csv"
    if not p.exists():
        return {}
    with p.open(newline="") as f:
        return {clean(r["alias"]): clean(r["net_name"]) for r in csv.DictReader(f) if r.get("alias")}


def net_names(sport):
    files = sorted((ROOT / "data" / sport).glob("*.csv"))
    with files[-1].open(newline="") as f:
        return {clean(r["team"]) for r in csv.DictReader(f)}


def load(sport):
    p = ROOT / "data" / "games" / sport / "games.csv"
    if not p.exists():
        return {}
    with p.open(newline="") as f:
        return {r["game_id"]: r for r in csv.DictReader(f)}


def save(sport, games):
    p = ROOT / "data" / "games" / sport / "games.csv"
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", newline="") as f:
        w = csv.DictWriter(f, FIELDS)
        w.writeheader()
        for g in sorted(games.values(), key=lambda g: (g["date"], int(g["game_id"]))):
            w.writerow({k: g.get(k, "") for k in FIELDS})


def run(sport, start, end, full=False):
    games = load(sport)
    aliases, d1 = load_aliases(), net_names(sport)
    is_d1 = lambda n: aliases.get(n, n) in d1  # noqa: E731
    today = datetime.now(timezone.utc).date()
    # resume point: re-scan a few past days, never before the season start
    if games and not start:
        played = [g["date"] for g in games.values() if g["state"] == "final"]
        start = max(SEASON_START, date.fromisoformat(max(played)) - timedelta(days=RESCAN_DAYS)) if played else SEASON_START
    start, end = start or SEASON_START, end or SEASON_END
    errors, seen, scanned = 0, set(), set()
    near_end = min(end, today + timedelta(days=NEAR_DAYS))
    far_start = max(start, near_end + timedelta(days=1))
    ledger_has_far = any(date.fromisoformat(g["date"]) >= far_start for g in games.values())
    scan_far = full or today.weekday() == 6 or not ledger_has_far     # Sunday UTC, --full, or first run
    ranges = [(start, near_end)] + ([(far_start, end)] if scan_far and far_start <= end else [])

    for lo, hi in ranges:
        d = lo
        while d <= hi:
            try:
                day = get(f"/scoreboard/{SPORTS[sport]}/d1/{d:%Y/%m/%d}")["games"]
            except RuntimeError as e:
                print("WARN", e); errors += 1; d += timedelta(days=1); continue
            scanned.add(f"{d:%Y-%m-%d}")
            for item in day:
                x = item["game"]; gid = x["gameID"]; seen.add(gid)
                old = games.get(gid, {})
                g = {**old, "game_id": gid, "date": f"{d:%Y-%m-%d}", "state": x["gameState"],
                     "away": clean(x["away"]["names"]["short"]), "home": clean(x["home"]["names"]["short"]),
                     "away_seo": x["away"]["names"].get("seo", ""), "home_seo": x["home"]["names"].get("seo", ""),
                     "away_score": x["away"]["score"], "home_score": x["home"]["score"],
                     "start_epoch": x.get("startTimeEpoch", "")}
                games[gid] = g
            d += timedelta(days=1)

    # games that vanished from dates we actually re-scanned were cancelled/moved
    for gid in [k for k, g in games.items() if g["date"] in scanned and k not in seen]:
        del games[gid]

    # Venue is fetched once per game. Final games need it for neutral-site inference; upcoming games inside the
    # window need it for Opponent Watch. `vchecked` records the last lookup, so games the NCAA has no venue for
    # (common in early-season tournaments) aren't re-requested forever: finals are never retried, upcoming games
    # are retried every RECHECK_DAYS in case a venue gets announced.
    todo = []
    for g in games.values():
        gd = date.fromisoformat(g["date"])
        if not (is_d1(g["away"]) and is_d1(g["home"])) or g.get("venue"):
            continue
        checked = g.get("vchecked")
        if g["state"] == "final":
            if not checked:
                todo.append(g)
        elif gd <= today + timedelta(days=DETAIL_WINDOW):
            if not checked or date.fromisoformat(checked) <= today - timedelta(days=RECHECK_DAYS):
                todo.append(g)
    print(f"{sport}: {len(games)} games, fetching {len(todo)} venues", flush=True)
    for i, g in enumerate(todo, 1):
        try:
            loc = get(f"/game/{g['game_id']}")["contests"][0].get("location") or {}
            g["venue"], g["city"], g["st"] = clean(loc.get("venue")), clean(loc.get("city")), loc.get("stateUsps") or ""
            g["vchecked"] = today.isoformat()
        except (RuntimeError, KeyError, IndexError) as e:
            print("WARN", g["game_id"], e); errors += 1
        if i % 200 == 0:
            save(sport, games); print(f"  {i}/{len(todo)}", flush=True)
    save(sport, games)
    print(f"{sport}: saved {len(games)} games ({errors} errors)")
    return errors


if __name__ == "__main__":
    args = sys.argv[1:]
    opt = lambda k: date.fromisoformat(args[args.index(k) + 1]) if k in args else None  # noqa: E731
    start, end, full = opt("--from"), opt("--to"), "--full" in args
    sports = [a for a in args if a in SPORTS] or ["men"]
    bad = sum(run(s, start, end, full) for s in sports)
    if bad > 5:
        sys.exit(f"{bad} request errors")
