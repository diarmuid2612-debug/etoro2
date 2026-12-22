"""Rebuild teams.csv from football-data.co.uk results files.

Usage:  python tools/build_teams.py <folder with E0.csv, E1.csv, ...> teams.csv
Files:  https://football-data.co.uk/mmz4281/2627/<code>.csv

Besides season goals, each team gets its last-5-games shots on target (for and against)
and its last-5 goals, plus the league's goals per shot on target. scan.py --likely uses
these for the shots check.
"""
import csv, sys, os, datetime

LEAGUES = {"E0": "Premier League", "E1": "Championship", "E2": "League One", "E3": "League Two",
           "EC": "National League", "D1": "Bundesliga", "I1": "Serie A", "SP1": "La Liga",
           "F1": "Ligue 1", "N1": "Eredivisie", "SC0": "Scottish Premiership",
           "SC1": "Scottish Championship"}
# football-data name -> [Betfair name, other spellings...]
ALIAS = {"Man United": ["Man Utd", "Manchester United"], "Man City": ["Man City", "Manchester City"],
 "Nott'm Forest": ["Nottm Forest", "Nottingham Forest"], "Sheffield United": ["Sheff Utd", "Sheffield Utd"],
 "Sheffield Weds": ["Sheff Wed", "Sheffield Wednesday"], "Milton Keynes Dons": ["MK Dons"],
 "Peterboro": ["Peterborough"], "Oxford": ["Oxford Utd", "Oxford United"], "Bristol Rvs": ["Bristol Rovers"],
 "Crawley Town": ["Crawley"], "Fleetwood Town": ["Fleetwood"], "Inverness C": ["Inverness CT", "Inverness"],
 "Raith Rvs": ["Raith", "Raith Rovers"], "Morton": ["Greenock Morton", "Morton"], "Partick": ["Partick Thistle", "Partick"],
 "Fylde": ["AFC Fylde", "Fylde"], "Boston Utd": ["Boston Utd", "Boston United"],
 "Paris SG": ["Paris St-G", "PSG", "Paris Saint Germain"], "Ath Bilbao": ["Athletic Bilbao"],
 "Ath Madrid": ["Atletico Madrid"], "Sociedad": ["Real Sociedad"], "Celta": ["Celta Vigo"],
 "Espanol": ["Espanyol"], "Vallecano": ["Rayo Vallecano"], "La Coruna": ["Deportivo", "Deportivo La Coruna"],
 "Santander": ["Racing Santander"], "Ein Frankfurt": ["Eintracht Frankfurt"],
 "M'gladbach": ["Mgladbach", "Monchengladbach", "Borussia Monchengladbach"], "FC Koln": ["FC Koln", "1. FC Koln"],
 "Hamburg": ["Hamburger SV"], "Milan": ["AC Milan"], "Dundee United": ["Dundee Utd"],
 "Nijmegen": ["NEC", "NEC Nijmegen"], "PSV Eindhoven": ["PSV"], "For Sittard": ["Fortuna Sittard"],
 "Den Haag": ["ADO Den Haag"], "AZ Alkmaar": ["AZ Alkmaar", "AZ"], "Zwolle": ["PEC Zwolle"],
 "Bayern Munich": ["Bayern Munich", "Bayern Munchen"], "Schalke 04": ["Schalke 04", "Schalke"],
 "Werder Bremen": ["Werder Bremen"]}
HEADER = ["team", "league", "played", "goals_for", "goals_against", "league_avg_goals_per_team", "estimated",
          "as_of", "sot_for_last5", "sot_against_last5", "goals_for_last5", "goals_against_last5",
          "league_goals_per_sot"]


def num(x):
    try:
        return int(float(x))
    except (TypeError, ValueError):
        return None


cur, out = sys.argv[1], sys.argv[2]
rows = []
for code, lg in LEAGUES.items():
    path = os.path.join(cur, code + ".csv")
    if not os.path.exists(path):
        print("missing", path)
        continue
    st, games_by_team, goals, games, sot_total, sot_goals, last = {}, {}, 0, 0, 0, 0, None
    for r in csv.DictReader(open(path, encoding="utf-8-sig", errors="ignore")):
        hg, ag = num(r.get("FTHG")), num(r.get("FTAG"))
        if not r.get("HomeTeam") or hg is None or ag is None:
            continue
        h, a = r["HomeTeam"], r["AwayTeam"]
        d = datetime.datetime.strptime(r["Date"], "%d/%m/%Y").date()
        hst, ast = num(r.get("HST")), num(r.get("AST"))
        for t, f, g, sf, sa in ((h, hg, ag, hst, ast), (a, ag, hg, ast, hst)):
            s = st.setdefault(t, [0, 0, 0]); s[0] += 1; s[1] += f; s[2] += g
            games_by_team.setdefault(t, []).append((d, f, g, sf, sa))
        goals += hg + ag; games += 1
        if hst is not None and ast is not None:
            sot_total += hst + ast; sot_goals += hg + ag
        last = max(last or d, d)
    avg = round(goals / (2 * games), 2)
    conv = round(sot_goals / sot_total, 3) if sot_total else ""
    for t in sorted(st):
        recent = [g for g in sorted(games_by_team[t], key=lambda x: x[0]) if g[3] is not None and g[4] is not None][-5:]
        shots = ["", "", "", ""]
        if len(recent) == 5:
            shots = [round(sum(g[3] for g in recent) / 5, 1), round(sum(g[4] for g in recent) / 5, 1),
                     sum(g[1] for g in recent), sum(g[2] for g in recent)]
        for name in dict.fromkeys([t] + ALIAS.get(t, [])):  # keep football-data's own name too
            rows.append([name, lg, *st[t], avg, "", last.isoformat(), *shots, conv])
    print(f"{lg}: {len(st)} teams, {games} games, avg {avg}, goals per shot on target {conv}, as of {last}")
with open(out, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(HEADER); w.writerows(rows)
print(len(rows), "rows")
