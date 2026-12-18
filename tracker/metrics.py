"""Yield math: v3/v4 tick sqrt-prices, principal decomposition, fee accrual,
and the spec's APY / IL / net-PnL formulas.

Price convention: on-chain sqrtPriceX96 = sqrt(raw token0 per raw token1) * 2^96.
Human spot price (token0 in token1 units) = (sqrtX96/2^96)^2 * 10^(d1-d0).
"""
from __future__ import annotations

Q128 = 2 ** 128


def sqrt_at(tick: float) -> float:
    """sqrt(1.0001^tick) - Uniswap v3/v4 tick sqrt-price (dimensionless)."""
    return 1.0001 ** (tick / 2.0)


def price_t1_per_t0(sqrt_x96: int, d0: int, d1: int) -> float:
    """Human price of token1 in token0 units, e.g. WETH/USDC pool: USDC per WETH.

    On-chain: sqrtPriceX96 = sqrt(raw1/raw0) * 2^96, and tick = ln(raw1/raw0)/ln(1.0001).
    """
    s = sqrt_x96 / 2 ** 96
    return s * s * (10.0 ** (d0 - d1))


def price_t0_per_t1(sqrt_x96: int, d0: int, d1: int) -> float:
    """Human price of token0 in token1 units, e.g. USDC/WETH pool: USDC per WETH."""
    s = sqrt_x96 / 2 ** 96
    return (10.0 ** (d1 - d0)) / (s * s)


def principal_amounts(liquidity: int, tl: int, tu: int, sqrt_x96: int):
    """Decompose an LP position into principal (a0_raw, a1_raw, in_range, state)."""
    if liquidity <= 0:
        return 0.0, 0.0, False, "closed"
    s_l, s_u = sqrt_at(tl), sqrt_at(tu)
    s_c = sqrt_x96 / 2 ** 96
    if s_c >= s_u:
        return 0.0, liquidity * (s_u - s_l), False, "above range"
    if s_c <= s_l:
        return liquidity * (1.0 / s_l - 1.0 / s_u), 0.0, False, "below range"
    return liquidity * (1.0 / s_c - 1.0 / s_u), liquidity * (s_c - s_l), True, "in range"


def v3_fees(owed0: int, owed1: int, fg0_in: int, fg1_in: int,
            fg0_last: int, fg1_last: int, liquidity: int):
    """Live unclaimed v3 fees in raw units: stored owed + fresh accrual."""
    if liquidity <= 0:
        return 0, 0
    u0 = owed0 + ((fg0_in - fg0_last) * liquidity) // Q128
    u1 = owed1 + ((fg1_in - fg1_last) * liquidity) // Q128
    return max(u0, 0), max(u1, 0)


def v4_fees(fg0_in: int, fg1_in: int, fg0_last: int, fg1_last: int, liquidity: int):
    """Live unclaimed v4 fees in raw units (no stored owed in core state)."""
    if liquidity <= 0:
        return 0, 0
    u0 = ((fg0_in - fg0_last) * liquidity) // Q128
    u1 = ((fg1_in - fg1_last) * liquidity) // Q128
    return max(u0, 0), max(u1, 0)


APY_CAP_PCT = 1_000_000.0  # >10,000,000% is not a meaningful annualized rate


def _cap_apy(r: float) -> float | None:
    """Return the annualized rate, or None if it is astronomically large
    (tiny elapsed window + non-zero fees) and therefore meaningless."""
    try:
        finite = r == r and r not in (float("inf"), float("-inf"))
    except Exception:  # noqa: BLE001
        return None
    return r if (finite and abs(r) <= APY_CAP_PCT) else None


def apy_pct(fees_ratio: float, days: float) -> float | None:
    """(1 + fees_ratio)^(365/days) - 1, in percent. None if not computable."""
    if days <= 1 / 24 or fees_ratio <= -1:
        return None
    try:
        return _cap_apy(((1 + fees_ratio) ** (365.0 / days) - 1.0) * 100.0)
    except OverflowError:
        return None  # short sample + high ratio -> not meaningfully annualizable
