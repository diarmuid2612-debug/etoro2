"""In-play goals check (runs in the cloud session, reads API-Football).

    python betting/inplay/inplay.py              # 15:20 view: top 3 Over 3.5 on this game's play only
    python betting/inplay/inplay.py --full       # every live game, all lines, with our pre-match model
    python betting/inplay/inplay.py --all        # any live game API-Football has stats for (testing)
    python betting/inplay/inplay.py --settle     # fill in final scores for logged checks
    python betting/inplay/inplay.py --report     # how the flagged picks have done so far

The API key is injected by the session's network proxy; it is never stored here.

How a game is rated
-------------------
goals still to come = the goals the bookmakers expected before kick-off (Over 2.5 prices, margin
removed; our team model or the league average if no prices) for the part of the game left
(55.5% of goals come after half-time), scaled by this game's PACE: its xG so far against what was
expected by now. Pace counts 36% at 25 mins and 50% at 45 mins. The chance of each Over line then
comes from a Poisson count of the goals still needed. Games before 15 mins are not rated.
So our chance differs from the market only where the game's chances so far differ from what the
market expected, which is the in-play edge being tested.

"Our chance" is compared with the live price. A line is FLAGGED when our chance x price >= 1.10
(10% better than the price) at a price between 1.30 and 6.0. This is a TEST, not a proven edge:
every check is logged and settled so the flagged lines can be judged after enough games.
"""
import argparse
import csv
import datetime as dt
import json
import math
import os
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scanner"))
import scan  # noqa: E402  (team model, Poisson helpers, team-name matching)

API = "https://v3.football.api-sports.io"
# Premier League, Championship, League One, League Two, Scottish Premiership (all have live stats)
DEFAULT_LEAGUES = {39: "Premier League", 40: "Championship", 41: "League One", 42: "League Two",
                   179: "Scottish Premiership"}
LOG = os.path.join(HERE, "log.csv")
LOG_FIELDS = ["checked_at", "fixture_id", "league", "match", "minute", "score", "xg_home", "xg_away",
              "sot_home", "sot_away", "shots_home", "shots_away", "box_home", "box_away", "corners", "red_cards", "xg_source",
              "pre_match_goals", "expected_final", "line", "our_chance", "price", "price_chance",
              "flagged", "final_score", "won"]
FLAG_VALUE, MIN_PRICE, MAX_PRICE = 1.10, 1.30, 6.0
LINES = (2.5, 3.5, 4.5)


def get(path, **params):
    q = "&".join(f"{k}={v}" for k, v in params.items())
    req = urllib.request.Request(f"{API}/{path}" + (f"?{q}" if q else ""),
                                 headers={"x-apisports-key": "proxy-injected"})  # proxy swaps in the real key
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if data.get("errors"):
        sys.exit(f"API-Football error on {path}: {data['errors']}")
    return data["response"]


def stat(stats, name):
    v = stats.get(name)
    if v in (None, ""):
        return None
    try:
        return float(str(v).rstrip("%"))
    except ValueError:
        return None


def team_stats(fixture_id):
    out = {}
    for t in get("fixtures/statistics", fixture=fixture_id):
        out[t["team"]["id"]] = {s["type"]: s["value"] for s in t["statistics"]}
    return out


def chance_quality(s):
    """Expected goals so far for one team: real xG if the feed has it, else a shots-based estimate."""
    xg = stat(s, "expected_goals")
    if xg is not None:
        return xg, "xG"
    sot = stat(s, "Shots on Goal") or 0
    inside = stat(s, "Shots insidebox") or 0
    total = stat(s, "Total Shots") or 0
    # ~0.30 goals per shot on target; small extra for pressure from other shots in the box
    return 0.30 * sot + 0.03 * max(0, inside - sot) + 0.01 * max(0, total - inside), "shots"


def live_over_prices(odds_entry, max_age_min=3):
    """{line: best Over price} from the live 'Match Goals' / 'Over/Under Line' markets.
    Ignores suspended or blocked markets and prices not updated in the last few minutes."""
    best = {}
    status = odds_entry.get("status", {})
    if status.get("blocked") or status.get("stopped"):
        return best
    try:
        updated = dt.datetime.fromisoformat(odds_entry["update"].replace("Z", "+00:00"))
        if dt.datetime.now(dt.timezone.utc) - updated > dt.timedelta(minutes=max_age_min):
            return best
    except (KeyError, ValueError):
        return best
    for market in odds_entry.get("odds", []):
        if market["id"] not in (25, 36):
            continue
        for v in market["values"]:
            if v["value"] != "Over" or v.get("suspended") or not v.get("handicap"):
                continue
            try:
                line, price = float(v["handicap"]), float(v["odd"])
            except ValueError:
                continue
            if line in LINES and price > 1:
                best[line] = max(best.get(line, 0), price)
    return best


def league_average_goals(league_name, teams):
    if league_name in LEAGUE_AVG_OVERRIDE:
        return LEAGUE_AVG_OVERRIDE[league_name]
    avgs = [t["league_avg"] for t in teams.values() if t["league"] == league_name]
    return 2 * avgs[0] if avgs else 2.7


def pre_match_goals(home, away, league_name, teams):
    """Total goals our pre-match team model expects, or twice the league average."""
    hk, ak = scan.find_team(home, teams), scan.find_team(away, teams)
    if hk and ak and hk != ak and teams[hk]["league"] == teams[ak]["league"]:
        h, a = teams[hk], teams[ak]
        hx, ax = scan.expected_goals((h["played"], h["gf"], h["ga"]), (a["played"], a["gf"], a["ga"]),
                                     h["league_avg"], 0.75, 1.10)
        return hx + ax, "model"
    avgs = [t["league_avg"] for t in teams.values() if t["league"] == league_name]
    return (2 * avgs[0], "league avg") if avgs else (2.7, "default")


SECOND_HALF_SHARE = 0.555  # share of goals scored after half-time (3,268 UK games, 2025-27)
LIVE_HALF_WEIGHT_AT = 45   # minute at which this game's own play counts 50%
MIN_MINUTE = 15            # too early to rate before this
LEAGUE_AVG_OVERRIDE = {"EFL Trophy": 3.85}  # season average, not in teams.csv


def share_played(minute):
    """Share of a typical game's goals already 'used up' by this minute (2nd half scores more)."""
    first = (1 - SECOND_HALF_SHARE) * min(minute, 45) / 45
    second = SECOND_HALF_SHARE * max(0, min(minute, 94) - 45) / 49
    return first + second


def rate_game(minute, goals_now, live_xg, pre_goals, live_half_weight_at=LIVE_HALF_WEIGHT_AT):
    """Goals still to come = pre-match expectation for the rest of the game, adjusted by how this
    game's chances (xG per minute) compare with that expectation so far."""
    played = share_played(minute)
    expected_so_far = pre_goals * played
    w_live = minute / (minute + live_half_weight_at) if minute > 0 else 0
    if expected_so_far > 0:
        pace = (1 - w_live) + w_live * (live_xg / expected_so_far)  # 1.0 = running as expected
    else:
        pace = 1.0
    still_to_come = pre_goals * (1 - played) * max(0.3, pace)
    chances = {}
    for line in LINES:
        need = int(line + 0.5) - goals_now
        chances[line] = 1.0 if need <= 0 else scan.poisson_at_least(still_to_come, need)
    return still_to_come, chances


def market_pre_goals(fixture_id):
    """Total goals the bookmakers expected before kick-off (Over 2.5, margin removed), or None."""
    from prematch import market_chances  # local import: prematch imports this module
    resp = get("odds", fixture=fixture_id, bet=5)
    if not resp:
        return None
    market, _, _ = market_chances(resp[0]["bookmakers"])
    return scan.total_xg_from_chance(market[2.5], 2.5) if 2.5 in market else None


def check(leagues, show_all, live_only=True, top=3):
    teams = scan.load_teams(os.path.join(HERE, "..", "scanner", "teams.csv"))
    league_names = dict(DEFAULT_LEAGUES)
    live = get("fixtures", live="all" if show_all else "-".join(str(l) for l in leagues))
    live = [f for f in live if f["fixture"]["status"]["short"] in ("1H", "HT", "2H")]
    if not live:
        print("No live games right now in these leagues.")
        return
    odds = {}
    for lg in sorted({f["league"]["id"] for f in live}):
        for o in get("odds/live", league=lg):
            odds[o["fixture"]["id"]] = o
    now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M")
    rows, printed, skipped = [], [], []
    for f in live:
        fid = f["fixture"]["id"]
        minute = f["fixture"]["status"]["elapsed"] or 0
        hg, ag = f["goals"]["home"] or 0, f["goals"]["away"] or 0
        home, away = f["teams"]["home"], f["teams"]["away"]
        st = team_stats(fid)
        sh, sa = st.get(home["id"], {}), st.get(away["id"], {})
        if not sh and not sa:
            continue  # no stats feed for this game
        shots_total = (stat(sh, "Total Shots") or 0) + (stat(sa, "Total Shots") or 0)
        sot_total = (stat(sh, "Shots on Goal") or 0) + (stat(sa, "Shots on Goal") or 0)
        if minute < MIN_MINUTE:
            continue
        if (minute >= 15 and shots_total == 0) or sot_total < hg + ag - 1:
            skipped.append(f"{home['name']} v {away['name']} ({minute}' {hg}-{ag}: stats feed looks incomplete)")
            continue
        (xh, src), (xa, _) = chance_quality(sh), chance_quality(sa)
        lname = league_names.get(f["league"]["id"], f["league"]["name"])
        if show_all and f["league"]["id"] not in DEFAULT_LEAGUES:
            lname = f"{lname} ({f['league']['country']})"
        # starting point: what the bookmakers expected before kick-off; else our model / league average
        pre, pre_src = market_pre_goals(fid), "market pre-match"
        if pre is None:
            pre, pre_src = pre_match_goals(home["name"], away["name"], lname, teams)
            if pre_src != "model":
                pre, pre_src = league_average_goals(lname, teams), "league avg"
        to_come, chances = rate_game(minute, hg + ag, xh + xa, pre)
        prices = live_over_prices(odds.get(fid, {}))
        reds = int((stat(sh, "Red Cards") or 0) + (stat(sa, "Red Cards") or 0))
        game = {"match": f"{home['name']} v {away['name']}", "league": lname, "minute": minute,
                "score": f"{hg}-{ag}", "xg": (xh, xa), "src": src,
                "sot": (int(stat(sh, "Shots on Goal") or 0), int(stat(sa, "Shots on Goal") or 0)),
                "shots": (int(stat(sh, "Total Shots") or 0), int(stat(sa, "Total Shots") or 0)),
                "corners": int((stat(sh, "Corner Kicks") or 0) + (stat(sa, "Corner Kicks") or 0)),
                "reds": reds, "pre": pre, "pre_src": pre_src, "final": hg + ag + to_come,
                "lines": []}
        for line in LINES:
            if hg + ag > line:
                continue  # already landed
            price = prices.get(line)
            ours = chances[line]
            flagged = bool(price and MIN_PRICE <= price <= MAX_PRICE and ours * price >= FLAG_VALUE)
            game["lines"].append((line, ours, price, flagged))
            rows.append({"checked_at": now, "fixture_id": fid, "league": lname, "match": game["match"],
                         "minute": minute, "score": game["score"], "xg_home": round(xh, 2),
                         "xg_away": round(xa, 2), "sot_home": game["sot"][0], "sot_away": game["sot"][1],
                         "shots_home": game["shots"][0], "shots_away": game["shots"][1],
                         "box_home": int(stat(sh, "Shots insidebox") or 0),
                         "box_away": int(stat(sa, "Shots insidebox") or 0),
                         "corners": game["corners"], "red_cards": reds, "xg_source": src,
                         "pre_match_goals": round(pre, 2), "expected_final": round(game["final"], 2),
                         "line": line, "our_chance": round(ours, 3), "price": price or "",
                         "price_chance": round(1 / price, 3) if price else "", "flagged": "yes" if flagged else "",
                         "final_score": "", "won": ""})
        printed.append(game)

    printed.sort(key=lambda g: g["final"], reverse=True)
    if live_only:
        write_log(rows)
        top_over35(printed, now, skipped, top)
        return
    if skipped:
        print("Skipped (bad data): " + "; ".join(skipped) + "\n")
    print(f"IN-PLAY GOALS CHECK  {now} UTC  ({len(printed)} live games with stats)\n")
    for i, g in enumerate(printed, 1):
        print(f"{i:>2}. {g['match']}  [{g['league']}]  {g['minute']}'  {g['score']}")
        print(f"    xG {g['xg'][0]:.2f}-{g['xg'][1]:.2f} ({g['src']}) | on target {g['sot'][0]}-{g['sot'][1]}"
              f" | shots {g['shots'][0]}-{g['shots'][1]} | corners {g['corners']}"
              + (f" | RED CARDS {g['reds']}" if g["reds"] else "")
              + f" | pre-match {g['pre']:.1f} goals ({g['pre_src']}) | expected final {g['final']:.1f}")
        parts = []
        for line, ours, price, flagged in g["lines"]:
            p = f"{price:.2f} ({1 / price:.0%})" if price else "no price"
            parts.append(f"O{line} ours {ours:.0%} v {p}" + ("  <<< FLAG" if flagged else ""))
        print("    " + " | ".join(parts) if parts else "    all lines already landed")
    flags = [(g, l) for g in printed for l in g["lines"] if l[3]]
    flags.sort(key=lambda x: x[1][1] * x[1][2], reverse=True)
    print("\nTEST PICKS (no stake - logged to judge the idea):")
    for g, (line, ours, price, _) in flags[:3]:
        print(f"  {g['match']} Over {line} @ {price:.2f}  ours {ours:.0%} v price {1 / price:.0%}")
    if not flags:
        print("  none - no line is 10%+ better than its price")

    write_log(rows)
    print(f"\nLogged {len(rows)} lines to {os.path.relpath(LOG)}")


def write_log(rows):
    new = not os.path.exists(LOG)
    with open(LOG, "a", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=LOG_FIELDS)
        if new:
            w.writeheader()
        w.writerows(rows)


def rating(ours, price):
    """Out of 10: our Over 3.5 chance x 10, +1 if 10%+ better than the price, -1 if worse than it."""
    r = ours * 10
    if price:
        r += 1 if ours * price >= FLAG_VALUE else (-1 if ours * price < 0.95 else 0)
    return max(1.0, min(10.0, r))


def top_over35(games, now, skipped, top=3):
    """The 15:25 view: the likeliest Over 3.5 games on this game's play so far, rated out of 10."""
    cands = []
    for g in games:
        for line, ours, price, flagged in g["lines"]:
            if line == 3.5:
                cands.append((ours, price, g))
    cands.sort(key=lambda c: (rating(c[0], c[1]), c[0]), reverse=True)
    print(f"TOP {top} OVER 3.5 - first {max((g['minute'] for g in games), default=0)} mins only  ({now} UTC, "
          f"{len(games)} live games checked)\n")
    for i, (ours, price, g) in enumerate(cands[:top], 1):
        if price:
            verdict = ("BETTER than the price" if ours * price >= FLAG_VALUE else
                       "about the price" if ours * price >= 0.95 else "WORSE than the price - skip")
            p = f"{price:.2f} (price says {1 / price:.0%}) -> {verdict}"
        else:
            p = "no live price yet"
        print(f"{i}. {rating(ours, price):.1f}/10  {g['match']}  {g['minute']}'  {g['score']}   [{g['league']}]")
        print(f"   Over 3.5: our chance {ours:.0%} | live {p}")
        print(f"   xG {g['xg'][0]:.2f}-{g['xg'][1]:.2f} | on target {g['sot'][0]}-{g['sot'][1]} | shots "
              f"{g['shots'][0]}-{g['shots'][1]} | corners {g['corners']}" + (" | RED CARD" if g["reds"] else ""))
    if not cands:
        print("No live game still needs goals for Over 3.5 with a usable stats feed.")
    if skipped:
        print("\nSkipped (bad data): " + "; ".join(skipped))
    print("\nTest picks - no stake until the log shows they beat the prices.")


def settle():
    if not os.path.exists(LOG):
        print("Nothing logged yet.")
        return
    rows = list(csv.DictReader(open(LOG, encoding="utf-8")))
    todo = sorted({r["fixture_id"] for r in rows if not r["final_score"]})
    finals = {}
    for i in range(0, len(todo), 20):  # the API takes up to 20 ids per call
        for f in get("fixtures", ids="-".join(todo[i:i + 20])):
            if f["fixture"]["status"]["short"] in ("FT", "AET", "PEN"):
                finals[str(f["fixture"]["id"])] = (f["score"]["fulltime"]["home"], f["score"]["fulltime"]["away"])
    n = 0
    for r in rows:
        if not r["final_score"] and r["fixture_id"] in finals:
            h, a = finals[r["fixture_id"]]
            r["final_score"] = f"{h}-{a}"
            r["won"] = "yes" if h + a > float(r["line"]) else "no"
            n += 1
    with open(LOG, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=LOG_FIELDS)
        w.writeheader()
        w.writerows(rows)
    print(f"Settled {n} logged lines ({len(todo) - len(finals)} games not finished yet).")


def report():
    rows = [r for r in csv.DictReader(open(LOG, encoding="utf-8")) if r["won"] and r["price"]]
    for label, sel in (("Flagged picks", [r for r in rows if r["flagged"]]),
                       ("Everything else", [r for r in rows if not r["flagged"]])):
        if not sel:
            print(f"{label}: none settled yet")
            continue
        won = sum(r["won"] == "yes" for r in sel)
        exp = sum(float(r["price_chance"]) for r in sel)
        profit = sum((float(r["price"]) - 1) if r["won"] == "yes" else -1 for r in sel)
        print(f"{label}: {len(sel)} lines, won {won} ({won / len(sel):.0%}) v prices said {exp / len(sel):.0%}, "
              f"level-stakes profit {profit:+.1f} units")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--all", action="store_true", help="every live game with stats, not just the default leagues")
    ap.add_argument("--full", action="store_true",
                    help="full table with all lines, using our pre-match team model as well (default: top 3 Over 3.5 on live play only)")
    ap.add_argument("--top", type=int, default=3, help="how many Over 3.5 games the default view lists")
    ap.add_argument("--settle", action="store_true", help="fill in final scores in the log")
    ap.add_argument("--report", action="store_true", help="results of logged checks so far")
    a = ap.parse_args()
    if a.settle:
        settle()
    elif a.report:
        report()
    else:
        check(list(DEFAULT_LEAGUES), a.all, live_only=not a.full, top=a.top)
