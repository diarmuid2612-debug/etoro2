# Excess liquidity tracker

Weekly check (Fridays ~09:00 Irish) asked for on 26 Oct 2026, following Raoul Pal's
Macro Investing Tool (19 Oct 2026): "until the excess liquidity measure gets back above
zero, the curve steepens from the front end and the dollar heads back under 100, I don't
have the signal I want. So I hold what I have; I don't add."

## Method (an approximation of GMI's measure, not the same series)

- **Broad US liquidity proxy** = Fed total assets (FRED WALCL) − Treasury General Account
  (WTREGEN) − overnight reverse repo (RRPONTSYD) + commercial bank credit (TOTBKCR).
  GMI's narrow measure also adds bank-held securities.
- **Flow** = 6-month annualised % change of the proxy.
- **Excess liquidity** = flow − nominal GDP growth (latest year-on-year, FRED GDP).
  Above zero = "abundant" (money left over for risk assets); below zero = "scarce".
- GMI's published readings on 17–19 Oct 2026: broad −2.0, narrow −4.5 ("scarce" since
  August; nowcast staying there into October). Our proxy will not match exactly; watch its
  direction and the zero crossing, and record any newer GMI reading when shared.

## Confirming signals (Raoul's list)

| Signal | Bad | Good |
|---|---|---|
| Excess liquidity | below zero, falling | crosses above zero |
| Dollar (DXY, eToro USDOLLAR id 25) | above 102 | below 100 (200-day, channel break) |
| 2s10s yield curve | flattening, below 35bp | back above 45bp, steepening from the front end |
| High-yield spread | rising towards 4% | falling back below ~3% |
| Global liquidity YoY | heading to 0% | holding above 5% |
| BTC spot ETF flows | weekly outflows | sustained inflows |
| Oil (WTI) | above $100 | falling back (Iran deal) |

Data: FRED, federalreserve.gov and api.coingecko.com were allowed in the environment on
26 Oct 2026 (coinmarketcap.com and farside.co.uk still fail). Script: `tools/liquidity_proxy.py`
(download the FRED CSVs for WALCL, WTREGEN, RRPONTSYD, TOTBKCR, GDP into a folder, then run
`python3 -I tools/liquidity_proxy.py <folder>`). Units: WALCL/WTREGEN $m, RRP and bank
credit $bn. Bank credit lags the Fed data by about a week. Nominal GDP YoY is quarterly
(latest Q2 2026: 6.31%).

Proxy history (excess = 6m annualised flow − nominal GDP YoY): +0.43 (22 Jul), +0.20
(29 Jul), −0.15 (5 Aug, first below zero, matching GMI's "scarce since August"), −1.00
(12 Aug), −2.19 (2 Sep), −2.46 (23 Sep), −2.91 (30 Sep), −2.99 (7 Oct, low), −2.78 (14 Oct),
−1.19 (21 Oct). YoY growth of the proxy: 3.6% (Aug) → 5.2% (Oct), close to GMI's 4.9%.

Morning chart (24 Nov 2026, account holder's request): `tools/liquidity_chart.sh <out dir>` downloads the
FRED series and renders a 4-panel PNG (proxy + BTC, excess liquidity, 2s10s + HY spread, broad dollar
DTWEXBGS, which is not DXY). Scheduled weekdays 07:55 Irish.

## Log

| Week of | Excess liq. (ours) | GMI reading | DXY | 2s10s | HY spread | BTC ETF flows | Oil | Verdict |
|---|---|---|---|---|---|---|---|---|
| 19 Oct 2026 (baseline, Raoul) | – | broad −2.0 / narrow −4.5 | 101.8 | 35bp | 3.23% | −$230m | ~$97 | Scarce; hold, don't add |
| 21 Oct 2026 (FRED, first proxy) | −1.19pp (from −2.99 on 7 Oct) | – | 101.5 (26 Oct) | 31bp (23 Oct) | 3.40% (22 Oct) | not fetched | not fetched | Still scarce but improving; curve and HY spread worse; dollar just under 102 |
| 30 Oct 2026 (FRED, H.4.1 of 28 Oct) | −1.39pp (21 Oct revised to −0.75; low −2.55 on 7 Oct) | – | 101.4 | 37bp (29 Oct) | 3.14% (28 Oct) | not found this week | oil ~102 | Still below zero; credit healthy, curve slowly steepening, dollar soft. Binance $6.3bn hack 29–30 Oct hit crypto sentiment. Not the turn yet |
| 6 Nov 2026 (FRED, H.4.1 of 4 Nov) | **−2.11pp** (28 Oct −1.23, 21 Oct −0.59; low −2.63 on 7 Oct); bank credit only to 21 Oct | – | 101.6 (dipped to 100.86 on 4–5 Nov, closed back above the 101.10 floor) | 38bp (5 Nov) | 3.32% (4 Nov) | not fetched | ~95 | Worse again: the 6-month growth rate slowed. Post-election reversal 5 Nov (Nasdaq −4–5%, chips −11%, ~$560m crypto longs liquidated). BTC ~75,600. Not the turn |
| 13 Nov 2026 (FRED, H.4.1 of 11 Nov) | **−2.35pp** (4 Nov −2.03; low −2.63 on 7 Oct); bank credit only to 28 Oct | – | **102.84** (above 102: the analysts' 'wrong' signal) | 24bp (12 Nov, flatter) | 3.30% (11 Nov, improving) | not found (search returned nothing after Sept) | 88.1 | Still re-tightening. Turn checklist **0 of 5** (FCI not available to us): DXY 102.84; 2-year 4.73 vs fed funds 3.88 = **+85bp** and rising (Dec hike ~77–81% priced, 8 Nov readings); 2s10s 24bp flatter; excess liquidity falling. Only positive: net Fed liquidity (WALCL − TGA − RRP) up ~$53bn on the week (TGA drawdown) and HY spread tight. BTC weekly low **67,555** (below Coutts' 70,000 'doubt the July low' line; regime filter 72,049 lost), now 68,742; part 1 (72,381) about −$15; part-2 order 1640672212 (65,000, 1x) pending. Part 3 not triggered. |

### 29 Oct 2026 (post-Fed check)
- Fed 28 Oct: hold at 3.75–4.00%, 10–2 (Cook, Hammack for a hike); Warsh hinted at a December hike, no forward guidance.
- Q3 GDP advance 3.4% annualised (vs ~3.2% expected); September PCE 3.6% y/y, core 3.1% (in line). A December hike is still on the table.
- DXY 101.9 (between 100 and 102, no break). 2s10s 38bp (28 Oct, up from 29; still under 45). HY spread 3.18% (27 Oct, tighter than the 3.23% baseline). Oil 99.9, back under $100. BTC ETF flows for this week not found (latest seen: +$527m on 19 Oct; October roughly flat to negative).
- Verdict: no liquidity turn yet. Mixed: credit fine, curve steepening slowly, the dollar is flat and a hawkish Fed is a headwind.

### 3 Nov 2026 (interim check, account holder asked)
- No new Fed balance-sheet data since 28 Oct (next H.4.1 on Thu 5 Nov). Proxy for 28 Oct now
  **−1.23pp** (bank credit to 21 Oct revised in); 21 Oct −0.59, low −2.63 on 7 Oct. Still below zero.
- 2s10s 32bp (2 Nov, flatter than 37); HY spread **3.43%** (2 Nov, wider than 3.14 on 28 Oct:
  some risk-off after the chip sell-off and the Binance hack); DXY 101.35, testing the 101.10
  range floor. RRP ~0. Verdict: no turn; credit slightly worse, dollar softer.

## Raoul Pal "Macro Investing Tool" 2 Nov 2026: the turn checklist

Account holder shared the report on 9 Nov. Raoul: the weakness is liquidity, not AI (none of the
hyperscalers cut 2027 capex). "So I hold, and I don't add yet." Expected sequence: a base first,
then a rally as the ISM falls. Lead from financial conditions to liquidity is ~30 days now;
liquidity leads the Nasdaq/Bitcoin by ~a quarter.

His readings (2 Nov): real-time FCI (3m) low 53.4 on 14 Oct, 54.2 on 2 Nov (a higher low, just
turning; the 3-month change crosses zero ~January if conditions hold). Excess liquidity index
−0.5σ; October nowcast −2.4 broad, −5.5 narrow. US broad liquidity $25.76tn, +5.4% y/y but only
+0.6% over 3 months; narrow $11.53tn, −1.1% over 3 months. Global liquidity +6.6% y/y. S&P
speculators net short −6.9% of open interest (washed out). Since 2011, 7 conditions turns: Nasdaq
higher 6 months later in 5 (median ~+12%); the 2 failures (2011, 2018) re-tightened.

**Turn checklist (track weekly):**

| Signal | Needed | 2 Nov (Raoul) | 6–9 Nov (ours) |
|---|---|---|---|
| Dollar (DXY) | under 100 | 101.87 | 101.6 |
| 2-year minus fed funds | falling toward 0 (hikes priced out) | 4.59 − 3.88 = +71bp; Dec hike ~83% | 4.46 − 3.88 = **+58bp** (5 Nov) |
| 2s10s | steepening from the front end | 38bp | 38bp |
| Real-time FCI (3m) | keeps rising | 54.2, higher low | not available to us |
| Excess liquidity | turning up | −2.4 broad nowcast | −2.11 (our proxy, 4 Nov) |

**Where he is wrong (2018 path):** the Fed hikes in December (FOMC 9–10 Dec), the dollar breaks
back above 102, the 2-year pushes higher. Then conditions re-tighten and the base takes longer.

## Jamie Coutts "Alpha Crypto Pulse" 11 Nov 2026 (shared by the account holder)

- More cautious: margin-debt velocity confirmed a rollover in Sept (past confirmations: median
  S&P 500 fall 12% within a year, 21% within two). Took profit on a position +100%; holding more
  cash. Base case: the liquidity trough resolves late Q1 2027.
- BTC levels: market regime filter **72,049**, 10-month average 72,470, 300-day average 73,390
  (all within ~4% of price). Below **70,000** with a weekly Trend Chameleon reversal and the
  filter turning down = doubt the July low. Below **60,000** = likely capitulation low (liquidity
  response closer). Above **86,000** (Sept high) with the filter holding = bull cycle confirmed.
- Cost bases: short-term holders ~75,600, ETF buyers ~84,500, realized price ~54,000.
- Gauges: valuation fair and turning up, trend "uptrend, momentum lost" (one step from a
  downtrend), derivatives neutral; a derivatives washout would be the strongest buy signal.
- Warning light: USD stablecoin supply $293B, −6% in 30 days (fastest since Terra, May 2022).
- Liquidity-response checklist (his): MOVE, 10y yield, inflation expectations and stress index
  moving the right way; the dollar (101.7) and repo stress are the holdouts.
- Altcoins: only ~2.5% of the top 50 in a Trend Chameleon uptrend; he only holds alts when BTC is
  above the regime filter and the alt's own trend is up.

### 12 Nov 2026 (interim, account holder asked) — turn checklist 0–1 of 5
- Excess liquidity **−2.03pp** (4 Nov; next Fed H.4.1 tonight). DXY **102.84**, broke back above
  102 (Raoul's and Coutts' "where I'm wrong" signal). 2-year 4.56 vs fed funds 3.88 = **+68bp**
  (worse than +58). 2s10s **25bp** (flatter, worse). HY spread 3.30% (slightly better).
  BTC ~71,300, below Coutts' 72,049 regime filter. Verdict: re-tightening, the 2018-style risk.

### 20 Nov 2026 (weekly) — turn checklist 0 of 5
- Excess liquidity **−2.50pp** (18 Nov; proxy 25,908bn, YoY 5.60%, 6m ann 3.37% vs nominal GDP 5.87%):
  worse than −1.88 a week ago and −1.55 the week before. Not turning up.
- DXY (eToro USDOLLAR) **103.53**, near its high (103.6), above 102 and far from 100. 2-year 4.80 vs
  fed funds 3.88 = **+92bp** (was +98; still pricing hikes). 2s10s **28bp** (flat; 27–30, no front-end
  steepening). HY spread **3.47%** (widening from 3.23–3.34, still under 4%). FCI: not available.
  BTC ETF flows and Dec FOMC odds: not fetched this week.
- BTC **61,846**: ~8% under the 200-week average (~67,500), under Coutts' 72,049 filter and the 80,300
  trigger, and just through the 15 Nov swing low (61,979). Five 1x positions, $890.81 in, **−$95.16**.
  No BTC orders pending. Overnight 19–20 Nov risk-off: Nasdaq 26,199, gold −4.5% to 3,514.
- Verdict: liquidity still tightening, 0 of 5 green. No 'trend has turned' add.

### 27 Nov 2026 (weekly) — turn checklist 0 of 5 (one improving)
- Excess liquidity **−2.25pp** (18 Nov; proxy 25,958bn, YoY 5.80%, 6m ann 3.77%): worse than −1.62 on 11 Nov
  (revised; the 20 Nov reading of −2.50 used older bank-credit data). The Fed H.4.1 for 25 Nov is not on
  FRED yet (Thanksgiving delay), so this is a week old. Not turning up.
- DXY (eToro USDOLLAR) **103.47** (104.19 high on 23 Nov): above 102, far from 100. 2-year 4.63 vs fed funds
  3.88 = **+75bp** (from +92: improving, still far from 0). 2s10s **24bp** (flatter, 28 last week).
  HY spread **3.72%** (from 3.47%: widening, under 4%). FCI, BTC ETF flows, Dec FOMC odds: not fetched.
- BTC **61,688**: ~9% under the 200-week average (estimate ~67,700 from the 14 Nov ~67,300 + ~200/week; not
  recomputed), under 72,049 and 80,300. This week's low **57,210** wicked under Coutts' 58,562 June low
  (the weekly close on Sunday decides). Six 1x positions, $1,040.79 in, **−$91.09**. MIT 1650960500 ($99.50
  at 54,000) pending.
- Markets: a sharp risk-on reversal from 25 Nov evening (Nasdaq +5.6% from 24,974, gold and oil up); cause
  not checked.
- Verdict: liquidity still tightening (excess falling, dollar high, curve flat, credit widening); 0 of 5.
  No 'trend has turned' add.

### 29 Nov 2026 — first GMI readings via the Real Vision connector (free MCP, as of 29 Nov)
- Regime: environment risk-on, "Expansion · fading" (since 1 Oct); global liquidity rising (trend
  intact) but decelerating; financial conditions **red** since 25 Sep; rates: hikes priced; excess
  liquidity **scarce** since Feb 2025; clock "mid to late rise"; season Summer, cooling (inflation
  gauge Hot, "the top is forming"). Bank lending +7.7% YoY (the cycle-extension tell).
- Crypto: BTC $59,186 (28 Nov), 1.7σ under GMI fair value (~$141–143k). **Bitcoin Market Light red
  (cash/T-bills) since 13 Nov.** Crypto Liquidity Composite −0.57σ (22 Nov), flat over 3 months.
  Stablecoin 90-day supply change −6.07% (9th percentile of 5 years). Fear & Greed 11.
- Source: GMI, Real Vision — https://app.realvision.com/datacenter?topic=dashboards&subTopic=gmi&utm_source=realvision_mcp&utm_medium=ai_assistant&utm_campaign=free_mcp&utm_content=rv_macro_regime
- Use from now on: record the Market Light, the Crypto Liquidity Composite and the regime states in
  the weekly check alongside our FRED proxy. A green Market Light counts toward the turn.

### 4 Dec 2026 (weekly) — turn checklist 0 of 6
- Excess liquidity (ours) **−2.05pp** (2 Dec; proxy 25,922bn, YoY 5.77%, 6m ann 3.97%) vs −1.98 on 25 Nov: not turning up.
- DXY (eToro USDOLLAR) **104.84**, rising (103.47 last week): above 102. 2-year 4.86 vs fed funds 3.89 = **+97bp**
  (worse, from +75: more hikes priced). 2s10s **22bp** (flat). HY spread **3.48%** (from 3.72%: tighter, under 4%).
  BTC ETF flows and Dec FOMC (9–10 Dec) odds: not fetched. Reports on 3 Dec cite "rising rate hike bets" and
  negative ETF flows to open December.
- GMI, Real Vision (as of 3 Dec): no regime state changes. Environment risk-on "Expansion · fading"; liquidity rising
  (decelerating); financial conditions **red** (since 25 Sep); rates hikes priced; excess liquidity **scarce**; clock
  mid-to-late rise; season Summer, cooling, inflation gauge Hot. **Market Light red** (since 13 Nov). Crypto Liquidity
  Composite −0.62σ (29 Nov, falling); stablecoin 90-day supply −6.43% (8th pct). BTC −1.78σ under GMI fair value
  $143,569 (lowest in 5 years); cycle gauge −1.43σ; Mayer multiple 0.84.
- BTC **50,551** after a ~15% fall on 3 Dec (crypto-security / NSA-AI cryptography and quantum fears, >$2bn
  liquidations); this week's low **50,010** (new weekly swing low). ~25% under the 200-week average (estimate
  ~67,800: 14 Nov ~67,300 plus ~175/week as 2023 closes roll off; not recomputed in full). Under 72,049 (Coutts),
  58,562 (June low) and 80,300. This is the "break" zone (47,000–50,500) noted on 14 Nov, not a normal dip.
- BTC holdings: 7 positions at 1x, 0.017223 BTC, $1,139.29 in, avg 66,149, value $870.65, **−$268.64 (−23.6%)**.
  MIT 1650960500 ($99.50 at 54,000) FILLED 3 Dec at 53,886 (position 3653426283). No BTC orders pending;
  free cash $0.01.
- Checklist: DXY under 100 ✗; 2y−FF toward 0 ✗ (widening); 2s10s steepening ✗; financial conditions ✗ (red);
  excess liquidity turning up ✗; Market Light green ✗. **0 of 6.** No 'trend has turned' buy.
- Source: GMI, Real Vision — https://app.realvision.com/datacenter?topic=dashboards&subTopic=gmi&utm_source=realvision_mcp&utm_medium=ai_assistant&utm_campaign=free_mcp&utm_content=rv_macro_regime

### 6 Dec 2026 (interim, account holder asked) — still 0 of 6
- GMI, Real Vision (as of 6 Dec): **Market Light red** for the week of 4 Dec (since 13 Nov); regime unchanged (financial
  conditions red, excess liquidity scarce, rates hikes priced, liquidity rising but decelerating). Crypto Liquidity
  Composite −0.60σ (29 Nov, flat); stablecoin 90-day supply **−7.25%** (7th pct, falling).
- Payrolls (4 Dec) **−6K** vs +90K forecast (prior revised to 144K); ISM Services 55.8, ISM Manufacturing 55.4. A weak
  jobs print could cool hike pricing before the 9–10 Dec FOMC; not yet visible in the dollar (USDOLLAR 104.59, from 104.84).
- Ours: no new FRED data since 4 Dec (excess −2.05pp, 2 Dec).
- BTC fell through the 47,000–50,500 "break" zone: low **40,819** (5 Dec, 12:00 UTC), now ~44,770 (first time under
  45,000 since Feb 2024). Reported drivers: NSA/CISA post-quantum warnings, spot ETF outflows (−$716m on 3 Dec),
  ~$3.65bn liquidations. BTC holdings 0.017223 BTC, $1,139.29 in, value $771, **−$368 (−32%)**. No orders; cash $0.01.

### 11 Dec 2026 (weekly) — turn checklist 0 of 6 (one improving)
- Excess liquidity (ours) **−1.83pp** (9 Dec; proxy 26,072bn, YoY 5.97%, 6m ann 4.18%) vs −1.65 (2 Dec, revised up
  by the H.8 bank-credit update): not turning up; the 6-month growth rate keeps slowing.
- FOMC 9 Dec: **+25bp to 4.00–4.25%**, 12-0, projections point to more hikes in 2027. CPI (10 Dec) in line: headline
  3.7% YoY (−0.1% MoM, petrol −8.6%), core 2.9% YoY (+0.2% MoM; the YoY jump is mostly a base effect).
- DXY (eToro USDOLLAR) **104.75** (105.35 close 10 Dec): above 102. 2-year 4.78 vs fed funds ~4.13 after the hike
  = **~+65bp** (from +97: improving, as the hike caught up with the 2-year; still far from 0). 2s10s **15bp**
  (flatter: 22 → 18 → 14 → 15). HY spread **3.65%** (slowly widening, under 4%). BTC ETF flows and January hike odds:
  not fetched.
- GMI, Real Vision (as of 10 Dec): no regime state changes (financial conditions red; excess liquidity scarce;
  rates hikes priced; liquidity rising, decelerating; season Summer cooling, inflation gauge Hot). Market Light
  **red** (week of 4 Dec; this week's reading comes on today's Friday close). Crypto Liquidity Composite −0.68σ;
  stablecoin 90-day supply −6.25% (improving from −7.25%). BTC −2.14σ vs fair value $143,516; MVRV 0.91;
  Mayer 0.68; realized price $51,459 (falling).
- BTC **46,625**: weekly swing low 40,819 (5 Dec); under the realized price, 58,562, 72,049, 80,300; ~31% under
  the 200-week average (~68,000 est., not recomputed). This week's range 45,520–51,048 (bounce stalled at ~51k,
  just under the realized price). BTC 7 positions, $1,139.29 in, **−$336 (−29.5%)**; no pending orders; cash $0.01.
- Checklist: DXY <100 ✗; 2y−FF toward 0 ✗ (improving, +65bp); 2s10s steepening ✗; financial conditions ✗ (red);
  excess liquidity turning up ✗; Market Light green ✗. **0 of 6.** No 'trend has turned' buy.
- Source: GMI, Real Vision — https://app.realvision.com/datacenter?topic=dashboards&subTopic=gmi&utm_source=realvision_mcp&utm_medium=ai_assistant&utm_campaign=free_mcp&utm_content=rv_macro_regime

### 18 Dec 2026 (weekly) — turn checklist 0 of 6 (two improving)
- Excess liquidity (ours) **−1.44pp** (16 Dec; proxy 26,087bn, YoY 5.80%, 6m ann 4.58%) vs −1.83 (9 Dec): first
  improvement in weeks, still below 0. Not yet "turning up" (one week; needs a run of rises).
- Week of central banks: BoE **held** 4.00% (5–4, surprise; hike was ~80% priced); ECB +25bp to 2.75% (hints the
  cycle may be over); BoJ +25bp to 1.50% (7–2, no timetable for more). Fed January (26–27 Jan) hike odds **~80–83%**
  (Polymarket 82.5%, CME FedWatch 80–83%, 17 Dec), up from ~64% early Dec.
- DXY (eToro USDOLLAR) **105.74** (104.75 last week): rising, above 102. 2-year 4.71 vs fed funds 4.14 = **+57bp**
  (from +65: narrowing, still far from 0). 2s10s **18bp** (from 15; slightly steeper, not from the front end).
  HY spread **3.89%** (3.65 → 3.91 → 3.89: widening, just under 4%). BTC ETF weekly flows: not fetched.
- GMI, Real Vision (as of 18 Dec): no regime state changes (environment risk-on "Expansion · fading"; liquidity rising,
  decelerating; financial conditions **red** since 25 Sep; rates hikes priced; excess liquidity **scarce**; clock
  mid-to-late rise). Seasons: US Summer · cooling, tide rising but decelerating, inflation gauge Hot ("the top is
  forming"); 7 of 16 economies turning to Fall. **Market Light red** (week of 11 Dec, since 13 Nov; today's Friday
  close gives the next read). Crypto Liquidity Composite −0.68σ (13 Dec, falling); stablecoin 90-day supply −6.67%
  (8th pct). BTC −2.23σ vs GMI fair value $143,576 (lowest in 5 years); cycle gauge −2.09σ; Mayer 0.66; MVRV 0.90;
  realized price $49,996.
- BTC **44,713** (week range 42,451–48,001; last week's close 47,870). Weekly swing low 40,819 (5 Dec). Under the
  realized price ~50,000, 58,562 (June low), 72,049 (Coutts) and 80,300; ~34% under the 200-week average
  (~68,200, estimate: 11 Dec ~68,000 plus ~175/week; not recomputed in full).
- BTC holdings: 7 positions at 1x, 0.017223 BTC, $1,139.29 in, avg 66,149, value $770, **−$369 (−32.4%)**. No BTC
  orders pending; free cash $0.01.
- Checklist: DXY <100 ✗ (105.7, rising); 2y−FF toward 0 ✗ (improving, +57bp); 2s10s steepening from the front end ✗;
  financial conditions ✗ (GMI red); excess liquidity turning up ✗ (first uptick, −1.44); Market Light green ✗.
  **0 of 6.** No 'trend has turned' buy.
- Source: GMI, Real Vision — https://app.realvision.com/datacenter?topic=dashboards&subTopic=gmi&utm_source=realvision_mcp&utm_medium=ai_assistant&utm_campaign=free_mcp&utm_content=rv_macro_regime

### 25 Dec 2026 (weekly) — turn checklist 0 of 6 (two improving, one worse)
- Excess liquidity (ours) **−0.98pp** (16 Dec data; proxy 26,150bn) vs −1.37 a week earlier (revised by the H.8 bank-credit
  update): second straight rise, closest to 0 since mid-October. The 23 Dec Fed (H.4.1) update was delayed by the holiday.
- PCE/GDP (23 Dec): core PCE Nov **3.4%** YoY (f 3.4%, prev 3.3%), Q3 GDP **4.3%** (f 4.3%): in line. January hike still
  ~80% priced (17–18 Dec readings; not re-checked).
- DXY (eToro USDOLLAR) **105.68** (105.74 last week): flat, above 102. 2-year 4.85 vs fed funds 4.14 = **+71bp** (from +57:
  worse, front end repricing hikes). 2s10s **19bp** (from 18). HY spread **3.55%** (3.89 → 3.55: clearly easing, under 4%).
  BTC ETF weekly flows: not fetched.
- GMI, Real Vision (as of 25 Dec): no regime state changes (risk-on "Expansion · fading"; liquidity rising, decelerating;
  financial conditions **red** since 25 Sep; hikes priced; excess liquidity **scarce**; clock mid-to-late rise). Seasons not
  re-read (monthly; 18 Dec: Summer cooling, inflation gauge Hot). **Market Light red** (week of 18 Dec, since 13 Nov; tonight's
  Friday close gives the next read). Crypto Liquidity Composite −0.72σ (20 Dec, falling); stablecoin 90-day supply −7.61%
  (6th pct). BTC −2.03σ vs fair value $143,737; cycle gauge −1.91σ; Mayer 0.72; **MVRV 1.00 = BTC back at the realized price
  $49,587**.
- BTC **~49,950** (24 Dec daily close 48,571, just under the 48,700 lower-high line; today high 50,175). Weekly swing low
  42,451 (16 Dec), cycle low 40,819 (5 Dec). Under 58,562, 72,049, 80,300 and the 200-week average (~68,600 est., not
  recomputed). A daily/weekly close above ~48,700–51,000 would be the first 'low is in' sign.
- BTC holdings: 7 positions at 1x, $1,139.29 in, value $860, **−$279 (−24.5%)** (from −32% last week). No pending BTC orders;
  free cash $0.01.
- Checklist: DXY <100 ✗; 2y−FF toward 0 ✗ (worse, +71bp); 2s10s steepening ✗; financial conditions ✗ (GMI red; HY easing);
  excess liquidity turning up ✗ (second uptick, −0.98, nearly there); Market Light green ✗. **0 of 6.** No 'trend has turned' buy.
- Source: GMI, Real Vision — https://app.realvision.com/datacenter?topic=dashboards&subTopic=gmi&utm_source=realvision_mcp&utm_medium=ai_assistant&utm_campaign=free_mcp&utm_content=rv_macro_regime

### 1 Jan 2027 (weekly) — turn checklist 0 of 6 (liquidity slipped back)
- Excess liquidity (ours) **−1.22pp** (30 Dec data; proxy 26,109bn) vs −1.15 (23 Dec) and −1.02 (16 Dec): the two-week rise
  has reversed; still below 0. Bank credit lags ~1 week.
- DXY (eToro USDOLLAR) **107.12** (31 Dec close; 105.68 last week): rising, further from 102/100. 2-year 4.83 vs fed funds 4.14
  = **+69bp** (from +71: flat). 2s10s **23bp** (from 19: steeper, but from the long end, not the front end). HY spread
  **3.56%** (flat, under 4%). BTC ETF weekly flows: not fetched. January hike odds: not re-checked (~80% on 17–18 Dec).
- GMI, Real Vision (as of 1 Jan 2027): no regime state changes (risk-on "Expansion · fading"; liquidity rising; financial
  conditions **red** since 25 Sep; hikes priced; excess liquidity **scarce**; clock mid-to-late rise). Seasons not re-read
  (monthly). **Market Light red** (week of 25 Dec, since 13 Nov; tonight's Friday close gives the next read). Crypto Liquidity
  Composite −0.74σ (27 Dec, falling); stablecoin 90-day supply −8.36% (5th pct). BTC −2.04σ vs fair value $143,868; cycle
  gauge −1.85σ; Mayer 0.74; MVRV 1.03; realized price $49,430 (BTC just above it).
- BTC **49,335** (week so far 47,649–51,644; last weekly close 49,624). Weekly swing low 42,451 (16 Dec), cycle low 40,819
  (5 Dec). Under 58,562, 72,049, 80,300 and the 200-week average (~68,800 est., +~175/week from 25 Dec; not recomputed).
  Two weekly closes near the realized price; a close above ~51,000 would be the first 'low is in' sign.
- BTC holdings: 7 positions at 1x, 0.017223 BTC, $1,139.29 in, avg 66,149, value $850, **−$290 (−25.4%)**. No pending BTC
  orders; free cash $0.01.
- Checklist: DXY <100 ✗ (107, rising); 2y−FF toward 0 ✗ (+69bp); 2s10s steepening from the front end ✗; financial
  conditions ✗ (GMI red); excess liquidity turning up ✗ (slipped back to −1.22); Market Light green ✗. **0 of 6.** No 'trend
  has turned' buy.
- Source: GMI, Real Vision — https://app.realvision.com/datacenter?topic=dashboards&subTopic=gmi&utm_source=realvision_mcp&utm_medium=ai_assistant&utm_campaign=free_mcp&utm_content=rv_macro_regime
