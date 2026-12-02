#!/usr/bin/env python3
"""Compare a probe's "= " lines with its Python reference, by the golden format's class-A rule.

    python3 -I -B scripts/probes/compare.py <probe output> <reference>

Lines must agree token for token, except that two 16-hex-digit tokens which are both NaN bit patterns match whatever
their sign and payload: an invalid operation's default NaN is negative on x86_64 and positive on aarch64
(port-parity.md §0.4), and class A ignores a NaN's bits. Exit 0 when every line agrees, 1 otherwise (the first ten
differences are printed).
"""
import sys


def is_nan_hex(t):
    if len(t) != 16:
        return False
    try:
        w = int(t, 16)
    except ValueError:
        return False
    return (w & 0x7FFFFFFFFFFFFFFF) > 0x7FF0000000000000


def same(a, b):
    ta, tb = a.split(" "), b.split(" ")
    if len(ta) != len(tb):
        return False
    return all(x == y or (is_nan_hex(x) and is_nan_hex(y)) for x, y in zip(ta, tb))


def main(got_path, want_path):
    got = [line.rstrip("\r\n") for line in open(got_path, encoding="utf-8", errors="replace") if line.startswith("= ")]
    want = [line.rstrip("\n") for line in open(want_path, encoding="utf-8")]
    bad = 0
    if len(got) != len(want):
        print(f"compare: {len(got)} lines, reference has {len(want)}")
        bad += 1
    for k, (a, b) in enumerate(zip(got, want)):
        if not same(a, b):
            bad += 1
            if bad <= 10:
                print(f"compare: line {k + 1}: got  {a}\ncompare: line {k + 1}: want {b}")
    print(f"compare: {min(len(got), len(want))} lines, {bad} differ")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
