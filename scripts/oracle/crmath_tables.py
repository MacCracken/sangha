"""Check src/crmath_data.cyr, the vendored tables of the correctly rounded primitives, against MPFR (ADR-006).

    python3 -I -B scripts/oracle/crmath_tables.py                 # recompute every table and compare, bit for bit
    python3 -I -B scripts/oracle/crmath_tables.py --data FILE     # check another copy (the self-test: a tampered one)

src/crmath_data.cyr is copied from pramana by scripts/vendor_crmath.py (kimiya's tables, generated there from MPFR).
This script recomputes each of its 32 items here, independently of that copy, with the generator rasayan 2.0.1 keeps
as scripts/oracle/mathx_tables.py (ushma's, kimiya's originally): the same algorithms and the same assertions, for
the same subset (exp, expm1, ln and pow; log1p reads only ln's tables). Every value comes from MPFR at 400 bits
(scripts/oracle/mpfr.py's library) or from exact rationals (Python's Fraction), split into doubles, each the nearest
double to what the previous ones leave. It then checks:

1. every item of src/crmath_data.cyr equals its recomputed value, bit for bit, and has the recomputed length. Since
   2.0.2 each table is a `const` string literal (its little-endian 64-bit words, every byte a `\\xHH` escape) and
   each scalar a `var`; both are read;
2. the items are exactly the `_SNG_KM_CR_*` names src/crmath.cyr reads in code: none missing, none unread, none
   that this script cannot recompute.

While recomputing, the generator asserts the properties the error analysis in src/crmath.cyr relies on, so a table
that would break a proof fails here even if its copy matched:
- exp: A_j has at most 26 significant bits and A_j + B_j + C_j is 2^(j/512) to 2^-128 relative; L1 has at most 33
  bits (K·L1 is exact for |K| < 2^20).
- ln: for each of the 512 intervals of m, r = m·c_j − 1 is exactly representable for every double m in the interval
  and |r| < 2^-9; c = 1 and L = 0 on the interval holding 1; |L_j| ≥ max |r| elsewhere (the Fast2Sum precondition).
- the thresholds (EXP_OVF, EXP_UNF, EXPM1_OVF, EXPM1_M1) are bisected over bit patterns with MPFR's correctly rounded
  exp and expm1.

Exit status 1 on any difference or failed assertion. Stdlib plus libmpfr only.
"""
from fractions import Fraction
import ctypes
import importlib.util
import re
import struct
import sys
from pathlib import Path

sys.dont_write_bytecode = True   # no __pycache__ in scripts/oracle/
# mpfr.py sits beside this script; `-I` keeps the script's directory off sys.path, so load it by path.
_spec = importlib.util.spec_from_file_location("mpfr", Path(__file__).resolve().parent / "mpfr.py")
mpfr_ref = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mpfr_ref)   # the binding: emin/emax already set for binary64

_m = mpfr_ref._m
_P = ctypes.c_void_p
_RNDN = 0
PREC = 400

_m.mpfr_exp2.argtypes = [_P, _P, ctypes.c_int]
_m.mpfr_log.argtypes = [_P, _P, ctypes.c_int]
_m.mpfr_const_log2.argtypes = [_P, ctypes.c_int]
_m.mpfr_sub.argtypes = [_P, _P, _P, ctypes.c_int]
_m.mpfr_add.argtypes = [_P, _P, _P, ctypes.c_int]
_m.mpfr_mul.argtypes = [_P, _P, _P, ctypes.c_int]
_m.mpfr_div.argtypes = [_P, _P, _P, ctypes.c_int]
_m.mpfr_set.argtypes = [_P, _P, ctypes.c_int]
_m.mpfr_neg.argtypes = [_P, _P, ctypes.c_int]
_m.mpfr_clear.argtypes = [_P]


class _V:
    """An MPFR number at `prec` bits (400 by default)."""

    def __init__(self, prec=PREC):
        self.t = (ctypes.c_byte * 32)()
        _m.mpfr_init2(ctypes.byref(self.t), prec)

    @property
    def p(self):
        return ctypes.byref(self.t)

    def __del__(self):
        _m.mpfr_clear(ctypes.byref(self.t))


def _d(x):
    v = _V()
    _m.mpfr_set_d(v.p, x, _RNDN)
    return v


def _op(fn, a, b=None):
    r = _V()
    if b is None:
        getattr(_m, fn)(r.p, a.p, _RNDN)
    else:
        getattr(_m, fn)(r.p, a.p, b.p, _RNDN)
    return r


def _ln2():
    r = _V()
    _m.mpfr_const_log2(r.p, _RNDN)
    return r


def _get(v):
    return _m.mpfr_get_d(v.p, _RNDN)


def _round_bits(v, bits):
    """v rounded to nearest at `bits` significant bits, as a double (exact for bits <= 53)."""
    r = _V(bits)
    _m.mpfr_set(r.p, v.p, _RNDN)
    return _m.mpfr_get_d(r.p, _RNDN)


def _split(v, n, first_bits=53):
    """n doubles: the first rounded to `first_bits` bits, each next the nearest double to what is left."""
    out = []
    rest = _op("mpfr_set", v)
    for i in range(n):
        h = _round_bits(rest, first_bits) if i == 0 else _get(rest)
        out.append(h)
        rest = _op("mpfr_sub", rest, _d(h))
    return out


def _fsplit(q, n, first_bits=53):
    """The same split of an exact Fraction."""
    out = []
    rest = q
    for i in range(n):
        if i == 0 and first_bits < 53:
            h = _fround_bits(rest, first_bits)
        else:
            h = float(rest)       # Fraction -> float is correctly rounded
        out.append(h)
        rest = rest - Fraction(h)
    return out


def _fround_bits(q, bits):
    """A Fraction rounded to nearest-even at `bits` significant bits."""
    if q == 0:
        return 0.0
    s = -1 if q < 0 else 1
    a = abs(q)
    e = a.numerator.bit_length() - a.denominator.bit_length()
    while Fraction(2) ** e > a:
        e -= 1
    while Fraction(2) ** (e + 1) <= a:
        e += 1
    scale = Fraction(2) ** (bits - 1 - e)
    n = a * scale
    fl = n.numerator // n.denominator
    rem = n - fl
    if rem > Fraction(1, 2) or (rem == Fraction(1, 2) and fl % 2 == 1):
        fl += 1
    return s * float(Fraction(fl) / scale)


def bits(x):
    return struct.unpack("<Q", struct.pack("<d", x))[0]


def _sigbits(x):
    """The number of significant bits of a double (0 for 0)."""
    if x == 0.0:
        return 0
    f = Fraction(abs(x))
    n, d = f.numerator, f.denominator
    while n % 2 == 0:
        n //= 2
    return n.bit_length()


def _exact(xs):
    return sum((Fraction(x) for x in xs), Fraction(0))


def _rel(approx, v):
    """|approx - v| / |v| as a float, for an exact Fraction approx and an MPFR v."""
    d = _op("mpfr_sub", _d_frac(approx), v)
    return abs(_get(d) / _get(v))


def _d_frac(q):
    """An MPFR number holding the Fraction q (a sum of a few doubles) exactly, at 400 bits."""
    acc = _d(0.0)
    rest = q
    for _ in range(12):
        if rest == 0:
            break
        h = float(rest)
        acc = _op("mpfr_add", acc, _d(h))
        rest -= Fraction(h)
    assert rest == 0, "Fraction is not a short sum of doubles"
    return acc


# ── exp: 2^(j/512) = A + B + C, the reduction and the polynomials ────────────────────────────────

N_EXP = 512


def exp_table():
    rows = []
    for j in range(N_EXP):
        v = _op("mpfr_exp2", _d(j / N_EXP))
        a, b, c, d = _split(v, 4, first_bits=26)
        assert _sigbits(a) <= 26
        assert _rel(_exact([a, b, c]), v) < 2.0 ** -128, j
        assert _rel(_exact([a, b, c, d]), v) < 2.0 ** -180, j
        if j == 0:
            assert (a, b, c, d) == (1.0, 0.0, 0.0, 0.0)
        rows.append((a, b, c, d))
    return rows


def exp_consts():
    ln2 = _ln2()
    ln2n = _op("mpfr_div", ln2, _d(float(N_EXP)))
    inv = _get(_op("mpfr_div", _d(float(N_EXP)), ln2))
    l1, l2, l3, l4 = _split(ln2n, 4, first_bits=33)
    assert _sigbits(l1) <= 33
    return {
        "INVLN2N": inv, "L1": l1, "L2": l2, "L3": l3, "L4": l4,
        "P3": float(Fraction(1, 6)), "P4": float(Fraction(1, 24)), "P5": float(Fraction(1, 120)),
    }


def _fact(n):
    r = 1
    for i in range(2, n + 1):
        r *= i
    return r


def expm1_poly():
    """1/3!, 1/4!, ..., 1/9!: the coefficients of expm1's small-|x| fast path, x³·S(x)."""
    return [float(Fraction(1, _fact(k))) for k in range(3, 10)]


def exp_acc():
    """1/k! for k = 2 ... 17 as triple-doubles: the accurate paths' Taylor series."""
    return [_fsplit(Fraction(1, _fact(k)), 3) for k in range(2, 18)]


# ── ln: m·c_j ≈ 1 over 512 intervals of m in [0.7495, 1.4990), −ln c_j as a triple-double ───────

N_LN = 512
LN_OFF = 0x3FE7FC0000000000   # bits(1) − 256.5·2^43: interval 256 is centred (in bits) on 1


def _m_of_bits(b):
    return struct.unpack("<d", struct.pack("<Q", b))[0]


def ln_table():
    rows = []
    for j in range(N_LN):
        lo_b = LN_OFF + j * (1 << 43)
        hi_b = lo_b + (1 << 43) - 1                 # the last double of the interval
        m_lo, m_hi = _m_of_bits(lo_b), _m_of_bits(hi_b)
        if j == 256:
            c = 1.0
        else:
            mid = (Fraction(m_lo) + Fraction(m_hi)) / 2
            inv = 1 / mid
            # c on the grid 2^-9 (c >= 1, m < 1) or 2^-10 (c < 1, m >= 1): r = m·c − 1 then fits 53 bits.
            g = 9 if m_hi < 1.0 else 10
            c = float(Fraction(round(inv * 2 ** g), 2 ** g))
        cf = Fraction(c)
        r_lo = Fraction(m_lo) * cf - 1
        r_hi = Fraction(m_hi) * cf - 1
        rmax = max(abs(r_lo), abs(r_hi))
        assert rmax < Fraction(1, 2 ** 9), (j, float(rmax))
        # Exactness of r = m·c − 1 for every double m of the interval: r is a multiple of
        # ulp(m)·ulp(c), and |r| < 2^-9, so it has at most log2(2^-9 / (ulp(m)·ulp(c))) bits.
        for mm in (m_lo, m_hi):
            if j == 256:
                continue
            um = Fraction(2) ** (_exp2(mm) - 52)
            uc = _ulp_grid(c)
            nbits = (Fraction(1, 2 ** 9) / (um * uc)).numerator.bit_length() - 1
            assert nbits <= 53, (j, nbits)
            assert _exp2(mm) == _exp2(m_lo), j    # the interval stays in one binade
        if j == 256:
            lh, ll, lt = 0.0, 0.0, 0.0
            assert m_lo < 1.0 < m_hi
        else:
            lv = _op("mpfr_neg", _op("mpfr_log", _d(c)))
            lh, ll, lt = _split(lv, 3)
            assert abs(lh) >= float(rmax), j      # Fast2Sum(L, r) precondition
        rows.append((c, lh, ll, lt))
    return rows


def _exp2(x):
    """The binary exponent of a positive double."""
    return ((bits(x) >> 52) & 0x7FF) - 1023


def _ulp_grid(c):
    """The coarsest power of two c is a multiple of."""
    f = Fraction(c)
    g = Fraction(1)
    while (f / g).denominator != 1:
        g /= 2
    while (f / (g * 2)).denominator == 1:
        g *= 2
    return g


def ln_consts():
    ln2 = _ln2()
    h, mid, lo = _split(ln2, 3, first_bits=42)
    assert _sigbits(h) <= 42
    return {
        "LN2H": h, "LN2M": mid, "LN2L": lo,
        "C3": float(Fraction(1, 3)), "C4": -0.25, "C5": float(Fraction(1, 5)),
        "C6": float(Fraction(-1, 6)), "C7": float(Fraction(1, 7)), "C8": -0.125,
    }


def ln_acc():
    """(−1)^(k+1)/k for k = 2 ... 16 as triple-doubles: the accurate log1p series."""
    return [_fsplit(Fraction((-1) ** (k + 1), k), 3) for k in range(2, 17)]


# ── thresholds, from the correctly rounded MPFR functions ───────────────────────────────────────

def _last_true(pred, lo_b, hi_b):
    """The largest bit pattern b in [lo_b, hi_b] with pred(b), for pred monotone (true then false)."""
    assert pred(lo_b) and not pred(hi_b)
    while hi_b - lo_b > 1:
        mid = (lo_b + hi_b) // 2
        if pred(mid):
            lo_b = mid
        else:
            hi_b = mid
    return lo_b


def limits():
    fb = _m_of_bits
    inf = float("inf")
    # Positive arguments: bit patterns increase with x.
    exp_ovf = _last_true(lambda b: mpfr_ref.exp(fb(b)) < inf, bits(700.0), bits(720.0))
    expm1_ovf = _last_true(lambda b: mpfr_ref.expm1(fb(b)) < inf, bits(700.0), bits(720.0))
    # Negative arguments: bit patterns increase with |x|.
    exp_unf = _last_true(lambda b: mpfr_ref.exp(fb(b)) > 0.0, bits(-740.0), bits(-750.0))
    expm1_m1 = _last_true(lambda b: mpfr_ref.expm1(fb(b)) > -1.0, bits(-30.0), bits(-40.0))
    return {
        "EXP_OVF": exp_ovf, "EXP_UNF": exp_unf, "EXPM1_OVF": expm1_ovf, "EXPM1_M1": expm1_m1,
    }


# ── the check ────────────────────────────────────────────────────────────────────────────────────

PREFIX = "_SNG_KM_CR_"
EXP_K_ORDER = ["INVLN2N", "L1", "L2", "L3", "L4", "P3", "P4", "P5"]
EXPM1_ORDER = ["Q3", "Q4", "Q5", "Q6", "Q7", "Q8", "Q9"]
LN_K_ORDER = ["LN2H", "LN2M", "LN2L", "C3", "C4", "C5", "C6", "C7", "C8"]
LIM_ORDER = ["EXP_OVF", "EXP_UNF", "EXPM1_OVF", "EXPM1_M1"]


def expected():
    """{name without the prefix: [bit patterns]}: every item, recomputed."""
    out = {"EXP_T": [bits(v) for row in exp_table() for v in row]}
    ek = exp_consts()
    for k in EXP_K_ORDER:
        out["EXP_" + k] = [bits(ek[k])]
    for k, v in zip(EXPM1_ORDER, expm1_poly()):
        out["EXPM1_" + k] = [bits(v)]
    out["EXP_ACC"] = [bits(v) for row in exp_acc() for v in row]
    out["LN_T"] = [bits(v) for row in ln_table() for v in row]
    lk = ln_consts()
    for k in LN_K_ORDER:
        out["LN_" + k] = [bits(lk[k])]
    out["LN_ACC"] = [bits(v) for row in ln_acc() for v in row]
    lim = limits()
    for k in LIM_ORDER:
        out[k] = [lim[k]]
    return out


def vendored(text):
    """{name without the prefix: [bit patterns]} for every item of the data file, and the names in file order: each
    scalar a `var` (`0x…`), each table (2.0.2, pramana 2.0.2's copy of kimiya 2.0.2's form) a `const` string literal
    on one line, `const NAME = "\\xHH…";   #skip-lint`, every byte an uppercase escape, little-endian 64-bit words."""
    out, order = {}, []
    found = []
    for m in re.finditer(r"^var " + PREFIX + r"(\w+)(?:: i64\[(\d+)\])? = (\{.*?\};|0x[0-9A-Fa-f]+;)", text,
                         re.M | re.S):
        words = [int(w, 16) for w in re.findall(r"0x[0-9A-Fa-f]+", m.group(3))]
        if m.group(2) is not None and int(m.group(2)) != len(words):
            words.append(None)   # a declared length the initialiser doesn't fill: never equal to the recomputed list
        found.append((m.start(), m.group(1), words))
    for m in re.finditer(r"^const " + PREFIX + r'(\w+) = "((?:\\x[0-9A-F]{2})*)";   #skip-lint$', text, re.M):
        data = bytes(int(h, 16) for h in re.findall(r"\\x([0-9A-F]{2})", m.group(2)))
        words = [int.from_bytes(data[k:k + 8], "little") for k in range(0, len(data) - 7, 8)]
        if len(data) % 8:
            words.append(None)   # a partial word: never equal to the recomputed list
        found.append((m.start(), m.group(1), words))
    for _, name, words in sorted(found):
        out[name] = words
        order.append(name)
    declared = re.findall(r"^(?:var|const) (\w+)", text, re.M)
    stray = [d for d in declared if not d.startswith(PREFIX)]
    return out, order, stray


def reads(root):
    """The `_SNG_KM_CR_*` names src/crmath.cyr reads in code (comments stripped), without the prefix."""
    code = "\n".join(line.split("#", 1)[0] for line in (root / "src/crmath.cyr").read_text().split("\n"))
    return {n[len(PREFIX):] for n in re.findall(r"\b" + PREFIX + r"\w+", code)}


def main():
    root = Path(__file__).resolve().parents[2]
    argv = sys.argv[1:]
    data = root / "src/crmath_data.cyr"
    if "--data" in argv:
        data = Path(argv[argv.index("--data") + 1]).resolve()
    want = expected()
    got, order, stray = vendored(data.read_text(encoding="utf-8"))
    used = reads(root)
    fails = []
    if stray:
        fails.append(f"items without the {PREFIX} prefix: {stray}")
    if len(order) != len(set(order)):
        fails.append("an item is declared twice")
    unparsed = sorted(set(re.findall(r"^(?:var|const) " + PREFIX + r"(\w+)", data.read_text(encoding="utf-8"),
                                     re.M)) - set(got))
    if unparsed:
        fails.append(f"items not in a form this script reads: {unparsed}")
    for name in sorted(set(got) | set(want) | used):
        g, w = got.get(name), want.get(name)
        if name not in used:
            fails.append(f"{PREFIX}{name} is in the data file but src/crmath.cyr never reads it")
        if w is None:
            fails.append(f"{PREFIX}{name} has no recomputation here")
        elif g is None:
            if name in used:
                fails.append(f"{PREFIX}{name} is read by src/crmath.cyr but missing from the data file")
        elif len(g) != len(w):
            fails.append(f"{PREFIX}{name}: {len(g)} words, recomputed {len(w)}")
        else:
            bad = [i for i in range(len(w)) if g[i] != w[i]]
            for i in bad[:3]:
                fails.append(f"{PREFIX}{name}[{i}]: 0x{g[i]:016X}, recomputed 0x{w[i]:016X}")
            if len(bad) > 3:
                fails.append(f"{PREFIX}{name}: {len(bad)} words differ in all")
    for f in fails:
        print(f"DIFFERS  {f}")
    words = sum(len(v) for v in got.values())
    rel = data.relative_to(root) if data.is_relative_to(root) else data
    if fails:
        print(f"crmath_tables: {rel}: {len(fails)} problem(s) (MPFR {mpfr_ref.VERSION})")
        sys.exit(1)
    tables = sum(1 for v in got.values() if len(v) > 1)
    print(f"crmath_tables: {rel}: all {len(got)} items ({tables} tables, {len(got) - tables} scalars; {words:,} "
          f"words) equal their MPFR recomputation, exactly the ones src/crmath.cyr reads (MPFR {mpfr_ref.VERSION})")


if __name__ == "__main__":
    main()
