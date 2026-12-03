"""The accuracy report: every float row's distance from the mathematically exact answer (port plan §5.1, ADR-004).

    python3 -I -B scripts/oracle/exact.py .                  # write docs/development/accuracy-report.md
    python3 -I -B scripts/oracle/exact.py . --check          # exit 1 if the report is stale or a model is missing
    python3 -I -B scripts/oracle/exact.py . --golden DIR     # measure another copy of the corpus and print the
                                                             # report, writing nothing (the self-test)

The golden rows are each function evaluated in binary64, in 1.1.0's operation order, with correctly rounded primitives
(gen.py and validate.py agree on every one). This is the third check ADR-004 names: for each row it computes what the
function is meant to compute, its mathematical definition, with no binary64 rounding anywhere. That is exact rationals
(`fractions`) where the definition is rational, and MPFR at 256 bits, with MPFR's widest exponent range, where it is
transcendental. It then measures each float output's distance from that exact value, in ulps of the exact value:
|golden − exact| / ulp(exact). A correctly rounded output is within 0.5. The definitions come from 1.1.0's
documentation and IEEE 754, never from the order of its operations, so a misreading of the Rust text that gen.py,
validate.py and the port all share would still show up here as a distance.

The report is not a gate (port plan §5.1). A large distance means the source's algorithm loses accuracy there, and that
is a finding for 2.1.x, never a reason to change the port, which reproduces the algorithm. The report is generated and
committed, so a corpus change that moves a distance shows in review. `--check` fails only when the report is stale,
when a function with float outputs has no model here, or when a model and a row disagree on their shape.

Conventions:
- the ulp of an exact value x ≠ 0 is 2^(max(⌊log2 |x|⌋, −1022) − 52), capped at the ulp of the largest double; the ulp
  of 0 is 2^-1074 (the smallest subnormal);
- a zero carries no sign in exact arithmetic, so ±0 against an exact 0 is distance 0. The parity classes judge the
  sign against the source's operation order;
- the special values follow IEEE 754 and C99 Annex F: an exact answer that is undefined is NaN (ln of a negative,
  ∞ − ∞, the mean of nothing), an exact infinity is ±∞ (ln 0, a sum with an infinite term), and a finite exact value
  of magnitude at least 2^1024 − 2^970 rounds to ±∞ (overflow). An output whose special value differs from the
  exact answer's is listed as a finding, with an infinite distance;
- `const` and `literal` rows are values, not computations. validate.py reads each from the Rust text and checks that it
  is the literal's nearest double, so they are not measured here.

Python 3 standard library plus libmpfr (its own ctypes binding, not mpfr.py's: 256 bits, the widest exponent range).
"""

import ctypes
import ctypes.util
import decimal
import struct
import sys
from fractions import Fraction
from pathlib import Path
from urllib.parse import unquote

sys.dont_write_bytecode = True

# ── MPFR at 256 bits, with the widest exponent range (so x^n for an i32 n never under- or overflows) ─────────────

_m = ctypes.CDLL(ctypes.util.find_library("mpfr") or "libmpfr.so.6")
_P = ctypes.c_void_p
_m.mpfr_get_version.restype = ctypes.c_char_p
_m.mpfr_get_emin_min.restype = ctypes.c_long
_m.mpfr_get_emax_max.restype = ctypes.c_long
_m.mpfr_set_emin.argtypes = [ctypes.c_long]
_m.mpfr_set_emax.argtypes = [ctypes.c_long]
_m.mpfr_init2.argtypes = [_P, ctypes.c_long]
_m.mpfr_set_d.argtypes = [_P, ctypes.c_double, ctypes.c_int]
_m.mpfr_pow_si.argtypes = [_P, _P, ctypes.c_long, ctypes.c_int]
_m.mpfr_get_str.argtypes = [_P, ctypes.POINTER(ctypes.c_long), ctypes.c_int, ctypes.c_size_t, _P, ctypes.c_int]
_m.mpfr_get_str.restype = _P
_m.mpfr_free_str.argtypes = [_P]
for _f in ("mpfr_nan_p", "mpfr_inf_p", "mpfr_zero_p", "mpfr_signbit"):
    getattr(_m, _f).argtypes = [_P]
for _f in ("mpfr_exp", "mpfr_expm1", "mpfr_log", "mpfr_log1p", "mpfr_sqrt"):
    getattr(_m, _f).argtypes = [_P, _P, ctypes.c_int]
_m.mpfr_mul_d.argtypes = [_P, _P, ctypes.c_double, ctypes.c_int]
_m.mpfr_set_emin(_m.mpfr_get_emin_min())
_m.mpfr_set_emax(_m.mpfr_get_emax_max())
PREC = 256
_RNDN = 0
_a = (ctypes.c_byte * 32)()
_r = (ctypes.c_byte * 32)()
_m.mpfr_init2(ctypes.byref(_a), PREC)
_m.mpfr_init2(ctypes.byref(_r), PREC)
MPFR_VERSION = _m.mpfr_get_version().decode()

# ── exact values: a Fraction, or one of these markers ────────────────────────────────────────────────────────────

NAN = "NaN"            # undefined
PINF = "+inf"          # an exact +∞ (ln of +∞, a sum with a +∞ term)
NINF = "-inf"
POVF = "+huge"         # finite, but beyond 2^2200: rounds to +∞
NOVF = "-huge"
TWO = Fraction(2)
OVERFLOW = TWO ** 1024 - TWO ** 970      # the least magnitude that rounds to ±∞


def from_bits(w):
    return struct.unpack("<d", struct.pack("<Q", w & 0xFFFFFFFFFFFFFFFF))[0]


def bits(x):
    return struct.unpack("<Q", struct.pack("<d", x))[0]


def is_nan(x):
    return x != x


def ext(x):
    """A double as an exact value (a zero loses its sign)."""
    if is_nan(x):
        return NAN
    if x == float("inf"):
        return PINF
    if x == float("-inf"):
        return NINF
    return Fraction(x)


def _mpfr_value():
    """_r as an exact value. Its 256-bit significand is read in base 16, which is exact."""
    r = ctypes.byref(_r)
    if _m.mpfr_nan_p(r):
        return NAN
    if _m.mpfr_inf_p(r):
        return NINF if _m.mpfr_signbit(r) else PINF
    if _m.mpfr_zero_p(r):
        return Fraction(0)
    e = ctypes.c_long()
    p = _m.mpfr_get_str(None, ctypes.byref(e), 16, 0, r, _RNDN)
    s = ctypes.string_at(p).decode()
    _m.mpfr_free_str(p)
    neg = s.startswith("-")
    digits = s.lstrip("-")
    exp2 = 4 * (e.value - len(digits))                  # value = 0.digits × 16^e = int(digits) × 2^exp2
    mant = int(digits, 16)
    top = exp2 + mant.bit_length()
    if top > 2200:
        return NOVF if neg else POVF
    if top < -2200:
        return Fraction(0)                                # below 2^-2200: within 2^-1126 ulp of 0
    q = Fraction(mant) * TWO ** exp2
    return -q if neg else q


def mp_unary(name, x):
    """The exact value of MPFR's function `name` at the double x (finite, in its domain), to 256 bits."""
    _m.mpfr_set_d(ctypes.byref(_a), x, _RNDN)
    getattr(_m, "mpfr_" + name)(ctypes.byref(_r), ctypes.byref(_a), _RNDN)
    return _mpfr_value()


def mp_pown(x, n):
    """x^n for a finite non-zero double x and an integer n, to 256 bits."""
    _m.mpfr_set_d(ctypes.byref(_a), x, _RNDN)
    _m.mpfr_pow_si(ctypes.byref(_r), ctypes.byref(_a), n, _RNDN)
    return _mpfr_value()


def mp_exp_product(x, y):
    """e^(x·y) for finite doubles x and y, to 256 bits: their product is exact at 256 bits (106 suffice)."""
    _m.mpfr_set_d(ctypes.byref(_a), x, _RNDN)
    _m.mpfr_mul_d(ctypes.byref(_a), ctypes.byref(_a), y, _RNDN)
    _m.mpfr_exp(ctypes.byref(_r), ctypes.byref(_a), _RNDN)
    return _mpfr_value()


# ── the definitions ──────────────────────────────────────────────────────────────────────────────────────────────

def x_sum(vals):
    """Σ of exact values, with IEEE's infinities: any NaN, or +∞ with −∞, is undefined."""
    if any(v == NAN for v in vals):
        return NAN
    pos, neg = PINF in vals, NINF in vals
    if pos and neg:
        return NAN
    if pos:
        return PINF
    if neg:
        return NINF
    return sum(vals, Fraction(0))


def d_exp(x):
    if is_nan(x):
        return NAN
    if x == float("inf"):
        return PINF
    if x == float("-inf"):
        return Fraction(0)
    return mp_unary("exp", x)


def d_expm1(x):
    if is_nan(x):
        return NAN
    if x == float("inf"):
        return PINF
    if x == float("-inf"):
        return Fraction(-1)
    return mp_unary("expm1", x)


def d_ln(x):
    if is_nan(x) or x < 0.0:
        return NAN
    if x == 0.0:
        return NINF
    if x == float("inf"):
        return PINF
    return mp_unary("log", x)


def d_ln1p(x):
    if is_nan(x) or x < -1.0:
        return NAN
    if x == -1.0:
        return NINF
    if x == float("inf"):
        return PINF
    return mp_unary("log1p", x)


def d_sqrt(x):
    if is_nan(x) or x < 0.0:
        return NAN
    if x == 0.0:
        return Fraction(0)
    if x == float("inf"):
        return PINF
    return mp_unary("sqrt", x)


def d_pown(x, n):
    """x^n for an integer n, IEEE 754's pown: x^0 = 1 for every x (NaN too); 0^n is 0 for n > 0 and ±∞ for n < 0
    (−∞ when x is −0 and n odd); ∞^n likewise."""
    if n == 0:
        return Fraction(1)
    if is_nan(x):
        return NAN
    negative = (bits(x) >> 63) == 1 and n % 2 == 1
    if x == 0.0:
        return Fraction(0) if n > 0 else (NINF if negative else PINF)
    if x in (float("inf"), float("-inf")):
        return (NINF if negative else PINF) if n > 0 else Fraction(0)
    return mp_pown(x, n)


def d_max(a, b):
    """IEEE 754-2019 maximumNumber: a NaN operand gives the other."""
    if is_nan(a):
        return ext(b)
    if is_nan(b):
        return ext(a)
    return ext(a if a >= b else b)


def d_min(a, b):
    if is_nan(a):
        return ext(b)
    if is_nan(b):
        return ext(a)
    return ext(a if a <= b else b)


def d_clamp(x, lo, hi):
    if is_nan(x):
        return NAN
    return ext(lo if x < lo else hi if x > hi else x)


def d_clamp01(x):
    """1.1.0's doc: clamp to [0, 1], mapping NaN to 0."""
    if is_nan(x):
        return Fraction(0)
    return ext(0.0 if x < 0.0 else 1.0 if x > 1.0 else x)


def d_midpoint(a, b):
    s = x_sum([ext(a), ext(b)])
    return s / 2 if isinstance(s, Fraction) else s


def d_mean(xs):
    """1.1.0's doc: the arithmetic mean of a non-empty slice."""
    if not xs:
        return NAN
    s = x_sum([ext(x) for x in xs])
    return s / len(xs) if isinstance(s, Fraction) else s


def lcg_constants(root):
    """The MMIX multiplier and increment from the `constants` golden rows (validate.py reads them from the source)."""
    out = {}
    for line in (root / "tests/golden/constants.tsv").read_text().split("\n"):
        cols = line.split("\t")
        if len(cols) >= 4 and cols[0] == "literal" and cols[2] in ("s:math::Lcg::next_u64::multiplier",
                                                                     "s:math::Lcg::next_u64::increment"):
            out[cols[2].rsplit("::", 1)[1]] = int(cols[3][2:]) % 2 ** 64
    return out["multiplier"], out["increment"]


def d_next_f64(seed, count, mult, inc):
    """1.1.0's doc: a uniform f64 in [0, 1) from the top 53 bits of each state, i.e. (s >> 11) / 2^53."""
    s = seed % 2 ** 64
    out = []
    for _ in range(count):
        s = (s * mult + inc) % 2 ** 64
        out.append(Fraction(s >> 11, 2 ** 53))
    return out


def d_json_number(text):
    """The exact value of a JSON number text (whitespace around it), the decimal it spells."""
    return Fraction(decimal.Decimal(text.strip(" \t\n\r")))


def total_order(xs):
    """The doubles in IEEE 754's totalOrder: −NaN < −∞ < … < −0 < +0 < … < +∞ < +NaN, by the bits read as signed with
    a negative's magnitude flipped."""
    def key(x):
        w = bits(x)
        s = w - (1 << 64) if w >> 63 else w
        return s ^ ((1 << 63) - 1) if s < 0 else s
    return sorted(xs, key=key)


# ── population (M2a part 1): the models' definitions, exactly ──

def fr(x):
    return Fraction(x)


def q_max0(q):
    """max(q, 0): the compartments' clamp."""
    return q if q > 0 else Fraction(0)


def d_sir_step(s, i, r, beta, gamma, dt):
    """One explicit Euler step of dS = −βSI, dI = βSI − γI, dR = γI, each clamped at zero, in exact rationals."""
    s, i, r, beta, gamma, dt = (fr(x) for x in (s, i, r, beta, gamma, dt))
    return [q_max0(s - beta * s * i * dt), q_max0(i + (beta * s * i - gamma * i) * dt), q_max0(r + gamma * i * dt)]


def d_sir_trajectory(s, i, r, beta, gamma, dt, steps):
    """The Euler trajectory, every frame. Exact rationals double in size each step, so this iterates in 400-digit
    decimals (each + − × correctly rounded at about 10^-400 relative, far below an ulp) and converts each frame."""
    with decimal.localcontext() as ctx:
        ctx.prec = 400
        D = decimal.Decimal
        st = [D(s), D(i), D(r)]
        b, g, h = D(beta), D(gamma), D(dt)
        out = [Fraction(v) for v in st]
        for _ in range(steps):
            si = b * st[0] * st[1]
            nxt = [st[0] - si * h, st[1] + (si - g * st[1]) * h, st[2] + g * st[1] * h]
            st = [v if v > 0 else D(0) for v in nxt]
            out += [Fraction(v) for v in st]
        return out


def d_sir_from_json(text):
    """SirState's fields as the document spells them (map or sequence form), exactly."""
    import json as pyjson
    v = pyjson.loads(text, parse_float=decimal.Decimal, parse_int=decimal.Decimal,
                     object_pairs_hook=lambda pairs: dict(pairs))
    vals = [v[k] for k in ("s", "i", "r")] if isinstance(v, dict) else v
    return [Fraction(x) for x in vals]


def q_clamp01(q):
    return min(max(q, Fraction(0)), Fraction(1))


def d_loafing(size, effort, loss):
    """1.1.0's documented definition: effort · max(1 − loss · ln(size), 0.1), with 0.1 the decimal one tenth."""
    if size == 0:
        return Fraction(0)
    ln = mp_unary("log", float(size))
    if not isinstance(ln, Fraction):
        return ln
    return fr(effort) * max(1 - fr(loss) * ln, Fraction(1, 10))


def d_groupthink(c, i, b):
    c, i, b = (q_clamp01(fr(x)) for x in (c, i, b))
    return q_clamp01(Fraction(2, 5) * c + Fraction(3, 10) * i + Fraction(3, 10) * b)


def d_collective(d, i, c):
    return q_clamp01(sum((q_clamp01(fr(x)) for x in (d, i, c)), Fraction(0)) / 3)


# ── opinion and inequality (M2b part 1): the definitions in 1.1.0's documentation, exactly ──

def d_deffuant(o1, o2, threshold, mu):
    """Deffuant et al.'s step: when |Δ| < threshold (Δ = o2 − o1), each moves μ·Δ toward the other; else neither."""
    a, b, t, m = (fr(x) for x in (o1, o2, threshold, mu))
    d = b - a
    if abs(d) < t:
        return [a + m * d, b - m * d]
    return [a, b]


def d_echo(xs):
    """The population variance of the opinions over 1/4 (an even split at 0 and 1), at most 1."""
    q = [fr(x) for x in xs]
    m = sum(q, Fraction(0)) / len(q)
    return [min(sum(((x - m) ** 2 for x in q), Fraction(0)) * 4 / len(q), Fraction(1))]


def d_gini(xs):
    """G = 2·Σ i·yᵢ / (n·Σ yᵢ) − (n + 1)/n over the incomes ascending (i from 1); 0 for one income or all zero; at
    least 0. Scale-invariant, so the incomes need no rescaling."""
    ys = sorted(fr(x) for x in xs)
    n = len(ys)
    total = sum(ys, Fraction(0))
    if n == 1 or total == 0:
        return [Fraction(0)]
    g = 2 * sum((i * y for i, y in enumerate(ys, 1)), Fraction(0)) / (n * total) - Fraction(n + 1, n)
    return [max(g, Fraction(0))]


def d_lorenz(xs):
    """(0, 0), then (i/n, the share of the i smallest incomes) for i = 1 … n; the line of equality when all are 0."""
    ys = sorted(fr(x) for x in xs)
    n = len(ys)
    total = sum(ys, Fraction(0))
    out = [Fraction(0), Fraction(0)]
    running = Fraction(0)
    for i, y in enumerate(ys, 1):
        running += y
        out += [Fraction(i, n), running / total if total > 0 else Fraction(i, n)]
    return out


# ── game_theory (M2b part 2): the definitions in 1.1.0's documentation, exactly ──

# The prisoner's dilemma as `prisoners_dilemma`'s documentation tabulates it: (row, column) -> (player 1, player 2).
PD_TABLE = {(0, 0): (3, 3), (0, 1): (0, 5), (1, 0): (5, 0), (1, 1): (1, 1)}


def d_json_tree(text):
    """A JSON document with every number as the decimal it spells (exactly), objects as dicts."""
    import json as pyjson
    return pyjson.loads(text, parse_float=decimal.Decimal, parse_int=decimal.Decimal,
                        object_pairs_hook=lambda pairs: dict(pairs))


def d_payoffs_from_json(text):
    v = d_json_tree(text)
    rows = v["payoffs"] if isinstance(v, dict) else v[0]
    return [Fraction(x) for row in rows for cell in row for x in cell]


def d_nash_from_json(text):
    v = d_json_tree(text)
    pay = v["payoffs"] if isinstance(v, dict) else v[2]
    return [Fraction(x) for x in pay]


# ── network (M3a): the definitions in 1.1.0's documentation, exactly. The rows' inputs are its raw tokens ──

def d_net(toks, k=0):
    """(node_count, lists, the index after) of the network written at token k: `i:node_count v:lists`, then each
    list's `v:len` and its entries' `i:neighbour f:weight`; a usize from its i64 bits."""
    nc = int(toks[k][2:]) % 2 ** 64
    at, lists = k + 2, []
    for _ in range(int(toks[k + 1][2:])):
        size = int(toks[at][2:])
        lists.append([(int(toks[at + 1 + 2 * e][2:]) % 2 ** 64, from_bits(int(toks[at + 2 + 2 * e][2:], 16)))
                      for e in range(size)])
        at += 1 + 2 * size
    return nc, lists, at


def d_net_edges(lists):
    """`edge_count`'s documented count: each undirected edge once, a self-loop stored once."""
    loops = sum(1 for i, lst in enumerate(lists) for j, _ in lst if j == i)
    return (sum(len(lst) for lst in lists) + loops) // 2


def d_net_add(nc, lists, a, b, w):
    """`add_edge`'s documented effect: (b, w) on a's list and (a, w) on b's (once for a self-loop) when both nodes
    exist, there is one list per node and w is finite; otherwise nothing changes."""
    if a < nc and b < nc and len(lists) == nc and w == w and abs(w) != float("inf"):
        lists[a].append((b, w))
        if a != b:
            lists[b].append((a, w))
    return lists


def d_net_weights(lists):
    return [ext(w) for lst in lists for _, w in lst]


def d_add_edge(toks):
    nc, lists, at = d_net(toks)
    a, b = int(toks[at][2:]) % 2 ** 64, int(toks[at + 1][2:]) % 2 ** 64
    return d_net_weights(d_net_add(nc, lists, a, b, from_bits(int(toks[at + 2][2:], 16))))


def d_build(toks):
    n = int(toks[0][2:])
    lists = [[] for _ in range(n)]
    for k in range(int(toks[1][2:])):
        a, b = int(toks[2 + 3 * k][2:]) % 2 ** 64, int(toks[3 + 3 * k][2:]) % 2 ** 64
        lists = d_net_add(n, lists, a, b, from_bits(int(toks[4 + 3 * k][2:], 16)))
    return d_net_weights(lists)


def d_average_degree(toks):
    nc, lists, _ = d_net(toks)
    return [Fraction(sum(len(lst) for lst in lists), nc) if nc else Fraction(0)]


def d_density(toks):
    nc, lists, _ = d_net(toks)
    return [Fraction(2 * d_net_edges(lists), nc * (nc - 1)) if nc >= 2 else Fraction(0)]


def d_ws_weights(toks):
    """Watts-Strogatz's documented network: n nodes, each linked to its k nearest, rewiring keeping the edge count:
    n·k/2 edges of weight 1, each stored at both ends."""
    n, k = int(toks[0][2:]) % 2 ** 64, int(toks[1][2:]) % 2 ** 64
    return [Fraction(1)] * (n * k)


def d_ba_weights(toks):
    """Barabási-Albert's documented network: an m-clique, then n − m newcomers with m edges each (m = 1: a tree of
    n − 1 edges), every weight 1, each edge stored at both ends."""
    n, m = int(toks[0][2:]) % 2 ** 64, int(toks[1][2:]) % 2 ** 64
    return [Fraction(1)] * (2 * (m * (m - 1) // 2 + (n - m) * m))


# ── collective (M4a part 1): the counts' definitions, exactly. A refused call has no float output ──

def e_plurality(votes, cc):
    """Each candidate's number of votes; nothing when 1.1.0 refuses (no votes, no candidates, a vote out of range, a
    candidate count whose scores can't exist)."""
    votes = [v % 2 ** 64 for v in votes]
    cc %= 2 ** 64
    if not votes or cc == 0 or cc * 8 >= 2 ** 63 or any(v >= cc for v in votes):
        return []
    return [Fraction(votes.count(c)) for c in range(cc)]


def e_borda(ballots, cc):
    """Each candidate's Borda points, Σ over the ballots of n − 1 − its rank; nothing when a ballot is no permutation
    of the candidates."""
    cc %= 2 ** 64
    ok = ballots and cc > 0 and all(sorted(b) == list(range(cc)) for b in ballots)
    if not ok:
        return []
    return [Fraction(sum(cc - 1 - b.index(c) for b in ballots)) for c in range(cc)]


def e_vote_doc(text):
    v = d_json_tree(text)
    scores = v["scores"] if isinstance(v, dict) else v[1]
    return [Fraction(x) for x in scores]


# ── coordination (M4b part 1): the definitions in 1.1.0's documentation, exactly ──

def e_round(pc, m, e, cs):
    """`payoff_i = (endowment − contribution_i) + multiplier · total / player_count`, and the total."""
    total = sum((Fraction(c) for c in cs), Fraction(0))
    share = Fraction(m) * total / pc
    return [(Fraction(e) - Fraction(c)) + share for c in cs] + [total]


def e_second_price(bids, kind):
    """The winner's price: the highest bid (FirstPrice), or the highest of the others, 0 when there are none
    (SecondPrice)."""
    top = max(bids)
    if kind[1].endswith("FirstPrice"):
        return [Fraction(top)]
    winner = bids.index(top)
    rest = bids[:winner] + bids[winner + 1:]
    return [Fraction(max(rest, default=0.0))]


def e_doc_fields(text, names):
    """The named numbers of a struct document, map or sequence form, as the decimals they spell."""
    v = d_json_tree(text)
    if isinstance(v, dict):
        return [Fraction(v[k]) for k in names]
    return [Fraction(v[i]) for i in range(len(names))]


def e_doc_values(text):
    """A CoalitionGame's or ShapleyValues' `values`, map or sequence form, as the decimals they spell."""
    v = d_json_tree(text)
    vals = v["values"] if isinstance(v, dict) else v[-1]
    return [Fraction(x) for x in vals]


def e_outcome_doc(text):
    v = d_json_tree(text)
    pay, total = (v["payoffs"], v["total_contribution"]) if isinstance(v, dict) else (v[0], v[1])
    return [Fraction(x) for x in pay] + [Fraction(total)]


def e_commons_round(pc, cap, cost, es):
    """`π_i = e_i · (K − E) − c · e_i` with E = Σ e, exactly."""
    total = sum((Fraction(e) for e in es), Fraction(0))
    return [Fraction(e) * (Fraction(cap) - total) - Fraction(cost) * Fraction(e) for e in es]


def e_discount(payoff, rounds, delta):
    """`V = Σ_{t<rounds} payoff · δ^t`: payoff · rounds for δ = 1, else payoff · (1 − δ^rounds) / (1 − δ). δ^rounds
    from MPFR at 256 bits (mpfr_pow_si); 0 for δ = ±0, and taken as 0 past 2^62 rounds, where it is below e^−512 for
    every double δ < 1, within 2^−700 of exact."""
    rounds %= 2 ** 64
    if delta == 1.0:
        return [Fraction(payoff) * rounds]
    if delta == 0.0 or rounds >= 1 << 62:
        power = Fraction(0)
    else:
        power = mp_pown(delta, rounds)
    if not isinstance(power, Fraction):
        return [NAN]
    return [Fraction(payoff) * (1 - power) / (1 - Fraction(delta))]


# ── coalition (M5a part 1): Shapley's definition, exactly ──

def e_shapley(pc, vals):
    """φᵢ = Σ_{S ⊆ N∖{i}} |S|!(n − |S| − 1)!/n! · (v(S ∪ {i}) − v(S)), in rationals (a NaN or infinite value makes the
    player's φ undefined)."""
    from math import factorial
    n = pc
    if n == 0 or len(vals) != 1 << n:
        return []
    q = [ext(v) for v in vals]
    out = []
    for i in range(n):
        bit = 1 << i
        terms = []
        for s in range(1 << n):
            if s & bit:
                continue
            k = bin(s).count("1")
            weight = Fraction(factorial(k) * factorial(n - k - 1), factorial(n))
            d = x_sum([q[s | bit], NEG.get(q[s], None) if not isinstance(q[s], Fraction) else -q[s]])
            terms.append(d * weight if isinstance(d, Fraction) else d)
        out.append(x_sum(terms))
    return out


NEG = {NAN: NAN, PINF: NINF, NINF: PINF}


def e_wisdom(xs, method):
    """1.1.0's doc: Mean the arithmetic mean; Median the middle value, or the midpoint of the two middle values; and
    TrimmedMean the mean once the ⌊n/10⌋ lowest and highest are removed. Nothing when 1.1.0 refuses (no estimates, a
    non-finite one)."""
    if not xs or any(is_nan(x) or abs(x) == float("inf") for x in xs):
        return []
    q = sorted(Fraction(x) for x in xs)
    n = len(q)
    name = method[1].split(".", 1)[1]
    if name == "Mean":
        return [sum(q, Fraction(0)) / n]
    if name == "Median":
        return [q[n // 2] if n % 2 else (q[n // 2 - 1] + q[n // 2]) / 2]
    cut = n // 10
    kept = q[cut:n - cut]
    return [sum(kept, Fraction(0)) / len(kept)]


def e_jury(p, n):
    """1.1.0's doc: P = Σ_{k=⌊n/2⌋+1}^{n} C(n, k) p^k (1 − p)^(n−k), the chance a strict majority of n jurors is right,
    capped at 1. p = a/d is dyadic, so P = Σ C(n, k) a^k b^(n−k) / d^n with b = d − a, a homogeneous polynomial summed
    by Horner in integers. Nothing when 1.1.0 refuses (p not in (0.5, 1), no jurors, n + 1 words past isize::MAX)."""
    n %= 2 ** 64
    if not 0.5 < p < 1.0 or n == 0 or min(n + 1, 2 ** 64 - 1) * 8 >= 2 ** 63:
        return []
    q = Fraction(p)
    a, d = q.numerator, q.denominator
    b = d - a
    t = n // 2 + 1
    acc, c, bp = 0, 1, 1                      # c = C(n, k) for k = n, n − 1, …, t; bp = b^(n − k)
    for k in range(n, t - 1, -1):
        acc = acc * a + c * bp
        bp *= b
        c = c * k // (n - k + 1)
    return [min(Fraction(acc * a ** t, d ** n), Fraction(1))]


def d_network_from_json(toks):
    v = d_json_tree(unquote(toks[0][2:]))
    edges = v["edges"] if isinstance(v, dict) else v[1]
    return [Fraction(w) for lst in edges for _, w in lst]



# ── network's clustering and paths (M3c part 1): the definitions, exactly ──

def e_ws(n, k, beta, seed):
    """Watts-Strogatz as 1.1.0 documents it: the ring lattice, then lap by lap each clockwise edge rewired with
    probability beta to a uniform node that is neither the node nor a neighbour, drawn from the Lcg."""
    lists = [[] for _ in range(n)]

    def link(a, b):
        lists[a].append(b)
        if a != b:
            lists[b].append(a)
    for i in range(n):
        for j in range(1, k // 2 + 1):
            link(i, (i + j) % n)
    if beta > 0:
        s = seed % 2 ** 64
        for j in range(1, k // 2 + 1):
            for i in range(n):
                s = (s * 6364136223846793005 + 1442695040888963407) % 2 ** 64
                if (s >> 11) / 2 ** 53 >= beta or len(lists[i]) >= n - 1:
                    continue
                while True:
                    s = (s * 6364136223846793005 + 1442695040888963407) % 2 ** 64
                    c = (s >> 33) % n
                    if c != i and c not in lists[i]:
                        break
                old = (i + j) % n
                lists[i] = [x for x in lists[i] if x != old]
                lists[old] = [x for x in lists[old] if x != i]
                link(i, c)
    return lists


def e_ba(n, m, seed):
    """Barabási-Albert as 1.1.0 documents it: an m-clique, then each newcomer to m distinct nodes drawn in proportion
    to degree from the edge ends (node 0 while there are none)."""
    lists = [[] for _ in range(n)]
    s = seed % 2 ** 64
    for a in range(m):
        for b in range(a + 1, m):
            lists[a].append(b)
            lists[b].append(a)
    ends = [a for a in range(m) for _ in lists[a]]
    for new in range(m, n):
        picks = [] if ends else [0]
        while len(picks) < m:
            s = (s * 6364136223846793005 + 1442695040888963407) % 2 ** 64
            t = ends[(s >> 33) % len(ends)]
            if t not in picks:
                picks.append(t)
        for t in picks:
            lists[new].append(t)
            lists[t].append(new)
            ends += [new, t]
    return lists


def e_clustering(lists, node):
    """The clustering coefficient's definition: the linked fraction of the k(k − 1)/2 pairs of node's distinct
    neighbours (itself excluded). For a one-way adjacency, a pair is linked as 1.1.0 reads it: up to 16 entries the
    endpoint with the shorter list (the first met on a tie) must list the other, past 16 the smaller index."""
    entries = lists[node]
    nb = []
    for j in entries:
        if j != node and j not in nb:
            nb.append(j)
    k = len(nb)
    if k < 2:
        return Fraction(0)
    owns = {v: set(lists[v]) for v in nb}
    links = 0
    if len(entries) <= 16:
        for p in range(k):
            for q in range(p + 1, k):
                a, b = nb[p], nb[q]
                ask, other = (a, b) if len(lists[a]) <= len(lists[b]) else (b, a)
                links += other in owns[ask]
    else:
        srt = sorted(nb)
        links = sum(1 for p in range(k) for q in range(p + 1, k) if srt[q] in owns[srt[p]])
    return Fraction(links, k * (k - 1) // 2)


def e_hops(lists, s):
    """Hop distances from s (breadth first)."""
    hops, frontier = {s: 0}, [s]
    while frontier:
        nxt = []
        for v in frontier:
            for w in lists[v]:
                if w not in hops:
                    hops[w] = hops[v] + 1
                    nxt.append(w)
        frontier = nxt
    return hops


def e_paths_net(fn, toks):
    """(kind, node_count, lists as neighbour lists, the index of the queries) for a clustering or path row."""
    kind, _, gen_fn = fn.partition("(")
    if gen_fn == "watts_strogatz_with_seed)":
        n, k, seed = int(toks[0][2:]), int(toks[1][2:]), int(toks[3][2:])
        lists = e_ws(n, k, from_bits(int(toks[2][2:], 16)), seed)
        return kind, n, lists, 4
    if gen_fn == "barabasi_albert_with_seed)":
        n, m, seed = int(toks[0][2:]), int(toks[1][2:]), int(toks[2][2:])
        return kind, n, e_ba(n, m, seed), 3
    nc, raw, at = d_net(toks)
    return kind, nc, [[j for j, _ in lst] for lst in raw], at


def e_betweenness(lists, node):
    """The definition: Σ over ordered pairs (s, t) of other nodes of σ_st(node)/σ_st, over (n − 1)(n − 2), in exact
    rationals, each node's out-neighbours taken once (parallel entries one edge, a self-loop on no shortest path)."""
    n = len(lists)
    outs = [list(dict.fromkeys(lst)) for lst in lists]
    total = Fraction(0)
    for s in range(n):
        if s == node:
            continue
        hops, sigma, order = {s: 0}, {s: 1}, [s]
        k = 0
        while k < len(order):
            v = order[k]
            k += 1
            for w in outs[v]:
                if w not in hops:
                    hops[w] = hops[v] + 1
                    sigma[w] = 0
                    order.append(w)
                if hops[w] == hops[v] + 1:
                    sigma[w] += sigma[v]
        dep = {v: Fraction(0) for v in order}
        for w in reversed(order):
            for v in order:
                if v in hops and w in outs[v] and hops[w] == hops[v] + 1:
                    dep[v] += Fraction(sigma[v], sigma[w]) * (1 + dep[w])
        total += dep.get(node, Fraction(0))
    return total / ((n - 1) * (n - 2))


def e_paths(fn, toks):
    """Each refused query gives no float, so the refusals are found as 1.1.0 finds them: a node out of bounds, a shape
    mismatch, a neighbour out of bounds where the computation reads it (the node's own list for one coefficient,
    every list for the averages, since every node is a source or is clustered)."""
    kind, nc, lists, at = e_paths_net(fn, toks)
    bad_any = any(j >= nc for lst in lists for j in lst)
    shaped = len(lists) == nc
    if kind == "average_clustering_coefficient":
        if nc == 0:
            return [Fraction(0)]
        if not shaped or bad_any:
            return []
        return [sum((e_clustering(lists, v) for v in range(nc)), Fraction(0)) / nc]
    if kind == "average_path_length":
        if nc < 2:
            return [Fraction(0)]
        if not shaped or bad_any:
            return []
        total = pairs = 0
        for s in range(nc):
            later = [h for v, h in e_hops(lists, s).items() if v > s]
            total += sum(later)
            pairs += len(later)
        return [Fraction(total, pairs) if pairs else Fraction(0)]
    out = []
    for q in range(int(toks[at][2:])):
        node = int(toks[at + 1 + q][2:]) % 2 ** 64
        if kind == "betweenness_centrality":
            # Refused for a node out of bounds or a shape mismatch; below 3 nodes, 0 before any search; then for a
            # neighbour out of bounds in a list some search reads: every other node's (each is a source), and the
            # node's own when another node lists it.
            if not (node < nc and shaped):
                continue
            if nc < 3:
                out.append(Fraction(0))
                continue
            others_bad = any(j >= nc for v in range(nc) if v != node for j in lists[v])
            own_read = any(node in lists[v] for v in range(nc) if v != node)
            if others_bad or (own_read and any(j >= nc for j in lists[node])):
                continue
            out.append(e_betweenness(lists, node))
        elif node < nc and shaped and all(j < nc for j in lists[node]):
            out.append(e_clustering(lists, node))
    return out


def d_nash(w):
    """The pure equilibria's payoffs: cell (i, j) where neither player gains by switching alone (a NaN never does)."""
    out = []
    for i in (0, 1):
        for j in (0, 1):
            a, b = w[4 * i + 2 * j], w[4 * i + 2 * j + 1]
            if a >= w[4 * (1 - i) + 2 * j] and b >= w[4 * i + 2 * (1 - j) + 1]:
                out += [ext(a), ext(b)]
    return out


def d_ipd(spec1, spec2, rounds):
    """The two totals of `rounds` rounds of the documented prisoner's dilemma, each strategy seeing the other's
    history."""
    def move(spec, own, other):
        if spec == "tit_for_tat":
            return other[-1] if other else 0
        if spec == "always_cooperate":
            return 0
        if spec == "always_defect":
            return 1
        if spec == "grim":
            return 1 if 1 in other else 0
        if spec == "pavlov":
            return 0 if not own or own[-1] == other[-1] else 1
        pattern = spec.split(":", 1)[1]
        return 0 if pattern[len(own) % len(pattern)] == "C" else 1
    h1, h2, t1, t2 = [], [], 0, 0
    for _ in range(rounds):
        a, b = move(spec1, h1, h2), move(spec2, h2, h1)
        h1.append(a)
        h2.append(b)
        t1 += PD_TABLE[(a, b)][0]
        t2 += PD_TABLE[(a, b)][1]
    return [Fraction(t1), Fraction(t2)]


# ── trust (M5b part 1): the definitions in 1.1.0's documentation, exactly. The rows' inputs are its raw tokens ──

def t_f(tok):
    return from_bits(int(tok[2:], 16))


def t_valid(n, lists, a, b):
    """Both agents exist and the network has one list per agent: add_trust's and get_trust's preconditions."""
    return a < n and b < n and len(lists) == n


def t_add_trust(toks):
    """`add_trust`'s documented effect, op by op: the directed level a → b set in place when the pair exists (1.1.0's
    fix), else appended, for agents in range and a level in [-1, 1]; otherwise nothing changes."""
    n = int(toks[0][2:]) % 2 ** 64
    lists = [[] for _ in range(n)]
    for k in range(int(toks[1][2:])):
        a, b, w = int(toks[2 + 3 * k][2:]) % 2 ** 64, int(toks[3 + 3 * k][2:]) % 2 ** 64, t_f(toks[4 + 3 * k])
        if not (t_valid(n, lists, a, b) and -1.0 <= w <= 1.0):
            continue
        at = next((j for j, (x, _) in enumerate(lists[a]) if x == b), None)
        if at is None:
            lists[a].append((b, w))
        else:
            lists[a][at] = (b, w)
    return [ext(w) for lst in lists for _, w in lst]


def t_get_trust(toks):
    """The level stored for (a, b), or nothing (None, or a refusal)."""
    nc, lists, at = d_net(toks)
    a, b = int(toks[at][2:]) % 2 ** 64, int(toks[at + 1][2:]) % 2 ** 64
    if not t_valid(nc, lists, a, b):
        return []
    return [ext(w) for x, w in lists[a] if x == b][:1]


def t_reputation(toks):
    """`Σ t·|t| / Σ |t|` over every relation to the target, 0 when there is none, exact (a non-finite level makes it
    undefined)."""
    nc, lists, at = d_net(toks)
    target = int(toks[at][2:]) % 2 ** 64
    levels = [w for lst in lists for x, w in lst if x == target]
    if any(is_nan(w) or abs(w) == float("inf") for w in levels):
        return [NAN]
    q = [Fraction(w) for w in levels]
    total = sum((abs(t) for t in q), Fraction(0))
    return [sum((t * abs(t) for t in q), Fraction(0)) / total if total else Fraction(0)]


def t_decay(toks):
    """`trust · e^(−rate · steps)`: the exponential from MPFR at 256 bits, the product with the level exact."""
    level, steps, rate = (t_f(t) for t in toks)
    e = mp_exp_product(-rate, steps)
    return [Fraction(level) * e if isinstance(e, Fraction) else e]


def t_betrayal(toks):
    """`max(−1, trust − severity · |trust|)`, exact."""
    t, sev = Fraction(t_f(toks[0])), Fraction(t_f(toks[1]))
    return [max(t - sev * abs(t), Fraction(-1))]


def t_mul(a, b):
    """a · b over exact values and IEEE's infinities: undefined (NaN) for a NaN or ∞ · 0."""
    if a == NAN or b == NAN:
        return NAN
    if isinstance(a, Fraction) and isinstance(b, Fraction):
        return a * b
    sa = 0 if a == 0 else (1 if a in (PINF,) or (isinstance(a, Fraction) and a > 0) else -1)
    sb = 0 if b == 0 else (1 if b in (PINF,) or (isinstance(b, Fraction) and b > 0) else -1)
    if sa == 0 or sb == 0:
        return NAN
    return PINF if sa * sb > 0 else NINF


def t_propagation(toks):
    """max over the walks of 1 to h relations from s to t of Π t_i · d^k, exact; 1 for s = t, 0 when no walk ends at
    t. Per walk length, each node's greatest and least value (multiplying by a constant is monotone). Past 5,000 hops
    the lengths stop at 2n + 1, which is exact when every |t·d| ≤ 1 and the optimum is positive (two cycles can always
    be cut from a longer walk) or no walk is that long. A network with a NaN or infinite level is enumerated walk by
    walk (an undefined walk, NaN or ∞ · 0, counts for nothing)."""
    nc, lists, at = d_net(toks)
    s, tg, hops = (int(toks[at + k][2:]) % 2 ** 64 for k in range(3))
    d = t_f(toks[at + 3])
    if s == tg:
        return [Fraction(1)]
    levels = [w for lst in lists for _, w in lst]
    if any(is_nan(w) or abs(w) == float("inf") for w in levels):
        if hops > 8:
            raise SystemExit("exact: trust_propagation enumerates walks only to 8 hops")
        found = []

        def walk(v, left, val):
            if left == 0:
                return
            for nb, w in lists[v]:
                nv = t_mul(t_mul(val, ext(w)), Fraction(d))
                if nb == tg and nv != NAN:
                    found.append(nv)
                if nb < nc:
                    walk(nb, left - 1, nv)
        walk(s, hops, Fraction(1))
        if not found:
            return [Fraction(0)]
        if PINF in found:
            return [PINF]
        finite = [v for v in found if isinstance(v, Fraction)]
        return [max(finite)] if finite else [NINF]
    limit = hops if hops <= 5000 else 2 * nc + 1
    hi, lo = {s: Fraction(1)}, {s: Fraction(1)}
    best = None
    k = 0
    while hi and k < limit:
        k += 1
        nhi, nlo = {}, {}
        for v in hi:
            for nb, w in lists[v]:
                q = Fraction(w) * Fraction(d)
                for c in (hi[v] * q, lo[v] * q):
                    nhi[nb] = max(nhi.get(nb, c), c)
                    nlo[nb] = min(nlo.get(nb, c), c)
        hi, lo = nhi, nlo
        if tg in hi:
            best = hi[tg] if best is None else max(best, hi[tg])
    if hi and k < hops:
        tight = all(abs(Fraction(w) * Fraction(d)) <= 1 for w in levels)
        if not (tight and best is not None and best > 0):
            raise SystemExit("exact: trust_propagation's walks past 2n + 1 hops are unbounded here")
    return [best if best is not None else Fraction(0)]

def t_network_doc(toks):
    v = d_json_tree(unquote(toks[0][2:]))
    rel = v["relations"] if isinstance(v, dict) else v[1]
    return [Fraction(w) for lst in rel for _, w in lst]


def t_doc_last(toks, names):
    return e_doc_fields(unquote(toks[0][2:]), names)[-1:]


# ── contagion (M6 part 1): the documented formulas, exactly. The rows' inputs are raw tokens (adjacency lists nest) ──

class CToks:
    def __init__(self, toks):
        self.toks, self.at = toks, 0

    def take(self):
        self.at += 1
        return self.toks[self.at - 1]

    def f(self):
        return t_f(self.take())

    def count(self):
        return int(self.take()[2:])

    def states(self):
        return [(self.f(), self.f()) for _ in range(self.count())]

    def adjacency(self):
        return [[(int(self.take()[2:]) % 2 ** 64, self.f()) for _ in range(self.count())] for _ in range(self.count())]


def c_clamp01(q):
    return min(max(q, Fraction(0)), Fraction(1))


def c_hatfield(toks):
    """v' = clamp(v + dt·(s·r·Σ w(v_j − v) + f·(expressed − v)), 0, 1), expressed = Σ w·v_j / Σ w when Σ w > 0, else v;
    the susceptibility kept."""
    c = CToks(toks)
    states, adj = c.states(), c.adjacency()
    rate, strength, dt = (Fraction(c.f()) for _ in range(3))
    out = []
    for (v, su), links in zip(states, adj):
        v, su = Fraction(v), Fraction(su)
        ws = sum((Fraction(w) for _, w in links), Fraction(0))
        wv = sum((Fraction(w) * Fraction(states[j][0]) for j, w in links), Fraction(0))
        expressed = wv / ws if ws > 0 else v
        dv = su * rate * (wv - v * ws) + strength * (expressed - v)
        out += [c_clamp01(v + dt * dv), su]
    return out


def c_sis(a):
    """One Euler step of dS = −βSI + γI, dI = βSI − γI, each clamped at 0, then S + I scaled to 1 (S = 1 when both
    are 0)."""
    s_, i_, beta, gamma, dt = (fr(x) for x in a)
    flow = beta * s_ * i_ - gamma * i_
    ns, ni = max(s_ - flow * dt, Fraction(0)), max(i_ + flow * dt, Fraction(0))
    total = ns + ni
    return [ns / total, ni / total] if total > 0 else [Fraction(1), Fraction(0)]


def c_mood(toks):
    """m' = clamp(m + dt·Σ w(m_j − m) − dt·decay·(m − 1/2), 0, 1)."""
    c = CToks(toks)
    moods = [c.f() for _ in range(c.count())]
    adj = c.adjacency()
    decay, dt = Fraction(c.f()), Fraction(c.f())
    out = []
    for m, links in zip(moods, adj):
        m = Fraction(m)
        diffusion = sum((Fraction(w) * (Fraction(moods[j]) - m) for j, w in links), Fraction(0))
        out.append(c_clamp01(m + dt * diffusion - dt * decay * (m - Fraction(1, 2))))
    return out


# contagion_threshold (M6 part 2): 1/ρ, ρ the Perron root of the weighted adjacency matrix, the largest real root of its
# characteristic polynomial (Faddeev-LeVerrier in rationals, scaled by the largest row sum, the root isolated by a Sturm
# sequence to 2^-220 of that sum); a symmetric matrix past 16 agents by the Rayleigh quotient at 80 digits.

def c_poly_rem(a, b):
    """The remainder of a by b, coefficient lists low to high."""
    a = list(a)
    while len(a) >= len(b) and any(a):
        if a[-1] == 0:
            a.pop()
            continue
        q = a[-1] / b[-1]
        shift = len(a) - len(b)
        for k, c in enumerate(b):
            a[shift + k] -= q * c
        a.pop()
    while a and a[-1] == 0:
        a.pop()
    return a


def c_primitive(p):
    """p scaled by a positive rational to coprime integers (the signs kept)."""
    from math import gcd, lcm
    den = 1
    for c in p:
        den = lcm(den, c.denominator)
    ints = [int(c * den) for c in p]
    g = 0
    for c in ints:
        g = gcd(g, c)
    return [Fraction(c, g or 1) for c in ints]


def c_sturm(p):
    chain = [c_primitive(p), c_primitive([k * p[k] for k in range(1, len(p))])]
    while len(chain[-1]) > 1:
        r = c_poly_rem(chain[-2], chain[-1])
        if not r:
            break
        chain.append(c_primitive([-c for c in r]))
    return chain


def c_changes(chain, x):
    signs = []
    for poly in chain:
        acc = Fraction(0)
        for c in reversed(poly):
            acc = acc * x + c
        if acc:
            signs.append(acc > 0)
    return sum(1 for a, b in zip(signs, signs[1:]) if a != b)


def c_perron(matrix, top):
    """The largest real root of det(xI − A): of A/top, in [0, 1], to 2^-220, times top (so relative to top)."""
    n = len(matrix)
    matrix = [[x / top for x in r] for r in matrix]
    m = [[Fraction(0)] * n for _ in range(n)]
    coeffs = [Fraction(0)] * (n + 1)
    coeffs[n] = Fraction(1)
    for k in range(1, n + 1):
        am = [[sum((matrix[i][t] * m[t][j] for t in range(n)), Fraction(0)) for j in range(n)] for i in range(n)]
        for i in range(n):
            am[i][i] += coeffs[n - k + 1]
        m = am
        trace = sum((sum((matrix[i][t] * m[t][i] for t in range(n)), Fraction(0)) for i in range(n)), Fraction(0))
        coeffs[n - k] = -trace / k
    chain = c_sturm(coeffs)
    nudge = Fraction(1, 2 ** 400)
    lo, hi = Fraction(0), Fraction(1) + nudge
    for _ in range(220):
        mid = (lo + hi) / 2
        if c_changes(chain, mid + nudge) - c_changes(chain, hi + nudge) >= 1:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2 * top


def c_rayleigh(matrix):
    """The largest eigenvalue of a symmetric matrix by power iteration's Rayleigh quotient at 80 digits."""
    ctx = decimal.Context(prec=80)
    n = len(matrix)
    a = [[decimal.Decimal(x.numerator) / decimal.Decimal(x.denominator) for x in r] for r in matrix]
    v = [decimal.Decimal(1)] * n
    prev = decimal.Decimal(0)
    for _ in range(20000):
        w = [ctx.add(sum((a[i][j] * v[j] for j in range(n) if a[i][j]), decimal.Decimal(0)), 0) for i in range(n)]
        lam = sum(v[i] * w[i] for i in range(n)) / sum(x * x for x in v)
        norm = ctx.sqrt(sum(x * x for x in w))
        v = [x / norm for x in w]
        if abs(lam - prev) <= abs(lam) * decimal.Decimal(10) ** -70:
            return Fraction(lam)
        prev = lam
    raise SystemExit("exact: the Rayleigh quotient did not settle")


def c_threshold(toks):
    adj = CToks(toks).adjacency()
    n = len(adj)
    matrix = [[Fraction(0)] * n for _ in range(n)]
    for i, links in enumerate(adj):
        for j, w in links:
            matrix[i][j] += Fraction(w)
    top = max(sum(r, Fraction(0)) for r in matrix)
    if n <= 16:
        rho = c_perron(matrix, top)
    elif all(matrix[i][j] == matrix[j][i] for i in range(n) for j in range(i)):
        with decimal.localcontext(decimal.Context(prec=80)):
            rho = c_rayleigh(matrix)
    else:
        raise SystemExit("exact: contagion_threshold's directed networks past 16 agents have no model")
    return [1 / rho]

def c_doc(toks, k0, k1):
    return e_doc_fields(unquote(toks[0][2:]), [k0, k1])

def models(root):
    """{fn: (definition, callable(inputs) -> [exact value per float output])}."""
    mult, inc = lcg_constants(root)
    table = {
        "f64::exp": ("e^x (MPFR, 256 bits)", lambda a: [d_exp(a[0])]),
        "f64::exp_m1": ("e^x − 1 (MPFR)", lambda a: [d_expm1(a[0])]),
        "f64::ln": ("ln x (MPFR)", lambda a: [d_ln(a[0])]),
        "f64::ln_1p": ("ln(1 + x) (MPFR)", lambda a: [d_ln1p(a[0])]),
        "f64::powi": ("x^n, IEEE pown (MPFR)", lambda a: [d_pown(a[0], a[1])]),
        "f64::sqrt": ("√x (MPFR)", lambda a: [d_sqrt(a[0])]),
        "f64::abs": ("|x|", lambda a: [ext(abs(a[0]))]),
        "f64::max": ("maximumNumber(a, b)", lambda a: [d_max(a[0], a[1])]),
        "f64::min": ("minimumNumber(a, b)", lambda a: [d_min(a[0], a[1])]),
        "f64::clamp": ("median(lo, x, hi); NaN stays", lambda a: [d_clamp(a[0], a[1], a[2])]),
        "f64::midpoint": ("(a + b) / 2, exact", lambda a: [d_midpoint(a[0], a[1])]),
        "iter::sum": ("Σ x, exact", lambda a: [x_sum([ext(x) for x in a[0]])]),
        "math::clamp01": ("clamp to [0, 1]; NaN → 0", lambda a: [d_clamp01(a[0])]),
        "math::mean": ("Σ x / n, exact", lambda a: [d_mean(a[0])]),
        "Lcg::next_f64": ("(s >> 11) / 2^53 per state", lambda a: d_next_f64(a[0], a[1], mult, inc)),
        "finite_result": ("x when finite", lambda a: [ext(a[0])]),
        "json::read_f64": ("the decimal the text spells", lambda a: [d_json_number(a[0])]),
        "logistic_growth": ("r·N·(1 − N/K), exact", lambda a: [fr(a[1]) * fr(a[0]) * (1 - fr(a[0]) / fr(a[2]))]),
        "logistic_growth_step": ("N + r·N·(1 − N/K)·dt, exact",
                                 lambda a: [fr(a[0]) + fr(a[1]) * fr(a[0]) * (1 - fr(a[0]) / fr(a[2])) * fr(a[3])]),
        "sir_step": ("one Euler step, clamped at 0, exact", lambda a: d_sir_step(*a)),
        "r_naught": ("β/γ, exact", lambda a: [fr(a[0]) / fr(a[1])]),
        "herd_immunity_threshold": ("1 − 1/R₀, exact", lambda a: [1 - 1 / fr(a[0])]),
        "sir_trajectory": ("every Euler frame, 400 digits", lambda a: d_sir_trajectory(*a)),
        "SirState::new": ("the fields given", lambda a: [ext(x) for x in a]),
        "SirState::from_json": ("the decimals the document spells", lambda a: d_sir_from_json(a[0])),
        "social_proof_weight": ("adopters / population, exact", lambda a: [Fraction(a[0], a[1])]),
        "bass_diffusion": ("(p + q·F)·(1 − F), F = a/N, exact",
                           lambda a: [(fr(a[2]) + fr(a[3]) * Fraction(a[0], a[1])) * (1 - Fraction(a[0], a[1]))]),
        "social_loafing": ("effort · max(1 − loss·ln n, 1/10) (MPFR)", lambda a: [d_loafing(*a)]),
        "groupthink_risk": ("(2/5·c + 3/10·i + 3/10·b) in [0, 1]", lambda a: [d_groupthink(*a)]),
        "collective_intelligence": ("the mean of the three, each in [0, 1]", lambda a: [d_collective(*a)]),
        "Opinion::new": ("clamp to [0, 1]; NaN → 0", lambda a: [d_clamp01(a[0])]),
        "Opinion::from_json": ("the decimal the text spells", lambda a: [d_json_number(a[0])]),
        "deffuant_interaction": ("o ± μ·Δ when |Δ| < threshold, exact", lambda a: d_deffuant(*a)),
        "echo_chamber_index": ("min(4·variance, 1), exact", lambda a: d_echo(a[0])),
        "gini_coefficient": ("2·Σ i·yᵢ / (n·Σ yᵢ) − (n + 1)/n, at least 0, exact", lambda a: d_gini(a[0])),
        "lorenz_curve": ("(i/n, share of the i smallest), exact", lambda a: d_lorenz(a[0])),
        "PayoffMatrix::new": ("the payoffs given", lambda a: [ext(x) for x in a]),
        "prisoners_dilemma": ("the documented table", lambda a: [Fraction(x) for c in sorted(PD_TABLE)
                                                                  for x in PD_TABLE[c]]),
        "PayoffMatrix::from_json": ("the decimals the document spells", lambda a: d_payoffs_from_json(a[0])),
        "NashEquilibrium::new": ("the payoffs given", lambda a: [ext(a[2]), ext(a[3])]),
        "NashEquilibrium::from_json": ("the decimals the document spells", lambda a: d_nash_from_json(a[0])),
        "find_nash_equilibria": ("each pure equilibrium's payoffs", lambda a: d_nash(a)),
        "iterated_prisoners_dilemma": ("Σ the documented payoffs, exact", lambda a: d_ipd(a[0], a[1], a[2])),
        "SocialNetwork::average_degree": ("Σ deg / n, exact", d_average_degree),
        "density": ("2E / (n(n − 1)), E each edge once, exact", d_density),
        "SocialNetwork::add_edge": ("the weights given, (b, w) and (a, w) appended", d_add_edge),
        "SocialNetwork::add_edge*": ("the weights given, in add order", d_build),
        "SocialNetwork::from_json": ("the decimals the document spells", d_network_from_json),
        "watts_strogatz_with_seed": ("weight 1 on each of the n·k/2 edges, both ends", d_ws_weights),
        "watts_strogatz": ("weight 1 on each of the n·k/2 edges, both ends", d_ws_weights),
        "barabasi_albert_with_seed": ("weight 1 on each of the m(m−1)/2 + (n−m)m edges, both ends", d_ba_weights),
        "barabasi_albert": ("weight 1 on each of the m(m−1)/2 + (n−m)m edges, both ends", d_ba_weights),
        "slice::sort_unstable_by(f64::total_cmp)": ("the inputs in total order",
                                                     lambda a: [ext(x) for x in total_order(a[0])]),
        "slice::select_nth_unstable_by(f64::total_cmp)": ("the k-th in total order",
                                                          lambda a: [ext(total_order(a[0])[a[1]])]),
    }
    table["plurality_vote"] = ("each candidate's vote count", lambda a: e_plurality(a[0], a[1]))
    table["borda_count"] = ("Σ (n − 1 − rank) per candidate", lambda a: e_borda(a[0], a[1]))
    table["VoteResult::new"] = ("the scores given", lambda a: [ext(x) for x in a[1]])
    table["VoteResult::from_json"] = ("the decimals the document spells", lambda a: e_vote_doc(a[0]))
    table["wisdom_of_crowds"] = ("the mean, the middle value(s), or the mean of the middle 80 %, exact",
                                 lambda a: e_wisdom(a[0], a[1]))
    table["jury_theorem"] = ("Σ_{k>n/2} C(n,k) p^k (1−p)^(n−k), at most 1, exact", lambda a: e_jury(a[0], a[1]))
    # coordination (M4b part 1).
    table["PublicGoodsGame::new"] = ("the fields given", lambda a: [ext(a[1]), ext(a[2])])
    table["PublicGoodsGame::from_json"] = ("the decimals the document spells",
                                           lambda a: e_doc_fields(a[0], ["player_count", "multiplier", "endowment"])[1:])
    table["public_goods_round"] = ("(e − cᵢ) + m · Σc / n, and Σc, exact", lambda a: e_round(*a))
    table["free_rider_equilibrium"] = ("e each when m/n ≥ 1, else 0", lambda a:
                                       [Fraction(a[2]) if Fraction(a[1]) / a[0] >= 1 else Fraction(0)] * a[0])
    table["social_optimum"] = ("e each", lambda a: [Fraction(a[2])] * a[0])
    table["sealed_bid_auction"] = ("the highest bid, or the highest other one (0 for none)",
                                   lambda a: e_second_price(a[0], a[1]))
    table["mechanism_efficiency"] = ("actual / optimal in [0, 1], exact",
                                     lambda a: [min(max(Fraction(a[0]) / Fraction(a[1]), Fraction(0)), Fraction(1))])
    table["PublicGoodsOutcome::new"] = ("the values given", lambda a: [ext(x) for x in a[0]] + [ext(a[1])])
    table["PublicGoodsOutcome::from_json"] = ("the decimals the document spells", lambda a: e_outcome_doc(a[0]))
    table["AuctionResult::new"] = ("the price given", lambda a: [ext(a[1])])
    table["AuctionResult::from_json"] = ("the decimal the document spells",
                                         lambda a: e_doc_fields(a[0], ["winner", "price"])[1:])
    # coordination (M4b part 2).
    table["TragedyOfCommons::new"] = ("the fields given", lambda a: [ext(a[1]), ext(a[2])])
    table["TragedyOfCommons::from_json"] = ("the decimals the document spells", lambda a:
                                            e_doc_fields(a[0], ["player_count", "resource_capacity",
                                                                "extraction_cost"])[1:])
    table["tragedy_of_commons_round"] = ("eᵢ · (K − E) − c · eᵢ, exact", lambda a: e_commons_round(*a))
    table["commons_nash_equilibrium"] = ("(K − c) / (n + 1) each, exact",
                                         lambda a: [(Fraction(a[1]) - Fraction(a[2])) / (a[0] + 1)] * a[0])
    table["commons_social_optimum"] = ("(K − c) / (2n) each, exact",
                                       lambda a: [(Fraction(a[1]) - Fraction(a[2])) / (2 * a[0])] * a[0])
    table["repeated_game_discount"] = ("Σ_{t<r} payoff · δ^t (MPFR's δ^r)", lambda a: e_discount(*a))
    # coalition (M5a part 1).
    table["CoalitionGame::new"] = ("the values given", lambda a: [ext(x) for x in a[1]])
    table["CoalitionGame::from_json"] = ("the decimals the document spells", lambda a: e_doc_values(a[0]))
    table["shapley_value"] = ("Σ_S |S|!(n−|S|−1)!/n! · (v(S∪{i}) − v(S)), exact", lambda a: e_shapley(a[0], a[1]))
    table["coalition_value"] = ("v of the members' set, the value given",
                                lambda a: [ext(a[1][sum(1 << (m % 2 ** 64) for m in set(a[2]))])])
    table["ShapleyValues::new"] = ("the values given", lambda a: [ext(x) for x in a[0]])
    table["ShapleyValues::from_json"] = ("the decimals the document spells", lambda a: e_doc_values(a[0]))
    # trust (M5b part 1): raw tokens, as a network's.
    table["TrustRelation::new"] = ("the level given", lambda a: [ext(t_f(a[2]))])
    table["TrustRelation::from_json"] = ("the decimal the document spells",
                                         lambda a: t_doc_last(a, ["truster", "trustee", "trust_level"]))
    table["TrustNetwork::add_trust*"] = ("the levels given, set in place per pair, in insertion order", t_add_trust)
    table["TrustNetwork::get_trust"] = ("the level stored for the pair", t_get_trust)
    table["TrustNetwork::from_json"] = ("the decimals the document spells", t_network_doc)
    table["ReputationScore::new"] = ("the score given", lambda a: [ext(t_f(a[1]))])
    table["ReputationScore::from_json"] = ("the decimal the document spells",
                                           lambda a: t_doc_last(a, ["agent", "score"]))
    table["trust_decay"] = ("trust · e^(−rate·steps) (MPFR)", t_decay)
    table["betrayal_impact"] = ("max(−1, t − s·|t|), exact", t_betrayal)
    table["trust_propagation"] = ("max over walks of ≤ h relations of Π t·d^k, exact; 1 for s = t, 0 for none",
                                  t_propagation)
    table["reputation_aggregate"] = ("Σ t·|t| / Σ |t| over the relations to it, 0 for none, exact", t_reputation)
    # contagion (M6 part 1): raw tokens, as a network's.
    for kind, k0, k1 in [("EmotionalState", "valence", "susceptibility"), ("SisState", "s", "i"),
                         ("HatfieldConfig", "mimicry_rate", "feedback_strength")]:
        table[kind + "::new"] = ("the fields given", lambda a: [ext(t_f(a[0])), ext(t_f(a[1]))])
        table[kind + "::from_json"] = ("the decimals the document spells", lambda a, k0=k0, k1=k1: c_doc(a, k0, k1))
    table["hatfield_contagion_step"] = ("clamp(v + dt·(s·r·Σw(v_j − v) + f·(expressed − v)), 0, 1), exact",
                                        c_hatfield)
    table["sis_step"] = ("one Euler step, clamped at 0, S + I scaled to 1, exact", lambda a: c_sis([t_f(x) for x in a]))
    table["sis_endemic_equilibrium"] = ("1 − γ/β when β > γ, else 0, exact",
                                        lambda a: [1 - fr(t_f(a[1])) / fr(t_f(a[0])) if t_f(a[0]) > t_f(a[1])
                                                   else Fraction(0)])
    table["contagion_threshold"] = ("1/ρ, ρ the Perron root (characteristic polynomial, Sturm; 2^-220)", c_threshold)
    table["mood_propagation"] = ("clamp(m + dt·Σw(m_j − m) − dt·decay·(m − ½), 0, 1), exact", c_mood)
    # network's clustering and paths (M3c part 1), on a written network or on a generated one.
    paths = {"clustering_coefficient": "the linked fraction of the k(k−1)/2 neighbour pairs, exact",
             "average_clustering_coefficient": "the mean of every node's coefficient, exact",
             "average_path_length": "Σ hops / pairs over the joined pairs i < j, exact",
             "betweenness_centrality": "Σ σ_st(v)/σ_st over ordered pairs, over (n−1)(n−2), exact"}
    for kind, definition in paths.items():
        for suffix in ("", "(watts_strogatz_with_seed)", "(barabasi_albert_with_seed)"):
            table[kind + suffix] = (definition, lambda a, f=kind + suffix: e_paths(f, a))
    return table


# Rows that are values, not computations (see the docstring).
NOT_MEASURED = {"const": "a constant's value", "literal": "an inline literal's value"}

# ── distances ────────────────────────────────────────────────────────────────────────────────────────────────────

def floor_log2(q):
    """⌊log2 q⌋ for a Fraction q > 0."""
    n, d = q.numerator, q.denominator
    e = n.bit_length() - d.bit_length()
    if (n < d << e) if e >= 0 else ((n << -e) < d):
        e -= 1
    return e


def ulp(q):
    if q == 0:
        return TWO ** -1074
    return TWO ** (min(max(floor_log2(abs(q)), -1022), 1023) - 52)


def measure(g, x):
    """(distance in ulps as a float, correctly rounded?, special?) for golden double g against exact value x."""
    g_nan = is_nan(g)
    g_inf = g in (float("inf"), float("-inf"))
    if x == NAN:
        return (0.0, True, True) if g_nan else (float("inf"), False, True)
    if x in (PINF, NINF, POVF, NOVF):
        want = float("inf") if x in (PINF, POVF) else float("-inf")
        return (0.0, True, True) if g == want else (float("inf"), False, True)
    if g_nan:
        return float("inf"), False, True
    if abs(x) >= OVERFLOW:
        want = float("inf") if x > 0 else float("-inf")
        return (0.0, True, True) if g == want else (float("inf"), False, True)
    if g_inf:
        return float("inf"), False, True
    d = abs(Fraction(g) - x) / ulp(x)
    return float(d), Fraction(g) == Fraction(float(x)), False


# ── the corpus ───────────────────────────────────────────────────────────────────────────────────────────────────

def read_values(toks):
    """The tokens of an inputs field as Python values: f → float, i → int, s → str, v:n → a list of the next n."""
    pos = 0

    def one():
        nonlocal pos
        kind, val = toks[pos].split(":", 1)
        pos += 1
        if kind == "f":
            return from_bits(int(val, 16))
        if kind == "i":
            return int(val)
        if kind == "s":
            return unquote(val)
        if kind == "v":
            return [one() for _ in range(int(val))]
        return (kind, val)

    out = []
    while pos < len(toks):
        out.append(one())
    return out


def rows(golden):
    """(module, line number, fn, class, inputs, [golden float outputs], note) for every row, in modules.txt order."""
    listed = (golden / "modules.txt").read_text().split("\n")
    for module in [m.strip() for m in listed if m.strip() and not m.startswith("#")]:
        for n, line in enumerate((golden / f"{module}.tsv").read_text().split("\n"), 1):
            if not line or line.startswith("#"):
                continue
            fn, cls, ins, outs, note = line.split("\t")
            in_toks = [] if ins == "-" else ins.split(" ")
            floats = [from_bits(int(t[2:], 16)) for t in ([] if outs == "-" else outs.split(" ")) if t[:2] == "f:"]
            # A network's tokens nest pairs in its lists, which read_values can't take: its models (and trust's and
            # contagion's, whose lists are the same form) read the raw tokens.
            raw = module in ("network", "trust", "contagion")
            yield module, n, fn, cls, in_toks if raw else read_values(in_toks), floats, note


def fmt_d(d):
    if d == float("inf"):
        return "∞"
    return f"{d:.3f}" if d < 1000 else f"{d:.3e}"


def build(root, golden):
    """(report text, problems) for the corpus in golden."""
    table = models(root)
    stats = {}          # (module, fn) -> dict
    order = []
    findings = []       # (distance, module, n, fn, k, note)
    problems = []
    skipped = {}
    for module, n, fn, cls, ins, floats, note in rows(golden):
        if not floats:
            continue
        if fn in NOT_MEASURED:
            skipped[fn] = skipped.get(fn, 0) + 1
            continue
        if fn not in table:
            if (module, fn) not in stats:
                problems.append(f"{module}: {fn} has float outputs but no exact model in scripts/oracle/exact.py")
                stats[(module, fn)] = None
            continue
        exact = table[fn][1](ins)
        if len(exact) != len(floats):
            problems.append(f"{module}.tsv:{n}: {fn}'s model gives {len(exact)} values for {len(floats)} float outputs")
            continue
        key = (module, fn)
        if key not in stats:
            stats[key] = {"cls": cls, "rows": 0, "outs": 0, "cr": 0, "special": 0, "max": -1.0, "at": "", "sum": 0.0}
            order.append(key)
        st = stats[key]
        st["rows"] += 1
        for k, (g, x) in enumerate(zip(floats, exact)):
            d, cr, special = measure(g, x)
            st["outs"] += 1
            st["cr"] += cr
            st["special"] += special
            if d > st["max"]:
                st["max"] = d
                st["at"] = f"{module}.tsv:{n}" + (f" [{k}]" if len(floats) > 1 else "")
            if d > 0.5:
                findings.append((d, module, n, fn, k if len(floats) > 1 else None, note))
    if problems:
        return None, problems
    findings.sort(key=lambda f: (-f[0], f[1], f[2], f[4] or 0))
    outs = sum(stats[k]["outs"] for k in order)
    cr = sum(stats[k]["cr"] for k in order)
    lines = [
        "# Accuracy report",
        "",
        f"> GENERATED by `scripts/oracle/exact.py` from `tests/golden/` (MPFR {MPFR_VERSION}, {PREC} bits): do not",
        "> edit. Regenerate with `python3 -I -B scripts/oracle/exact.py .`; `--check` verifies it is current.",
        "",
        "Every float output of the golden corpus, measured against the mathematically exact answer of its function:",
        "the function's definition evaluated with exact rationals or MPFR at 256 bits, with no binary64 rounding. The",
        "distance is |golden − exact| / ulp(exact); a correctly rounded output is within 0.5. The golden values are",
        "1.1.0's algorithms in binary64 (gen.py and validate.py agree on every row, and the port reproduces them),",
        "so a distance above 0.5 measures the algorithm, never the port. It is a finding for 2.1.x, not a gate (port",
        "plan §5.1).",
        "",
        f"**{len(order)} functions, {sum(stats[k]['rows'] for k in order):,} rows, {outs:,} float outputs; {cr:,} "
        f"correctly rounded, {outs - cr:,} not.**",
        "",
        "Not measured: " + ", ".join(f"`{fn}` ({c} rows, {NOT_MEASURED[fn]})" for fn, c in sorted(skipped.items()))
        + ".",
        "validate.py checks each of them against the Rust text.",
        "",
        "| Module | Function | Class | Exact answer | Rows | Outputs | Correctly rounded | Specials | Max distance "
        "(ulp) | At |",
        "|---|---|---|---|---:|---:|---:|---:|---:|---|",
    ]
    for key in order:
        st = stats[key]
        module, fn = key
        definition = table[fn][0].replace("|", "\\|")
        lines.append(f"| `{module}` | `{fn}` | {st['cls']} | {definition} | {st['rows']:,} | {st['outs']:,} | "
                     f"{st['cr']:,} | {st['special']:,} | {fmt_d(st['max'])} | {st['at']} |")
    lines += ["", "Specials: outputs whose exact answer is NaN, ±∞ or beyond the largest double; each agrees with its",
              "golden value unless it is listed below with distance ∞.", ""]
    lines.append("## Findings: the outputs more than 0.5 ulp from the exact answer")
    lines.append("")
    if not findings:
        lines.append("None: every measured output is correctly rounded.")
    else:
        lines.append(f"{len(findings):,} outputs, the 40 farthest first.")
        lines.append("")
        lines.append("| Distance (ulp) | Row | Note |")
        lines.append("|---:|---|---|")
        for d, module, n, fn, k, note in findings[:40]:
            text = note if len(note) <= 90 else note[:87] + "..."
            text = text.replace("|", "\\|")
            lines.append(f"| {fmt_d(d)} | {module}.tsv:{n}" + (f" [{k}]" if k is not None else "") + f" | {text} |")
    return "\n".join(lines) + "\n", []


def main():
    argv = sys.argv[1:]
    root = Path(argv[0] if argv and not argv[0].startswith("-") else ".").resolve()
    golden = root / "tests/golden"
    if "--golden" in argv:
        golden = Path(argv[argv.index("--golden") + 1]).resolve()
    out = root / "docs/development/accuracy-report.md"
    text, problems = build(root, golden)
    for p in problems:
        print(f"NO MODEL  {p}")
    if problems:
        print(f"exact: {len(problems)} problem(s)")
        return 1
    summary = next(line for line in text.split("\n") if line.startswith("**"))
    print("exact: " + summary.split("**")[1])
    if "--golden" in argv:
        sys.stdout.write(text)
        return 0
    if "--check" in argv:
        if not out.exists() or out.read_text(encoding="utf-8") != text:
            print("exact: STALE docs/development/accuracy-report.md "
                  "(regenerate: python3 -I -B scripts/oracle/exact.py .)")
            return 1
        print("exact: docs/development/accuracy-report.md current")
        return 0
    out.write_text(text, encoding="utf-8")
    print(f"exact: wrote docs/development/accuracy-report.md ({text.count(chr(10))} lines)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
