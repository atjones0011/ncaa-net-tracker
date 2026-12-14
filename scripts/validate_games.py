"""Acceptance check: do the derived game results reproduce the NET page's own columns?

Usage: python scripts/validate_games.py men [women]
Compares, for the latest NET snapshot and D1 opponents only: overall record, Home/Road/Neutral, Quad 1-4.
Also lists (1) NET schools with no games in the ledger and (2) ledger names that match no NET school,
which is the work list for data/team_aliases.csv.
"""
import csv, sys
from collections import Counter
from derive_games import NON_D1, clean, derive, load_aliases, ROOT

wl_str = lambda w, l: f"{w}-{l}"  # noqa: E731


def check(sport):
    D = derive(sport)
    snap, net = D["snapshot"], D["net"]
    with (ROOT / "data" / sport / f"{snap}.csv").open(newline="") as f:
        cols = {clean(r["team"]): r for r in csv.DictReader(f)}
    stats = Counter(); bad = {k: [] for k in ("record", "home", "road", "neutral", "q1", "q2", "q3", "q4")}
    for t, v in D["teams"].items():
        played = [x for x in v["games"] if x["res"] and x["date"] <= snap and x["opp"] != NON_D1]
        w = lambda xs: wl_str(sum(x["res"] == "W" for x in xs), sum(x["res"] == "L" for x in xs))  # noqa: E731
        got = {"record": w(played), "home": w([x for x in played if x["loc"] == "H"]),
               "road": w([x for x in played if x["loc"] == "A"]), "neutral": w([x for x in played if x["loc"] == "N"]),
               **{f"q{i}": w([x for x in played if x["q"] == i]) for i in (1, 2, 3, 4)}}
        for k, val in got.items():
            stats[k] += val == cols[t][k]
            if val != cols[t][k]:
                bad[k].append((t, cols[t][k], val))
    n = len(net)
    print(f"\n=== {sport}: snapshot {snap}, {n} teams, {len(D['ledger'])} ledger games ===")
    for k in bad:
        print(f"{k:8} match {stats[k]:3}/{n} ({100*stats[k]/n:.1f}%)")
    for k in ("record", "neutral", "q1"):
        if bad[k]:
            print(f"  {k} mismatches (NET vs derived):", ", ".join(f"{t} {a} vs {b}" for t, a, b in bad[k][:12]))

    aliases = load_aliases()
    seen = Counter()
    for g in D["ledger"]:
        for side in ("home", "away"):
            seen[aliases.get(clean(g[side]), clean(g[side]))] += 1
    no_games = sorted(t for t in net if seen[t] == 0)
    print(f"\nNET schools with NO games in the ledger ({len(no_games)}):")
    for t in no_games:
        print("  ", t)
    unmatched = [(c, n_) for n_, c in seen.items() if n_ not in net]
    seos = {}
    for g in D["ledger"]:
        seos[clean(g["home"])] = g["home_seo"]; seos[clean(g["away"])] = g["away_seo"]
    print(f"\nLedger names matching no NET school ({len(unmatched)}; mostly genuine non-D1). Most frequent 25:")
    for c, n_ in sorted(unmatched, reverse=True)[:25]:
        print(f"   {n_!r:34} games={c:2} seo={seos.get(n_, '')}")
    return bad


if __name__ == "__main__":
    for s in sys.argv[1:] or ["men"]:
        check(s)
