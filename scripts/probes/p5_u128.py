#!/usr/bin/env python3
"""The reference for probe 5 (port plan §4 step 9, §1.2 row 2): u128 sums and their conversion to f64.

    python3 -I -B scripts/probes/p5_u128.py > build/probes/p5_u128.ref

sangha 1.1.0's `average_path_length` sums BFS distances into `u128` totals, then returns `total as f64 / pairs as f64`.
Rust's `u128 as f64` rounds to nearest, ties to even, as Python's `float(int)` does. Each case is a 128-bit value
(hi, lo words) and its double's bits; the sums are runs of u64 additions with carries, from the Lcg.
"""
import struct

M64 = (1 << 64) - 1


def bits(x):
    return struct.unpack("<Q", struct.pack("<d", x))[0]


class Lcg:
    def __init__(self, seed):
        self.s = seed & M64

    def next(self):
        self.s = (self.s * 6364136223846793005 + 1442695040888963407) & M64
        return self.s


def values():
    v = [0, 1, 2, 3, (1 << 53) - 1, 1 << 53, (1 << 53) + 1, (1 << 53) + 2, (1 << 53) + 3, (1 << 54) + 1, (1 << 54) + 2,
         (1 << 54) + 3, (1 << 54) + 6, (1 << 63) - 1, 1 << 63, (1 << 63) + 1, (1 << 63) + (1 << 10),
         (1 << 63) + (1 << 10) + 1, (1 << 63) + 3 * (1 << 10), M64 - 1, M64, 1 << 64, (1 << 64) + 1,
         (1 << 64) + (1 << 11), (1 << 64) + (1 << 11) + 1, (1 << 64) + 3 * (1 << 11), (1 << 65) - 1, 1 << 100,
         (1 << 100) + (1 << 47), (1 << 100) + 3 * (1 << 47), (1 << 127) - 1, 1 << 127, (1 << 128) - 1]
    r = Lcg(0x75313238)   # "u128"
    for _ in range(300):
        hi = r.next() >> (r.next() % 64)
        lo = r.next()
        v.append((hi << 64) | lo)
    return v


def sums():
    """(case, count, step bound) runs: each adds `count` draws of (Lcg word >> shift) into a u128."""
    return [(0, 1000, 0), (1, 100000, 1), (2, 100000, 11), (3, 1000000, 40)]


def lines():
    out = []
    for k, x in enumerate(values()):
        out.append(f"= u2f {k} {x >> 64:016x} {x & M64:016x} {bits(float(x)):016x}")
    for case, count, shift in sums():
        r = Lcg(5000 + case)
        t = 0
        for _ in range(count):
            t += r.next() >> shift
        pairs = count * (count + 1)
        out.append(f"= usum {case} {t >> 64:016x} {t & M64:016x} {bits(float(t)):016x} "
                   f"{bits(float(t) / float(pairs)):016x}")
    return out


if __name__ == "__main__":
    assert float((1 << 54) + 2) == float(1 << 54) and float((1 << 54) + 6) == float((1 << 54) + 8)
    print("\n".join(lines()))
