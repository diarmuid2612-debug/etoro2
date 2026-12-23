"""Pre-match goals ratings from the cloud (no laptop, no Betfair login).

    python betting/inplay/prematch.py 2026-12-26            # UK leagues on that date
    python betting/inplay/prematch.py 2026-12-26 --top 25

Market chance for each Over line = bookmaker Over/Under prices with the margin removed
(Pinnacle when it prices the game, as the sharpest book; otherwise the average of all books).
Where both teams are in betting/scanner/teams.csv it is blended 30% team model / 70% market,
as in the scanner. Rating /10 = Over 3.5 chance x 10 + 1, +0.5 if model and market agree within
10 points, -1 if more than 20 apart, -0.5 if market only. "Best" = the best Over price on offer.
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "scanner"))
import scan  # noqa: E402
from inplay import get  # noqa: E402

LEAGUES = {39: "Premier League", 40: "Championship", 41: "League One", 42: "League Two",
           43: "National League", 179: "Scottish Premiership", 180: "Scottish Championship",
           183: "Scottish League One", 184: "Scottish League Two",
           50: "National League North", 51: "National League South", 408: "NIFL Premiership"}
LINES = (2.5, 3.5, 4.5)


def market_chances(bookmakers):
    per_line, best = {}, {}
    pinnacle = {}
    for b in bookmakers:
        for bet in b["bets"]:
            if bet["name"] != "Goals Over/Under":
                continue
            prices = {v["value"]: float(v["odd"]) for v in bet["values"]}
            for line in LINES:
                o, u = prices.get(f"Over {line}"), prices.get(f"Under {line}")
                if not o or not u or o <= 1 or u <= 1:
                    continue
                ch = (1 / o) / (1 / o + 1 / u)
                per_line.setdefault(line, []).append(ch)
                best[line] = max(best.get(line, 0), o)
                if b["name"] == "Pinnacle":
                    pinnacle[line] = ch
    chances = {l: pinnacle.get(l, sum(v) / len(v)) for l, v in per_line.items()}
    return chances, best, bool(pinnacle)


def main(date, top):
    teams = scan.load_teams(os.path.join(HERE, "..", "scanner", "teams.csv"))
    rows = []
    for lid, lname in LEAGUES.items():
        fixtures = {f["fixture"]["id"]: f for f in get("fixtures", league=lid, season=2026, date=date)}
        if not fixtures:
            continue
        odds, page = [], 1
        while True:
            # paging is only reported inside the full payload; loop until a page comes back short
            resp = get("odds", league=lid, season=2026, date=date, bet=5, page=page)
            odds += resp
            if len(resp) < 10:
                break
            page += 1
        by_fixture = {o["fixture"]["id"]: o for o in odds}
        for fid, f in fixtures.items():
            home, away = f["teams"]["home"]["name"], f["teams"]["away"]["name"]
            o = by_fixture.get(fid)
            if not o:
                rows.append({"kick": f["fixture"]["date"][11:16], "match": f"{home} v {away}", "league": lname,
                             "missing": True})
                continue
            market, best, pin = market_chances(o["bookmakers"])
            if 3.5 not in market:
                continue
            hk, ak = scan.find_team(home, teams), scan.find_team(away, teams)
            model = None
            if hk and ak and hk != ak and teams[hk]["league"] == teams[ak]["league"]:
                h, a = teams[hk], teams[ak]
                hx, ax = scan.expected_goals((h["played"], h["gf"], h["ga"]), (a["played"], a["gf"], a["ga"]),
                                             h["league_avg"], 0.75, 1.10)
                model = {l: scan.poisson_at_least(hx + ax, int(l + 0.5)) for l in LINES}
            chance = {l: (market[l] if model is None else 0.3 * model[l] + 0.7 * market[l])
                      for l in LINES if l in market}
            gap = None if model is None else (model[3.5] - market[3.5]) * 100
            r, note = chance[3.5] * 10 + 1, []
            if model is None:
                r -= 0.5; note.append("market only")
            elif abs(gap) <= 10:
                r += 0.5; note.append("model agrees")
            elif abs(gap) > 20:
                r -= 1; note.append(f"model {gap:+.0f}pts off")
            rows.append({"kick": f["fixture"]["date"][11:16], "match": f"{home} v {away}", "league": lname,
                         "rating": max(1.0, min(10.0, r)), "chance": chance, "best": best, "model": model,
                         "market": market, "note": ", ".join(note), "pin": pin, "missing": False})
    rated = sorted([r for r in rows if not r["missing"]], key=lambda r: (r["rating"], r["chance"][3.5]), reverse=True)
    print(f"PRE-MATCH OVER 3.5 RATINGS  {date}  ({len(rated)} games rated)\n")
    for i, r in enumerate(rated[:top], 1):
        c, b = r["chance"], r["best"]
        line = f"{i:>2}. {r['rating']:.1f}  {r['kick']}  {r['match']}  [{r['league']}]"
        o35 = f"O3.5 {c[3.5]:.0%} fair {1 / c[3.5]:.2f} best {b.get(3.5, 0):.2f}"
        o25 = f"O2.5 {c[2.5]:.0%} best {b.get(2.5, 0):.2f}" if 2.5 in c else ""
        o45 = f"O4.5 {c[4.5]:.0%} best {b.get(4.5, 0):.2f}" if 4.5 in c else ""
        print(line)
        print(f"     {o35} | {o25} | {o45} | {r['note']}")
    missing = [r for r in rows if r["missing"]]
    if missing:
        print(f"\nNo odds yet for {len(missing)}: " + "; ".join(f"{r['match']} [{r['league']}]" for r in missing))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("date")
    ap.add_argument("--top", type=int, default=30)
    a = ap.parse_args()
    main(a.date, a.top)
