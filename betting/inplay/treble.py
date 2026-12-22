"""Saturday 3pm overs treble, picked after the team sheets are out (about 14:00).

    python betting/inplay/treble.py                 # today's 15:00 games
    python betting/inplay/treble.py 2026-12-26
    python betting/inplay/treble.py 2026-12-26 --kick 12:30 --legs 4
    python betting/inplay/treble.py --settle        # fill in results for logged trebles
    python betting/inplay/treble.py --report        # how the trebles have done

For every game:
  1. Pre-match chance of each Over line = bookmaker prices with the margin removed (Pinnacle, or
     the average of books), blended 30% with our team model where we have both teams
     (as prematch.py).
  2. Team news. Each side's starting XI is compared with its regulars (players who started 3+
     of its last 5 league games). A regular goalkeeper or regular defenders missing push the
     opponent's goals up; regular forwards missing push the team's own goals down; 5+ regulars
     missing is flagged as rotation. The sizes below are STARTING GUESSES, not measured: every
     treble is logged with the absences so the effect can be measured after a few weeks.
  3. Edge = our chance - the chance the best price implies.

Main treble: the 3 games with the highest chance of Over 2.5 - prices play no part in the pick
(they are shown so you know the odds). Bigger-payout treble: the same for Over 3.5.
--value instead picks where our chance beats the price most (Over 2.5 at 1.40-2.30, Over 3.5 at 2.00-4.00).
Test bets: the season backtest found no edge in pre-match overs from results-table stats; the
team-news part is what is being tested. Small stakes until the log says otherwise.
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


def pick(date, kick, legs, check_news=True):
    teams = scan.load_teams(os.path.join(HERE, "..", "scanner", "teams.csv"))
    games = []
    for lid, lname in LEAGUES.items():
        fixtures = [f for f in get("fixtures", league=lid, season=2026, date=date)
                    if f["fixture"]["date"][11:16] == kick and f["fixture"]["status"]["short"] == "NS"]
        if not fixtures:
            continue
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
            home, away = f["teams"]["home"]["name"], f["teams"]["away"]["name"]
            if fid not in by_fixture:
                continue
            market, best, _ = market_chances(by_fixture[fid]["bookmakers"])
            if 2.5 not in market:
                continue
            # our pre-match total: market, blended 30% with the team model where we have it
            m_total = scan.total_xg_from_chance(market[2.5], 2.5)
            share, total = 0.5, m_total
            hk, ak = scan.find_team(home, teams), scan.find_team(away, teams)
            if hk and ak and hk != ak and teams[hk]["league"] == teams[ak]["league"]:
                h, a = teams[hk], teams[ak]
                hx, ax = scan.expected_goals((h["played"], h["gf"], h["ga"]), (a["played"], a["gf"], a["ga"]),
                                             h["league_avg"], 0.75, 1.10)
                share, total = hx / (hx + ax), 0.3 * (hx + ax) + 0.7 * m_total
            news, text = None, "line-ups not out"
            if check_news:
                news = team_news(fid, lid, date, (f["teams"]["home"]["id"], f["teams"]["away"]["id"]))
            if news:
                hf, af, text = news
                total = total * share * hf + total * (1 - share) * af
            ours = {l: scan.poisson_at_least(total, int(l + 0.5)) for l in (2.5, 3.5)}
            games.append({"fid": fid, "match": f"{home} v {away}", "league": lname, "ours": ours,
                          "best": best, "news": text, "has_news": bool(news)})
    return games


def build(games, line, lo, hi, legs, value=False):
    """Default: the legs with the highest chance of goals, prices ignored.
    value=True: the legs where our chance beats the price most, within the price band."""
    cands = []
    for g in games:
        price = g["best"].get(line)
        if not price:
            continue
        if value and not lo <= price <= hi:
            continue
        edge = g["ours"][line] - 1 / price
        cands.append((edge if value else g["ours"][line], edge, g, price))
    cands.sort(key=lambda c: -c[0])
    return [(edge, g, price) for _, edge, g, price in cands[:legs]]


def show_and_log(date, games, legs, value=False):
    now = dt.datetime.utcnow().strftime("%Y-%m-%d %H:%M")
    with_news = sum(g["has_news"] for g in games)
    print(f"SATURDAY OVERS TREBLE  {date}  ({len(games)} games priced, team news for {with_news})\n")
    rows = []
    for name, (line, lo, hi) in TREBLES.items():
        picks = build(games, line, lo, hi, legs, value)
        if len(picks) < legs:
            print(f"{name}: not enough legs\n")
            continue
        odds = prod(p for _, _, p in picks)
        title = ("MAIN" if name == "main" else "BIGGER PAYOUT") + (" (value)" if value else " (most likely goals)")
        print(f"{title}: Over {line} {'treble' if legs == 3 else f'{legs}-fold'} @ {odds:.2f}  (EUR10 returns EUR{10 * odds:.0f})")
        for i, (edge, g, price) in enumerate(picks, 1):
            print(f"  {i}. {g['match']} [{g['league']}]  O{line} @ {price:.2f}")
            print(f"     ours {g['ours'][line]:.0%} v price {1 / price:.0%} ({edge * 100:+.0f} pts) | {g['news']}")
            rows.append({"picked_at": now, "date": date, "treble": name, "leg": i, "fixture_id": g["fid"],
                         "match": g["match"], "league": g["league"], "line": line, "price": price,
                         "price_chance": round(1 / price, 3), "our_chance": round(g["ours"][line], 3),
                         "edge": round(edge, 3), "team_news": g["news"], "combined_odds": round(odds, 2)})
        print()
    flagged = [g for g in games if "keeper" in g["news"] or "ROTATED" in g["news"] or g["news"].count(" def") >= 1]
    if flagged:
        print("Team-news flags:")
        for g in flagged:
            print(f"  {g['match']}: {g['news']}")
    print("\nTest bets - small stakes until the log shows the team-news edge is real.")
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
        odds = float(legs[0]["combined_odds"])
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
        show_and_log(a.date, pick(a.date, a.kick, a.legs, not a.no_news), a.legs, a.value)
