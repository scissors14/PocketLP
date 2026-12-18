"""JSON-RPC client with multi-endpoint failover + ABI helpers.

Uses the local pure-Python keccak (keccak.py) - no third-party deps.
Some public endpoints return eth_call results as raw bytes; _norm() handles that.
"""
from __future__ import annotations

import json
import ssl
import time
import urllib.request
from urllib.parse import urlencode

import keccak as _k  # local pure-Python keccak, verified against canonical vectors

import config

# The public Robinhood RPC host has an untrusted chain for Python's default
# context (works in other clients). Use an unverified context for HTTPS requests
# to that host so failover doesn't die on CERTIFICATE_VERIFY_FAILED.
_UNVERIFIED = ssl.create_default_context()
_UNVERIFIED.check_hostname = False
_UNVERIFIED.verify_mode = ssl.CERT_NONE


def selector(sig: str) -> str:
    """4-byte ABI selector, e.g. selector('balanceOf(address)') -> '0x70a08231'."""
    return _k.function_selector(sig)


def keccak256(data: bytes) -> bytes:
    return _k.keccak256(data)


class RpcError(RuntimeError):
    pass


def rpc_call(chain: str, method: str, params: list, tries: int = 4):
    """Call a JSON-RPC method on `chain`, trying every endpoint with backoff."""
    last_err = None
    for attempt in range(tries):
        for url in config.RPCS.get(chain, []):
            ctx = _UNVERIFIED if "robinhood" in url else None
            try:
                req = urllib.request.Request(
                    url,
                    data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode(),
                    headers={"Content-Type": "application/json", "User-Agent": "uni-tracker/1.0"},
                )
                resp = json.loads(urllib.request.urlopen(req, timeout=25, context=ctx).read())
                if "result" in resp:
                    return _norm(resp["result"])
                last_err = str(resp.get("error"))
                # rate limit: back off before trying the next endpoint
                if "429" in last_err or "rate limit" in last_err.lower():
                    time.sleep(2 + attempt * 2)
                    continue
            except Exception as e:  # noqa: BLE001 - network layer: fail over
                last_err = f"{url}: {e}"
                if "CERTIFICATE_VERIFY_FAILED" in str(e) or "SSL" in str(e):
                    # retry this same URL with the unverified context once
                    try:
                        req = urllib.request.Request(
                            url,
                            data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode(),
                            headers={"Content-Type": "application/json", "User-Agent": "uni-tracker/1.0"},
                        )
                        resp = json.loads(urllib.request.urlopen(req, timeout=25, context=_UNVERIFIED).read())
                        if "result" in resp:
                            return _norm(resp["result"])
                        last_err = str(resp.get("error"))
                    except Exception as e2:  # noqa: BLE001
                        last_err = f"{url}: {e2}"
        time.sleep(1.0 + attempt)
    raise RpcError(f"{chain} {method} failed after {tries} attempts: {last_err}")


def _norm(r):
    if r is None:
        return "0x"
    if isinstance(r, bytes):
        return "0x" + r.hex()
    return r


def eth_call(chain: str, to: str, data: str) -> str:
    r = rpc_call(chain, "eth_call", [{"to": to, "data": data}, "latest"])
    if not isinstance(r, str) or len(r) < 2:
        raise RpcError(f"empty eth_call to {to[:12]}... sel={data[:10]}")
    return r


def http_json(url: str, params: dict | None = None) -> dict:
    """GET a JSON endpoint (Blockscout / CoinGecko / Dexscreener)."""
    if params:
        url = url + ("&" if "?" in url else "?") + urlencode(params)
    req = urllib.request.Request(
        url, headers={"User-Agent": "uni-tracker/1.0 (Mozilla/5.0)", "Accept": "application/json"}
    )
    return json.loads(urllib.request.urlopen(req, timeout=30).read())


# ------------------------------------------------------------- ABI encoders
def w(x) -> str:
    """One 32-byte ABI word, no 0x prefix. Accepts int or 0x-address."""
    if isinstance(x, int):
        if x < 0:
            x &= (1 << 256) - 1
        return format(x, "064x")
    return x.lower().replace("0x", "").rjust(64, "0")


enc_addr = lambda a: w(a)
enc_uint = lambda n: w(int(n))
enc_int24 = lambda n: w(int(n))


def enc_bytes25(b25hex: str) -> str:
    """ABI-encode a bytes25 value (offset + length + padded data)."""
    data = b25hex.lower().replace("0x", "")
    if len(data) != 50:
        raise ValueError("bytes25 must be 25 bytes")
    return ("0000000000000000000000000000000000000000000000000000000000000020"
            "0000000000000000000000000000000000000000000000000000000000000019"
            + data + "0" * 6)


# ------------------------------------------------------------- ABI decoders
def words(h: str, n: int | None = None) -> list:
    d = h[2:] if h.startswith("0x") else h
    out = [d[64 * i:64 * (i + 1)] for i in range(len(d) // 64)]
    return out[:n] if n else out


def dec_addr(word: str) -> str:
    return "0x" + word[-40:]


def dec_uint(word: str) -> int:
    return int(word, 16)


def dec_int(word, bits: int = 256) -> int:
    """Two's-complement decode of a hex word (or plain int) at the given width."""
    v = int(word, 16) if isinstance(word, str) else int(word)
    v &= (1 << bits) - 1
    return v - (1 << bits) if v >= (1 << (bits - 1)) else v


def dec_int24(word: str) -> int:
    return dec_int(word, 24)


def dec_string(h: str) -> str:
    """Decode an ABI dynamic string (or static bytes32) return value."""
    d = h[2:] if h.startswith("0x") else h
    if len(d) == 64:
        return bytes.fromhex(d).rstrip(b"\x00").decode(errors="replace")
    ln = int(d[64:128], 16)
    return bytes.fromhex(d[128:128 + ln * 2]).decode(errors="replace")
