# Weekly goals picks tracker

Each round: Claude's top 3 games for goals (picked on our numbers only, no prices) plus any of
Diarmuid's feel picks. One EUR10 Over 2.5 single on each, and one EUR5 acca of all the round's picks.

    python betting/tracker/goals.py add 2026-12-29 "Middlesbrough v Bolton" --source model --pred 3-2
    python betting/tracker/goals.py add 2026-12-29 "Tottenham v Brighton" --source feel
    python betting/tracker/goals.py price 2026-12-29 "Tottenham" 2.10   # price actually taken
    python betting/tracker/goals.py settle
    python betting/tracker/goals.py report

`goals_picks.csv` keeps every pick: reference price when logged, price taken, predicted score,
the exact final score and total goals (90 minutes), and won/lost. The report splits model and feel.
