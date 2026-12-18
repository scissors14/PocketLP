"""Pure-Python Keccak-256 (Ethereum variant, pad byte 0x01).

No third-party crypto deps. Verified against the canonical vectors:
    keccak256(b"")    == c5d2460186f7233c927e7db2dcc703c0e500b653ca82273b7bfad8045d85a470
    keccak256(b"abc") == 4e03657aea45a94fc7d47ba826c8d667c0d1e6e33a64a036ec44f58fa12d6c45
"""
from __future__ import annotations

_MASK64 = (1 << 64) - 1

# Round constants for Keccak-f[1600] (24 rounds).
_RC = [
    0x0000000000000001, 0x0000000000008082, 0x800000000000808A, 0x8000000080008000,
    0x000000000000808B, 0x0000000080000001, 0x8000000080008081, 0x8000000000008009,
    0x000000000000008A, 0x0000000000000088, 0x0000000080008009, 0x000000008000000A,
    0x000000008000808B, 0x800000000000008B, 0x8000000000008089, 0x8000000000008003,
    0x8000000000008002, 0x8000000000000080, 0x000000000000800A, 0x800000008000000A,
    0x8000000080008081, 0x8000000000008080, 0x0000000080000001, 0x8000000080008008,
]

def _make_rotation_table() -> list[list[int]]:
    """Generate r[x][y] for Keccak-f[1600].

    Canonical triangular-number walk: start at (x,y)=(1,0); at step t set
    r[x][y] = ((t+1)(t+2)/2) mod 64, then move (x,y) -> (y, (2x+3y) mod 5).
    Lane (0,0) stays 0. Reproduces the published Keccak rotation-offset table.
    """
    rot: list[list[int]] = [[0] * 5 for _ in range(5)]
    x, y = 1, 0
    for t in range(24):
        rot[x][y] = ((t + 1) * (t + 2) // 2) % 64
        x, y = y, (2 * x + 3 * y) % 5
    return rot


_ROT = _make_rotation_table()


def _rotl(x: int, n: int) -> int:
    n %= 64
    if n == 0:
        return x
    return ((x << n) | (x >> (64 - n))) & _MASK64


def _keccak_f1600(state: list[int]) -> list[int]:
    A = state  # 25 lanes, index = x + 5*y
    B = [0] * 25
    for rnd in range(24):
        # Theta
        C = [0] * 5
        for x in range(5):
            C[x] = A[x] ^ A[x + 5] ^ A[x + 10] ^ A[x + 15] ^ A[x + 20]
        for x in range(5):
            D = C[(x + 4) % 5] ^ _rotl(C[(x + 1) % 5], 1)
            for y in range(5):
                A[x + 5 * y] ^= D
        # Rho + Pi
        for x in range(5):
            for y in range(5):
                B[y + 5 * ((2 * x + 3 * y) % 5)] = _rotl(A[x + 5 * y], _ROT[x][y])
        # Chi
        for x in range(5):
            for y in range(5):
                A[x + 5 * y] = B[x + 5 * y] ^ ((~B[(x + 1) % 5 + 5 * y] & _MASK64) & B[(x + 2) % 5 + 5 * y])
        # Iota
        A[0] ^= _RC[rnd]
    return A


def keccak256(data: bytes) -> bytes:
    """Return the 32-byte keccak-256 digest of *data* (Ethereum padding 0x01/0x80)."""
    rate = 136  # bytes, for 512-bit capacity -> 256-bit output
    state = [0] * 25
    # pad: append 0x01, pad 0x00 to a full multiple of rate, then XOR 0x80 into the last byte
    msg = bytearray(data)
    msg.append(0x01)
    while len(msg) % rate != 0:
        msg.append(0x00)
    msg[-1] ^= 0x80
    for off in range(0, len(msg), rate):
        block = msg[off:off + rate]
        for i in range(rate // 8):  # 17 lanes per block
            state[i] ^= int.from_bytes(block[i * 8:(i + 1) * 8], "little")
        _keccak_f1600(state)
    out = bytearray()
    while len(out) < 32:
        out += state[0].to_bytes(8, "little")
        out += state[1].to_bytes(8, "little")
        out += state[2].to_bytes(8, "little")
        out += state[3].to_bytes(8, "little")
    return bytes(out[:32])


def function_selector(sig: str) -> str:
    """4-byte selector (hex, 0x-prefixed) for a canonical function signature."""
    return "0x" + keccak256(sig.encode("utf-8")).hex()[:8]


if __name__ == "__main__":
    # Verified canonical Keccak-256 (Ethereum) vectors.
    vectors = {
        b"": "c5d2460186f7233c927e7db2dcc703c0e500b653ca82273b7bfad8045d85a470",
        b"abc": "4e03657aea45a94fc7d47ba826c8d667c0d1e6e33a64a036ec44f58fa12d6c45",
        b"The quick brown fox jumps over the lazy dog":
            "4d741b6f1eb29cb2a9b9911c82f56fa8d73b04959d3d9d222895df6c0b28aa15",
    }
    for data, want in vectors.items():
        got = keccak256(data).hex()
        assert got == want, f"keccak mismatch for {data[:24]!r}: {got} != {want}"

    # Authoritative, widely-known ERC20 selectors.
    known_selectors = {
        "transfer(address,uint256)": "0xa9059cbb",
        "balanceOf(address)": "0x70a08231",
        "approve(address,uint256)": "0x095ea7b3",
    }
    for sig, want in known_selectors.items():
        got = function_selector(sig)
        assert got == want, f"{sig}: {got} != {want}"

    # Reference selectors (computed, printed for the ABI layer).
    for sig in ["positions(uint256)", "slot0()", "token0()", "permit2(address,address,address,uint256,uint256,uint256)"]:
        print(f"  {sig:52s} -> {function_selector(sig)}")
    print("keccak256 + selectors OK")
