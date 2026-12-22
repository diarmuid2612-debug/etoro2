"""Saturday 3pm overs treble on OUR numbers only - no bookmaker prices in the pick.

    python betting/inplay/treble.py 2026-12-26                       # after the team sheets (~14:05)
    python betting/inplay/treble.py 2026-12-26 --feel "Luton=+15,Celtic=-10"
    python betting/inplay/treble.py 2026-12-26 --legs 4
    python betting/inplay/treble.py --settle / --report

Goals expected for each game (all leagues with a table on API-Football, incl. National League and
Scottish lower leagues), from:
  * the season at this venue (home side at home, away side away)   40%
  * the whole season                                               35%
  * the last 5 league games                                        25%
each compared with the league average and pulled toward it so freak results don't dominate; then
  * team news: starting XI v the team's regulars (3+ starts in last 5). Regular keeper out +8% to the
    opponent's goals, each regular defender out +4%, each regular forward out -5% to own goals
    (starting guesses, being measured);
  * your feel: --feel "Team=+15" moves that game's goals by that percent.
Treble = the 3 games with the highest chance of Over 2.5 (and of Over 3.5 for the bigger payout).
Prices are fetched only to show the odds of the chosen legs; --value picks by edge instead.

Backtest of the numbers alone (top 3 by our chance every Saturday, 52 Saturdays over two seasons):
our numbers said the legs win ~70%, they won ~60%, about what the prices said - the trebles lost.
So the results-table part is no edge on its own; team news and your feel are what is being tested,
and every pick is logged with both so we can see if they add anything.
"""
import argparse
import csv
import datetime as dt
import os
import sys
from collections import Counter
from math import prod

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "scanner"))
import scan  # noqa: E402
from inplay import get  # noqa: E402
from prematch import LEAGUES, market_chances  # noqa: E402

LOG = os.path.join(HERE, "treble_log.csv")
LOG_FIELDS = ["picked_at", "date", "treble", "leg", "fixture_id", "match", "league", "line", "price",
              "price_chance", "our_chance", "edge", "team_news", "combined_odds", "final_score", "leg_won"]
GK_OUT, DEF_OUT, FWD_OUT = 0.08, 0.04, 0.05   # starting guesses per missing regular (see docstring)
TREBLES = {"main": (2.5, 1.40, 2.30), "big": (3.5, 2.00, 4.00)}


def norm(name):
    return (name or "").split()[-1].lower().strip(".")


def regulars(team_id, league_id, before):
    """Players who started 3+ of the team's last 5 league games: {key: pos}."""
    past = [f for f in get("fixtures", team=team_id, league=league_id, season=2026, last=8)
            if f["fixture"]["date"][:10] < before and f["fixture"]["status"]["short"] in ("FT", "AET", "PEN")]
    past = sorted(past, key=lambda f: f["fixture"]["date"])[-5:]
    starts, pos = Counter(), {}
    for f in past:
        for t in get("fixtures/lineups", fixture=f["fixture"]["id"], team=team_id):
            for p in t["startXI"]:
                key = p["player"]["id"] or norm(p["player"]["name"])
                starts[key] += 1
                pos[key] = p["player"]["pos"]
    return {k: pos[k] for k, n in starts.items() if n >= 3}, len(past)


def team_news(fid, league_id, date, teams_ids):
    """Returns (home_goal_factor, away_goal_factor, text) or None if line-ups are not out."""
    lu = get("fixtures/lineups", fixture=fid)
    if len(lu) < 2 or not lu[0]["startXI"]:
        return None
    missing = {}
    for t in lu:
        regs, n = regulars(t["team"]["id"], league_id, date)
        if n < 3:
            missing[t["team"]["id"]] = None
            continue
        xi = {p["player"]["id"] or norm(p["player"]["name"]) for p in t["startXI"]}
        xi_names = {norm(p["player"]["name"]) for p in t["startXI"]}
        out = [(k, pos) for k, pos in regs.items() if k not in xi and (isinstance(k, int) or k not in xi_names)]
        missing[t["team"]["id"]] = Counter(pos for _, pos in out)
    hid, aid = teams_ids
    mh, ma = missing.get(hid), missing.get(aid)

    def weaker_defence(m):
        return 0 if not m else GK_OUT * min(1, m["G"]) + DEF_OUT * min(3, m["D"])

    def weaker_attack(m):
        return 0 if not m else FWD_OUT * min(2, m["F"])

    home_f = (1 + weaker_defence(ma)) * (1 - weaker_attack(mh))
    away_f = (1 + weaker_defence(mh)) * (1 - weaker_attack(ma))

    def describe(name, m):
        if m is None:
            return f"{name}: too few past line-ups"
        bits = [f"{m[p]} {w}" for p, w in (("G", "keeper"), ("D", "def"), ("M", "mid"), ("F", "fwd")) if m[p]]
        rot = " ROTATED" if sum(m.values()) >= 5 else ""
        return f"{name}: " + (", ".join(bits) + " regular(s) out" if bits else "full strength") + rot

    return home_f, away_f, describe("H", mh) + " | " + describe("A", ma)


_recent_cache = {}


def recent_goals(team_id, league_id, before, n=5):
    """(goals for, goals against) per game over the team's last n league games, or None."""
    key = (team_id, league_id)
    if key not in _recent_cache:
        _recent_cache[key] = get("fixtures", team=team_id, league=league_id, season=2026, last=8)
    past = [f for f in _recent_cache[key] if f["fixture"]["date"][:10] < before
            and f["fixture"]["status"]["short"] in ("FT", "AET", "PEN")]
    past = sorted(past, key=lambda f: f["fixture"]["date"])[-n:]
    if len(past) < 3:
        return None
    gf = sum(f["goals"]["home"] if f["teams"]["home"]["id"] == team_id else f["goals"]["away"] for f in past)
    ga = sum(f["goals"]["away"] if f["teams"]["home"]["id"] == team_id else f["goals"]["home"] for f in past)
    return gf / len(past), ga / len(past)


def our_goals(st_h, st_a, league_tot, recent_h, recent_a):
    """Our own expected goals (home, away) - no bookmaker input.
    Mix of: the season at this venue (home side's home games, away side's away games), the whole
    season, and the last 5 league games; each measured against the league average and pulled 25-40%
    toward average so a few freak results don't dominate."""
    hp, ap_ = league_tot
    home_avg, away_avg = hp["home_gf"] / hp["n"], hp["away_gf"] / hp["n"]   # league goals per game by venue
    all_avg = (home_avg + away_avg) / 2

    def ratio(x, avg, shrink):
        return 1 + shrink * (x / avg - 1) if avg else 1

    h, a = st_h, st_a
    # venue split (smaller samples -> pulled harder to average)
    h_att_v = ratio(h["home"]["goals"]["for"] / max(1, h["home"]["played"]), home_avg, 0.6)
    h_def_v = ratio(h["home"]["goals"]["against"] / max(1, h["home"]["played"]), away_avg, 0.6)
    a_att_v = ratio(a["away"]["goals"]["for"] / max(1, a["away"]["played"]), away_avg, 0.6)
    a_def_v = ratio(a["away"]["goals"]["against"] / max(1, a["away"]["played"]), home_avg, 0.6)
    # whole season
    h_att_s = ratio(h["all"]["goals"]["for"] / max(1, h["all"]["played"]), all_avg, 0.75)
    h_def_s = ratio(h["all"]["goals"]["against"] / max(1, h["all"]["played"]), all_avg, 0.75)
    a_att_s = ratio(a["all"]["goals"]["for"] / max(1, a["all"]["played"]), all_avg, 0.75)
    a_def_s = ratio(a["all"]["goals"]["against"] / max(1, a["all"]["played"]), all_avg, 0.75)
    # last 5
    h_att_r, h_def_r = (ratio(recent_h[0], all_avg, 0.5), ratio(recent_h[1], all_avg, 0.5)) if recent_h else (h_att_s, h_def_s)
    a_att_r, a_def_r = (ratio(recent_a[0], all_avg, 0.5), ratio(recent_a[1], all_avg, 0.5)) if recent_a else (a_att_s, a_def_s)
    mix = lambda v, s_, r: 0.4 * v + 0.35 * s_ + 0.25 * r
    hx = home_avg * mix(h_att_v, h_att_s, h_att_r) * mix(a_def_v, a_def_s, a_def_r)
    ax = away_avg * mix(a_att_v, a_att_s, a_att_r) * mix(h_def_v, h_def_s, h_def_r)
    return max(0.2, hx), max(0.2, ax)


def parse_feel(text):
    """'Luton=+15,Celtic=-10' -> {'luton': 1.15, 'celtic': 0.90} (percent change to the game's goals)."""
    out = {}
    for part in filter(None, (text or "").split(",")):
        name, _, pct = part.partition("=")
        out[name.strip().lower()] = 1 + float(pct) / 100
    return out


def pick(date, kick, legs, check_news=True, feel=None):
    feel = feel or {}
    games = []
    for lid, lname in LEAGUES.items():
        fixtures = [f for f in get("fixtures", league=lid, season=2026, date=date)
                    if f["fixture"]["date"][11:16] == kick and f["fixture"]["status"]["short"] == "NS"]
        if not fixtures:
            continue
        table = {}
        for group in (get("standings", league=lid, season=2026) or [{"league": {"standings": []}}])[0]["league"]["standings"]:
            for row in group:
                table[row["team"]["id"]] = row
        if not table:
            continue
        tot = {"n": sum(r["home"]["played"] for r in table.values()),
               "home_gf": sum(r["home"]["goals"]["for"] for r in table.values()),
               "away_gf": sum(r["away"]["goals"]["for"] for r in table.values())}
        # prices are fetched only to show the odds of the legs chosen - they play no part in the pick
        odds, page = [], 1
        while True:
            resp = get("odds", league=lid, season=2026, date=date, bet=5, page=page)
            odds += resp
            if len(resp) < 10:
                break
            page += 1
        by_fixture = {o["fixture"]["id"]: o for o in odds}
        for f in fixtures:
            fid = f["fixture"]["id"]
            home, away = f["teams"]["home"], f["teams"]["away"]
            if home["id"] not in table or away["id"] not in table or table[home["id"]]["all"]["played"] < 5:
                continue
            rh, ra = recent_goals(home["id"], lid, date), recent_goals(away["id"], lid, date)
            hx, ax = our_goals(table[home["id"]], table[away["id"]], (tot, None), rh, ra)
            notes = []
            news, text = None, "line-ups not out"
            if check_news:
                news = team_news(fid, lid, date, (home["id"], away["id"]))
            if news:
                hf, af, text = news
                hx, ax = hx * hf, ax * af
            for name, factor in feel.items():
                if name in home["name"].lower() or name in away["name"].lower():
                    hx, ax = hx * factor, ax * factor
                    notes.append(f"your feel {factor - 1:+.0%}")
            total = hx + ax
            ours = {l: scan.poisson_at_least(total, int(l + 0.5)) for l in (2.5, 3.5)}
            best = market_chances(by_fixture[fid]["bookmakers"])[1] if fid in by_fixture else {}
            form = lambda r: f"{r[0]:.1f}-{r[1]:.1f}" if r else "?"
            games.append({"fid": fid, "match": f"{home['name']} v {away['name']}", "league": lname,
                          "ours": ours, "xg": (hx, ax), "best": best, "has_news": bool(news),
                          "news": text + (" | " + ", ".join(notes) if notes else ""),
                          "why": f"last 5: {home['name']} {form(rh)}, {away['name']} {form(ra)} (scored-conceded per game)"})
    return games


def build(games, line, lo, hi, legs, value=False):
    """Default: the games with the highest chance of goals by OUR numbers - prices play no part.
    value=True: where our chance beats the price most, within the price band."""
    cands = []
    for g in games:
        price = g["best"].get(line)
        if value:
            if not price or not lo <= price <= hi:
                continue
            cands.append((g["ours"][line] - 1 / price, g, price))
        else:
            cands.append((g["ours"][line], g, price))
    cands.sort(key=lambda c: -c[0])
    return cands[:legs]


def show_and_log(date, games, legs, value=False, top_list=10):
    now = dt.datetime.utcnow().strftime("%Y-%m-%d %H:%M")
    with_news = sum(g["has_news"] for g in games)
    print(f"GOAL POTENTIAL  {date}  ({len(games)} games rated on our numbers only, team news for {with_news})\n")
    ranked = sorted(games, key=lambda g: -(g["xg"][0] + g["xg"][1]))
    for i, g in enumerate(ranked[:top_list], 1):
        print(f"{i:>2}. {g['match']} [{g['league']}]  {g['xg'][0] + g['xg'][1]:.2f} goals expected | "
              f"O2.5 {g['ours'][2.5]:.0%}  O3.5 {g['ours'][3.5]:.0%}")
        print(f"    {g['why']} | {g['news']}")
    print()
    rows = []
    for name, (line, lo, hi) in TREBLES.items():
        picks = build(games, line, lo, hi, legs, value)
        if len(picks) < legs:
            continue
        priced = all(p for _, _, p in picks)
        odds = prod(p for _, _, p in picks) if priced else 0
        title = ("MAIN" if name == "main" else "BIGGER PAYOUT") + (" (value)" if value else "")
        kind = "treble" if legs == 3 else f"{legs}-fold"
        print(f"{title}: Over {line} {kind}" + (f" - odds {odds:.2f} (EUR10 returns EUR{10 * odds:.0f})" if priced else ""))
        for i, (_, g, price) in enumerate(picks, 1):
            print(f"  {i}. {g['match']}  O{line} {g['ours'][line]:.0%}" + (f"  (best price {price:.2f})" if price else "  (no price found)"))
            rows.append({"picked_at": now, "date": date, "treble": name, "leg": i, "fixture_id": g["fid"],
                         "match": g["match"], "league": g["league"], "line": line, "price": price or "",
                         "price_chance": round(1 / price, 3) if price else "", "our_chance": round(g["ours"][line], 3),
                         "edge": round(g["ours"][line] - 1 / price, 3) if price else "",
                         "team_news": g["news"], "combined_odds": round(odds, 2) if priced else ""})
        print()
    flagged = [g for g in games if "keeper" in g["news"] or "ROTATED" in g["news"] or " def" in g["news"]]
    if flagged:
        print("Team-news flags:")
        for g in flagged:
            print(f"  {g['match']}: {g['news']}")
    print("\nPicked on our numbers only (no prices). Test bets - small stakes until the log shows an edge.")
    if rows:
        new = not os.path.exists(LOG)
        with open(LOG, "a", newline="") as f:
            w = csv.DictWriter(f, fieldnames=LOG_FIELDS)
            if new:
                w.writeheader()
            w.writerows(rows)


def settle():
    if not os.path.exists(LOG):
        sys.exit("No treble log yet.")
    rows = list(csv.DictReader(open(LOG)))
    todo = sorted({r["fixture_id"] for r in rows if not r["final_score"]})
    results = {}
    for i in range(0, len(todo), 20):
        for f in get("fixtures", ids="-".join(todo[i:i + 20])):
            if f["fixture"]["status"]["short"] in ("FT", "AET", "PEN"):
                ft = f["score"]["fulltime"]
                results[str(f["fixture"]["id"])] = (ft["home"], ft["away"])
    for r in rows:
        if not r["final_score"] and r["fixture_id"] in results:
            h, a = results[r["fixture_id"]]
            r["final_score"] = f"{h}-{a}"
            r["leg_won"] = int(h + a > float(r["line"]))
    with open(LOG, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=LOG_FIELDS)
        w.writeheader()
        w.writerows(rows)
    print(f"Settled {len(results)} games.")
    report()


def report():
    rows = list(csv.DictReader(open(LOG))) if os.path.exists(LOG) else []
    bets = {}
    for r in rows:
        bets.setdefault((r["picked_at"], r["treble"]), []).append(r)
    staked = returned = 0
    for (when, name), legs in sorted(bets.items()):
        done = all(l["leg_won"] != "" for l in legs)
        won = done and all(l["leg_won"] == "1" for l in legs)
        odds = float(legs[0]["combined_odds"] or 0)
        status = "pending" if not done else ("WON" if won else "lost")
        print(f"{legs[0]['date']} {name:<5} @ {odds:.2f} {status:<7} " +
              " | ".join(f"{l['match']} {l['final_score'] or '?'}" for l in legs))
        if done:
            staked += 10
            returned += 10 * odds if won else 0
    if staked:
        print(f"\nEUR10 a treble: staked EUR{staked}, returned EUR{returned:.0f} ({(returned - staked) / staked:+.0%})")
    legs = [r for r in rows if r["leg_won"] != ""]
    if legs:
        hit = sum(r["leg_won"] == "1" for r in legs) / len(legs)
        imp = sum(float(r["price_chance"]) for r in legs) / len(legs)
        print(f"Legs: {len(legs)}, won {hit:.0%} v prices said {imp:.0%}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("date", nargs="?", default=dt.date.today().isoformat())
    ap.add_argument("--kick", default="15:00", help="kick-off time (UTC = UK time in winter)")
    ap.add_argument("--legs", type=int, default=3)
    ap.add_argument("--feel", default="", help="your feel, e.g. \"Luton=+15,Celtic=-10\" (%% change to that game's goals)")
    ap.add_argument("--value", action="store_true", help="pick by edge over the price instead of most likely")
    ap.add_argument("--no-news", action="store_true", help="skip the line-up check")
    ap.add_argument("--settle", action="store_true")
    ap.add_argument("--report", action="store_true")
    a = ap.parse_args()
    if a.settle:
        settle()
    elif a.report:
        report()
    else:
        show_and_log(a.date, pick(a.date, a.kick, a.legs, not a.no_news, parse_feel(a.feel)), a.legs, a.value)
