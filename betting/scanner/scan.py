"""Read-only Betfair Exchange goals scanner.

Pulls Over/Under 2.5 / 3.5 / 4.5 prices for upcoming football matches,
rates each line with the goals model, and lists bets that pass the rules.
It never places a bet.

Usage (Windows PowerShell, inside this folder):
    python scan.py                 # next 24 hours
    python scan.py --hours 48      # next 48 hours
    python scan.py --selftest      # check the model maths, no Betfair login
"""
import argparse
import configparser
import csv
import re
import datetime as dt
import difflib
import getpass
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MARKETS = {"OVER_UNDER_15": 1.5, "OVER_UNDER_25": 2.5, "OVER_UNDER_35": 3.5, "OVER_UNDER_45": 4.5}
# Lines used by --likely (no value maths, just which games are most likely to have lots of goals)
LIKELY_MARKETS = {"OVER_UNDER_25": 2.5, "OVER_UNDER_35": 3.5, "OVER_UNDER_45": 4.5, "OVER_UNDER_55": 5.5}
BOOK_CHUNK = 40  # keeps each listMarketBook request under Betfair's data-weight limit


# ---------------- model ----------------
def poisson_at_least(lam, k):
    return 1 - sum(math.exp(-lam) * lam ** i / math.factorial(i) for i in range(k))


def expected_goals(home, away, league_avg, shrink, home_adv):
    """home/away = (played, goals_for, goals_against). Returns (home_xg, away_xg)."""
    r = lambda x: shrink * x + (1 - shrink) * league_avg
    hp, hf, ha = home
    ap, af, aa = away
    home_xg = r(hf / hp) * r(aa / ap) / league_avg * home_adv
    away_xg = r(af / ap) * r(ha / hp) / league_avg / home_adv
    return home_xg, away_xg


def line_chance(total_xg, line, side):
    over = poisson_at_least(total_xg, int(line + 0.5))
    return over if side == "Over" else 1 - over


# ---------------- data ----------------
def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def shots_check(h, a, market_xg, per_goal=0.0, cap=0.5):
    """Compare the goals the last 5 games' shots on target point to with the market's total.

    Bookmakers already price shots in, so this is only a small nudge: it rewards games where
    the shots say MORE goals than the price (teams creating chances but finishing badly lately,
    which the market can underrate) and marks down games where recent goals are running ahead
    of the shots (hot finishing that tends not to last, which the market can overrate).
    Backtest on 2,238 games of 2026/27 (12 Dec 2026): it did NOT beat the market - games where
    shots pointed to 0.5+ more goals than the price went Over 3.5 31% v the market's 33%. So by
    default the nudge is 0 (shots_per_goal = 0) and the figures are shown for information only.
    Returns (rating adjustment, shots-based total goals, recent-goals total) or None."""
    need = ("sot_for5", "sot_ag5", "gf5", "ga5", "goals_per_sot")
    if any(t.get(k) is None for t in (h, a) for k in need):
        return None
    conv = h["goals_per_sot"]
    shots_total = conv * ((h["sot_for5"] + a["sot_ag5"]) / 2 + (a["sot_for5"] + h["sot_ag5"]) / 2)
    recent_total = ((h["gf5"] + a["ga5"]) / 2 + (a["gf5"] + h["ga5"]) / 2) / 5
    adjust = max(-cap, min(cap, per_goal * (shots_total - market_xg)))
    return adjust, shots_total, recent_total


def load_teams(path):
    teams = {}
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if not row.get("team"):
                continue
            teams[row["team"].strip().lower()] = {
                "league": row["league"].strip(),
                "played": int(row["played"]),
                "gf": int(row["goals_for"]),
                "ga": int(row["goals_against"]),
                "league_avg": float(row["league_avg_goals_per_team"]),
                "estimated": row.get("estimated", "").strip().lower() in ("yes", "y", "1", "true"),
                # last-5-games shots on target and goals (blank when not available)
                "sot_for5": _num(row.get("sot_for_last5")), "sot_ag5": _num(row.get("sot_against_last5")),
                "gf5": _num(row.get("goals_for_last5")), "ga5": _num(row.get("goals_against_last5")),
                "goals_per_sot": _num(row.get("league_goals_per_sot")),
            }
    return teams


YOUTH_WORDS = {"u18", "u19", "u20", "u21", "u23", "ii", "b", "w", "women", "reserves", "res", "jong"}


def is_youth_or_women(text):
    words = set(re.sub(r"[^a-z0-9 ]", " ", text.lower().replace("-", " ")).split())
    return bool(words & YOUTH_WORDS) or "women" in text.lower()


def find_team(name, teams):
    key = name.strip().lower()
    if key in teams:
        return key
    words = set(re.sub(r"[^a-z0-9 ]", " ", key.replace("-", " ")).split())
    # Never map youth, reserve or women's sides onto a senior team's data.
    if words & YOUTH_WORDS:
        return None
    match = difflib.get_close_matches(key, teams.keys(), n=1, cutoff=0.8)
    if match:
        return match[0]
    # Betfair often adds a prefix or suffix ("AC Monza", "FC Utrecht", "Celtic FC"):
    # accept a team name that appears as whole words inside the Betfair name, or vice versa.
    for team in teams:
        team_words = set(team.replace("-", " ").split())
        shorter, longer = sorted((team_words, words), key=len)
        if shorter and shorter <= longer and len(" ".join(shorter)) >= 4:
            return team
    return None


def load_config():
    cfg = configparser.ConfigParser()
    path = os.path.join(HERE, "config.ini")
    if not os.path.exists(path):
        sys.exit("config.ini not found. Copy config.example.ini to config.ini and fill it in.")
    cfg.read(path)
    return cfg


# ---------------- betfair ----------------
def betfair_client(cfg):
    import betfairlightweight  # imported here so --selftest works without it

    bf = cfg["betfair"]
    password = getpass.getpass("Betfair password (not stored): ")
    certs = bf.get("certs_folder", "").strip()
    client = betfairlightweight.APIClient(bf["username"], password, app_key=bf["app_key"], certs=certs or None)
    if certs:
        client.login()  # certificate login
    else:
        client.login_interactive()  # username/password login
    return client


def setup_app_key(cfg):
    """Fetch (or create) the account's delayed app key and write it into config.ini."""
    import re
    import requests

    client = betfair_client(cfg)  # login does not need a valid app key

    def account_call(method, params):
        # The app-key operations only need the session token (no X-Application header).
        resp = requests.post(
            "https://api.betfair.com/exchange/account/json-rpc/v1",
            json={"jsonrpc": "2.0", "method": "AccountAPING/v1.0/" + method, "params": params, "id": 1},
            headers={"X-Authentication": client.session_token, "Content-Type": "application/json"},
            timeout=30,
        )
        data = resp.json()
        if "error" in data:
            sys.exit(f"Betfair refused {method}: {data['error']}")
        return data["result"]

    apps = account_call("getDeveloperAppKeys", {}) or []
    if not apps:
        print("No app keys yet - creating them...")
        apps = [account_call("createDeveloperAppKeys", {"appName": "goals-scanner"})]
    delayed = [v for app in apps for v in app.get("appVersions", []) if v.get("delayData")]
    if not delayed:
        sys.exit("Could not find a delayed app key on this account. Check developer.betfair.com.")
    key = delayed[0]["applicationKey"]
    if not delayed[0].get("active", True):
        print("Note: Betfair shows this delayed key as inactive.")
    path = os.path.join(HERE, "config.ini")
    with open(path, encoding="utf-8") as f:
        text = f.read()
    text = re.sub(r"(?m)^app_key\s*=.*$", "app_key = " + key, text)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    print("Delayed app key saved to config.ini. Now run: python scan.py")


def fetch_markets(client, hours, market_types=None, start_at=None):
    from betfairlightweight import filters

    now = start_at or dt.datetime.now(dt.timezone.utc)
    # Betfair returns at most 1000 markets per request, so ask per goal line and per 12-hour window.
    catalogue, seen = [], set()
    start = now
    while start < now + dt.timedelta(hours=hours):
        end = min(start + dt.timedelta(hours=12), now + dt.timedelta(hours=hours))
        for market_type in (market_types or MARKETS):
            mfilter = filters.market_filter(
                event_type_ids=["1"],  # football
                market_type_codes=[market_type],
                market_start_time={"from": start.strftime("%Y-%m-%dT%H:%M:%SZ"),
                                   "to": end.strftime("%Y-%m-%dT%H:%M:%SZ")},
            )
            for m in client.betting.list_market_catalogue(
                filter=mfilter,
                # Zero-weight projections only, so 1000 markets stay inside Betfair's data limit.
                market_projection=["EVENT", "COMPETITION", "RUNNER_DESCRIPTION", "MARKET_START_TIME"],
                max_results=1000,
                sort="FIRST_TO_START",
            ):
                if m.market_id not in seen:
                    seen.add(m.market_id)
                    catalogue.append(m)
        start = end
    books = {}
    ids = [m.market_id for m in catalogue]
    for i in range(0, len(ids), BOOK_CHUNK):
        chunk = client.betting.list_market_book(
            market_ids=ids[i : i + BOOK_CHUNK],
            price_projection=filters.price_projection(price_data=["EX_BEST_OFFERS"]),
        )
        for b in chunk:
            books[b.market_id] = b
    return catalogue, books


def market_line(market_name, lines=None):
    """'Over/Under 2.5 Goals' -> 2.5 (None if not one of our lines)."""
    found = re.search(r"(\d)\.5", market_name or "")
    line = float(found.group(0)) if found else None
    return line if line in (lines or MARKETS.values()) else None


def best_back(runner_book):
    offers = runner_book.ex.available_to_back
    return (offers[0].price, offers[0].size) if offers else (None, None)


# ---------------- main scan ----------------
def scan(cfg, hours):
    rules = cfg["rules"]
    shrink = float(rules.get("shrink", 0.75))
    home_adv = float(rules.get("home_advantage", 1.10))
    min_price = float(rules.get("min_price", 1.65))
    value_line = float(rules.get("value_threshold", 1.15))
    gap_warning = float(rules.get("gap_warning_points", 15))
    # How much to trust the market's price vs our model when judging value. Our simple model
    # overshoots on extreme matchups (Monza v Fiorentina: model 68%, market 39%, actual xG ~44%),
    # so value is judged on a blend that leans toward the market.
    market_weight = float(rules.get("market_weight", 0.7))
    commission = float(rules.get("commission", 0.05))
    teams = load_teams(os.path.join(HERE, cfg["files"].get("teams_csv", "teams.csv")))
    # Champions League games use each team's Champions League record (small samples,
    # so they are pulled harder toward the competition average).
    cl_path = os.path.join(HERE, cfg["files"].get("cl_teams_csv", "teams_cl.csv"))
    cl_teams = load_teams(cl_path) if os.path.exists(cl_path) else {}
    cl_shrink = float(rules.get("cl_shrink", 0.35))

    client = betfair_client(cfg)
    try:
        catalogue, books = fetch_markets(client, hours)
    except Exception as e:  # turn Betfair's long error dump into a clear message
        if "INVALID_APP_KEY" in str(e):
            sys.exit("Betfair says the app_key in config.ini is not valid.\n"
                     "Run:  python scan.py --setup-key   to fetch your delayed key automatically.")
        raise
    print(f"Fetched {len(catalogue)} over/under markets.\n")

    rows, skipped = [], set()
    for m in catalogue:
        event = m.event.name
        if " v " not in event:
            continue
        home_name, away_name = [s.strip() for s in event.split(" v ", 1)]
        competition = m.competition.name if m.competition else ""
        comp = competition.lower()
        # European club competitions use each team's record in that competition (teams_cl.csv).
        is_cl = any(c in comp for c in ("champions league", "europa league", "conference league")) and "women" not in comp
        table, game_shrink = (cl_teams, cl_shrink) if is_cl else (teams, shrink)
        hk, ak = find_team(home_name, table), find_team(away_name, table)
        if not hk or not ak:
            skipped.add(f"{event} (no data for {home_name if not hk else away_name})")
            continue
        if hk == ak or table[hk] is table[ak] or (table[hk]["gf"], table[hk]["ga"], table[hk]["played"]) == (table[ak]["gf"], table[ak]["ga"], table[ak]["played"]):
            skipped.add(f"{event} (both names matched the same team - rate manually)")
            continue
        h, a = table[hk], table[ak]
        if h["league"] != a["league"]:
            skipped.add(f"{event} (different leagues - rate manually)")
            continue
        hxg, axg = expected_goals((h["played"], h["gf"], h["ga"]), (a["played"], a["gf"], a["ga"]),
                                  h["league_avg"], game_shrink, home_adv)
        line = market_line(m.market_name)
        book = books.get(m.market_id)
        if line is None or book is None:
            continue
        names = {r.selection_id: r.runner_name for r in m.runners}
        for rb in book.runners:
            label = names.get(rb.selection_id, "")
            side = "Over" if label.startswith("Over") else "Under" if label.startswith("Under") else None
            if not side:
                continue
            price, size = best_back(rb)
            if not price:
                continue
            chance = line_chance(hxg + axg, line, side)
            market_chance = 1 / price
            payout = lambda p: 1 + (p - 1) * (1 - commission)  # after commission
            blended = lambda p: (1 - market_weight) * chance + market_weight / p
            value = blended(price) * payout(price)
            # lowest price at which the blended value reaches the value line
            needed = next((p / 100 for p in range(101, 5001) if blended(p / 100) * payout(p / 100) >= value_line), 50.0)
            needed = max(min_price, needed)
            gap = (chance - market_chance) * 100
            rows.append({
                "kickoff": m.market_start_time.strftime("%a %H:%M"),
                "match": event,
                "competition": m.competition.name if m.competition else "",
                "bet": f"{side} {line}",
                "price": price,
                "available": round(size or 0),
                "model_chance": chance,
                "market_chance": market_chance,
                "value": value,
                "back_at": needed,
                "pass": price >= min_price and value >= value_line,
                "warning": ("GAP " + f"{gap:+.0f}pts - half stake") if abs(gap) > gap_warning else "",
                "estimated": "yes" if (h["estimated"] or a["estimated"]) else "",
                "xg": f"{hxg:.2f}-{axg:.2f}",
                "european": is_cl,
                "gap": gap,
                "blended_chance": blended(price),
            })
    apply_review_rules(rows, rules)
    report(rows, skipped, cfg)


def apply_review_rules(rows, rules):
    """Extra filters from the 20 Nov - 9 Dec tips review (betting/review).

    Over 3.5 picks hit 59% (model said 56%), but over 2.5 picks in average games hit 40%,
    Champions League overs 33%, model unders 29% and long shots above 4.0 were 0 from 12.
    A bet that passes the value rules is only kept if it also passes these.
    """
    max_price = float(rules.get("max_price", 4.0))
    max_gap = float(rules.get("max_gap_points", 20))
    strong_game = float(rules.get("strong_game_over25", 0.65))
    allow_unders = rules.get("allow_unders", "no").strip().lower() in ("yes", "y", "1", "true")
    allow_european_overs = rules.get("allow_european_overs", "no").strip().lower() in ("yes", "y", "1", "true")
    # How strong a goals game is: the blended (model + market) chance of 3+ goals.
    over25 = {r["match"]: r["blended_chance"] for r in rows if r["bet"] == "Over 2.5"}
    for r in rows:
        r["blocked"] = ""
        r["strong_game"] = (not r["european"]) and over25.get(r["match"], 0) >= strong_game
        if not r["pass"]:
            continue
        side = r["bet"].split()[0]
        reasons = []
        if r["price"] > max_price:
            reasons.append(f"price over {max_price:g} (long shots were 0 from 12)")
        if abs(r["gap"]) > max_gap:
            reasons.append(f"model and market {abs(r['gap']):.0f} pts apart")
        if side == "Under" and not allow_unders:
            reasons.append("model unders hit 29%")
        if side == "Over" and r["european"] and not allow_european_overs:
            reasons.append("European overs hit 33% - consider both teams to score instead")
        if side == "Over" and over25.get(r["match"], 0) < strong_game:
            reasons.append(f"not a strong goals game (3+ goals {over25.get(r['match'], 0):.0%}, needs {strong_game:.0%})")
        if reasons:
            r["pass"] = False
            r["blocked"] = "; ".join(reasons)
    # Prefer Over 3.5 to Over 2.5 in the same game.
    o35 = {r["match"] for r in rows if r["pass"] and r["bet"] == "Over 3.5"}
    for r in rows:
        if r["pass"] and r["bet"] == "Over 2.5" and r["match"] in o35:
            r["pass"] = False
            r["blocked"] = "Over 3.5 also passes - take that instead"


def report(rows, skipped, cfg):
    rows.sort(key=lambda r: r["value"], reverse=True)
    passing = [r for r in rows if r["pass"]]
    # Printed in reverse order of importance so the passing bets end up right above
    # "Press any key", visible without scrolling.
    if skipped:
        print(f"Not rated ({len(skipped)}): " + "; ".join(sorted(skipped)[:15]) + (" ..." if len(skipped) > 15 else ""))
    print("\nTop 10 near-misses (back at these prices or better):")
    for r in [r for r in rows if not r["pass"]][:10]:
        print(f"{r['kickoff']}  {r['match']:<34} {r['bet']:<10} now {r['price']:<5} -> back at {r['back_at']:.2f}")
    acca = sorted((r for r in rows if r["bet"] == "Over 1.5"), key=lambda r: -r["model_chance"])
    if acca:
        print("\nOver 1.5 lines for accas (study - model vs market, not value bets):")
        for r in acca[:12]:
            print(f"{r['kickoff']}  {r['match']:<34} Over 1.5  @ {r['price']:<5} model {r['model_chance']:.0%} vs market {r['market_chance']:.0%}")
    strong = sorted((r for r in rows if r["bet"] == "Over 3.5" and r.get("strong_game")),
                    key=lambda r: -r["blended_chance"])
    if strong:
        print("\nStrong goals games (3+ goals at least 65%) - Over 3.5 price and chance (model+market):")
        for r in strong[:12]:
            fair = 1 / r["blended_chance"]
            print(f"{r['kickoff']}  {r['match']:<34} Over 3.5 @ {r['price']:<5} chance {r['blended_chance']:.0%} "
                  f"(fair {fair:.2f})  model {r['model_chance']:.0%} vs market {r['market_chance']:.0%}")
    blocked = [r for r in rows if r.get("blocked")]
    if blocked:
        print(f"\nPassed on value but blocked by the review rules ({len(blocked)}, study only):")
        for r in blocked[:12]:
            print(f"{r['kickoff']}  {r['match']:<34} {r['bet']:<10} @ {r['price']:<5} - {r['blocked']}")
    print(f"\n=== BETS THAT PASS THE RULES ({len(passing)}, best first) ===")
    print("Still check team news, and only bet what you'd rate 6.5/10 or better.")
    if not passing:
        print("None. No bet is the right bet today.")
    for r in passing:
        print(f"{r['kickoff']}  {r['match']:<34} {r['bet']:<10} @ {r['price']:<5} "
              f"(EUR {r['available']} avail)  model {r['model_chance']:.0%} vs market {r['market_chance']:.0%}  "
              f"value {r['value']:.2f}  {r['warning']} {'[estimated data]' if r['estimated'] else ''}")
    out_dir = os.path.join(HERE, "output")
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, f"scan_{dt.datetime.now():%Y%m%d_%H%M}.csv")
    if rows:
        with open(out, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
        print(f"\nFull results saved to {out}")


# ---------------- most-likely mode (--likely) ----------------
def total_xg_from_chance(over_chance, line):
    """Solve the total expected goals that gives this chance of going over the line."""
    lo, hi = 0.2, 9.0
    for _ in range(40):
        mid = (lo + hi) / 2
        if poisson_at_least(mid, int(line + 0.5)) < over_chance:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def next_weekend():
    """(start, hours) covering the coming Saturday 00:00 to Monday 00:00 (UTC = Irish time in winter).
    Run on Saturday or Sunday it starts from now."""
    now = dt.datetime.now(dt.timezone.utc)
    days = -1 if now.weekday() == 6 else 5 - now.weekday()  # Sunday: this weekend's Saturday was yesterday
    saturday = (now + dt.timedelta(days=days)).replace(hour=0, minute=0, second=0, microsecond=0)
    end = saturday + dt.timedelta(days=2)
    start = max(now, saturday)
    return start, max(1, int((end - start).total_seconds() // 3600) + 1)


def likely(cfg, hours, top, start_at=None):
    """Rank every game by how likely it is to have 4+ goals. No value maths: this answers
    'which games are most likely to go Over 3.5 / 4.5 / 5.5?', not 'is the price good?'."""
    rules = cfg["rules"]
    shrink = float(rules.get("shrink", 0.75))
    home_adv = float(rules.get("home_advantage", 1.10))
    market_weight = float(rules.get("market_weight", 0.7))
    min_money = float(rules.get("likely_min_money", 20))
    teams = load_teams(os.path.join(HERE, cfg["files"].get("teams_csv", "teams.csv")))
    cl_path = os.path.join(HERE, cfg["files"].get("cl_teams_csv", "teams_cl.csv"))
    cl_teams = load_teams(cl_path) if os.path.exists(cl_path) else {}
    cl_shrink = float(rules.get("cl_shrink", 0.35))

    client = betfair_client(cfg)
    catalogue, books = fetch_markets(client, hours, LIKELY_MARKETS, start_at)
    print(f"Fetched {len(catalogue)} over/under markets.\n")

    games = {}
    for m in catalogue:
        event = m.event.name
        if " v " not in event:
            continue
        line = market_line(m.market_name, LIKELY_MARKETS.values())
        book = books.get(m.market_id)
        if line is None or book is None or getattr(book, "inplay", False) or book.status != "OPEN":
            continue
        g = games.setdefault(event, {
            "match": event, "kickoff": m.market_start_time,
            "competition": m.competition.name if m.competition else "", "lines": {}})
        names = {r.selection_id: r.runner_name for r in m.runners}
        sides = {}
        for rb in book.runners:
            label = names.get(rb.selection_id, "")
            side = "Over" if label.startswith("Over") else "Under" if label.startswith("Under") else None
            if side:
                sides[side] = best_back(rb)
        g["lines"][line] = {"over": sides.get("Over", (None, None)), "under": sides.get("Under", (None, None)),
                            "matched": book.total_matched or 0}

    rows, dropped_youth, dropped_thin = [], 0, 0
    for g in games.values():
        if is_youth_or_women(g["match"] + " " + g["competition"]):
            dropped_youth += 1
            continue
        # Market chance for each line: Over and Under prices with the bookmaker margin removed.
        market, money = {}, 0
        for line, d in g["lines"].items():
            (op, osz), (up, usz) = d["over"], d["under"]
            # Both sides priced, a sane margin (below 0.98 means a stale, broken book) and real money.
            if op and up and 0.98 <= 1 / op + 1 / up <= 1.25 and min(osz or 0, usz or 0) >= min_money / 2:
                market[line] = (1 / op) / (1 / op + 1 / up)
                money += d["matched"]
        if not market:
            dropped_thin += 1
            continue
        # One total-goals figure from the most reliable line (2.5 is the busiest market),
        # used to fill any line Betfair has no fair price for.
        base = next(l for l in (2.5, 3.5, 4.5, 5.5) if l in market)
        market_xg = total_xg_from_chance(market[base], base)
        if market_xg > 6:  # no real football match is priced like this - a broken market
            dropped_thin += 1
            continue
        for line in (3.5, 4.5, 5.5):
            market.setdefault(line, poisson_at_least(market_xg, int(line + 0.5)))

        # Our own team model, where we have data for both teams.
        comp = g["competition"].lower()
        is_euro = any(c in comp for c in ("champions league", "europa league", "conference league"))
        table, game_shrink = (cl_teams, cl_shrink) if is_euro else (teams, shrink)
        home_name, away_name = [s.strip() for s in g["match"].split(" v ", 1)]
        hk, ak = find_team(home_name, table), find_team(away_name, table)
        model_xg, shots = None, None
        if hk and ak and hk != ak and table[hk] is not table[ak] and table[hk]["league"] == table[ak]["league"]:
            h, a = table[hk], table[ak]
            if (h["gf"], h["ga"], h["played"]) != (a["gf"], a["ga"], a["played"]):
                hx, ax = expected_goals((h["played"], h["gf"], h["ga"]), (a["played"], a["gf"], a["ga"]),
                                        h["league_avg"], game_shrink, home_adv)
                model_xg = hx + ax
                if not is_euro:
                    shots = shots_check(h, a, market_xg, float(rules.get("shots_per_goal", 0.0)),
                                        float(rules.get("shots_cap", 0.5)))

        chance = {}
        for line in (3.5, 4.5, 5.5):
            if model_xg is None:
                chance[line] = market[line]
            else:
                model = poisson_at_least(model_xg, int(line + 0.5))
                chance[line] = (1 - market_weight) * model + market_weight * market[line]
        gap = None if model_xg is None else (poisson_at_least(model_xg, 4) - market[3.5]) * 100

        # Rating out of 10: the over chance, adjusted for how much we trust it.
        adjust, notes = 1.0, []
        if model_xg is None:
            adjust -= 0.5
            notes.append("market only")
        elif abs(gap) <= 10:
            adjust += 0.5
            notes.append("model agrees")
        elif abs(gap) > 20:
            adjust -= 1
            notes.append(f"model {gap:+.0f}pts off market")
        if is_euro:
            adjust -= 1
            notes.append("European (overs 3/9 in review)")
        if money < 1000:
            adjust -= 0.5
            notes.append("small market")
        if shots:
            adjust += shots[0]
            notes.append(f"shots say {shots[1]:.1f} goals v market {market_xg:.1f}, recent goals {shots[2]:.1f}")
        rating = chance[3.5] * 10 + adjust
        o35 = g["lines"].get(3.5, {}).get("over", (None, None))[0]
        rows.append({
            "rating": max(0.0, min(10.0, rating)),
            "kickoff": g["kickoff"].strftime("%a %H:%M"),
            "match": g["match"], "competition": g["competition"],
            "xg": model_xg if model_xg is not None else market_xg,
            "o35_price": o35, "o35": chance[3.5],
            "o45_price": g["lines"].get(4.5, {}).get("over", (None, None))[0], "o45": chance[4.5],
            "o55_price": g["lines"].get(5.5, {}).get("over", (None, None))[0], "o55": chance[5.5],
            "money": round(money), "notes": ", ".join(notes), "adjust": adjust,
            "shots_adj": shots[0] if shots else None, "shots_goals": shots[1] if shots else None,
            "recent_goals": shots[2] if shots else None,
        })

    rows.sort(key=lambda r: (r["rating"], r["o35"]), reverse=True)
    show = rows[:min(top, 10)]
    price = lambda p: f"{p:.2f}" if p else " -- "
    print(f"Rated {len(rows)} games ({dropped_youth} women's/youth games left out, "
          f"{dropped_thin} with no usable prices).\n")
    print(f"=== TOP {len(show)} GAMES IN DETAIL (no value check - these are the likeliest, not the best prices) ===")
    print("Rating = Over 3.5 chance, +/- for how far we trust it. Fair = the price that chance is worth;")
    print("a bookmaker price above fair is a bonus, below fair means you pay for the likelihood.\n")
    for i, r in enumerate(show, 1):
        print(f"{i:>2}. {r['rating']:.1f}/10  {r['kickoff']}  {r['match']}  [{r['competition']}]")
        print(f"      O3.5 {r['o35']:.0%} fair {1 / r['o35']:.2f} (Betfair {price(r['o35_price'])})"
              f" | O4.5 {r['o45']:.0%} fair {1 / r['o45']:.2f} (Betfair {price(r['o45_price'])})"
              f" | O5.5 {r['o55']:.0%} fair {1 / r['o55']:.2f}")
        print(f"      goals expected {r['xg']:.1f} | matched EUR {r['money']:,}" + (f" | {r['notes']}" if r["notes"] else ""))

    # One flat list of every over bet (3.5, 4.5, 5.5), each rated on its own chance.
    bets = []
    for r in rows:
        for line, key, pkey in ((3.5, "o35", "o35_price"), (4.5, "o45", "o45_price"), (5.5, "o55", "o55_price")):
            bets.append((max(1.0, min(10.0, r[key] * 10 + r["adjust"])), line, r, r[key], r.get(pkey)))
    bets.sort(key=lambda b: (b[0], b[3]), reverse=True)
    print(f"\n=== THE WEEKEND OVERS LIST - every over bet rated 1-10 (top {top}) ===")
    print(f"{'#':>2}  {'rate':>4}  {'kick-off':<9}  {'bet':<9}  {'chance':>6}  {'fair':>5}  {'Betfair':>7}  {'shots':>5}  match")
    for i, (rate, line, r, ch, bf) in enumerate(bets[:top], 1):
        sh = f"{r['shots_goals']:.1f}" if r["shots_goals"] is not None else "  -"
        print(f"{i:>2}  {rate:>4.1f}  {r['kickoff']:<9}  Over {line:<4}  {ch:>6.0%}  {1 / ch:>5.2f}  {price(bf):>7}  {sh:>5}  "
              f"{r['match']} [{r['competition']}]")
    print("shots = goals the last 5 games' shots on target point to (info only - backtest showed the market already prices it).")
    print("Only bet 6.5+ ratings. Over 4.5 / 5.5 rate low because they usually lose - that is the honest number.")

    out_dir = os.path.join(HERE, "output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, dt.datetime.now().strftime("likely_%Y%m%d_%H%M.csv"))
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()) if rows else ["match"])
        w.writeheader()
        for r in rows:
            w.writerow({k: (f"{v:.3f}" if isinstance(v, float) else v) for k, v in r.items()})
    print(f"\nAll {len(rows)} rated games saved to {path}")
    return rows


def selftest():
    # Feyenoord v Excelsior, 21 Nov: the model gave about 4.8 expected goals and 70% for Over 3.5.
    hxg, axg = expected_goals((12, 36, 17), (12, 16, 29), 1.85, 0.75, 1.10)
    o35 = line_chance(hxg + axg, 3.5, "Over")
    assert 4.7 < hxg + axg < 4.85, hxg + axg
    assert 0.69 < o35 < 0.71, o35
    assert abs(line_chance(2.0, 2.5, "Over") + line_chance(2.0, 2.5, "Under") - 1) < 1e-9
    teams = load_teams(os.path.join(HERE, "teams.csv"))
    assert find_team("Feyenoord", teams) and find_team("feyenord", teams)
    print(f"Self-test passed: Feyenoord v Excelsior xG {hxg:.2f}-{axg:.2f}, Over 3.5 {o35:.0%}. "
          f"{len(teams)} teams loaded.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Read-only Betfair goals value scanner")
    ap.add_argument("--hours", type=int, default=24, help="look this many hours ahead (default 24)")
    ap.add_argument("--selftest", action="store_true", help="check the model maths without logging in")
    ap.add_argument("--setup-key", action="store_true", help="fetch your delayed app key and save it to config.ini")
    ap.add_argument("--likely", action="store_true",
                    help="ignore value: list the games most likely to go Over 3.5 / 4.5 / 5.5")
    ap.add_argument("--weekend", action="store_true",
                    help="with --likely: only the coming Saturday and Sunday (ignores --hours)")
    ap.add_argument("--top", type=int, default=20, help="how many games --likely lists (default 20)")
    args = ap.parse_args()
    if args.likely or args.weekend:
        if args.weekend:
            start, hrs = next_weekend()
            print(f"Weekend scan: {start:%a %d %b %H:%M} to Sunday midnight ({hrs} hours).")
            likely(load_config(), hrs, args.top, start)
        else:
            likely(load_config(), args.hours, args.top)
    elif args.selftest:
        selftest()
    elif args.setup_key:
        setup_app_key(load_config())
    else:
        scan(load_config(), args.hours)
