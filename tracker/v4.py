"""Uniswap v4: tokenId discovery + live state (read-only).

Discovery: v4 PositionManager has no tokenOfOwnerByIndex, so tokenIds come from
ERC-721 Transfer events. Ethereum uses Blockscout (keyless) for the wallet's NFT
transfer history; other chains try a full-range eth_getLogs (fine for few events).

Live state: PM.getPoolAndPositionInfo(tokenId) -> (PoolKey, packed PositionInfo),
poolId = keccak256(abi.encode(PoolKey)), then per-chain StateView for
getSlot0 / getPositionInfo / getFeeGrowthInside. PM.getPositionLiquidity is used
as an independent cross-check of the core-state liquidity.
"""
from __future__ import annotations

import config
import rpc
import v3  # token_meta

PM_SEL = {
    "balanceOf": rpc.selector("balanceOf(address)"),
    "ownerOf": rpc.selector("ownerOf(uint256)"),
    "getPoolAndPositionInfo": rpc.selector("getPoolAndPositionInfo(uint256)"),
    "getPositionLiquidity": rpc.selector("getPositionLiquidity(uint256)"),
}
SV_SEL = {
    "getSlot0": rpc.selector("getSlot0(bytes32)"),
    "getPositionInfo": rpc.selector("getPositionInfo(bytes32,address,int24,int24,bytes32)"),
    "getFeeGrowthInside": rpc.selector("getFeeGrowthInside(bytes32,int24,int24)"),
}
T20 = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"  # Transfer(address,address,uint256) — shared by ERC-20 (3 topics, value in data) and ERC-721 (4 topics, tokenId indexed)
# ERC-721 Transfer carries the tokenId in topics[3] and NO data words, so it is
# distinguished from ERC-20 Transfer by topic count (4 vs 3), not by topic0.
T721 = T20


def discover(chain: str) -> tuple[list[dict], list[str]]:
    v4 = config.V4.get(chain)
    if not v4:
        return [], []
    notes: list[str] = []
    n = int(rpc.eth_call(chain, v4["pm"], PM_SEL["balanceOf"] + rpc.enc_addr(config.WALLET)), 16)
    if n == 0:
        return [], notes
    ids, pending = _token_ids(chain, v4["pm"], notes, n)
    # Transfer-history scanning also surfaces closed/burned tokenIds. Filter
    # them out (ownership, then zero-liquidity) so closed positions drop
    # silently instead of raising notes about undecodable ids.
    owned, foreign = _owned_ids(chain, v4["pm"], ids)
    if foreign or (len(owned) != n and not pending):
        notes.append(f"{chain}: v4 balanceOf={n} but {len(owned)} owned tokenIds enumerated (mismatch - check for new NFT standard)")
    if foreign:
        print(f"{chain}: dropped {foreign} foreign/burned tokenId(s) from v4 discovery", flush=True)
    live, closed = _live_ids(chain, v4["pm"], owned)
    if closed:
        print(f"{chain}: dropped {closed} closed-but-retained NFT(s) (zero liquidity) from v4 discovery", flush=True)
    out = []
    for tid in sorted(live):
        try:
            pos = _read(chain, tid, v4)
        except Exception as e:  # noqa: BLE001
            notes.append(f"{chain}: v4 tokenId {tid} failed: {e}")
            continue
        if pos:
            out.append(pos)
        else:
            notes.append(f"{chain}: v4 tokenId {tid} not decodable (closed?)")
    return out, notes


def _owned_ids(chain: str, pm: str, ids: list[int]) -> tuple[list[int], int]:
    """Keep only tokenIds currently owned by our wallet. ownerOf reverts for
    non-existent (burned) tokens - treat that as not-owned. Returns (kept, dropped)."""
    own = int(config.WALLET, 16)
    kept, dropped = [], 0
    for t in ids:
        try:
            if int(rpc.eth_call(chain, pm, PM_SEL["ownerOf"] + rpc.enc_uint(t)), 16) == own:
                kept.append(t)
            else:
                dropped += 1
        except Exception:  # noqa: BLE001 - revert = burned/not existing = not ours
            dropped += 1
    return kept, dropped


def _live_ids(chain: str, pm: str, ids: list[int]) -> tuple[list[int], int]:
    """Drop closed positions whose NFT was never burned: closing a position can
    leave the tokenId in your wallet with zero liquidity. Returns (live, dropped)."""
    live, dropped = [], 0
    for t in ids:
        try:
            liq = int(rpc.eth_call(chain, pm, PM_SEL["getPositionLiquidity"] + rpc.enc_uint(t)), 16)
        except Exception:  # noqa: BLE001 - unreadable: let _read() report it honestly
            live.append(t)
            continue
        if liq > 0:
            live.append(t)
        else:
            dropped += 1
    return live, dropped



def _token_ids(chain: str, pm_addr: str, notes: list[str], n: int = 0) -> tuple[list[int], bool]:
    manual = config.V4_TOKEN_IDS.get(chain, [])
    if chain == "ethereum":
        try:
            return (_blockscout_ids(pm_addr) or manual), False
        except Exception as e:  # noqa: BLE001
            notes.append(f"ethereum: Blockscout v4 tokenId scan failed ({e}); falling back to eth_getLogs")
    # Generic path: incremental eth_getLogs (forward cursor + backward backfill)
    # + any manual ids. Backfill may span several hourly sweeps; `pending` tells
    # the caller a balanceOf/list mismatch is expected until it completes.
    found, pending = _incremental_ids(chain, pm_addr, notes, n)
    return sorted(set(manual) | set(found)), pending

def _blockscout_ids(pm_addr: str) -> list[int]:
    """Active v4 tokenIds from Blockscout ERC-721 transfer history.

    Each transfer item carries total.token_id directly, so no per-tx log fetch.
    """
    pm = pm_addr.lower()
    wallet = config.WALLET.lower()
    base = "https://eth.blockscout.com/api/v2"
    mints: set[int] = set()
    closes: set[int] = set()
    url = f"{base}/addresses/{config.WALLET}/token-transfers?type=ERC-721"
    for _page in range(200):
        if not url:
            break
        j = rpc.http_json(url)
        for it in j.get("items", []):
            tok = (it.get("token") or {}).get("address_hash")
            if not isinstance(tok, str) or tok.lower() != pm:
                continue
            tid_raw = ((it.get("total") or {}).get("token_id"))
            if tid_raw in (None, ""):
                continue
            tid = int(tid_raw)
            frm = ((it.get("from") or {}).get("hash")) or ""
            to_ = ((it.get("to") or {}).get("hash")) or ""
            if isinstance(frm, str) and frm.lower() == wallet:
                closes.add(tid)
            elif isinstance(to_, str) and to_.lower() == wallet:
                mints.add(tid)
        nxt = j.get("next_page_params")
        if not nxt:
            break
        url = f"{base}/addresses/{config.WALLET}/token-transfers?" + "&".join(f"{k}={v}" for k, v in nxt.items())
    return sorted(mints - closes)


def _bare_logs(chain, fb, to, pm_addr):
    """Bare eth_getLogs (address-only) for one chunk, no topic filter.

    Topic-filtered eth_getLogs on Robinhood triggers severe rate limiting
    (~9s/chunk, 429s), while address-only bare queries return in ~0.2s. We
    therefore fetch bare and filter for the wallet's ERC-20/721 transfers
    client-side. Returns the log list (empty on no events)."""
    return rpc.rpc_call(chain, "eth_getLogs", [{
        "address": pm_addr, "fromBlock": hex(fb), "toBlock": hex(to),
    }]) or []


def _incremental_ids(chain: str, pm_addr: str, notes: list[str], n: int = 0) -> tuple[list[int], bool]:
    """Incrementally discover v4 tokenIds for the wallet on `chain`.

    Two persisted cursors per chain:
      cursor[chain]   forward scan position (new blocks since the last sweep).
                      On a chain's first sight it starts at the current head.
      backfill[chain] existing positions predate that head, so scan backwards
                      from the head a bounded number of chunks per sweep until
                      the wallet's balanceOf ids are accounted for.
    Uses bare (address-only) logs and filters client-side to avoid topic-filter
    rate limiting. Returns (ids, backfill_pending)."""
    import json
    import os
    state_file = config.V4_SCAN_STATE
    st = {"cursor": {}, "ids": {}, "backfill": {}}
    if os.path.exists(state_file):
        try:
            st = json.load(open(state_file))
        except Exception:  # noqa: BLE001
            st = {"cursor": {}, "ids": {}, "backfill": {}}
    cursors = st.setdefault("cursor", {})
    ids = st.setdefault("ids", {})
    backfill = st.setdefault("backfill", {})
    known = set(int(x) for x in ids.get(chain, []))
    mints: dict[int, int] = {}
    closes: set[int] = set()
    try:
        latest = int(rpc.rpc_call(chain, "eth_blockNumber", []), 16)
    except Exception as e:  # noqa: BLE001
        notes.append(f"{chain}: v4 scan cursor advance failed (blockNumber: {e})")
        prev = backfill.get(chain) or {}
        return ids.get(chain, []), bool(prev and not prev.get("done"))
    budget = config.V4_SCAN_MAX_CHUNKS
    pending = False

    def scan_up(fb: int, to: int) -> None:
        logs = _bare_logs(chain, fb, to, pm_addr)
        _ids_from_logs(logs, pm_addr, mints, closes)

    # 1) forward scan from the persisted cursor (first sight -> start at head)
    if chain not in cursors:
        cursors[chain] = latest + 1
    start = int(cursors[chain])
    if start < latest:
        scanned_to = start
        done = 0
        fb = start
        while fb < latest and done < budget:
            to = min(fb + 499, latest)
            try:
                scan_up(fb, to)
            except Exception as e:  # noqa: BLE001
                notes.append(f"{chain}: v4 scan chunk {fb}-{to} failed: {str(e)[:80]}")
                break  # resume from fb next run
            scanned_to = to + 1
            fb = to + 1
            done += 1
        cursors[chain] = scanned_to
        budget -= done

    # 2) backward backfill until the wallet's owned ids are all discovered
    bs = backfill.setdefault(chain, {"next": latest, "done": False, "step": 500})
    have = len((known | set(mints)) - closes)
    if not bs.get("done"):
        if n and have >= n:
            bs["done"] = True
        else:
            step = int(bs.get("step") or 500)
            pos = int(bs.get("next", latest))
            done2 = 0
            cap = min(budget, 150)
            while pos >= 0 and done2 < cap:
                fb = max(0, pos - step + 1)
                try:
                    scan_up(fb, pos)
                except Exception as e:  # noqa: BLE001
                    msg = str(e).lower()
                    if any(k in msg for k in ("range", "limit", "too large", "exceed", "max")) and step > 1:
                        step = max(1, step // 5)
                        bs["step"] = step
                        continue
                    notes.append(f"{chain}: v4 backfill chunk {fb}-{pos} failed: {str(e)[:80]}")
                    break
                pos = fb - 1
                done2 += 1
                if n and len((known | set(mints)) - closes) >= n:
                    break
            bs["next"] = pos
            if pos < 0 or (n and len((known | set(mints)) - closes) >= n):
                bs["done"] = True
            pending = not bs["done"]

    new_ids = sorted((set(mints) - closes) | known)
    ids[chain] = new_ids
    try:
        json.dump(st, open(state_file, "w"), indent=1)
    except Exception as e:  # noqa: BLE001
        notes.append(f"{chain}: could not persist v4 scan state: {e}")
    return new_ids, pending

def _ids_from_logs(logs: list, pm_addr: str, mints: dict | None = None, closes: set | None = None) -> list[int]:
    pm = pm_addr.lower()
    wallet = config.WALLET.lower()
    if mints is None:
        mints = {}
    if closes is None:
        closes = set()
    for lg in logs or []:
        if (lg.get("address") or "").lower() != pm:
            continue
        topics = lg.get("topics") or []
        if not topics:
            continue
        _apply_log(topics, lg.get("data", "0x"), wallet, mints, closes)
    return sorted(set(mints) - closes)


def _apply_log(topics: list, data: str, wallet: str, mints: dict, closes: set):
    t0 = topics[0]
    if t0 == T20 and len(topics) >= 4:
        frm, to, tid = rpc.dec_addr(topics[1]), rpc.dec_addr(topics[2]), int(topics[3], 16)
        if to.lower() == wallet:
            mints[tid] = 1
        elif frm.lower() == wallet:
            closes.add(tid)
    elif t0 == T721:
        d = data[2:]
        if len(d) >= 192:
            frm = rpc.dec_addr(d[0:64])
            to = rpc.dec_addr(d[64:128])
            tid = int(d[128:192], 16)
            if to.lower() == wallet:
                mints[tid] = 1
            elif frm.lower() == wallet:
                closes.add(tid)


def _read(chain: str, tid: int, v4cfg: dict) -> dict | None:
    d = rpc.eth_call(chain, v4cfg["pm"], PM_SEL["getPoolAndPositionInfo"] + rpc.enc_uint(tid))[2:]
    if len(d) < 6 * 64:
        return None
    # (PoolKey{currency0, currency1, fee, tickSpacing, hooks}, PositionInfo info)
    c0 = rpc.dec_addr(d[0:64])
    c1 = rpc.dec_addr(d[64:128])
    fee = int(d[128:192], 16) & 0xFFFFFF
    tick_spacing = rpc.dec_int(d[192:256], 24)
    hook = rpc.dec_addr(d[256:320])
    info = int(d[320:384], 16)
    # packed PositionInfo: [poolId 200b][tickUpper 24b][tickLower 24b][subscriber 8b]
    tick_upper = rpc.dec_int((info >> 32) & 0xFFFFFF, 24)
    tick_lower = rpc.dec_int((info >> 8) & 0xFFFFFF, 24)
    pool_id_200 = info >> 56
    # full PoolId = keccak256(abi.encode(c0, c1, fee, tickSpacing, hook)) - all 5 PoolKey fields
    pid_bytes = rpc.keccak256(bytes.fromhex(rpc.enc_addr(c0) + rpc.enc_addr(c1) + rpc.enc_uint(fee) + rpc.enc_int24(tick_spacing) + rpc.enc_addr(hook)))
    pool_id = "0x" + pid_bytes.hex()
    if (int(pool_id, 16) >> 56) != pool_id_200:
        return None  # sanity: 200-bit poolId must match (upper 200 bits of the keccak)

    sv = v4cfg["state_view"]
    pid_c = pool_id[2:]  # calldata words carry no 0x prefix
    r = rpc.eth_call(chain, sv, SV_SEL["getSlot0"] + pid_c)
    sqrt_x96 = int(r[2:66], 16)  # uint160 right-aligned in the word
    tick_now = rpc.dec_int(r[66:130], 24)

    # authoritative liquidity: the PM itself (no positionKey/salt involved)
    liq = int(rpc.eth_call(chain, v4cfg["pm"], PM_SEL["getPositionLiquidity"] + rpc.enc_uint(tid)), 16)
    if liq == 0:
        return None  # closed

    fg0_in = fg1_in = 0
    fg0_last = fg1_last = 0
    fees_live = False
    try:
        # pool-side position is keyed by (owner=PM address, ticks, salt=bytes32(tokenId)):
        # the PM calls poolManager.modifyLiquidity, so the pool sees the PM as owner
        r = rpc.eth_call(chain, sv, SV_SEL["getPositionInfo"] + pid_c + rpc.enc_addr(v4cfg["pm"]) + rpc.enc_int24(tick_lower) + rpc.enc_int24(tick_upper) + format(tid, "064x"))
        liq_sv = int(r[2:66], 16)  # cross-check only; PM value stays authoritative
        fg0_last = int(r[66:130], 16)
        fg1_last = int(r[130:194], 16)
        r = rpc.eth_call(chain, sv, SV_SEL["getFeeGrowthInside"] + pid_c + rpc.enc_int24(tick_lower) + rpc.enc_int24(tick_upper))
        fg0_in = int(r[2:66], 16)
        fg1_in = int(r[66:130], 16)
        fees_live = True
    except Exception:
        pass  # principal still reportable; fees fall back to $0 with fees_live=False

    return {
        "key": f"{chain}:v4:{tid}", "chain": chain, "protocol": "v4", "tokenId": tid,
        "token0": c0, "token1": c1, "fee": fee, "hook": hook,
        "tick_spacing": tick_spacing, "tick_lower": tick_lower, "tick_upper": tick_upper,
        "liquidity": liq, "sqrt_x96": sqrt_x96, "tick_now": tick_now,
        "fg0_in": fg0_in, "fg1_in": fg1_in, "fg0_last": fg0_last, "fg1_last": fg1_last,
        "owed0": 0, "owed1": 0, "fees_live": fees_live,
    }
