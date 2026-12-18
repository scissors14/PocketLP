"""Markdown report + alert rules (spec section 5 was truncated in the brief;
rules here are the implemented default - edit freely)."""
from __future__ import annotations

import config

ALERT_PREFIX = "ALERT"


def _usd(x) -> str:
    if x is None:
        return "n/a"
    return f"${x:,.2f}"


def _pct(x) -> str:
    if x is None:
        return "n/a"
    return f"{x:+.2f}%"


def _num(x, nd=6) -> str:
    if x is None:
        return "n/a"
    s = f"{x:,.{nd}f}".rstrip("0").rstrip(".")
    return s or "0"


def render(rows: list[dict], cache: dict, nat: dict, errors: list, notes: list, closed_now: list) -> str:
    now = cache.get("updated_at") or "?"
    open_n = len(rows)
    v3_n = sum(1 for r in rows if r["protocol"] == "v3")
    v4_n = sum(1 for r in rows if r["protocol"] == "v4")
    closed_hist = [k for k, e in cache["positions"].items() if e.get("closed")]

    L = []
    L.append(f"# Uniswap LP Tracker - {config.WALLET}")
    L.append("")
    L.append(f"Run: {now} UTC | open positions: **{open_n}** (v3: {v3_n}, v4: {v4_n}) | historically closed: {len(closed_hist)}")
    L.append("")

    alerts = _alerts(rows, errors, notes)
    if alerts:
        L.append("## " + ALERT_PREFIX.upper() + "s")
        L.append("")
        for a in alerts:
            L.append(f"- {a}")
        L.append("")

    if rows:
        L.append("## Open positions")
        L.append("")
        L.append("| # | Chain | Ver | Position | Pool | State | Principal | Fees (unclaimed) | Total | Fee yield | APY (since baseline) | 7d APY | IL | Net P&L |")
        L.append("|---|-------|-----|----------|------|-------|-----------|------------------|-------|-----------|----------------------|--------|----|---------|")
        for i, r in enumerate(rows, 1):
            L.append(
                f"| {i} | {r['chain']} | {r['protocol']} | `{r['token_id']}` | {r['pool']} | {r['state']} "
                f"| {_usd(r['p_usd'])} | {_usd(r['f_usd'])} | {_usd(r['total_usd'])} "
                f"| {_pct(r['yield_pct'])} | {_pct(r['apy_pct'])} | {_pct(r['apy_7d_pct'])} | {_pct(r['il_pct'])} | {_usd(r['net_pnl_usd'])} |"
            )
        L.append("")
        L.append("### Detail")
        L.append("")
        for r in rows:
            L.append(f"**{r['chain']} / {r['protocol']} / {r['token_id']}** - {r['pool']}")
            L.append(f"- range: tick {r['tick']} (range {r['tick_lower']}..{r['tick_upper']}) | liquidity: {_num(r['liquidity'], 0)}")
            L.append(f"- principal: {_num(r['t0_amt'])} {r['token0']} ({_usd((r['t0_amt'] or 0) * (r['t0_price'] or 0))}) + {_num(r['t1_amt'])} {r['token1']} ({_usd((r['t1_amt'] or 0) * (r['t1_price'] or 0))})")
            L.append(f"- unclaimed fees: {_num(r['f0_amt'])} {r['token0']} + {_num(r['f1_amt'])} {r['token1']} | cumulative fees (incl. claims): {_usd(r['cum_fees_usd'])}")
            L.append(f"- baseline: {_usd(r['init_usd'])} on {r.get('init_date', '?')} | spot ({r['token0']} in {r['token1']}): {_num(r['spot_t0_in_t1'], 8)}")
            L.append(f"- url: {r['url']}")
            if r.get("note"):
                L.append(f"- note: {r['note']}")
            L.append("")
    else:
        L.append("No open positions found.")
        L.append("")

    if nat:
        L.append("## Wallet native balances")
        L.append("")
        L.append("| Chain | Balance |")
        L.append("|-------|---------|")
        for c, bal in nat.items():
            L.append(f"| {c} | {bal / 1e18:,.6f} {config.NATIVE_SYMBOL.get(c, '')} |")
        L.append("")

    if notes:
        L.append("## Notes")
        L.append("")
        for n in notes:
            L.append(f"- {n}")
        L.append("")

    if errors:
        L.append("## Errors")
        L.append("")
        for e in errors:
            L.append(f"- {e}")
        L.append("")

    if closed_now:
        L.append("### Closed this run")
        L.append("")
        for k in closed_now:
            L.append(f"- {k}")
        L.append("")

    L.append("---")
    L.append("Baselines: first recorded snapshot (or INITIAL_DEPOSITS_OVERRIDE in config.py). "
             "IL positive = worth less than simply holding. Ledger: `uniswap_yield_ledger.csv`.")
    return "\n".join(L) + "\n"


def _alerts(rows: list[dict], errors: list, notes: list) -> list[str]:
    out = []
    for r in rows:
        il = r.get("il_pct")
        if il is not None and il > config.IL_ALERT_THRESHOLD_PCT:
            out.append(f"IL {r['key']}: {il:+.2f}% exceeds {config.IL_ALERT_THRESHOLD_PCT}% threshold ({r['pool']})")
        if r.get("state") and "range" in str(r["state"]) and r["state"] != "in range":
            out.append(f"Out of range: {r['key']} {r['state']} ({r['pool']})")
    for e in errors:
        out.append(f"run error: {e}")
    for n in notes:
        out.append(f"note: {n}")
    return out
