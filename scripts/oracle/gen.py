#!/usr/bin/env python3
"""The golden-row generator (ADR-004).

    python3 -I -B scripts/oracle/gen.py --write .     # write tests/golden/<module>.tsv and tests/golden/modules.txt
    python3 -I -B scripts/oracle/gen.py --check .     # regenerate in memory; every file must be byte-identical

The reference is accuracy: each row's outputs are its function evaluated in binary64, in the operation order of
sangha 1.1.0's source, with every primitive correctly rounded (MPFR, through mpfr.py). Python's own float arithmetic
is IEEE binary64 with each `+ - * /` correctly rounded, and its integers model the u64 arithmetic. rust-old/ is the
functional spec, read as text (rustsrc.py); no Rust is compiled or run. The Cyrius port is the second implementation
the parity harness replays every row against, and validate.py is an independent model of every row.

Modules (in tests/golden/modules.txt order):
- constants: every `const` item of rust-old/src, class A (with a completeness proof against an independent count);
- lcg: the seeded generator of src/math.rs (P10): raw-word streams, `next_f64` and `next_index` streams, and FNV-1a
  digests of 10^6 words, class A;
- math: the primitives sangha calls through Rust std at special values, its call sites' argument ranges and seeded
  grids: `exp`, `ln`, `exp_m1`, `ln_1p`, `powi` (class C, correctly rounded; ADR-006), `sqrt`, `max`, `min`, `clamp`,
  `total_cmp`, `abs` (class A), `midpoint` and the −0.0-seeded `sum` (class B).
"""
import math
import pathlib
import re
import struct
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import golden as g  # noqa: E402
import mpfr  # noqa: E402
import rustsrc  # noqa: E402

ROOT = HERE.parents[1]
GOLDEN = ROOT / "tests" / "golden"
REGENERATE = "python3 -I -B scripts/oracle/gen.py --write ."
M64 = (1 << 64) - 1
INF = math.inf
NAN = math.nan
MAX = sys.float_info.max
TINY = sys.float_info.min
SUB = 5e-324


def bits(x):
    return struct.unpack("<Q", struct.pack("<d", x))[0]


def from_bits(w):
    return struct.unpack("<d", struct.pack("<Q", w & M64))[0]


def i64(w):
    """A u64 as the i64 with the same bits (the token the Cyrius harness reads back as the same word)."""
    w &= M64
    return w - (1 << 64) if w >> 63 else w


# ── Rust 1.100's f64 semantics (core/src/num/f64.rs and iter/traits/accum.rs at tag 1.100.0, read as text) ──

def rmax(a, b):
    """`a.max(b)`: maximumNumber (a NaN gives the other); P12b's zero, max(-0, +0) = +0."""
    if b != b:
        return a
    if a != a:
        return b
    if a > b:
        return a
    if b > a:
        return b
    return a if bits(a) == 0 else b


def rmin(a, b):
    """`a.min(b)`: minimumNumber (a NaN gives the other); P12b's zero, min(-0, +0) = -0."""
    if b != b:
        return a
    if a != a:
        return b
    if a < b:
        return a
    if b < a:
        return b
    return a if bits(a) != 0 else b


def rclamp(x, lo, hi):
    """`x.clamp(lo, hi)`: two comparisons (NaN stays NaN; a zero keeps its sign)."""
    if x < lo:
        x = lo
    if x > hi:
        x = hi
    return x


def total_cmp(a, b):
    def key(x):
        w = i64(bits(x))
        return w ^ 0x7FFFFFFFFFFFFFFF if w < 0 else w
    ka, kb = key(a), key(b)
    return -1 if ka < kb else (1 if ka > kb else 0)


def ieee_sqrt(x):
    """IEEE `sqrt`: NaN for a negative or NaN argument (Python raises), -0 for -0."""
    if x != x or x < 0.0:
        return NAN
    return math.sqrt(x)


HI = MAX * 0.5


def midpoint(a, b):
    """`a.midpoint(b)`: `(a + b) * 0.5` unless a magnitude exceeds `f64::MAX * 0.5`."""
    if abs(a) <= HI and abs(b) <= HI:
        return (a + b) * 0.5
    return (a * 0.5) + (b * 0.5)


def rsum(xs):
    """`xs.iter().sum::<f64>()`: folded from -0.0."""
    s = -0.0
    for x in xs:
        s = s + x
    return s


# ── the grids' generator (xorshift64*, rasayan's; not the Lcg under test) ──

class Rng:
    def __init__(self, seed):
        self.s = max(seed, 1)

    def next(self):
        x = self.s
        x ^= x >> 12
        x ^= (x << 25) & M64
        x ^= x >> 27
        self.s = x
        return (x * 0x2545F4914F6CDD1D) & M64

    def unit(self):
        return float(self.next() >> 11) * (1.0 / 9007199254740992.0)

    def int(self, lo, hi):
        return lo + self.next() % (hi - lo + 1)

    def binade(self, lo2, hi2):
        """A uniform mantissa in [1, 2) times 2^k, k uniform in [lo2, hi2]."""
        k = self.int(max(lo2, -1074), min(hi2, 1023))
        return (1.0 + self.unit()) * math.ldexp(1.0, k)


SPECIAL = [NAN, -INF, -MAX, -1.5, -1.0, -TINY, -SUB, -0.0, 0.0, SUB, TINY, 0.5, 1.0, 1.5, HI, MAX, INF]


# ── constants ──

def tokens_of(v):
    if isinstance(v, float):
        return [g.f(v)]
    if isinstance(v, int):
        return [g.i(i64(v))]
    out = [g.v(len(v))]
    for x in v:
        out.extend(tokens_of(x))
    return out


def gen_constants():
    m = g.Module("constants")
    total = 0
    for module in rustsrc.modules():
        items = rustsrc.const_items(module)
        if len(items) != rustsrc.const_count(module):
            raise SystemExit(f"gen: {module}.rs: {rustsrc.const_count(module)} const items, read {len(items)}")
        total += len(items)
        for path, ty, expr in items:
            m.row("const", "A", [g.s(path)], tokens_of(rustsrc.eval_const(ty, expr)), extra=f"{ty} = {expr}")
    if total == 0:
        raise SystemExit("gen: no constants read")
    return m


# ── lcg (sangha 1.1.0 src/math.rs, P10) ──

class Lcg:
    def __init__(self, seed):
        self.s = seed & M64

    def next_u64(self):
        self.s = (self.s * 6364136223846793005 + 1442695040888963407) & M64
        return self.s

    def next_f64(self):
        scale = 1.0 / float(1 << 53)   # `const SCALE: f64 = 1.0 / (1u64 << 53) as f64`
        return float(self.next_u64() >> 11) * scale

    def next_index(self, n):
        return (self.next_u64() >> 33) % n


def fnv1a_words(seed, count):
    """FNV-1a over `count` raw words, each as its eight bytes, least significant first (the test-side digest)."""
    r = Lcg(seed)
    h = 0xCBF29CE484222325
    for _ in range(count):
        w = r.next_u64()
        for _ in range(8):
            h ^= w & 255
            h = (h * 0x100000001B3) & M64
            w >>= 8
    return h


def lcg_seeds():
    fixed = [0, 1, 2, 7, 42, 123, 2147483647, 1 << 32, 1 << 53, (1 << 63) - 1, 1 << 63, M64, 0xDEADBEEF,
             1442695040888963407, 6364136223846793005]
    rng = Rng(0x5A4E6A41)   # "ZNjA": a fixed seed for the grid, recorded here
    while len(fixed) < 40:
        fixed.append(rng.next())
    return fixed


def gen_lcg():
    m = g.Module("lcg")
    seeds = lcg_seeds()
    for seed in seeds:
        r = Lcg(seed)
        words = [r.next_u64() for _ in range(256)]
        m.row("Lcg::next_u64", "A", [g.i(i64(seed)), g.i(256)], [g.v(256)] + [g.i(i64(w)) for w in words],
              text=f"Lcg::new({seed}).next_u64() x 256 -> [{words[0]}, {words[1]}, ..., {words[-1]}]")
    for seed in seeds:
        r = Lcg(seed)
        xs = [r.next_f64() for _ in range(32)]
        m.row("Lcg::next_f64", "A", [g.i(i64(seed)), g.i(32)], [g.v(32)] + [g.f(x) for x in xs],
              text=f"Lcg::new({seed}).next_f64() x 32 -> [{g.rust_debug_f64(xs[0])}, ..., "
                   f"{g.rust_debug_f64(xs[-1])}]")
    for seed in seeds[:16]:
        for n in (1, 2, 3, 5, 10, 100, 1000, 2147483647, 2147483648, (1 << 32) + 1, 1 << 62):
            r = Lcg(seed)
            ks = [r.next_index(n) for _ in range(32)]
            m.row("Lcg::next_index", "A", [g.i(i64(seed)), g.i(n), g.i(32)], [g.v(32)] + [g.i(k) for k in ks],
                  text=f"Lcg::new({seed}).next_index({n}) x 32 -> [{ks[0]}, ..., {ks[-1]}]")
    for seed in (0, 1, 7, 42, 123, M64):
        m.row("lcg::fnv1a_digest", "A", [g.i(i64(seed)), g.i(1000000)], [g.i(i64(fnv1a_words(seed, 1000000)))],
              text=f"FNV-1a of Lcg::new({seed}).next_u64() x 10^6")
    return m


# ── math ──

def gen_math():
    m = g.Module("math")
    rng = Rng(0x6D617468)   # "math"

    def unary(name, fn, cls, xs):
        for x in xs:
            m.row(name, cls, [g.f(x)], [g.f(fn(x))])

    # exp: jury terms and decay (x <= 0), conformity's exp(-0.5 n), the overflow and underflow edges, grids.
    xs = list(SPECIAL)
    xs += [709.782712893384, 709.7827128933841, -745.1332191019411, -745.1332191019412, -708.3964185322641,
           -708.3964185322642, 1e-300, -1e-300, 2.0 ** -54, -(2.0 ** -54)]
    xs += [-0.5 * n for n in range(0, 2001)]
    xs += [-rng.binade(-60, 9) for _ in range(1500)] + [rng.binade(-60, 9) for _ in range(500)]
    xs += [rng.unit() * 1455.0 - 745.0 for _ in range(1000)]
    unary("f64::exp", mpfr.exp, "C", xs)

    # ln: the jury's log-factorials ln(i), ln p and ln(1 - p) for p in (0, 1), loafing's ln n, every binade.
    xs = list(SPECIAL) + [float(i) for i in range(1, 2001)]
    ps = [rng.unit() for _ in range(500)] + [0.5 + 0.5 * rng.unit() for _ in range(500)]
    xs += ps + [1.0 - p for p in ps]
    xs += [rng.binade(-1074, 1023) for _ in range(1500)]
    xs += [1.0 + rng.unit() * 2.0 ** -20 for _ in range(200)] + [1.0 - rng.unit() * 2.0 ** -20 for _ in range(200)]
    unary("f64::ln", mpfr.ln, "C", xs)

    # exp_m1 and ln_1p: repeated_game_discount's -expm1(rounds * ln_1p(delta - 1)), delta in (0.5, 1).
    xs = list(SPECIAL) + [-(2.0 ** -1022), 2.0 ** -1022, 1e-310, -1e-310]
    xs += [-rng.binade(-1074, 10) for _ in range(1500)] + [rng.binade(-1074, 9) for _ in range(500)]
    unary("f64::exp_m1", mpfr.expm1, "C", xs)
    xs = list(SPECIAL) + [-1.0, -0.9999999999999999, -0.5000000000000001, -1e-300, 1e-300]
    xs += [-0.5 * rng.unit() for _ in range(1000)] + [-rng.unit() for _ in range(500)]
    xs += [-rng.binade(-1074, -1) for _ in range(500)] + [rng.binade(-1074, 1023) for _ in range(500)]
    unary("f64::ln_1p", mpfr.ln_1p, "C", xs)

    # powi(delta, rounds): delta in [0, 1] (the discount factor), rounds from 1 to i32::MAX, plus general bases.
    deltas = [0.0, -0.0, SUB, 0.5, 0.9, 0.99, 0.999, 0.9999999, 1.0 - 2.0 ** -53, 1.0, 1.0 + 2.0 ** -52, 2.0, -0.5,
              -1.0, 10.0, NAN, INF]
    deltas += [rng.unit() for _ in range(40)] + [1.0 - rng.unit() * 2.0 ** -20 for _ in range(20)]
    ns = [0, 1, 2, 3, 7, 10, 64, 100, 1000, 65536, 1000000, 2147483647, -1, -2, -2147483648]
    for d in deltas:
        for n in ns:
            m.row("f64::powi", "C", [g.f(d), g.i(n)], [g.f(mpfr.powi(d, n))])
    # The discount's switch: delta^rounds against 0.5 (rounds = 1 .. 64 at delta = 0.5^(1/rounds) and neighbours).
    for n in range(1, 65):
        base = mpfr.pow(0.5, 1.0 / n)
        for d in (math.nextafter(base, 0.0), base, math.nextafter(base, 1.0)):
            m.row("f64::powi", "C", [g.f(d), g.i(n)], [g.f(mpfr.powi(d, n))])

    # sqrt (IEEE, so class A): contagion_threshold's 1/sqrt(n) and norms.
    xs = list(SPECIAL) + [float(n) for n in range(1, 513)] + [rng.binade(-1074, 1023) for _ in range(500)]
    unary("f64::sqrt", ieee_sqrt, "A", xs)

    # abs, max, min, total_cmp, midpoint over every pair of special values and a seeded set.
    pool = SPECIAL + [rng.binade(-1074, 1023) * (1 if rng.next() & 1 else -1) for _ in range(23)]
    for a in pool:
        m.row("f64::abs", "A", [g.f(a)], [g.f(abs(a))])
    for a in pool:
        for b in pool:
            m.row("f64::max", "A", [g.f(a), g.f(b)], [g.f(rmax(a, b))])
            m.row("f64::min", "A", [g.f(a), g.f(b)], [g.f(rmin(a, b))])
            m.row("f64::total_cmp", "A", [g.f(a), g.f(b)], [g.i(total_cmp(a, b))])
            m.row("f64::midpoint", "B", [g.f(a), g.f(b)], [g.f(midpoint(a, b))])
    for a in pool:
        for lo, hi in ((0.0, 1.0), (-1.0, 1.0), (0.0, 0.5), (-0.0, 0.0)):
            m.row("f64::clamp", "A", [g.f(a), g.f(lo), g.f(hi)], [g.f(rclamp(a, lo, hi))])

    # The -0.0-seeded sum: empty, signed zeros, cancellation, overflow, and seeded sequences.
    seqs = [[], [-0.0], [0.0], [-0.0, 0.0], [0.0, -0.0], [-0.0, -0.0], [1.0, -1.0], [-1.0, 1.0], [MAX, MAX],
            [MAX, -MAX], [INF, -INF], [NAN, 1.0], [0.1, 0.2, 0.3], [1e16, 1.0, -1e16]]
    for _ in range(40):
        n = rng.int(1, 64)
        seqs.append([rng.binade(-30, 30) * (1 if rng.next() & 1 else -1) for _ in range(n)])
    for s in seqs:
        m.row("iter::sum", "B", [g.v(len(s))] + [g.f(x) for x in s], [g.f(rsum(s))])
    return m


GENERATORS = {"constants": gen_constants, "lcg": gen_lcg, "math": gen_math}


def render_all():
    mods = {name: fn() for name, fn in GENERATORS.items()}
    files = {f"{name}.tsv": mod.render(mpfr.VERSION, REGENERATE) for name, mod in mods.items()}
    files["modules.txt"] = "# sangha golden corpus: one module per line; tests/parity.tcyr replays each\n" + \
        "".join(f"{name}\n" for name in GENERATORS)
    return files, {name: len(mod) for name, mod in mods.items()}


MPFR_IN_HEADER = re.compile(r"\(MPFR \d+\.\d+\.\d+[^)]*\)")


def same_corpus(a, b):
    """Byte-identical but for the MPFR version the header records: correct rounding doesn't depend on it, so a
    machine with another MPFR 4.x reproduces the same rows (CI installs the distribution's libmpfr6)."""
    return MPFR_IN_HEADER.sub("(MPFR *)", a) == MPFR_IN_HEADER.sub("(MPFR *)", b)


def main(argv):
    if len(argv) != 3 or argv[1] not in ("--write", "--check"):
        print(__doc__.split("\n\n")[1])
        return 2
    mpfr.self_checks()
    files, counts = render_all()
    bad = 0
    for fname, content in files.items():
        path = pathlib.Path(argv[2]) / "tests" / "golden" / fname
        if argv[1] == "--write":
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)
        elif not path.exists() or not same_corpus(path.read_text(), content):
            print(f"gen: tests/golden/{fname} is not what gen.py writes")
            bad += 1
    summary = ", ".join(f"{k} {v}" for k, v in counts.items())
    verb = "wrote" if argv[1] == "--write" else ("current" if not bad else "STALE")
    print(f"gen: {verb}: {summary} rows ({sum(counts.values())}), MPFR {mpfr.VERSION}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
