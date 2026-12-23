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

## Saturday 3pm overs treble (`treble.py`)

Run at about 14:05, once the team sheets are out:

    python betting/inplay/treble.py 2026-12-26

Prices every 3pm game in the Premier League, EFL, National League (incl. North and South), Scottish leagues and NIFL Premiership, checks each
side's starting XI against its regulars (3+ starts in the last 5 league games), and picks:

* **Main** – Over 2.5 treble: the 3 games with the most goals expected on OUR numbers (season at venue, whole season, last 5, team news, your `--feel`). No prices in the pick.
* **Bigger payout** – the same for Over 3.5. (`--value` picks by edge over the price instead.)

A missing regular keeper (+8%) or defenders (+4% each) raise the opponent's expected goals; missing
regular forwards (−5% each) lower the team's own. These sizes are starting guesses: every treble is
logged to `treble_log.csv` with the team news, so `--settle` and `--report` show whether it works.
`--legs 4` builds a four-fold, `--no-news` skips the line-up check.

## In-play model (December 2026 change)

The live check now starts from the bookmakers' own pre-match expectation and only moves away from it
when the game's xG so far runs ahead of or behind that expectation (55.5% of goals come after
half-time, which is allowed for). The old version started from a league average and let 20 minutes of
play dominate, which left it 15–40 points below the market in every game of the 22 Dec trial.
Games before 15 minutes are no longer rated.
