#!/usr/bin/env python3
"""The reference for probe 8 (port plan §4 step 9, P13, ADR-005 row 1): Rust's Display of an f64, and sangha 1.1.0's
error messages.

    python3 -I -B scripts/probes/p8_messages.py > build/probes/p8_messages.ref

Rust 1.100's `{}` on an f64: the shortest decimal digits that read back to the same double, the closest to the exact
value among them, and on an exact tie the upper one (core's Grisu/Dragon; scripts/oracle/golden.py's `_rust_shortest`
gives these digits). It writes them positionally, never with an exponent, without a trailing `.0`, `-0` for
negative zero, and `NaN`, `inf`, `-inf`. The messages are rust-old/src/error.rs's (read as text): the four Display
prefixes of `SanghaError` and the `format!` forms of its helpers.
"""
import math
import pathlib
import struct
import sys
from decimal import Decimal

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "oracle"))
import golden  # noqa: E402

M64 = (1 << 64) - 1


def from_bits(w):
    return struct.unpack("<d", struct.pack("<Q", w & M64))[0]


def display(x):
    """`format!("{x}")` for an f64."""
    if x != x:
        return "NaN"
    if math.isinf(x):
        return "inf" if x > 0 else "-inf"
    return format(Decimal(golden._rust_shortest(x)).normalize(), "f")


class Lcg:
    def __init__(self, seed):
        self.s = seed & M64

    def next(self):
        self.s = (self.s * 6364136223846793005 + 1442695040888963407) & M64
        return self.s


def sweep():
    """The doubles of the Display rows, as bits: specials, powers of ten and two, the tie cases, and random bit
    patterns from the Lcg (every kind of double)."""
    ws = [0x0, 0x8000000000000000, 0x7FF8000000000000, 0xFFF8000000000000, 0x7FF0000000000000, 0xFFF0000000000000,
          0x1, 0x8000000000000001, 0x000FFFFFFFFFFFFF, 0x0010000000000000, 0x7FEFFFFFFFFFFFFF, 0x3FF0000000000000,
          0xBFF0000000000000, 0x3E60000000000000]   # ... 2^-25 = 2.9802322387695313e-8, core's tie rounds up
    for k in range(-30, 31):
        ws.append(struct.unpack("<Q", struct.pack("<d", float(f"1e{k}")))[0])
    for k in range(-60, 61, 3):
        ws.append(struct.unpack("<Q", struct.pack("<d", math.ldexp(1.0, k)))[0])
    for x in (0.1, 0.2, 0.3, 1.5, -0.1, 2.5, 1e-7, 123456789.125, 0.000123, 9007199254740993.0, 1e21, 1e22, 1e23):
        ws.append(struct.unpack("<Q", struct.pack("<d", x))[0])
    r = Lcg(0x70386D73)   # "p8ms"
    for _ in range(1500):
        ws.append(r.next())
    return ws


PREFIX = {0: "invalid network: ", 1: "invalid population: ", 2: "simulation failed: ", 3: "computation error: "}

# (kind, form, name, index, requirement, value bits); form 0: `{name} must be {req}, got {v}`; 1: the same with
# `{name}[{index}]`; 2: `{name} is not finite (overflow), got {v}`; 3: `cannot allocate {index} elements`;
# 4: `node index {index} out of bounds for {value} nodes` (value an integer here). range_error reports a non-finite
# value as "finite", whatever the requirement asked.
CASES = [
    (3, 0, "x", -1, "finite", 0x7FF8000000000000),
    (3, 0, "x", -1, "positive", 0x0),
    (3, 0, "x", -1, "non-negative", 0xBFB999999999999A),
    (3, 0, "p", -1, "in [0, 1]", 0x3FF8000000000000),
    (3, 0, "x", -1, "positive", 0x7FF0000000000000),
    (3, 0, "x", -1, "non-negative", 0xFFF0000000000000),
    (3, 1, "bids", 3, "finite", 0x7FF0000000000000),
    (3, 1, "bids", 0, "non-negative", 0xC000000000000000),
    (3, 1, "opinions", 7, "in [0, 1]", 0x4000000000000000),
    (3, 1, "p", 2, "in [0, 1]", 0x7FF8000000000000),
    (3, 0, "discount_factor", -1, "in [0, 1]", 0x3FF0000000000001),
    (3, 0, "weight", -1, "finite", 0x8000000000000000),
    (3, 2, "betweenness centrality", -1, "", 0x7FF0000000000000),
    (3, 2, "discounted sum", -1, "", 0xFFF0000000000000),
    (3, 3, "", 18446744073709551615 & ((1 << 63) - 1), "", 0),
    (0, 4, "", 9, "", 3),
    (0, 4, "", 1000000, "", 50),
]


def message(kind, form, name, index, req, w):
    x = from_bits(w)
    if form in (0, 1):
        req = req if math.isfinite(x) else "finite"
        who = name if form == 0 else f"{name}[{index}]"
        text = f"{who} must be {req}, got {display(x)}"
    elif form == 2:
        text = f"{name} is not finite (overflow), got {display(x)}"
    elif form == 3:
        text = f"cannot allocate {index} elements"
    else:
        text = f"node index {index} out of bounds for {w} nodes"
    return PREFIX[kind] + text


def lines():
    out = [f"= display {w:016x} {display(from_bits(w))}" for w in sweep()]
    for k, case in enumerate(CASES):
        out.append(f"= msg {k} {message(*case)}")
    return out


if __name__ == "__main__":
    assert display(1.0) == "1" and display(-0.0) == "-0" and display(1e-7) == "0.0000001"
    assert display(2.0 ** -25) == "0.000000029802322387695313"
    assert display(100.0) == "100" and display(0.1) == "0.1" and display(1e21) == "1000000000000000000000"
    print("\n".join(lines()))
