"""USD price resolution without paid APIs or keys.

Order per token: stablecoin peg -> $1.00 ; (chain,address) CoinGecko id map ;
symbol CoinGecko map ; Dexscreener token-price API ; (caller-side pool anchor).
"""
from __future__ import annotations

import time

import config
import rpc

STABLES = {"USDC", "USDCE", "USDT", "DAI", "USDS", "PYUSD", "GUSD", "USDB", "FRAX", "USD1", "USDE", "SUSDE", "BUSD", "FDUSD"}

_CHAIN_ID = {"ethereum": 1, "arbitrum": 42161, "base": 8453, "optimism": 10, "polygon": 137}


def prices_for(tokens: dict) -> dict:
    """tokens: key -> (chain, address, symbol). Returns key -> usd float (or missing)."""
    out: dict[str, float] = {}
    by_cg: dict[str, list[str]] = {}
    unknown: dict[str, tuple[str, str]] = {}

    for key, (chain, addr, sym) in tokens.items():
        a = (addr or "").lower()
        s = (sym or "").upper()
        if s in STABLES:
            out[key] = 1.0
            continue
        if a == config.NATIVE:
            cg = config.COINGECKO_BY_ADDR.get((chain, a))
            if cg:
                by_cg.setdefault(cg, []).append(key)
                continue
        cg = config.COINGECKO_BY_ADDR.get((chain, a)) or config.COINGECKO_BY_SYMBOL.get(s)
        if cg:
            by_cg.setdefault(cg, []).append(key)
        else:
            unknown[key] = (chain, a)

    if by_cg:
        ids = sorted(by_cg)
        for i in range(0, len(ids), 10):
            chunk = ids[i:i + 10]
            try:
                j = rpc.http_json("https://api.coingecko.com/api/v3/simple/price",
                                  {"ids": ",".join(chunk), "vs_currencies": "usd"})
                for cid in chunk:
                    p = (j.get(cid) or {}).get("usd")
                    if p:
                        for key in by_cg[cid]:
                            out[key] = float(p)
            except Exception:
                pass
            time.sleep(0.5)

    for key, (chain, addr) in unknown.items():
        if key in out or not addr:
            continue
        p = _dexscreener(chain, addr)
        if p:
            out[key] = p
    return out


def _dexscreener(chain: str, addr: str) -> float | None:
    try:
        j = rpc.http_json(f"https://api.dexscreener.com/latest/dex/tokens/{addr}")
    except Exception:
        return None
    pairs = j.get("pairs") or []
    if not pairs:
        return None

    def best(sub):
        top = None
        for p in sub:
            liq = ((p.get("liquidity") or {}).get("usd")) or 0
            if p.get("priceUsd") and (top is None or liq > top[0]):
                top = (liq, float(p["priceUsd"]))
        return top[1] if top else None

    cid = _CHAIN_ID.get(chain)
    if cid:
        p = best([p for p in pairs if p.get("chainId") == cid])
        if p:
            return p
    return best(pairs)
