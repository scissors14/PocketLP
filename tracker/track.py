#!/usr/bin/env python3
"""Uniswap v3 + v4 LP position & yield tracker (read-only, public RPCs, no keys).

Usage:
  python track.py              # full run: discover -> price -> compute -> log -> report
  python track.py report       # re-print the last saved report
"""
from __future__ import annotations

import statistics
import sys
from datetime import timedelta

import config
import ledger
import metrics
import prices
import report
import rpc
import v3
import v4


def _price_of(key: str, pr: dict):
    return pr.get(key)


# 8-dp BTC-denominated tokens: 1 unit = 10**8 sats
_BTC_SYMS = ("WBTC", "TBTC")


def sats_of(sym: str, amt) -> float:
    if sym not in _BTC_SYMS:
        return 0.0
    return float(amt or 0) * 10**8


# A fee reading >FEE_OUTLIER_MULT x the 7-day median AND more than
# FEE_OUTLIER_ABS dollars above it is treated as a bad RPC fee-growth read,
# not a real spike (2026-12-09: one polygon WPOL/WETH read minted ~$568 of
# phantom fees against a ~$4/hour pool; the reversion was then booked as
# "claims", inflating cumulative P&L to $1,682).
FEE_OUTLIER_MULT = 3.0
FEE_OUTLIER_ABS = 20.0
FEE_HIST_DAYS = 7
FEE_HIST_MIN = 3  # reference readings needed before the guard can fire


def _fee_hist(rows_ledger: list[dict], key: str, now) -> list[dict]:
    """This position's ledger rows from the last 7 days with usable fee data,
    oldest -> newest. Token prices are those recorded on each row."""
    cutoff = now - timedelta(days=FEE_HIST_DAYS)
    out = []
    for r in rows_ledger:
        if r.get("key") != key or r.get("f_usd") in ("", None):
            continue
        try:
            ts = ledger.parse_ts(r["ts_utc"])
            fu = float(r["f_usd"])
            f0 = float(r.get("f0_amt") or 0)
            f1 = float(r.get("f1_amt") or 0)
            p0 = float(r.get("t0_price") or 0) or None
            p1 = float(r.get("t1_price") or 0) or None
        except (ValueError, KeyError):
            continue
        if ts >= cutoff:
            out.append({"ts": ts, "f_usd": fu, "f0": f0, "f1": f1, "p0": p0, "p1": p1})
    return out


def _is_fee_outlier(f_usd: float, hist) -> bool:
    # Accepts ledger dicts or plain f_usd numbers (callers pass both).
    vals = [h["f_usd"] if isinstance(h, dict) else float(h) for h in hist]
    if len(vals) < FEE_HIST_MIN:
        return False
    med = statistics.median(vals)
    return f_usd > FEE_OUTLIER_MULT * med and f_usd - med > FEE_OUTLIER_ABS


def _compute(p: dict, cache: dict, rows_ledger: list[dict], now) -> dict:
    """Turn one live position into a ledger row + metrics (spec section 4)."""
    key = p["key"]
    chain, proto = p["chain"], p["protocol"]
    d0, d1 = p["meta0"]["decimals"], p["meta1"]["decimals"]
    pr0, pr1 = p["price0"], p["price1"]
    spot = p["spot"]

    # principal decomposition (raw -> human)
    a0, a1, in_range, state = metrics.principal_amounts(p["liquidity"], p["tick_lower"], p["tick_upper"], p["sqrt_x96"])
    if proto == "v3":
        f0, f1 = metrics.v3_fees(p["owed0"], p["owed1"], p["fg0_in"], p["fg1_in"], p["fg0_last"], p["fg1_last"], p["liquidity"])
    else:
        f0, f1 = metrics.v4_fees(p["fg0_in"], p["fg1_in"], p["fg0_last"], p["fg1_last"], p["liquidity"])
    t0_amt = a0 / 10 ** d0
    t1_amt = a1 / 10 ** d1
    f0_amt = f0 / 10 ** d0
    f1_amt = f1 / 10 ** d1

    p0_usd = t0_amt * pr0 if pr0 else None
    p1_usd = t1_amt * pr1 if pr1 else None
    f0_usd = f0_amt * pr0 if pr0 else None
    f1_usd = f1_amt * pr1 if pr1 else None
    p_usd = (p0_usd or 0) + (p1_usd or 0)
    f_usd = (f0_usd or 0) + (f1_usd or 0)
    f_sats = sats_of(p["meta0"]["symbol"], f0_amt) + sats_of(p["meta1"]["symbol"], f1_amt)

    note = ""
    if pr0 is None or pr1 is None:
        note = "USD price missing for one or both tokens"
    if proto == "v3" and not p.get("fees_live"):
        note = (note + "; live fee-growth read failed - fees are stored-owed only").strip("; ")
    elif proto == "v4" and not p.get("fees_live"):
        note = (note + "; live fee-growth read failed - unclaimed fees show $0").strip("; ")

    fee_tier = (p["fee"] / 1e4) if proto == "v3" else None  # hundredths-of-bps -> percent
    pool_label = f"{p['meta0']['symbol']}/{p['meta1']['symbol']}"
    if fee_tier:
        pool_label += f" {fee_tier:g}%"
    if proto == "v4" and p.get("hook"):
        pool_label += " (hooks)"

    # fee-read sanity: one bad RPC fee-growth read must not mint phantom fees
    # (or, after it reverts, phantom "claims") - compare against the 7-day
    # history and fall back to the last normal reading.
    hist = _fee_hist(rows_ledger, key, now)
    fee_outlier = _is_fee_outlier(f_usd, hist)
    if fee_outlier:
        last_good = None
        for h in reversed(hist):
            ref = [x["f_usd"] for x in hist if x is not h]
            if not _is_fee_outlier(h["f_usd"], ref):
                last_good = h
                break
        if last_good is not None:
            note = (note + f"; suspicious fee read (${f_usd:,.2f} vs ${last_good['f_usd']:,.2f} 7-day norm) - using last normal reading").strip("; ")
            f0_amt, f1_amt = last_good["f0"], last_good["f1"]
            f_usd = last_good["f_usd"]
            f_sats = sats_of(p["meta0"]["symbol"], f0_amt) + sats_of(p["meta1"]["symbol"], f1_amt)
        else:
            fee_outlier = False

    # ---------- baseline / claimed fees (spec 4.1) ----------
    ent = cache["positions"].get(key)
    if ent is None:
        ov = config.INITIAL_DEPOSITS_OVERRIDE.get(key)
        if ov and "usd" in ov:
            baseline = {
                "date": ov.get("date", now.strftime("%Y-%m-%d")),
                "usd": float(ov["usd"]),
                "t0": float(ov.get("token0", 0) or 0),
                "t1": float(ov.get("token1", 0) or 0),
                "claimed": float(ov.get("claimed_fees_usd", 0) or 0),
            }
            bts = ledger.parse_ts(baseline["date"] + " 00:00:00")
        else:
            baseline = {"date": now.strftime("%Y-%m-%d"), "usd": p_usd, "t0": t0_amt, "t1": t1_amt, "claimed": 0.0}
            bts = now
        ent = cache["positions"][key] = {
            "first_seen": ledger.iso(now), "last_seen": ledger.iso(now), "closed": False,
            "chain": chain, "protocol": proto, "tokenId": p["tokenId"], "pool": pool_label,
            "token0": p["meta0"]["symbol"], "token1": p["meta1"]["symbol"],
            "url": f"https://app.uniswap.org/positions/{proto}/{chain}/{p['tokenId']}",
            "claimed_fees_usd": baseline["claimed"], "baseline": baseline,
        }
        ent["baseline"]["_ts"] = ledger.iso(bts)
    else:
        ent["last_seen"] = ledger.iso(now)
        ent["closed"] = False  # a live, discovered position is open even if an earlier run errored
        baseline = ent["baseline"]
        ov = config.INITIAL_DEPOSITS_OVERRIDE.get(key)
        if ov and "usd" in ov:
            baseline = {
                "date": ov.get("date", baseline.get("date")),
                "usd": float(ov["usd"]),
                "t0": float(ov.get("token0", 0) or 0),
                "t1": float(ov.get("token1", 0) or 0),
                "claimed": float(ov.get("claimed_fees_usd", ent.get("claimed_fees_usd", 0)) or 0),
            }
            baseline["_ts"] = ledger.iso(ledger.parse_ts(baseline["date"] + " 00:00:00"))
            ent["baseline"] = baseline
        # claim detection: unclaimed fee *token amounts* dropped vs the previous
        # snapshot. Token amounts only change on a collect (or a bad read), so
        # price swings can no longer mint phantom claims - the old USD-value
        # comparison booked ~$1,682 of phantom claims on 2026-12-09. Skipped
        # when either snapshot's fee reading was an outlier.
        prev = hist[-1] if hist else None
        if prev is not None:
            prev_outlier = _is_fee_outlier(prev["f_usd"], hist[:-1])
            if fee_outlier or prev_outlier:
                note = (note + "; fee-claim check skipped (outlier fee reading)").strip("; ")
            else:
                c0 = max(prev["f0"] - f0_amt, 0.0)
                c1 = max(prev["f1"] - f1_amt, 0.0)
                c_usd = (c0 * prev["p0"] if prev["p0"] else 0.0) + (c1 * prev["p1"] if prev["p1"] else 0.0)
                if c_usd >= 0.005:
                    ent["claimed_fees_usd"] = float(ent.get("claimed_fees_usd", 0)) + c_usd
                    note = (note + f"; ~${c_usd:,.2f} fees claimed since last snapshot").strip("; ")
                    drop_sats = max(sats_of(p["meta0"]["symbol"], prev["f0"]) - sats_of(p["meta0"]["symbol"], f0_amt), 0.0) \
                        + max(sats_of(p["meta1"]["symbol"], prev["f1"]) - sats_of(p["meta1"]["symbol"], f1_amt), 0.0)
                    if drop_sats > 0:
                        ent["claimed_fees_sats"] = float(ent.get("claimed_fees_sats", 0)) + drop_sats

    claimed_total = float(ent.get("claimed_fees_usd", 0))
    cum = claimed_total + f_usd
    cum_sats = float(ent.get("claimed_fees_sats", 0)) + f_sats
    init_usd = float(baseline.get("usd") or 0)
    days = (now - ledger.parse_ts(baseline.get("_ts", ledger.iso(now)))).total_seconds() / 86400.0

    # ---------- spec 4.3 / 4.4 / 4.5 / 4.6 ----------
    yield_pct = (cum / init_usd * 100) if init_usd else None
    apy = metrics.apy_pct(cum / init_usd, days) if init_usd else None

    apy_7d = None
    mine = [r for r in rows_ledger if r.get("key") == key and r.get("cum_fees_usd") not in ("", None)]
    if mine:
        target = now - timedelta(days=7)
        best = min(mine, key=lambda r: abs((ledger.parse_ts(r["ts_utc"]) - target).total_seconds()))
        elapsed = (now - ledger.parse_ts(best["ts_utc"])).total_seconds() / 86400.0
        fees_7d = cum - float(best["cum_fees_usd"])
        if elapsed > 1 / 24 and p_usd > 0 and fees_7d > 0:
            try:
                apy_7d = metrics._cap_apy(((1 + fees_7d / p_usd) ** (365.0 / elapsed) - 1) * 100)
            except OverflowError:
                apy_7d = None
        elif fees_7d <= 0 and elapsed > 1 / 24:
            apy_7d = 0.0

    il = None
    if pr0 and pr1 and init_usd:
        hodl = (float(baseline.get("t0") or 0)) * pr0 + (float(baseline.get("t1") or 0)) * pr1
        if hodl > 0:
            il = ((p_usd - hodl) / hodl) * 100
    net_pnl = (p_usd + cum) - init_usd if init_usd else None

    return {
        "ts_utc": ledger.iso(now), "key": key, "chain": chain, "protocol": proto,
        "pool": pool_label, "fee_tier": fee_tier if fee_tier is not None else "",
        "token_id": p["tokenId"], "state": state,
        "tick": p["tick_now"], "tick_lower": p["tick_lower"], "tick_upper": p["tick_upper"],
        "liquidity": p["liquidity"],
        "token0": p["meta0"]["symbol"], "token1": p["meta1"]["symbol"],
        "t0_amt": t0_amt, "t1_amt": t1_amt, "f0_amt": f0_amt, "f1_amt": f1_amt,
        "t0_price": pr0, "t1_price": pr1, "spot_t0_in_t1": spot,
        "p_usd": p_usd, "f_usd": f_usd, "total_usd": p_usd + f_usd, "cum_fees_usd": cum,
        "cum_fees_sats": cum_sats,
        "init_usd": init_usd, "init_t0": baseline.get("t0"), "init_t1": baseline.get("t1"),
        "init_date": baseline.get("date"),
        "yield_pct": yield_pct, "apy_pct": apy, "apy_7d_pct": apy_7d,
        "il_pct": il, "net_pnl_usd": net_pnl,
        "data_source": "onchain", "note": note, "url": ent["url"],
    }


def run() -> int:
    now = ledger.now_utc()
    errors: list[str] = []
    notes: list[str] = []
    open_pos: list[dict] = []

    print(f"== discover {config.WALLET[:10]}… across {len(config.ACTIVE_CHAINS)} chains ==", file=sys.stderr)
    # Chains with a position already known (cache) raise alerts on RPC failure;
    # quiet chains the wallet has never used only print to stderr, so one dead
    # public RPC among the long tail cannot spam the alert feed every hour.
    known_chains = {k.split(":")[0] for k in ledger.load_cache().get("positions", {})}
    for chain in config.ACTIVE_CHAINS:
        if chain in config.V3:
            try:
                found = v3.discover(chain)
                open_pos.extend(found)
                if found:
                    print(f"  v3  {chain}: {len(found)}", file=sys.stderr)
            except Exception as e:  # noqa: BLE001
                if chain in known_chains:
                    errors.append(f"v3 {chain}: {e}")
                else:
                    print(f"  v3  {chain}: skipped ({str(e)[:90]})", file=sys.stderr)
        if chain in config.V4:
            try:
                found, n4 = v4.discover(chain)
                open_pos.extend(found)
                notes.extend(n4)
                if found:
                    print(f"  v4  {chain}: {len(found)}", file=sys.stderr)
            except Exception as e:  # noqa: BLE001
                if chain in known_chains:
                    errors.append(f"v4 {chain}: {e}")
                else:
                    print(f"  v4  {chain}: skipped ({str(e)[:90]})", file=sys.stderr)

    if open_pos:
        print(f"== pricing {len(open_pos)} positions ==", file=sys.stderr)
        for p in open_pos:
            p["meta0"] = v3.token_meta(p["chain"], p["token0"])
            p["meta1"] = v3.token_meta(p["chain"], p["token1"])
            d0, d1 = p["meta0"]["decimals"], p["meta1"]["decimals"]
            p["spot"] = metrics.price_t0_per_t1(p["sqrt_x96"], d0, d1)
        tokens = {}
        for p in open_pos:
            tokens[p["key"] + ":t0"] = (p["chain"], p["token0"], p["meta0"]["symbol"])
            tokens[p["key"] + ":t1"] = (p["chain"], p["token1"], p["meta1"]["symbol"])
        pr = prices.prices_for(tokens)
        for p in open_pos:
            p0, p1 = pr.get(p["key"] + ":t0"), pr.get(p["key"] + ":t1")
            # pool-anchor fallback when one leg is unpriced
            # spot = token0 per token1 (e.g. USDC per WETH): t1_usd = t0_usd * spot
            if p0 and not p1 and p["spot"]:
                p1 = p0 * p["spot"]
                pr[p["key"] + ":t1"] = p1
            elif p1 and not p0 and p["spot"]:
                p0 = p1 / p["spot"]
                pr[p["key"] + ":t0"] = p0
            p["price0"], p["price1"] = p0, p1

    cache = ledger.load_cache()
    rows_ledger = ledger.load_ledger()
    new_rows = []
    still_open = set()
    for p in open_pos:
        try:
            row = _compute(p, cache, rows_ledger, now)
            new_rows.append(row)
            still_open.add(p["key"])
        except Exception as e:  # noqa: BLE001
            import traceback
            errors.append(f"{p['key']}: {e}")
            traceback.print_exc()

    closed_now = []
    for key, ent in cache["positions"].items():
        if not ent.get("closed") and key not in still_open and key != "":
            ent["closed"] = True
            closed_now.append(key)

    ledger.append_rows(new_rows)
    ledger.save_cache(cache)

    nat = {}
    for chain in config.ACTIVE_CHAINS:
        try:
            nat[chain] = int(rpc.rpc_call(chain, "eth_getBalance", [config.WALLET, "latest"]), 16)
        except Exception as e:  # noqa: BLE001
            if chain in known_chains:
                errors.append(f"native balance {chain}: {e}")
            else:
                print(f"  native balance {chain}: skipped ({str(e)[:80]})", file=sys.stderr)

    md = report.render(new_rows, cache, nat, errors, notes, closed_now)
    with open(config.REPORT_FILE, "w", encoding="utf-8") as f:
        f.write(md)
    print(md)
    return 0


def main() -> int:
    if len(sys.argv) > 1 and sys.argv[1] == "report":
        try:
            with open(config.REPORT_FILE, encoding="utf-8") as f:
                print(f.read(), end="")
            return 0
        except FileNotFoundError:
            print("No report yet - run `python track.py` first.", file=sys.stderr)
            return 1
    return run()


if __name__ == "__main__":
    sys.exit(main())
