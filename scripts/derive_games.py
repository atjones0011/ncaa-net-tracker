"""Derive per-team results from the game ledger: neutral-site inference, Quads, conference record, SOS.

Rules (agreed with the project owner):
- Only games with a D1 school on at least one side matter. An opponent that is not a NET school is labelled
  "non-D1": its result counts as a Quad 4 game and, for SOS, it carries rank = (lowest NET rank) + 1.
- SOS = average NET rank of all opponents played. Lower is better (tougher schedule).
- Opponent ranks use the latest NET snapshot (as NCAA team sheets do).
- A D1-vs-D1 game is neutral when its venue is not one of the listed home team's home venues (a venue where it is
  the listed home team on dates a week or more apart), or when a final game has no venue in the NCAA data at all.
"""
import csv
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# (Q1 max, Q2 max, Q3 max) opponent NET by location; anything worse is Q4. The women's cuts are tighter; they were
# fitted to the NET page's own Quad columns (99% of team-quad cells match), and the same fit reproduces the men's.
QUAD_CUTS_BY_SPORT = {
    "men": {"H": (30, 75, 160), "N": (50, 100, 200), "A": (75, 135, 240)},
    "women": {"H": (25, 55, 90), "N": (35, 65, 105), "A": (45, 80, 130)},
}
QUAD_CUTS = QUAD_CUTS_BY_SPORT["men"]
NON_D1 = "non-D1"
TBD_NAMES = {"tba", "tbd"}   # placeholder opponents (a data gap, not a team): shown on the schedule, excluded from Quads and SOS
BLANK_VENUE_IS_NEUTRAL = True  # see derive()
ET = ZoneInfo("America/New_York")


def game_date(g):
    """Game date as NET counts it: the local calendar date. The scoreboard files late West Coast / Hawaii games
    under the next day, so a tip-off before 5am Eastern belongs to the previous evening."""
    try:
        t = datetime.fromtimestamp(int(g["start_epoch"]), ET)
    except (KeyError, ValueError):
        return g["date"]
    return (t - timedelta(days=1) if t.hour < 5 else t).date().isoformat()


def quad(loc, rank, cuts=QUAD_CUTS):
    for i, cut in enumerate(cuts[loc], 1):
        if rank <= cut:
            return i
    return 4


def clean(s):
    return " ".join((s or "").split())


def load_aliases():
    p = ROOT / "data" / "team_aliases.csv"
    if not p.exists():
        return {}
    with p.open(newline="") as f:
        return {clean(r["alias"]): clean(r["net_name"]) for r in csv.DictReader(f) if r.get("alias")}


def latest_net(sport):
    f = sorted((ROOT / "data" / sport).glob("*.csv"))[-1]
    with f.open(newline="") as fh:
        net = {clean(r["team"]): {"rank": int(r["rank"]), "conf": r["conf"], "home": r.get("home"), "road": r.get("road"), "neutral": r.get("neutral")} for r in csv.DictReader(fh)}
    return f.stem, net


def load_ledger(sport):
    p = ROOT / "data" / "games" / sport / "games.csv"
    if not p.exists():
        return []
    with p.open(newline="") as f:
        return list(csv.DictReader(f))


def home_venues(rows, norm, net):
    """Home venue(s) per team, from D1-vs-D1 games with a venue where the team is the listed home team.

    Tournament weekends list one team as "home" for several games at a neutral hub within a few days, while a real
    home venue is used across weeks (St. John's plays at Carnesecca Arena AND Madison Square Garden). So a venue
    counts as home when the team is listed home there on dates at least 7 days apart. Fallbacks: the most common
    venue if there is a clear winner with 2+ games, or the only venue seen in a single game. Otherwise the team
    gets no home venue yet and nothing is inferred as neutral for it.
    """
    c = defaultdict(lambda: defaultdict(list))
    for g in rows:
        h, a = norm(g["home"]), norm(g["away"])
        if g.get("venue") and h in net and a in net:
            c[h][g["venue"]].append(date.fromisoformat(g["date"]))
    out = {}
    for team, venues in c.items():
        homes = {v for v, ds in venues.items() if (max(ds) - min(ds)).days >= 7}
        if not homes:
            ranked = sorted(venues.items(), key=lambda kv: -len(kv[1]))
            if len(ranked[0][1]) >= 2 and (len(ranked) == 1 or len(ranked[1][1]) < len(ranked[0][1])):
                homes = {ranked[0][0]}
            elif len(ranked) == 1 and len(ranked[0][1]) == 1:
                homes = {ranked[0][0]}
        if homes:
            out[team] = homes
    return out



def _games(wl):
    a, b = wl.split("-")
    return int(a) + int(b)


def resolve_blank_venues(rows, norm, net, hv, snap):
    """Decide neutral/not for final D1-vs-D1 games that have no venue in the NCAA data.

    NET publishes each team's Home/Road/Neutral game counts, and a team's blank games must add up to them, so for a
    team the number of its blank listed-home games that were really neutral is n_h = known_home + blank_home -
    NET_home (likewise n_a for away). Where that forces a game (n = 0, or n = all of them) we resolve it, which
    in turn fixes the opponent's count; repeat. Leftovers are decided by the average neutral share of both teams.
    Returns {game_id: is_neutral}. Only games on or before the NET snapshot can be constrained.
    """
    def d1(g):
        return norm(g["home"]) in net and norm(g["away"]) in net

    known = defaultdict(Counter)   # team -> Counter(H/A/N) over games whose venue we have
    slots = defaultdict(list)      # (team, "H"|"A") -> blank game ids
    blank = {}
    for g in rows:
        if g["state"] != "final" or not d1(g) or game_date(g) > snap:
            continue
        h, a = norm(g["home"]), norm(g["away"])
        if g.get("venue"):
            n = h in hv and g["venue"] not in hv[h]
            known[h]["N" if n else "H"] += 1
            known[a]["N" if n else "A"] += 1
        else:
            blank[g["game_id"]] = (h, a)
            slots[(h, "H")].append(g["game_id"])
            slots[(a, "A")].append(g["game_id"])

    need = {}   # (team, side) -> neutral games still unexplained among its blank games on that side
    for (t, side), ids in slots.items():
        col = "home" if side == "H" else "road"
        if not net[t].get(col):
            continue
        n = known[t][side] + len(ids) - _games(net[t][col])
        need[(t, side)] = n if 0 <= n <= len(ids) else None   # None: inconsistent, don't trust

    state = {}
    changed = True
    while changed:
        changed = False
        for key, ids in slots.items():
            if need.get(key) is None:
                continue
            open_ = [i for i in ids if i not in state]
            k = sum(state[i] for i in ids if i in state)
            want = need[key] - k
            if open_ and (want <= 0 or want >= len(open_)):
                for i in open_:
                    state[i] = want >= len(open_) and want > 0
                changed = True
    for i, (h, a) in blank.items():          # leftovers: average of both teams' remaining neutral share
        if i in state:
            continue
        shares = []
        for key in ((h, "H"), (a, "A")):
            if need.get(key) is not None:
                open_ = [j for j in slots[key] if j not in state]
                if open_:
                    shares.append((need[key] - sum(state[j] for j in slots[key] if j in state)) / len(open_))
        state[i] = (sum(shares) / len(shares) >= 0.5) if shares else True
    return state


def home_locations(rows, norm, net, hv):
    """[venue, city, state] of each team's main home arena (most listed-home games among its home venues)."""
    place = {g["venue"]: (g.get("city", ""), g.get("st", "")) for g in rows if g.get("venue")}
    cnt = defaultdict(Counter)
    for g in rows:
        h, a = norm(g["home"]), norm(g["away"])
        if g.get("venue") and h in hv and g["venue"] in hv[h] and a in net:
            cnt[h][g["venue"]] += 1
    out = {}
    for t, vs in hv.items():
        best = cnt[t].most_common(1)[0][0] if cnt[t] else sorted(vs)[0]
        out[t] = [best, *place.get(best, ("", ""))]
    return out


def derive(sport):
    snap, net = latest_net(sport)
    aliases = load_aliases()
    norm = lambda n: aliases.get(clean(n), clean(n))  # noqa: E731
    cuts = QUAD_CUTS_BY_SPORT[sport]
    rows = load_ledger(sport)
    non_d1_rank = max(t["rank"] for t in net.values()) + 1
    hv = home_venues(rows, norm, net)
    blank_state = resolve_blank_venues(rows, norm, net, hv, snap)
    teams = {t: [] for t in net}

    for g in rows:
        home, away = norm(g["home"]), norm(g["away"])
        final = g["state"] == "final"
        hs, as_ = (int(g["home_score"]), int(g["away_score"])) if final and g["home_score"] != "" and g["away_score"] != "" else (None, None)
        if final and hs is None:
            continue
        both = home in net and away in net
        if both and g.get("venue"):
            neutral = home in hv and g["venue"] not in hv[home]
        else:
            # NCAA data has no venue for some early-season tournament games; NET counts those as neutral
            neutral = blank_state.get(g["game_id"], bool(both and final and BLANK_VENUE_IS_NEUTRAL))
        for me, opp, listed in ((home, away, "H"), (away, home, "A")):
            if me not in net:
                continue
            ts, os_ = (hs, as_) if listed == "H" else (as_, hs)
            if opp in net:
                loc = "N" if neutral else listed
                orank = net[opp]["rank"]
                name, q = opp, quad(loc, orank, cuts)
                conf = int(net[opp]["conf"] == net[me]["conf"])
            elif opp.lower() in TBD_NAMES:
                loc, orank, name, q, conf = listed, None, "TBA", None, 0
            else:
                loc, orank, name, q, conf = listed, non_d1_rank, NON_D1, 4, 0
            teams[me].append({
                "date": game_date(g), "opp": name, "raw": clean(g["away"] if listed == "H" else g["home"]),
                "rank": orank, "loc": loc, "q": q, "conf": conf, "venue": g.get("venue", ""),
                "res": "" if not final else ("W" if ts > os_ else "L"), "ts": ts, "os": os_,
            })

    out = {}
    for t, gl in teams.items():
        gl.sort(key=lambda x: x["date"])
        played = [x for x in gl if x["res"]]
        up = [x for x in gl if not x["res"]]
        avg = lambda xs: round(sum(x["rank"] for x in xs) / len(xs), 1) if xs else None  # noqa: E731
        xs_ = lambda xs: [x for x in xs if x["rank"] is not None]  # noqa: E731  (TBA games have no rank)
        wl = lambda xs: [sum(x["res"] == "W" for x in xs), sum(x["res"] == "L" for x in xs)]  # noqa: E731
        wins = [x for x in played if x["res"] == "W" and x["opp"] != NON_D1]
        losses = [x for x in played if x["res"] == "L"]
        out[t] = {
            "games": gl,
            "sos": avg(xs_(played)), "sos_nc": avg(xs_([x for x in played if not x["conf"]])), "sos_rem": avg(xs_(up)),
            "conf_wl": wl([x for x in played if x["conf"]]),
            "quads": [wl([x for x in played if x["q"] == i]) for i in (1, 2, 3, 4)],
            "quad_loc": [dict(Counter(x["loc"] for x in played if x["q"] == i)) for i in (1, 2, 3, 4)],
            "best_win": min(wins, key=lambda x: x["rank"]) if wins else None,
            "worst_loss": max(losses, key=lambda x: x["rank"]) if losses else None,
        }
    ranked = sorted((v["sos"], t) for t, v in out.items() if v["sos"] is not None)
    for i, (_, t) in enumerate(ranked, 1):
        out[t]["sos_rank"] = i
    return {"snapshot": snap, "non_d1_rank": non_d1_rank, "home_venues": {t: sorted(v) for t, v in hv.items()}, "home_loc": home_locations(rows, norm, net, hv), "teams": out, "net": net, "ledger": rows}
