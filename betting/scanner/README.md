# Betfair goals scanner (read-only)

Pulls Betfair Exchange Over/Under 2.5 / 3.5 / 4.5 prices for the next 24 hours,
rates every line with our goals model, and prints the bets that pass the rules
(price ≥ 1.65, model chance × price ≥ 1.15 after commission). **It never places bets.**

## One-time setup on Windows (ThinkPad)

1. **Install Python**: download it from python.org (Windows installer). On the first
   installer screen, tick **"Add python.exe to PATH"**, then click Install.
2. **Get this folder onto the laptop**: download the repository from GitHub
   (Code → Download ZIP) and unzip it, then open the `betting\scanner` folder.
3. **Open PowerShell in that folder**: in File Explorer, click the address bar,
   type `powershell` and press Enter.
4. **Install the Betfair library**:
   ```
   pip install -r requirements.txt
   ```
5. **Create your settings file**: copy `config.example.ini` to `config.ini` and fill in
   your Betfair username and your **delayed** app key. Your password is not stored;
   the scanner asks for it each run. `config.ini` is never uploaded to GitHub.
   If you don't have the key (or the Betfair Demo Tool won't work), run
   `python scan.py --setup-key`: it logs in, fetches your delayed key and saves it for you.
6. **Check the model works** (no login needed):
   ```
   python scan.py --selftest
   ```

## Every day

**Double-click `run_scan.bat`** in this folder. It asks for your Betfair password,
runs the scan and waits until you press a key. (Tip: right-click it → Send to → Desktop (create shortcut).)

**Double-click `update_scanner.bat`** whenever Claude says the scanner or team data has been updated.
It downloads the latest `scan.py`, `teams.csv` and `run_scan.bat`; your `config.ini` is not touched.

Or from PowerShell in this folder:

```
python scan.py              # next 24 hours
python scan.py --hours 48   # next 48 hours
python scan.py --weekend --top 30            # coming Saturday + Sunday only, every over bet rated 1-10
python scan.py --likely --hours 14 --top 30   # same list for the next 14 hours
```

### Most-likely mode (`--likely`)

This ignores value. It rates **every** game Betfair prices, including the leagues the team model
doesn't cover. Women's and youth games are left out, and so are broken markets with one-sided or
stale prices. Games are ranked by their chance of Over 3.5.

- **Chance**: the margin-free Betfair Over/Under price. Where both teams are in `teams.csv` or
  `teams_cl.csv`, it is blended 30% model, 70% market.
- **Rating /10**: Over 3.5 chance × 10, plus 1. Adjustments: +0.5 if model and market agree within
  10 points; −1 if they differ by more than 20; −0.5 if market only (no team data); −1 for
  European games (overs won 3 of 9 in the review); −0.5 for small markets (under €1,000 matched).
- **Fair**: the price the chance is worth. A bookmaker price above fair is a bonus.
- **Shots** column: the goals the last 5 games' shots on target point to (both teams, converted
  with the league's goals per shot on target). Information only: a backtest of 2,238 games this
  season found the bookmakers already price shots in, so it does not change the rating
  (`shots_per_goal = 0` in config). `teams.csv` now also covers League One, League Two, the
  National League and the Scottish Championship; rebuild it with `tools/build_teams.py`.
- Over 4.5 and Over 5.5 chances are shown too, with top-5 lists for each. All games go to
  `output/likely_*.csv`.

The output lists, best first:
- **Bets that pass the rules**, with price, money available, model chance vs market chance,
  and a **GAP warning** (use half stake) when the model and market disagree by more than 15 points.
- **Near-misses**, with the price to request.
- **Games not rated**, because a team is missing from `teams.csv` or the teams are in
  different leagues (e.g. Champions League). Rate those manually.

A full CSV of every line is saved in the `output` folder.

## Keeping the model's data current

`teams.csv` holds each team's games played, goals for and goals against. The model is only
as good as this file, so update it weekly (or ask Claude to). Team names must match
Betfair's spelling (e.g. `Man City`, `Paris St-G`, `Dundee Utd`); close spellings are matched
automatically. Mark a row `estimated = yes` when a number is a guess.

## Settings (`config.ini`, `[rules]`)

| Setting | Default | Meaning |
|---|---|---|
| min_price | 1.65 | Never bet below this price |
| value_threshold | 1.15 | Model chance × price (after commission) must reach this |
| commission | 0.05 | Betfair commission on winnings |
| gap_warning_points | 15 | Flag half stake when model and market differ by more than this |
| shrink | 0.75 | How much to trust each team's own numbers vs the league average (lower = more cautious) |
| home_advantage | 1.10 | Home team boost |
| max_price | 4.0 | Ignore passes above this price (long shots went 0 from 12 in the review) |
| max_gap_points | 20 | Ignore passes where model and market disagree by more than this |
| strong_game_over25 | 0.65 | Overs only in games with at least this blended chance of 3+ goals |
| allow_unders | no | Model unders hit 29% in the review, so they are off by default |
| allow_european_overs | no | European overs hit 33%, so they are off by default |

These five come from the 20 Nov - 9 Dec tips review (`betting/review`). You don't need to add them to
`config.ini`: the defaults above apply. Bets that pass on value but break one of these rules are listed
separately as "blocked by the review rules", for study. If Over 2.5 and Over 3.5 both pass in the same
game, only Over 3.5 is kept. The final check is still yours: team news, and only bets you'd rate 6.5/10 or better.

## Troubleshooting

- **Login fails with "CERT_AUTH_REQUIRED" or similar**: Betfair wants certificate login.
  Follow Betfair's "Non-Interactive (bot) login" guide, put the two certificate files in a
  folder, and set `certs_folder` in `config.ini`.
- **Prices look a few seconds old**: normal with the free delayed key.
