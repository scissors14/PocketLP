"""Uniswap v3: position discovery + live state (read-only).

Discovery is direct PM enumeration (balanceOf + tokenOfOwnerByIndex + positions) -
far more reliable than log scanning. Live fees use TickLens.getFeeGrowthInside so
unclaimed fees reflect the current moment, not the last collect.
"""
from __future__ import annotations

import config
import rpc

SEL = {
    "balanceOf": rpc.selector("balanceOf(address)"),
    "tokenOfOwnerByIndex": rpc.selector("tokenOfOwnerByIndex(address,uint256)"),
    "positions": rpc.selector("positions(uint256)"),
    "getPool": rpc.selector("getPool(address,address,uint24)"),
    "slot0": rpc.selector("slot0()"),
    "fgGlobal0": rpc.selector("feeGrowthGlobal0X128()"),
    "fgGlobal1": rpc.selector("feeGrowthGlobal1X128()"),
    "tickInfo": rpc.selector("tickInfo(int24)"),
    "symbol": rpc.selector("symbol()"),
    "decimals": rpc.selector("decimals()"),
    "name": rpc.selector("name()"),
}

_meta_cache: dict = {}


def token_meta(chain: str, addr: str) -> dict:
    """ERC20 (or native) symbol/decimals, cached per (chain, address)."""
    key = (chain, addr.lower())
    if key in _meta_cache:
        return _meta_cache[key]
    if addr.lower() == config.NATIVE:
        m = {"address": addr, "symbol": config.NATIVE_SYMBOL.get(chain, "NATIVE"), "name": "Native", "decimals": 18}
    else:
        sym, dec, nm = "UNKNOWN", 18, None
        try:
            sym = rpc.dec_string(rpc.eth_call(chain, addr, SEL["symbol"])) or "UNKNOWN"
        except Exception:
            pass
        try:
            dec = int(rpc.eth_call(chain, addr, SEL["decimals"]), 16)
        except Exception:
            pass
        try:
            nm = rpc.dec_string(rpc.eth_call(chain, addr, SEL["name"]))
        except Exception:
            pass
        m = {"address": addr, "symbol": sym, "name": nm, "decimals": dec}
    _meta_cache[key] = m
    return m


_ticklens_ok: dict = {}  # (kept for reference; fee math now uses pool-native getters)


def discover(chain: str) -> list[dict]:
    """All OPEN v3 positions for the wallet on `chain`, with live pool state."""
    v3 = config.V3[chain]
    n = int(rpc.eth_call(chain, v3["pm"], SEL["balanceOf"] + rpc.enc_addr(config.WALLET)), 16)
    out = []
    for i in range(n):
        tid = int(rpc.eth_call(chain, v3["pm"], SEL["tokenOfOwnerByIndex"] + rpc.enc_addr(config.WALLET) + rpc.enc_uint(i)), 16)
        try:
            pos = _read(chain, tid, v3)
        except Exception:
            continue
        if pos:
            out.append(pos)
    return out


def _read(chain: str, tid: int, v3cfg: dict) -> dict | None:
    d = rpc.eth_call(chain, v3cfg["pm"], SEL["positions"] + rpc.enc_uint(tid))[2:]
    if len(d) < 12 * 64:
        return None
    (nonce, operator, token0, token1, fee_w, tl_w, tu_w,
     liq_w, fg0l_w, fg1l_w, owed0_w, owed1_w) = [d[64 * i:64 * (i + 1)] for i in range(12)]
    token0, token1 = rpc.dec_addr(token0), rpc.dec_addr(token1)
    fee, tl, tu = int(fee_w, 16), rpc.dec_int24(tl_w), rpc.dec_int24(tu_w)
    liq, fg0l, fg1l = int(liq_w, 16), int(fg0l_w, 16), int(fg1l_w, 16)
    owed0, owed1 = int(owed0_w, 16), int(owed1_w, 16)
    if liq == 0:
        return None  # closed positions are burned; shouldn't be enumerated

    pool = rpc.dec_addr(rpc.eth_call(chain, v3cfg["factory"], SEL["getPool"] + rpc.enc_addr(token0) + rpc.enc_addr(token1) + rpc.enc_uint(fee)))
    r = rpc.eth_call(chain, pool, SEL["slot0"])
    sqrt_x96 = int(r[2:66], 16)  # uint160 is right-aligned in the 32-byte word
    tick_now = rpc.dec_int24(r[66:130])

    # live fee growth inside [tl, tu]. Two data paths:
    #  1) pool-native functions: inside = global - outside(tl) - outside(tu)
    #  2) raw storage (pools lacking tickInfo): tickInfo mapping, canonical slot 5,
    #     Tick.Info = {u128 liqGross | u128 liqNet} @base, fgOut0 @base+1, fgOut1 @base+2
    fg0_in = fg1_in = 0
    fees_live = False
    try:
        r0 = rpc.eth_call(chain, pool, SEL["fgGlobal0"])
        r1 = rpc.eth_call(chain, pool, SEL["fgGlobal1"])
        g0, g1 = int(r0, 16), int(r1, 16)
        try:
            rt = rpc.eth_call(chain, pool, SEL["tickInfo"] + rpc.enc_int24(tl))
            ru = rpc.eth_call(chain, pool, SEL["tickInfo"] + rpc.enc_int24(tu))
            fg0_in = g0 - int(rt[130:194], 16) - int(ru[130:194], 16)
            fg1_in = g1 - int(rt[194:258], 16) - int(ru[194:258], 16)
        except Exception:
            # fallback: read the tickInfo mapping straight from storage
            def _outside(t: int) -> tuple[int, int]:
                key = (t & ((1 << 256) - 1)).to_bytes(32, "big")
                ms = int.from_bytes(rpc.keccak256(key + (5).to_bytes(32, "big")), "big")
                w1 = rpc.rpc_call(chain, "eth_getStorageAt", [pool, hex(ms + 1), "latest"])
                w2 = rpc.rpc_call(chain, "eth_getStorageAt", [pool, hex(ms + 2), "latest"])
                return int(w1, 16), int(w2, 16)
            o0_tl, o1_tl = _outside(tl)
            o0_tu, o1_tu = _outside(tu)
            fg0_in = g0 - o0_tl - o0_tu
            fg1_in = g1 - o1_tl - o1_tu
        fees_live = True
    except Exception:
        pass  # fall back to stored owed amounts only

    return {
        "key": f"{chain}:v3:{tid}", "chain": chain, "protocol": "v3", "tokenId": tid,
        "token0": token0, "token1": token1, "fee": fee,
        "tick_lower": tl, "tick_upper": tu, "liquidity": liq,
        "sqrt_x96": sqrt_x96, "tick_now": tick_now,
        "fg0_in": fg0_in, "fg1_in": fg1_in, "fg0_last": fg0l, "fg1_last": fg1l,
        "owed0": owed0, "owed1": owed1, "fees_live": fees_live,
    }
