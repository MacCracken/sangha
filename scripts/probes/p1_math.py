#!/usr/bin/env python3
"""The reference for probe 1, the math check (port plan §4 step 4): the lines p1_math.cyr prints, computed in Python.

    python3 -I -B scripts/probes/p1_math.py > build/probes/p1_math.ref

Every value follows Rust 1.100's semantics as its source text states them (rust-lang/rust tag 1.100.0, read, never
run): core/src/num/f64.rs (`max`/`min` are IEEE 754-2019 maximumNumber/minimumNumber, and on +0/-0 "either input may
be returned non-deterministically", so the port fixes P12b's zero; `clamp` is two comparisons; `total_cmp` folds the
sign; `midpoint` is `(a + b) * 0.5`, or `a * 0.5 + b * 0.5` when either magnitude exceeds `f64::MAX * 0.5`) and
core/src/iter/traits/accum.rs (float `Sum` starts at -0.0); sangha 1.1.0's rust-old/src/math.rs for the Lcg.
Python's float arithmetic is IEEE binary64 with each operation correctly rounded, and `float(int)` rounds to nearest,
ties to even, as Rust's `as f64` does.
"""
import struct

M64 = (1 << 64) - 1


def bits(x):
    return struct.unpack("<Q", struct.pack("<d", x))[0]


def from_bits(w):
    return struct.unpack("<d", struct.pack("<Q", w & M64))[0]


def hex16(w):
    return f"{w & M64:016x}"


def is_nan(x):
    return x != x


def rmax(a, b):
    if is_nan(b):
        return a
    if is_nan(a):
        return b
    if a > b:
        return a
    if b > a:
        return b
    return a if bits(a) == 0 else b


def rmin(a, b):
    if is_nan(b):
        return a
    if is_nan(a):
        return b
    if a < b:
        return a
    if b < a:
        return b
    return a if bits(a) != 0 else b


def rclamp(x, lo, hi):
    if x < lo:
        x = lo
    if x > hi:
        x = hi
    return x


def total_key(x):
    w = bits(x)
    k = w - (1 << 64) if w >> 63 else w
    if k < 0:
        k ^= 0x7FFFFFFFFFFFFFFF
    return k


def total_cmp(a, b):
    ka, kb = total_key(a), total_key(b)
    return -1 if ka < kb else (1 if ka > kb else 0)


MAX = from_bits(0x7FEFFFFFFFFFFFFF)
HI = MAX * 0.5


def midpoint(a, b):
    if abs(a) <= HI and abs(b) <= HI:
        return (a + b) * 0.5
    return (a * 0.5) + (b * 0.5)


def fsum_rust(xs):
    s = -0.0
    for x in xs:
        s = s + x
    return s


VALUES = [0x7FF8000000000000, 0xFFF0000000000000, 0xFFEFFFFFFFFFFFFF, 0xBFF0000000000000, 0x8010000000000000,
          0x8000000000000001, 0x8000000000000000, 0x0000000000000000, 0x0000000000000001, 0x0010000000000000,
          0x3FF0000000000000, 0x3FF8000000000000, 0x7FDFFFFFFFFFFFFF, 0x7FE0000000000000, 0x7FEFFFFFFFFFFFFF,
          0x7FF0000000000000]
V = [from_bits(w) for w in VALUES]


class Lcg:
    def __init__(self, seed):
        self.s = seed & M64

    def next_u64(self):
        self.s = (self.s * 6364136223846793005 + 1442695040888963407) & M64
        return self.s

    def next_f64(self):
        return float(self.next_u64() >> 11) * (1.0 / float(1 << 53))

    def next_index(self, n):
        return (self.next_u64() >> 33) % n


def fnv_word(h, w):
    for _ in range(8):
        h ^= w & 255
        h = (h * 1099511628211) & M64
        w >>= 8
    return h


def pair(label, i, j, w):
    return f"= {label} {i} {j} {hex16(w)}"


def lines():
    out = []
    seeds = [0, 1, 7, 42, 123, 3735928559, 1 << 63, M64]
    index_n = [1, 2, 3, 100, 1000, 2147483647, 2147483648]
    for seed in seeds:
        r = Lcg(seed)
        for k in range(4):
            out.append(f"= lcg.word {hex16(seed)} {k} {hex16(r.next_u64())}")
        out.append(f"= lcg.f64 {hex16(seed)} {hex16(bits(r.next_f64()))}")
        for n in index_n:
            out.append(f"= lcg.index {hex16(seed)} {n} {r.next_index(n)}")
    for seed in (0, 42, 7, 123, M64):
        r = Lcg(seed)
        h = 0xCBF29CE484222325
        for _ in range(1000000):
            h = fnv_word(h, r.next_u64())
        out.append(f"= lcg.digest {hex16(seed)} 1000000 {hex16(h)}")
    for i, a in enumerate(V):
        for j, b in enumerate(V):
            out.append(pair("max", i, j, bits(rmax(a, b))))
            out.append(pair("min", i, j, bits(rmin(a, b))))
            out.append(pair("total_cmp", i, j, total_cmp(a, b)))
            out.append(pair("midpoint", i, j, bits(midpoint(a, b))))
        out.append(pair("clamp01", i, 0, bits(rclamp(a, 0.0, 1.0))))
        out.append(pair("clamp11", i, 0, bits(rclamp(a, -1.0, 1.0))))
    sums = [(0, 0, []), (1, 6, [6]), (1, 7, [7]), (2, 67, [6, 7]), (2, 66, [6, 6]), (2, 310, [3, 10]),
            (2, 1414, [14, 14])]
    for n, tag, idx in sums:
        out.append(pair("sum", n, tag, bits(fsum_rust([V[k] for k in idx]))))
    two53 = 1 << 53
    for k in range(6):
        out.append(pair("i2f", k, 0, bits(float(two53 + k))))
    out.append(pair("i2f", 62, 1, bits(float((1 << 62) + 1))))
    out.append(pair("i2f", 63, 0, bits(float((1 << 63) - 1))))
    out.append(pair("i2f", -53, 1, bits(float(-(two53 + 1)))))
    return out


def self_checks():
    # The NaN payload class A ignores is still the quiet NaN both sides produce here; the zeros are P12b's.
    assert bits(rmax(-0.0, 0.0)) == 0 and bits(rmin(0.0, -0.0)) == 1 << 63
    assert bits(fsum_rust([])) == 1 << 63 and bits(fsum_rust([-0.0, 0.0])) == 0
    assert total_cmp(-0.0, 0.0) == -1 and total_cmp(float("nan"), float("inf")) == 1
    assert midpoint(MAX, MAX) == MAX and midpoint(1.0, 3.0) == 2.0
    assert Lcg(0).next_u64() == 1442695040888963407


if __name__ == "__main__":
    self_checks()
    print("\n".join(lines()))
