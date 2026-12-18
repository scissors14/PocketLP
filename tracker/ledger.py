"""CSV yield ledger + JSON position cache (spec: LEDGER_FILE / POSITION_CACHE_FILE)."""
from __future__ import annotations

import csv
import json
import os
from datetime import datetime, timezone

import config

CSV_FIELDS = [
    "ts_utc", "key", "chain", "protocol", "pool", "fee_tier", "token_id", "state",
    "tick", "tick_lower", "tick_upper", "liquidity",
    "token0", "token1", "t0_amt", "t1_amt", "f0_amt", "f1_amt",
    "t0_price", "t1_price", "spot_t0_in_t1",
    "p_usd", "f_usd", "total_usd", "cum_fees_usd", "cum_fees_sats",
    "init_usd", "init_t0", "init_t1",
    "yield_pct", "apy_pct", "apy_7d_pct", "il_pct", "net_pnl_usd",
    "data_source", "note",
]


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def parse_ts(s: str) -> datetime:
    return datetime.strptime(s, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)


def load_ledger() -> list[dict]:
    if not os.path.exists(config.LEDGER_FILE):
        return []
    with open(config.LEDGER_FILE, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def append_rows(rows: list[dict]):
    # one-time header migration: file header may predate newly added columns
    if os.path.exists(config.LEDGER_FILE):
        with open(config.LEDGER_FILE, newline="", encoding="utf-8") as f:
            old_header = next(csv.reader(f), None)
        if old_header is not None and old_header != list(CSV_FIELDS):
            with open(config.LEDGER_FILE, newline="", encoding="utf-8") as f:
                old_rows = list(csv.reader(f))
            old_header, data = old_rows[0], old_rows[1:]
            migrated = []
            for r in data:
                r = r + [""] * (len(old_header) - len(r))  # pad short rows
                if len(r) == len(CSV_FIELDS):
                    migrated.append(r)  # already in the new layout
                else:
                    migrated.append([r[old_header.index(f)] if f in old_header else ""
                                     for f in CSV_FIELDS])
            with open(config.LEDGER_FILE, "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(list(CSV_FIELDS))
                w.writerows(migrated)
    new = not os.path.exists(config.LEDGER_FILE)
    with open(config.LEDGER_FILE, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        if new:
            w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in CSV_FIELDS})


def load_cache() -> dict:
    if os.path.exists(config.CACHE_FILE):
        with open(config.CACHE_FILE, encoding="utf-8") as f:
            return json.load(f)
    return {"wallet": config.WALLET, "updated_at": None, "positions": {}}


def save_cache(cache: dict):
    cache["updated_at"] = iso(now_utc())
    with open(config.CACHE_FILE, "w", encoding="utf-8") as f:
        json.dump(cache, f, indent=2)
