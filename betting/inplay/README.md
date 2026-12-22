# In-play goals check

Runs in the Claude cloud session (no laptop needed). Data: API-Football Pro (key held in the
session's network settings, never in this repo).

- `python betting/inplay/inplay.py` – **the 15:20 view**: top 3 Over 3.5 games judged only on the
  play so far (xG and shots, pulled toward a typical game in that league - no team history), each
  with the live price and whether our chance is better than it. Logged like the full view.
- `--full` – live Premier League, Championship, League One, League Two and
  Scottish Premiership games: score, xG, shots on target, corners, live Over 2.5/3.5/4.5 prices,
  our chance for each line, and up to 3 flagged test picks. Every line is appended to `log.csv`.
- `--settle` – fills in final scores for logged lines.
- `--report` – flagged picks v everything else: win rate v the prices' chance, level-stakes profit.

A line is flagged when our chance x price >= 1.10 at a price of 1.30–6.0. **This is an untested
idea.** Treat flagged picks as paper bets until the report shows them beating their prices over
enough games (aim for 50+ flagged lines).
