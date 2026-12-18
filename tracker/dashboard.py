"""Render the Uniswap dashboard widget (uniswap_dashboard.html).

Reads the latest ledger rows (current state + history), the report (alerts,
native balances) and the cache (links/metadata, claimed fees), then writes a
self-contained, themed HTML dashboard. Called by track.py's hourly wrapper;
also run manually anytime to refresh the widget.
"""
from __future__ import annotations

import csv
import html
import pathlib
from datetime import datetime

HOME = pathlib.Path.home()
LEDGER = HOME / "uniswap_yield_ledger.csv"
REPORT = HOME / "uniswap_latest_report.md"
CACHE = HOME / "uniswap_positions_cache.json"
OUT = HOME / "uniswap_dashboard.html"

GREEN = "#3fb950"
AMBER = "#d29922"
RED = "#f85149"
VIOLET = "#a371f7"

# Tokens where 1 unit = 10**dec sats / 1e8 (i.e. BTC-denominated, 8 dp).
BTC_DENOMS = {"WBTC": 8, "TBTC": 8}

CHAIN_STYLE = {
    "ethereum": ("Ethereum", "#627eea"),
    "polygon": ("Polygon", "#8247e5"),
    "arbitrum": ("Arbitrum", "#2d374b"),
    "base": ("Base", "#0052ff"),
    "optimism": ("Optimism", "#ff0420"),
}


def f_usd(x, sign=False) -> str:
    if x is None or x == "":
        return "–"
    x = float(x)
    s = f"{abs(x):,.2f}"
    if sign:
        return f"+${s}" if x > 0 else (f"-${s}" if x < 0 else "$0.00")
    return f"${s}"


def f_amt(x) -> str:
    if x is None or x == "":
        return "–"
    x = float(x)
    if x == 0:
        return "0"
    if abs(x) >= 1000:
        return f"{x:,.2f}"
    if abs(x) >= 1:
        return f"{x:,.4f}"
    return f"{x:.6f}".rstrip("0").rstrip(".")


def f_pct(x, signed=False) -> str:
    if x is None or x == "":
        return "–"
    x = float(x)
    s = f"{x:+.2f}%" if signed else f"{x:.2f}%"
    return s


def f_sats(x, show: bool) -> str:
    return "–" if not show else f"{x:,.2f} sats"


def ycompact(v: float) -> str:
    if v >= 1000:
        return f"${v / 1000:.1f}k"
    if v >= 100:
        return f"${v:,.0f}"
    return f"${v:.0f}"


def scompact(v: float) -> str:
    if v >= 1000:
        return f"{v / 1000:.1f}k"
    return f"{v:,.0f}"


def esc(s) -> str:
    return html.escape(str(s))


def _sats_for(sym: str, amt) -> float:
    d = BTC_DENOMS.get(sym)
    if not d:
        return 0.0
    # 1 unit of an 8-dp BTC token = 10**8 sats
    return float(amt or 0) * 10**d


def fee_sats(r) -> float:
    return _sats_for(r["token0"], r["f0_amt"]) + _sats_for(r["token1"], r["f1_amt"])


def has_btc_tok(r) -> bool:
    return bool(BTC_DENOMS.get(r["token0"]) or BTC_DENOMS.get(r["token1"]))


def claimed_info(meta: dict, r) -> tuple[float, float, bool]:
    """(usd, sats, has_btc) for fees claimed on this position so far."""
    usd, sats = 0.0, 0.0
    has_btc = has_btc_tok(r)
    # current cache format: scalar claimed_fees_usd / claimed_fees_sats
    if "claimed_fees_usd" in meta or "claimed_fees_sats" in meta:
        usd = float(meta.get("claimed_fees_usd") or 0)
        sats = float(meta.get("claimed_fees_sats") or 0)
    else:
        # legacy format: per-token {sym: amt}
        for sym, amt in (meta.get("claimed_fees") or {}).items():
            price = 0.0
            if sym == r["token0"]:
                price = float(r["t0_price"] or 0)
            elif sym == r["token1"]:
                price = float(r["t1_price"] or 0)
            usd += float(amt or 0) * price
            sats += _sats_for(sym, amt)
            has_btc = has_btc or sym in BTC_DENOMS
    usd += float((meta.get("baseline") or {}).get("claimed") or 0)
    return usd, sats, has_btc


def load_positions():
    rows = list(csv.DictReader(open(LEDGER, newline="", encoding="utf-8")))
    last: dict[str, dict] = {}
    for r in rows:
        last[r["key"]] = r
    runs: dict[str, list] = {}
    for r in rows:
        runs.setdefault(r["ts_utc"], []).append(r)
    series = []
    for ts in sorted(runs):
        series.append({
            "ts": ts,
            "total": sum(float(r["total_usd"] or 0) for r in runs[ts]),
            "fees": sum(float(r["cum_fees_usd"] or 0) for r in runs[ts]),
            # older rows predate the sats column: fall back to unclaimed sats
            "fees_sats": sum(float(r.get("cum_fees_sats") or fee_sats(r)) for r in runs[ts]),
        })
    cache = {}
    if CACHE.exists():
        import json
        cache = json.loads(CACHE.read_text()).get("positions", {})
    return [last[k] for k in sorted(last)], series, cache, rows


def load_report():
    text = REPORT.read_text(errors="replace")
    alerts, in_a = [], False
    for line in text.splitlines():
        if line.startswith("## ALERTs"):
            in_a = True
            continue
        if in_a:
            if line.startswith("## "):
                break
            if line.strip():
                alerts.append(line.strip().lstrip("- ").strip())
    natives, in_n = [], False
    for line in text.splitlines():
        if line.startswith("## Wallet native balances"):
            in_n = True
            continue
        if in_n:
            if line.startswith("## "):
                break
            if line.startswith("|") and "Chain" not in line and "---" not in line:
                parts = [p.strip() for p in line.strip("|").split("|")]
                if len(parts) == 2:
                    natives.append((parts[0], parts[1]))
    return alerts, natives


def svg_chart(series, init_total: float | None = None):
    W, H, PL, PR, PT, PB = 640, 110, 46, 50, 10, 20
    if len(series) < 2:
        return '<div class="chart-note">Not enough history yet - the chart appears after the second hourly run.</div>'
    totals = [p["total"] for p in series]
    tmin, tmax = min(totals), max(totals)
    if init_total:
        tmin = min(tmin, init_total)
        tmax = max(tmax, init_total)
    if tmax == tmin:
        tmax = tmin + 1
    n = len(totals)
    bottom = H - PB

    def X(i):
        return PL + (W - PL - PR) * (i / (n - 1))

    def YT(v):
        return PT + (H - PT - PB) * (1 - (v - tmin) / (tmax - tmin))

    tpts = [f"{X(i):.1f},{YT(totals[i]):.1f}" for i in range(n)]
    area = f"M {tpts[0]} L " + " L ".join(tpts[1:]) + f" L {X(n - 1):.1f},{bottom} L {PL},{bottom} Z"
    dots = "".join(
        f'<circle cx="{X(i):.1f}" cy="{YT(totals[i]):.1f}" r="2.5" class="dot"/>' for i in range(n)
    )
    grid, ylabs = [], []
    for i in range(3):
        v = tmax - (tmax - tmin) * i / 2
        y = PT + (H - PT - PB) * i / 2
        grid.append(f'<line x1="{PL}" y1="{y:.1f}" x2="{W - PR}" y2="{y:.1f}" class="grid"/>')
        ylabs.append(f'<text x="{PL - 5}" y="{y + 3:.1f}" class="yl" text-anchor="end">{ycompact(v)}</text>')
    base_html = ""
    if init_total:
        yb = YT(init_total)
        base_html = (f'<line x1="{PL}" y1="{yb:.1f}" x2="{W - PR}" y2="{yb:.1f}" class="lbase"/>'
                     f'<text x="{W - PR - 4}" y="{yb - 4:.1f}" class="bl" text-anchor="end">initial {ycompact(init_total)}</text>')
    x0, x1 = series[0]["ts"][11:16], series[-1]["ts"][11:16]
    return f'''<svg viewBox="0 0 {W} {H}" preserveAspectRatio="xMidYMid meet" role="img" aria-label="portfolio value over time">
<path d="{area}" class="area"/>
{''.join(grid)}{''.join(ylabs)}
{base_html}
<polyline points="{' '.join(tpts)}" class="lt"/>
{dots}
<text x="{PL}" y="{H - 6}" class="xl">{x0}</text>
<text x="{W - PR}" y="{H - 6}" class="xl" text-anchor="end">{x1} UTC</text>
</svg>'''


def fees_chart(series):
    W, H, PL, PR, PT, PB = 640, 80, 46, 16, 8, 18
    if len(series) < 2:
        return ""
    cum = [p["fees"] for p in series]
    incrs = [cum[0]] + [cum[i] - cum[i - 1] for i in range(1, len(cum))]
    vmax = max(cum[-1], max(incrs), 1e-9) * 1.1
    n = len(cum)

    def X(i):
        return PL + (W - PL - PR) * (i / (n - 1))

    def Y(v):
        return PT + (H - PT - PB) * (1 - v / vmax)

    step = (W - PL - PR) / (n - 1)
    bw = max(3.0, min(14.0, step * 0.55))
    bars = ""
    seen = False
    for i in range(n):
        v = incrs[i]
        if v <= 0:  # fee drops (price revaluation) render no bar
            continue
        y1 = Y(v)
        cls = "bar" if seen else "bar first"
        seen = True
        bars += f'<rect x="{X(i) - bw / 2:.1f}" y="{y1:.1f}" width="{bw:.1f}" height="{(H - PB) - y1:.1f}" rx="1.5" class="{cls}"/>'
    cpts = " ".join(f"{X(i):.1f},{Y(cum[i]):.1f}" for i in range(n))
    grid, ylabs = [], []
    for i in range(3):
        v = vmax * (1 - i / 2)
        y = PT + (H - PT - PB) * i / 2
        grid.append(f'<line x1="{PL}" y1="{y:.1f}" x2="{W - PR}" y2="{y:.1f}" class="grid"/>')
        ylabs.append(f'<text x="{PL - 5}" y="{y + 3:.1f}" class="yl" text-anchor="end">{ycompact(v)}</text>')
    x0, x1 = series[0]["ts"][11:16], series[-1]["ts"][11:16]
    return f'''<svg viewBox="0 0 {W} {H}" preserveAspectRatio="xMidYMid meet" role="img" aria-label="fees earned per run and total over time">
{''.join(grid)}{''.join(ylabs)}
{bars}
<polyline points="{cpts}" class="lf"/>
<text x="{PL}" y="{H - 4}" class="xl">{x0}</text>
<text x="{W - PR}" y="{H - 4}" class="xl" text-anchor="end">{x1} UTC</text>
</svg>'''


def range_bar(tick: float, tl: float, tu: float, state: str) -> str:
    span = tu - tl
    pct = 0.0 if span == 0 else (tick - tl) / span
    if state == "in range":
        p = min(max(pct, 0.0), 1.0)
        marker = f'<span class="mark in" style="left:{p * 100:.1f}%"></span>'
        tag = ""
    elif state == "above range":
        marker = '<span class="mark above" style="left:100%"></span>'
        tag = '<span class="rtag">price above range &rarr; all token1</span>'
    else:
        marker = '<span class="mark below" style="left:0%"></span>'
        tag = '<span class="rtag">&larr; all token0, price below range</span>'
    return f'''<div class="rwrap">
<div class="rbar" data-tip="The dot is the current price inside the range you chose. Middle = earning fees on both tokens. Pushed to an edge = price left the range: you hold one token 100% and fees pause until price returns.">{marker}</div>
<div class="rlabels"><span>{tl:+,.0f}</span>{tag}<span>{tu:+,.0f}</span></div></div>'''


def card(r, meta):
    state = r["state"]
    chip_cls = "chip-in" if state == "in range" else "chip-out"
    cname, ccolor = CHAIN_STYLE.get(r["chain"], (r["chain"], "#888"))
    il = float(r["il_pct"] or 0)
    il_cls = "bad" if il > 0.5 else ("good" if il < -0.5 else "muted")
    pnl = float(r["net_pnl_usd"] or 0)
    pnl_cls = "good" if pnl > 0 else ("bad" if pnl < 0 else "muted")
    yield_ = r["yield_pct"]
    yield_cls = "good" if float(yield_ or 0) > 0 else "muted"
    url = meta.get("url", "")
    link = f'<a class="app" href="{esc(url)}" target="_blank" data-tip="Opens this position in the Uniswap app, where you collect fees (you approve each collection in your wallet).">Uniswap &nearr;</a>' if url else ""
    chip_tip = ("This position is in range: the price is inside your range, so it is earning fees." if state == "in range"
                else "Price is outside your range: this position holds one token 100% and earns little or no fee until the price comes back.")
    f_s = fee_sats(r)
    show_s = has_btc_tok(r)
    c_usd, c_s, c_btc = claimed_info(meta, r)
    c_cls = "fee" if c_usd > 0 else "zero"
    init = float(r["init_usd"] or 0)
    p_delta = t_delta = ""
    if init > 0:
        dp = float(r["p_usd"] or 0) - init
        p_delta = f'<span class="delta {"up" if dp >= 0 else "down"}">{dp:+,.2f} vs initial</span>'
        dt = (float(r["total_usd"] or 0) - init) / init * 100
        t_delta = f'<span class="delta {"up" if dt >= 0 else "down"}">{dt:+.1f}% vs initial</span>'
    return f'''<div class="card">
<div class="chead"><span class="pool">{esc(r["pool"])}</span>
<span class="chain" style="--cc:{ccolor}" data-tip="The network this pool runs on (Ethereum or Polygon). Fees and tokens live on that chain.">{cname}</span><span class="ver" data-tip="Version of the Uniswap protocol this pool uses. v4 supports extra logic (hooks) like the WPEARL pool.">{r["protocol"]}</span>
<span class="chip {chip_cls}" data-tip="{chip_tip}">{esc(state)}</span></div>
{range_bar(float(r["tick"]), float(r["tick_lower"]), float(r["tick_upper"]), state)}
<div class="grid3">
<div data-tip="Current value of the tokens this position holds - it moves with token prices. The line below shows whether it is up or down versus your initial investment."><div class="k">Principal</div><div class="v">{f_usd(r["p_usd"])}{p_delta}</div></div>
<div data-tip="This position's principal plus its unclaimed fees. The percentage below compares it to your initial investment."><div class="k">Total value</div><div class="v tot">{f_usd(r["total_usd"])}{t_delta}</div></div>
<div data-tip="Fees earned so far as a percentage of principal. Not annualized - it is the raw amount of yield you have received."><div class="k">Fee yield</div><div class="v {yield_cls}">{f_pct(yield_)}</div></div>
<div data-tip="Fees this position has earned that you have not collected yet. They are still in the pool."><div class="k">Unclaimed</div><div class="v fee">{f_usd(r["f_usd"])}<span class="sat">{f_sats(f_s, show_s)}</span></div></div>
<div data-tip="Fees already collected from this position into your wallet."><div class="k">Claimed</div><div class="v {c_cls}">{f_usd(c_usd)}<span class="sat">{f_sats(c_s, c_btc)}</span></div></div>
<div data-tip="Impermanent loss: how much less this position is worth versus simply holding the two tokens. Fees usually offset it - Net P&amp;L is the true bottom line."><div class="k">IL</div><div class="v {il_cls}">{f_pct(il, True)}</div></div>
</div>
<div class="tokens" data-tip="The exact tokens this position holds right now, plus the unclaimed fee amounts per token.">
{f_amt(r["t0_amt"])} {esc(r["token0"])} &nbsp;+&nbsp; {f_amt(r["t1_amt"])} {esc(r["token1"])}
<span class="feetok">&nbsp;&middot;&nbsp;fees {f_amt(r["f0_amt"])} {esc(r["token0"])} + {f_amt(r["f1_amt"])} {esc(r["token1"])}</span></div>
<div class="mrow"><span data-tip="This position's total result: all fees plus price movement, minus what you put in. The bottom line for this pool.">Net P&amp;L <b class="{pnl_cls}">{f_usd(pnl, True)}</b></span>
<span class="spot" data-tip="Current market price: how much of the first token you get per one of the second token.">spot {f_amt(r["spot_t0_in_t1"])} {esc(r["token0"])} per {esc(r["token1"])}</span>{link}</div>
</div>'''


def render() -> pathlib.Path:
    positions, series, cache, _ = load_positions()
    alerts, natives = load_report()
    updated = ""
    for p in positions:
        updated = max(updated, p["ts_utc"])

    tot_value = sum(float(p["total_usd"] or 0) for p in positions)
    tot_fees = sum(float(p["f_usd"] or 0) for p in positions)
    tot_cum = sum(float(p["cum_fees_usd"] or 0) for p in positions)
    tot_fees_sat = sum(fee_sats(p) for p in positions)
    tot_claimed = sum(claimed_info(cache.get(p["key"], {}), p)[0] for p in positions)
    tot_claimed_sat = sum(claimed_info(cache.get(p["key"], {}), p)[1] for p in positions)
    tot_cum_sat = tot_fees_sat + tot_claimed_sat  # cumulative = unclaimed + claimed
    in_range = sum(1 for p in positions if p["state"] == "in range")
    any_btc = any(has_btc_tok(p) for p in positions)
    tot_pnl = sum(float(p["net_pnl_usd"] or 0) for p in positions)
    init_total = sum(float(p["init_usd"] or 0) for p in positions)
    init_dates = sorted({(cache.get(p["key"]) or {}).get("baseline", {}).get("date") for p in positions
                         if (cache.get(p["key"]) or {}).get("baseline", {}).get("date")})
    init_label = init_dates[0] if init_dates else ""

    # principal-weighted portfolio APY (APY is a rate -> weight by principal).
    # Annualizing a few hours of fees overflows to e+100s; only trust APY once
    # it is finite, <= 1,000,000%, AND every baseline is >24h old. Until then
    # show the (non-annualized) yield-to-date instead.
    VALID_APY = 1_000_000.0
    w = wa = wy = 0.0
    pv_sum = 0.0
    min_age_days: float | None = None
    try:
        now_dt = datetime.strptime(updated, "%Y-%m-%d %H:%M:%S")
    except (TypeError, ValueError):
        now_dt = None
    for p in positions:
        try:
            pv = float(p["p_usd"] or 0)
        except (TypeError, ValueError):
            continue
        if pv <= 0:
            continue
        pv_sum += pv
        # yield-to-date: include every position (empty apy is fine)
        try:
            yld = float(p["yield_pct"] or 0)
        except (TypeError, ValueError):
            yld = 0.0
        wy += pv * yld / 100.0
        # baseline-age gate: a <24h baseline makes its annualized APY garbage
        bts = (cache.get(p["key"]) or {}).get("baseline", {}).get("_ts")
        if now_dt:
            try:
                age = (now_dt - datetime.strptime(bts, "%Y-%m-%d %H:%M:%S")).total_seconds() / 86400.0
            except (TypeError, ValueError):
                age = 0.0  # unknown baseline -> conservative
            min_age_days = age if min_age_days is None else min(min_age_days, age)
        # annualized APY: only when present, sane, and fees actually accrued
        try:
            ap = float(p["apy_pct"])
        except (TypeError, ValueError):
            ap = None
        if ap is not None and ap <= VALID_APY and float(p["cum_fees_usd"] or 0) > 0:
            w += pv
            wa += pv * ap
    apy_trustworthy = min_age_days is not None and min_age_days > 1.0
    port_apy = wa / w if (w and apy_trustworthy) else None
    port_yield = wy / pv_sum * 100.0 if pv_sum else None
    apy_hours_left = max(0.0, 24.0 - (min_age_days or 0.0) * 24.0) if min_age_days is not None else None

    if port_apy is not None:
        apy_kpi = f'<div class="kpi" data-tip="Annualized return - what your money would earn in a year at the current pace. Only shown once positions have 24h+ of history; before that the annualized number is meaningless."><div class="k">Portfolio APY</div><div class="v tot">{port_apy:,.1f}%</div></div>'
    elif port_yield is not None:
        sub = f'<span class="muted" style="display:block;font-size:11px;font-weight:500">APY unlocks in ~{apy_hours_left:,.0f}h</span>' if apy_hours_left else ""
        apy_kpi = f'<div class="kpi" data-tip="Earnings so far as a percentage of your principal (not annualized). After 24h of history this switches to Portfolio APY, which annualizes the pace."><div class="k">Yield to date</div><div class="v tot">{port_yield:+.2f}%{sub}</div></div>'
    else:
        apy_kpi = '<div class="kpi" data-tip="Annualized return - what your money would earn in a year at the current pace. Only shown once positions have 24h+ of history."><div class="k">Portfolio APY</div><div class="v tot">&ndash;</div></div>'

    pnl_cls = "good" if tot_pnl > 0 else ("bad" if tot_pnl < 0 else "zero")
    pnl_kpi = (f'<div class="kpi" data-tip="Total profit or loss since your money went in: all fees earned PLUS price movement, minus your initial investment. Green = up, red = down. This is the number that tells you if you are making money.">'
               f'<div class="k">Total P&amp;L</div>'
               f'<div class="v {pnl_cls}">{f_usd(tot_pnl, True)}'
               f'<span class="muted" style="display:block;font-size:11px;font-weight:500">since {esc(init_label)}</span></div></div>')

    alert_html = ""
    if alerts:
        items = "".join(f'<span class="alert">{esc(a)}</span>' for a in alerts)
        alert_html = f'<div class="alerts" data-tip="A position has gone out of range: it holds one token 100% and earns little or no fee until the price comes back into range. No action needed - the tracker watches it every hour.">{items}</div>'

    nat_html = ""
    if natives:
        parts = " &nbsp;&middot;&nbsp; ".join(f"{esc(c)} {esc(v)}" for c, v in natives if v != "0.000000")
        if parts:
            nat_html = f'<div class="natives" data-tip="Native tokens sitting in your wallet (ETH, POL, ...). That is gas money, not part of your LP positions.">Native: {parts}</div>'

    cards = "".join(card(p, cache.get(p["key"], {})) for p in positions)
    chart = svg_chart(series, init_total)
    fees_html = fees_chart(series)
    runs = len(series)

    html_doc = f'''<!DOCTYPE html>
<html><head><meta charset="utf-8">
<script>
/* In the chat widget the app exposes window.hermes and injects live theme
   vars; opened directly (browser/file) we apply our own dark palette so the
   site matches the dash display, and repurpose the run button: there is no
   agent behind the site to run a sweep, so it reloads the latest rendered
   data instead of doing nothing. */
if (typeof window.hermes === "undefined") {{
document.documentElement.classList.add("standalone");
document.addEventListener("DOMContentLoaded", function () {{
  var rb = document.querySelector(".runbtn");
  if (rb) {{ rb.textContent = "Reload latest data"; rb.addEventListener("click", function () {{ location.reload(); }}); }}
}});
}}
/* Tips toggle: works in the chat widget AND standalone. Turns on dashed
   outlines + hover tooltips for every element carrying a data-tip. */
document.addEventListener("DOMContentLoaded", function () {{
  var tb = document.getElementById("tipbtn");
  if (tb) tb.addEventListener("click", function () {{
    var on = document.documentElement.classList.toggle("tips");
    tb.classList.toggle("on", on);
    tb.textContent = on ? "Tips ON" : "Tips";
  }});
}});
</script>
<style>
:root {{ color-scheme: light dark; }}
html.standalone {{ color-scheme: dark; background: #0d1117;
--foreground: #e6edf3; --muted-foreground: #8b949e; --card: #161b22;
--border: #30363d; --accent: #58a6ff; }}
* {{ box-sizing: border-box; }}
.dash {{ display: flex; flex-direction: column; gap: 14px; padding: 4px 0; font-size: 13.5px; }}
.dash, .dash * {{ color: var(--foreground, #1f2328); }}
.dash .muted {{ color: var(--muted-foreground, #656d76); }}
.head {{ display: flex; flex-wrap: wrap; align-items: baseline; gap: 10px; }}
.head h1 {{ font-size: 17px; margin: 0; font-weight: 650; }}
.head .upd {{ color: var(--muted-foreground, #656d76); font-size: 12px; }}
.kpis {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(120px, 1fr)); gap: 8px; }}
.kpi {{ background: var(--card, #f6f8fa); border: 1px solid var(--border, #d0d7de); border-radius: 10px; padding: 10px 12px; }}
.kpi .k {{ font-size: 11px; color: var(--muted-foreground, #656d76); text-transform: uppercase; letter-spacing: .04em; }}
.kpi .v {{ font-size: 19px; font-weight: 650; margin-top: 2px; }}
.kpi .v.fee {{ color: {GREEN}; }}
.kpi .v.zero {{ color: var(--muted-foreground, #656d76); font-weight: 500; }}
.kpi .v .sat {{ display: block; font-size: 11px; font-weight: 500; color: {GREEN}; opacity: .8; }}
.alerts {{ display: flex; flex-wrap: wrap; gap: 6px; }}
.alert {{ background: color-mix(in srgb, {AMBER} 16%, transparent); color: {AMBER};
border: 1px solid color-mix(in srgb, {AMBER} 40%, transparent); border-radius: 999px; padding: 3px 10px; font-size: 12px; }}
.chartbox {{ background: var(--card, #f6f8fa); border: 1px solid var(--border, #d0d7de); border-radius: 10px; padding: 8px 12px 4px; }}
.chartbox .ct {{ display: flex; gap: 14px; font-size: 11.5px; color: var(--muted-foreground, #656d76); margin-bottom: 2px; }}
.sw {{ display: inline-block; width: 10px; height: 3px; border-radius: 2px; vertical-align: middle; margin-right: 4px; }}
svg {{ width: 100%; height: auto; display: block; }}
.grid {{ stroke: var(--border, #d0d7de); stroke-width: 1; }}
.yl, .xl {{ fill: var(--muted-foreground, #656d76); font-size: 10px; }}
.lbase {{ stroke: var(--muted-foreground, #656d76); stroke-width: 1; stroke-dasharray: 4 4; }}
.bl {{ fill: var(--muted-foreground, #656d76); font-size: 10px; font-weight: 600; }}
.bar {{ fill: {GREEN}; opacity: .30; }}
.bar.first {{ opacity: .14; }}
.lf {{ fill: none; stroke: {GREEN}; stroke-width: 1.75; stroke-linejoin: round; stroke-linecap: round; }}
.ct.fees {{ margin-top: 8px; }}
.area {{ fill: var(--accent, #0969da); opacity: .08; }}
.lt {{ fill: none; stroke: var(--accent, #0969da); stroke-width: 2; stroke-linejoin: round; stroke-linecap: round; }}
.dot {{ fill: var(--accent, #0969da); }}
.chart-note {{ color: var(--muted-foreground, #656d76); font-size: 12px; padding: 8px 0; }}
.cards {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(330px, 1fr)); gap: 10px; }}
.card {{ background: var(--card, #f6f8fa); border: 1px solid var(--border, #d0d7de); border-radius: 12px; padding: 12px 14px; display: flex; flex-direction: column; gap: 9px; }}
.chead {{ display: flex; align-items: center; gap: 7px; flex-wrap: wrap; }}
.pool {{ font-weight: 650; font-size: 14px; }}
.chain {{ font-size: 10.5px; padding: 1.5px 8px; border-radius: 999px; border: 1px solid var(--cc); color: var(--cc); }}
.ver {{ font-size: 10.5px; padding: 1.5px 7px; border-radius: 999px; background: color-mix(in srgb, var(--accent, #0969da) 14%, transparent); color: var(--accent, #0969da); }}
.chip {{ margin-left: auto; font-size: 11px; font-weight: 600; padding: 2px 9px; border-radius: 999px; }}
.chip-in {{ background: color-mix(in srgb, {GREEN} 15%, transparent); color: {GREEN}; }}
.chip-out {{ background: color-mix(in srgb, {AMBER} 16%, transparent); color: {AMBER}; }}
.rwrap {{ margin-top: 2px; }}
.rbar {{ position: relative; height: 8px; border-radius: 5px; background: color-mix(in srgb, var(--foreground, #1f2328) 10%, transparent); overflow: visible; }}
.mark {{ position: absolute; top: 50%; width: 14px; height: 14px; border-radius: 50%; transform: translate(-50%, -50%);
background: var(--card, #f6f8fa); border: 3px solid {GREEN}; }}
.mark.above {{ border-color: {AMBER}; left: calc(100% - 7px) !important; }}
.mark.below {{ border-color: {AMBER}; left: 7px !important; }}
.rlabels {{ display: flex; justify-content: space-between; font-size: 10px; color: var(--muted-foreground, #656d76); margin-top: 3px; gap: 6px; }}
.rtag {{ color: {AMBER}; }}
.grid3 {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 7px 8px; }}
.k {{ font-size: 10.5px; color: var(--muted-foreground, #656d76); text-transform: uppercase; letter-spacing: .04em; }}
.v {{ font-size: 14.5px; font-weight: 600; }}
.v.fee {{ color: {GREEN}; }}
.v.zero {{ color: var(--muted-foreground, #656d76); font-weight: 500; }}
.v .sat {{ display: block; font-size: 10.5px; font-weight: 500; color: {GREEN}; opacity: .8; }}
.v .delta {{ display: block; font-size: 10.5px; font-weight: 600; margin-top: 1px; }}
.v .delta.up {{ color: {GREEN}; }}
.v .delta.down {{ color: {RED}; }}
.v.zero .sat {{ color: var(--muted-foreground, #656d76); opacity: .7; }}
.v.tot {{ color: var(--accent, #0969da); }}
.v.good {{ color: {GREEN}; }}
.v.bad {{ color: {RED}; }}
.v.muted {{ color: var(--muted-foreground, #656d76); }}
.tokens {{ font-size: 12px; color: var(--muted-foreground, #656d76); }}
.feetok {{ color: {GREEN}; }}
.mrow {{ display: flex; flex-wrap: wrap; gap: 4px 14px; font-size: 11.5px; color: var(--muted-foreground, #656d76); border-top: 1px solid var(--border, #d0d7de); padding-top: 8px; }}
.mrow b {{ font-weight: 650; }}
.mrow .good {{ color: {GREEN}; }}
.mrow .bad {{ color: {RED}; }}
.mrow .muted {{ color: var(--muted-foreground, #656d76); }}
.spot {{ margin-left: auto; }}
.app {{ color: var(--accent, #0969da); text-decoration: none; font-size: 11.5px; }}
.help {{ background: var(--card, #f6f8fa); border: 1px solid var(--border, #d0d7de); border-radius: 10px; padding: 8px 14px; font-size: 12.5px; }}
.help summary {{ cursor: pointer; font-weight: 650; font-size: 13px; padding: 2px 0; }}
.help-body {{ padding-top: 10px; line-height: 1.5; }}
.help-body p {{ margin: 4px 0; }}
.help-body h3 {{ margin: 12px 0 4px; font-size: 12.5px; }}
.help-body ul {{ margin: 4px 0; padding-left: 18px; }}
.help-body li {{ margin: 4px 0; }}
.natives {{ font-size: 12px; color: var(--muted-foreground, #656d76); }}
.foot {{ display: flex; flex-wrap: wrap; align-items: center; gap: 12px; font-size: 11.5px; color: var(--muted-foreground, #656d76); border-top: 1px solid var(--border, #d0d7de); padding-top: 10px; }}
.runbtn {{ background: color-mix(in srgb, var(--accent, #0969da) 14%, transparent); color: var(--accent, #0969da);
border: 1px solid color-mix(in srgb, var(--accent, #0969da) 45%, transparent); border-radius: 8px; padding: 5px 12px;
font-size: 12px; font-weight: 600; cursor: pointer; }}
.tipbtn {{ background: color-mix(in srgb, var(--accent, #0969da) 14%, transparent); color: var(--accent, #0969da);
border: 1px solid color-mix(in srgb, var(--accent, #0969da) 45%, transparent); border-radius: 8px; padding: 3px 12px;
font-size: 12px; font-weight: 600; cursor: pointer; margin-left: auto; }}
.tipbtn.on {{ background: color-mix(in srgb, var(--accent, #0969da) 34%, transparent); }}
html.tips [data-tip] {{ position: relative; outline: 1px dashed color-mix(in srgb, var(--accent, #0969da) 45%, transparent);
outline-offset: 2px; cursor: help; }}
html.tips [data-tip]::after {{ content: attr(data-tip); display: none; position: absolute; left: 0; top: calc(100% + 6px);
width: min(270px, 70vw); z-index: 50; background: var(--card, #161b22); color: var(--foreground, #e6edf3);
border: 1px solid var(--border, #30363d); border-radius: 8px; padding: 8px 10px; font-size: 11.5px; font-weight: 400;
line-height: 1.45; text-transform: none; letter-spacing: 0; box-shadow: 0 8px 24px rgba(0,0,0,.35); white-space: normal; }}
html.tips [data-tip]:hover::after {{ display: block; }}
html.tips [data-tip][data-tippos="up"]::after {{ top: auto; bottom: calc(100% + 6px); }}
</style></head>
<body>
<div class="dash">
<div class="head">
<h1>Uniswap LP Portfolio</h1>
<span class="upd">wallet &middot; updated {esc(updated)} UTC &middot; {runs} runs &middot; refreshes hourly</span>
<button id="tipbtn" class="tipbtn">Tips</button>
</div>
{alert_html}
<details class="help">
<summary>How to read this dashboard (new here?)</summary>
<div class="help-body">
<p><b>What this is.</b> A live picture of your Uniswap LP positions, refreshed every hour straight from the on-chain pools. The "Run tracker now" button in the footer forces an immediate refresh.</p>
<h3>The top numbers</h3>
<ul>
<li><b>Total value</b> – what all your positions are worth right now.</li>
<li><b>Total P&amp;L</b> – profit or loss since your money went in: fees <i>plus</i> price movement. Green = up, red = down.</li>
<li><b>Unclaimed fees</b> – fees the pools owe you but you haven't collected. <b>Cumulative</b> = everything earned so far (claimed + unclaimed). <b>Fees claimed</b> = already collected into your wallet.</li>
<li><b>Yield to date / Portfolio APY</b> – earnings as a percentage. APY (annualized) only appears once positions have 24h+ of history; before that you see raw yield with a countdown.</li>
<li><b>sats</b> – the Bitcoin part of your fees in satoshis (1 BTC = 100,000,000 sats).</li>
</ul>
<h3>The charts</h3>
<ul>
<li><b>Portfolio value</b> – the blue line is your total value over time; the dashed grey line is what you initially invested. Above the dash = up, below = down.</li>
<li><b>Fees</b> – each bar is what that hourly run earned; the solid line is total earned to date. The tall faded first bar is fees that already existed before tracking started.</li>
</ul>
<h3>The position cards</h3>
<ul>
<li><b>Range bar</b> – the dot is the current price inside your pool's range. In the middle (green) = earning fees. Pushed to an edge (amber) = price left your range: you now hold one token 100% and fees slow down until price returns.</li>
<li><b>Principal / Total value</b> – the small "+… vs initial" line shows whether that position is up or down versus what you put in (green up, red down).</li>
<li><b>Unclaimed / Claimed</b> – the same fee split as the top numbers, per position.</li>
<li><b>IL</b> – impermanent loss: the paper loss versus simply holding the two tokens (fees excluded).</li>
<li><b>Net P&amp;L</b> – this position's total result: fees + price movement. The bottom line for that pool.</li>
<li><b>Uniswap ↗</b> – opens the position in the Uniswap app, where you collect fees (you sign in your wallet).</li>
</ul>
<h3>Alerts</h3>
<p>Amber pills under the header appear when a position goes out of range. The hourly job also messages you only when alerts change or a run fails – silence means all is well.</p>
</div>
</details>
<div class="kpis">
<div class="kpi" data-tip="What all your positions are worth right now: the current value of the tokens they hold, plus unclaimed fees. It moves with token prices."><div class="k">Total value</div><div class="v">{f_usd(tot_value)}</div></div>
{pnl_kpi}
<div class="kpi" data-tip="Fees the pools have earned for you but you have not collected yet. Collect via the Uniswap link on a position card - you sign in your wallet."><div class="k">Unclaimed fees</div><div class="v fee">{f_usd(tot_fees)}<span class="sat">{f_sats(tot_fees_sat, any_btc)}</span></div></div>
<div class="kpi" data-tip="Everything earned on these positions since tracking began: claimed plus unclaimed. The sats line is the Bitcoin part of it (1 BTC = 100,000,000 sats)."><div class="k">Cumulative fees</div><div class="v">{f_usd(tot_cum)}<span class="sat">{f_sats(tot_cum_sat, any_btc)}</span></div></div>
<div class="kpi" data-tip="Fees you have already collected into your wallet. Kept separate from unclaimed on purpose."><div class="k">Fees claimed</div><div class="v {"" if tot_claimed > 0 else "zero"}">{f_usd(tot_claimed)}<span class="sat">{f_sats(tot_claimed_sat, any_btc)}</span></div></div>
{apy_kpi}
<div class="kpi" data-tip="Open LP positions, and how many are currently in range - only in-range positions actively earn fees."><div class="k">Positions</div><div class="v">{len(positions)} <span class="muted">({in_range} in range)</span></div></div>
</div>
<div class="chartbox">
<div class="ct"><span data-tip="Blue line: total value of all your positions over time. Dashed grey line: what you initially invested - blue above it means you are ahead of what you put in."><span class="sw" style="background:var(--accent, #0969da)"></span>Portfolio value</span>
<span data-tip="The total you initially invested across all positions. Shown as the dashed reference line."><span class="sw" style="background:var(--muted-foreground, #656d76)"></span>Initial invested (dashed)</span></div>
{chart}
<div class="chart-note">All {len(positions)} positions: {f_usd(tot_value)} now vs the {f_usd(init_total)} you put in on {esc(init_label)}.</div>
<div class="ct fees"><span data-tip="One bar per hourly run = the fees earned in that run. The tall faded first bar is fees that already existed before tracking started."><span class="sw" style="background:{GREEN}; opacity:.35"></span>fees earned per run</span>
<span data-tip="Total fees earned so far - the solid line climbing with every run."><span class="sw" style="background:{GREEN}"></span>total earned to date</span></div>
{fees_html}
<div class="chart-note">First bar = fees already earned before tracking started &middot; {f_usd(tot_cum)} total.</div>
</div>
<div class="cards">{cards}</div>
{nat_html}
<div class="foot"><span>On-chain data &middot; v3 PM + pool state / v4 PM + StateView &middot; ledger: uniswap_yield_ledger.csv</span>
<button class="runbtn" data-tippos="up" data-tip="On the website: reloads the latest data the hourly job rendered. In the chat display: runs a full on-chain sweep right now (about a minute), then confirms fresh data." data-hermes-send="Run the Uniswap tracker now: cd  && python track.py && python dashboard.py - then confirm the dashboard shows fresh data.">Run tracker now</button></div>
</div>
</body></html>'''
    OUT.write_text(html_doc, encoding="utf-8")
    return OUT


if __name__ == "__main__":
    print(render())
