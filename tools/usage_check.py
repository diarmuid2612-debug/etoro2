"""Weekly on-chain usage check for SUI and NEAR (Solana as a yardstick), from DefiLlama.

Usage: python3 -I tools/usage_check.py <scratch dir> [repo dir]
Downloads DefiLlama data into <scratch dir>, prints a summary and appends one row per chain
to <repo dir>/USAGE_LOG.csv (date, chain, tvl_m, stables_m, dex_30d_m, fees_30d_m) so trends
can be compared week to week. Hosts: api.llama.fi, stablecoins.llama.fi.
"""
import csv, datetime as dt, json, os, sys, urllib.request

SCRATCH = sys.argv[1]
REPO = sys.argv[2] if len(sys.argv) > 2 else "."
CHAINS = ["Sui", "Near", "Solana"]
os.makedirs(SCRATCH, exist_ok=True)


def get(url, name):
    path = os.path.join(SCRATCH, name)
    with urllib.request.urlopen(url, timeout=40) as r, open(path, "wb") as f:
        f.write(r.read())
    return json.load(open(path))


chains = {c["name"]: c for c in get("https://api.llama.fi/v2/chains", "chains.json")}
stables = {c["name"]: c for c in get("https://stablecoins.llama.fi/stablecoinchains", "stab.json")}
q = "?excludeTotalDataChart=true&excludeTotalDataChartBreakdown=true"
today = dt.date.today().isoformat()
log = os.path.join(REPO, "USAGE_LOG.csv")
prev = {}
if os.path.exists(log):
    for row in csv.DictReader(open(log)):
        prev[row["chain"]] = row  # last row per chain wins
new = not os.path.exists(log)
with open(log, "a", newline="") as f:
    w = csv.writer(f)
    if new:
        w.writerow(["date", "chain", "tvl_m", "stables_m", "dex_30d_m", "fees_30d_m"])
    for c in CHAINS:
        tvl = chains.get(c, {}).get("tvl", 0) / 1e6
        st = sum(stables.get(c, {}).get("totalCirculatingUSD", {}).values()) / 1e6
        dex = get(f"https://api.llama.fi/overview/dexs/{c}{q}", f"dex_{c}.json")
        fees = get(f"https://api.llama.fi/overview/fees/{c}{q}", f"fees_{c}.json")
        d30 = (dex.get("total30d") or 0) / 1e6
        f30 = (fees.get("total30d") or 0) / 1e6
        w.writerow([today, c, round(tvl), round(st), round(d30), round(f30, 2)])
        p = prev.get(c)
        vs = ""
        if p:
            def ch(a, b):
                b = float(b)
                return f"{(a / b - 1) * 100:+.0f}%" if b else "n/a"
            vs = (f"  vs {p['date']}: TVL {ch(tvl, p['tvl_m'])}, stables {ch(st, p['stables_m'])}, "
                  f"DEX {ch(d30, p['dex_30d_m'])}, fees {ch(f30, p['fees_30d_m'])}")
        print(f"{c}: TVL ${tvl:,.0f}m | stables ${st:,.0f}m | DEX 30d ${d30:,.0f}m "
              f"(1m {dex.get('change_1m')}%) | fees 30d ${f30:,.2f}m (1m {fees.get('change_1m')}%){vs}")
