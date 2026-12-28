"""Weekly goals picks tracker: our top 3 + your feel picks, one single each and one small acca.

    python betting/tracker/goals.py add 2026-12-29 "Middlesbrough v Bolton" --source model --pred 3-2 --chance 0.61
    python betting/tracker/goals.py add 2026-12-29 "Tottenham v Brighton" --source feel
    python betting/tracker/goals.py price 2026-12-29 "Tottenham" 2.10      # the price you actually got
    python betting/tracker/goals.py settle                                # fills in goals from API-Football
    python betting/tracker/goals.py report                                # running record

Picks are made WITHOUT looking at prices. A reference price (best available when logged) is stored
so we can compare it with the price you got, but it plays no part in choosing.
Default bet: Over 2.5 goals, EUR10 single per pick, plus one EUR5 acca of all the round's picks.
"""
import argparse
import csv
import datetime as dt
import os
import sys
from math import prod

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "inplay"))
from inplay import get  # noqa: E402
from prematch import LEAGUES  # noqa: E402

LOG = os.path.join(HERE, "goals_picks.csv")
FIELDS = ["round", "fixture_id", "kickoff", "match", "league", "source", "line", "our_chance", "predicted",
          "ref_price", "price_taken", "single_stake", "acca_stake", "home_goals", "away_goals", "total_goals", "won"]
SINGLE, ACCA = 10.0, 5.0


def load():
    return list(csv.DictReader(open(LOG))) if os.path.exists(LOG) else []


def save(rows):
    with open(LOG, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)


def find_fixture(date, text):
    text = text.lower()
    for lid in LEAGUES:
        for f in get("fixtures", league=lid, season=2026, date=date):
            name = f"{f['teams']['home']['name']} v {f['teams']['away']['name']}"
            if all(part.strip() in name.lower() for part in text.split(" v ")):
                return f, name
    sys.exit(f"No fixture on {date} matching '{text}' in our leagues.")


def best_over(fid, line):
    best = 0
    for o in get("odds", fixture=fid, bet=5):
        for b in o["bookmakers"]:
            for bet in b["bets"]:
                for v in bet["values"]:
                    if v["value"] == f"Over {line}":
                        best = max(best, float(v["odd"]))
    return best or ""


def add(a):
    rows = load()
    f, name = find_fixture(a.date, a.match)
    if any(r["fixture_id"] == str(f["fixture"]["id"]) and r["line"] == str(a.line) for r in rows):
        sys.exit(f"{name} Over {a.line} is already logged.")
    rows.append({"round": a.date, "fixture_id": f["fixture"]["id"], "kickoff": f["fixture"]["date"][:16],
                 "match": name, "league": f["league"]["name"], "source": a.source, "line": a.line,
                 "our_chance": a.chance or "", "predicted": a.pred or "",
                 "ref_price": best_over(f["fixture"]["id"], a.line), "price_taken": "",
                 "single_stake": SINGLE, "acca_stake": ACCA, "home_goals": "", "away_goals": "",
                 "total_goals": "", "won": ""})
    save(rows)
    print(f"Logged {name} Over {a.line} ({a.source}), reference price {rows[-1]['ref_price']}")


def set_price(a):
    rows = load()
    hits = [r for r in rows if r["round"] == a.round and a.match.lower() in r["match"].lower()]
    if len(hits) != 1:
        sys.exit(f"{len(hits)} picks match '{a.match}' in round {a.round}.")
    hits[0]["price_taken"] = a.price
    save(rows)
    print(f"{hits[0]['match']}: price taken {a.price}")


def settle(_=None):
    rows = load()
    todo = sorted({r["fixture_id"] for r in rows if r["total_goals"] == ""})
    done = {}
    for i in range(0, len(todo), 20):
        for f in get("fixtures", ids="-".join(todo[i:i + 20])):
            if f["fixture"]["status"]["short"] in ("FT", "AET", "PEN"):
                ft = f["score"]["fulltime"]  # 90 minutes, which is what goals bets settle on
                done[str(f["fixture"]["id"])] = (ft["home"], ft["away"])
    for r in rows:
        if r["total_goals"] == "" and r["fixture_id"] in done:
            h, aw = done[r["fixture_id"]]
            r.update(home_goals=h, away_goals=aw, total_goals=h + aw, won=int(h + aw > float(r["line"])))
    save(rows)
    print(f"Settled {len(done)} games.")
    report()


def price_of(r):
    return float(r["price_taken"] or r["ref_price"] or 0)


def report(_=None):
    rows = load()
    if not rows:
        print("No picks yet.")
        return
    tot = {"model": [0, 0, 0, 0], "feel": [0, 0, 0, 0]}   # picks, won, staked, returned
    acca_staked = acca_ret = 0
    for rnd in sorted({r["round"] for r in rows}):
        picks = [r for r in rows if r["round"] == rnd]
        print(f"\n=== {rnd}")
        for r in picks:
            p = price_of(r)
            res = "pending" if r["won"] == "" else (f"{r['total_goals']} goals ({r['home_goals']}-{r['away_goals']}) "
                                                     + ("WON" if r["won"] == "1" else "lost"))
            taken = f"took {r['price_taken']}" if r["price_taken"] else f"ref {r['ref_price']}"
            print(f"  [{r['source']:<5}] {r['match']:<38} O{r['line']} {taken:<10} pred {r['predicted'] or '-':<4} {res}")
            if r["won"] != "":
                t = tot[r["source"]]
                t[0] += 1
                t[1] += r["won"] == "1"
                t[2] += float(r["single_stake"])
                t[3] += float(r["single_stake"]) * p if r["won"] == "1" else 0
        settled = all(r["won"] != "" for r in picks)
        odds = prod(price_of(r) for r in picks)
        stake = float(picks[0]["acca_stake"])
        if settled:
            win = all(r["won"] == "1" for r in picks)
            acca_staked += stake
            acca_ret += stake * odds if win else 0
            print(f"  ACCA ({len(picks)} legs) @ {odds:.2f}: {'WON EUR%.2f' % (stake * odds) if win else 'lost'}")
        else:
            print(f"  ACCA ({len(picks)} legs) @ {odds:.2f}: pending")
    print("\n=== RUNNING TOTAL (singles)")
    for src, (n, w, s, ret) in tot.items():
        if n:
            print(f"  {src:<5}: {w}/{n} won ({w / n:.0%}), staked EUR{s:.0f}, returned EUR{ret:.2f}, profit EUR{ret - s:+.2f}")
    if acca_staked:
        print(f"  accas: staked EUR{acca_staked:.0f}, returned EUR{acca_ret:.2f}, profit EUR{acca_ret - acca_staked:+.2f}")
    goals = [int(r["total_goals"]) for r in rows if r["total_goals"] != ""]
    if goals:
        print(f"  goals per picked game: {sum(goals) / len(goals):.2f} (a typical game here has about 2.7)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("add")
    p.add_argument("date")
    p.add_argument("match", help='"Home v Away" (part of each name is enough)')
    p.add_argument("--source", choices=["model", "feel"], default="model")
    p.add_argument("--line", type=float, default=2.5)
    p.add_argument("--pred", default="")
    p.add_argument("--chance", type=float)
    p.set_defaults(fn=add)
    p = sub.add_parser("price")
    p.add_argument("round")
    p.add_argument("match")
    p.add_argument("price", type=float)
    p.set_defaults(fn=set_price)
    sub.add_parser("settle").set_defaults(fn=settle)
    sub.add_parser("report").set_defaults(fn=report)
    a = ap.parse_args()
    a.fn(a)
