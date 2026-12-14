"""Collect each school's primary color into data/team_colors.csv (school,color).

Usage: python scripts/colors.py men women

The game detail endpoint returns a `color` hex for both teams, so a handful of well-chosen games covers every
school (greedy: always fetch the game that covers the most still-missing teams). Colors are keyed by NET school
name and shared across men's and women's. Corrections go in data/color_overrides.csv (school,color), which wins.
"""
import csv, re, sys
from derive_games import ROOT, clean, latest_net, load_aliases, load_ledger
from games import get

HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
OUT = ROOT / "data" / "team_colors.csv"


def load_colors():
    if not OUT.exists():
        return {}
    with OUT.open(newline="") as f:
        return {r["school"]: r["color"] for r in csv.DictReader(f)}


def save_colors(colors):
    with OUT.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["school", "color"])
        for k in sorted(colors):
            w.writerow([k, colors[k]])


def run(sport, colors):
    _, net = latest_net(sport)
    aliases = load_aliases()
    norm = lambda n: aliases.get(clean(n), clean(n))  # noqa: E731
    games = [g for g in load_ledger(sport) if g["state"] == "final" and norm(g["home"]) in net and norm(g["away"]) in net]
    need = {t for t in net if t not in colors}
    tried = set()
    while need:
        best = max((g for g in games if g["game_id"] not in tried),
                   key=lambda g: (norm(g["home"]) in need) + (norm(g["away"]) in need), default=None)
        if best is None or not ((norm(best["home"]) in need) or (norm(best["away"]) in need)):
            break
        tried.add(best["game_id"])
        try:
            teams = get(f"/game/{best['game_id']}")["contests"][0]["teams"]
        except (RuntimeError, KeyError, IndexError) as e:
            print("WARN", best["game_id"], e); continue
        for t in teams:
            name = norm(t.get("nameShort"))
            if name in net and HEX.match(t.get("color") or ""):
                colors[name] = t["color"].upper(); need.discard(name)
        if len(tried) % 50 == 0:
            save_colors(colors); print(f"  {len(tried)} games, {len(need)} schools still missing", flush=True)
    save_colors(colors)
    print(f"{sport}: {len(net) - len(need)}/{len(net)} schools have a color; missing: {sorted(need)}")


if __name__ == "__main__":
    colors = load_colors()
    for s in sys.argv[1:] or ["men"]:
        run(s, colors)
