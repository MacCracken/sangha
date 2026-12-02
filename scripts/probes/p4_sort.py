#!/usr/bin/env python3
"""The reference for probe 4 (port plan §4 step 9): f64 sorting and selection by total order, and integer sorting.

    python3 -I -B scripts/probes/p4_sort.py > build/probes/p4_sort.ref

sangha 1.1.0 sorts f64 with `sort_unstable_by(f64::total_cmp)` (Gini, Lorenz), selects with
`select_nth_unstable_by(k, f64::total_cmp)` (the median and the trimmed mean), and sorts `usize` neighbour lists with
`sort_unstable` (clustering). Under total order two elements compare equal only when their bits are equal, so every
correct sort gives the same sequence, and the k-th element is one bit pattern. Python's `sorted` with the
total-order key is the reference. The arrays come from the Lcg (sangha's MMIX step) by the rule p4_sort.cyr shares:
each draw w picks a kind by w % 8 (0: +0.0, 1: -0.0, 2: the bits w >> 1 with w's low bit as the sign, so every kind of
double including NaNs, infinities and subnormals, 3..7: an integer in [-50, 49] as a double, so many duplicates).
"""
import struct

M64 = (1 << 64) - 1


def from_bits(w):
    return struct.unpack("<d", struct.pack("<Q", w & M64))[0]


def key(w):
    s = w - (1 << 64) if w >> 63 else w
    return s ^ 0x7FFFFFFFFFFFFFFF if s < 0 else s


class Lcg:
    def __init__(self, seed):
        self.s = seed & M64

    def next(self):
        self.s = (self.s * 6364136223846793005 + 1442695040888963407) & M64
        return self.s


def f64_array(seed, n):
    r = Lcg(seed)
    out = []
    for _ in range(n):
        w = r.next()
        kind = w % 8
        if kind == 0:
            out.append(0)
        elif kind == 1:
            out.append(1 << 63)
        elif kind == 2:
            out.append(((w >> 1) & 0x7FFFFFFFFFFFFFFF) | ((w & 1) << 63))
        else:
            x = float(((w >> 40) % 100) - 50)
            out.append(struct.unpack("<Q", struct.pack("<d", x))[0])
    return out


def int_array(seed, n):
    r = Lcg(seed)
    return [(r.next() >> 33) % (n + 7) for _ in range(n)]


def digest(ws):
    h = 0xCBF29CE484222325
    for w in ws:
        h = ((h ^ w) * 0x100000001B3) & M64
    return h


SIZES = [0, 1, 2, 3, 10, 24, 25, 100, 1000, 10000, 100000, 1000000]


def ks(n):
    if n == 0:
        return []
    return sorted({0, n // 10, max(n // 2 - 1, 0), n // 2, n - 1 - n // 10, n - 1})


def lines():
    out = []
    for case, n in enumerate(SIZES):
        a = f64_array(1000 + case, n)
        s = sorted(a, key=key)
        out.append(f"= sort {case} {n} {digest(s):016x}")
        for k in ks(n):
            out.append(f"= select {case} {n} {k} {s[k]:016x}")
        b = int_array(2000 + case, n)
        out.append(f"= isort {case} {n} {digest(sorted(b)):016x}")
    return out


if __name__ == "__main__":
    assert key(1 << 63) < key(0) and key(0x7FF8000000000000) > key(0x7FF0000000000000)
    print("\n".join(lines()))
