#!/usr/bin/env python3
"""The golden-row generator (ADR-004).

    python3 -I -B scripts/oracle/gen.py --write .     # write tests/golden/*.tsv, modules.txt and src/constants.cyr
    python3 -I -B scripts/oracle/gen.py --check .     # regenerate in memory; every file must be byte-identical

The reference is accuracy: each row's outputs are its function evaluated in binary64, in the operation order of
sangha 1.1.0's source, with every primitive correctly rounded (MPFR, through mpfr.py). Python's own float arithmetic
is IEEE binary64 with each `+ - * /` correctly rounded, and its integers model the u64 arithmetic. rust-old/ is the
functional spec, read as text (rustsrc.py); no Rust is compiled or run. The Cyrius port is the second implementation
the parity harness replays every row against, and validate.py is an independent model of every row.

Modules (in tests/golden/modules.txt order):
- constants: every `const` item of rust-old/src, class A (with a completeness proof against an independent count),
  and the inline literals the port needs by name (`literal` rows: every exponent-notation float, proved complete, the
  Lcg's step, the default seed, the clustering mask limit, the prisoner's dilemma, f64::EPSILON); src/constants.cyr
  is written from the same values;
- lcg: the seeded generator of src/math.rs (P10): raw-word streams, `next_f64` and `next_index` streams, and FNV-1a
  digests of 10^6 words, class A;
- math: the primitives sangha calls through Rust std at special values, its call sites' argument ranges and seeded
  grids: `exp`, `ln`, `exp_m1`, `ln_1p`, `powi` (class C, correctly rounded; ADR-006), `sqrt`, `max`, `min`, `clamp`,
  `total_cmp`, `abs` (class A), `midpoint` and the −0.0-seeded `sum` (class B); and math.rs's own `clamp01` (A) and
  `mean` (B), each read from a pinned snippet;
- json: serde_json 1.0.154's bytes (ADR-007) for the leaves of sangha's serde types, class A: an f64 (`json::f64`),
  a usize (`json::usize`), a String (`json::str`), and `SanghaError` as serde's derive writes it
  (`SanghaError::to_json`, its derive line pinned and error.rs free of `#[serde]` attributes); and documents read
  as serde_json reads them (M1 part 3b): an f64 (`json::read_f64`), a usize (`json::read_usize`) and a
  `SanghaError` (`SanghaError::from_json`), each the value or `E:Deserialize`. The reading model is Python's json
  module with hooks for what serde_json does differently (`-0` and an underflowing integer are floats, NaN and
  lone surrogates refuse), and the accurate value where serde_json's float parse can be an ulp off (ADR-004);
- sort: Rust's slice sorts by total order (M1 part 4), class A: `sort_unstable_by(f64::total_cmp)`,
  `select_nth_unstable_by(k, f64::total_cmp)` (the k-th element) and `sort_unstable` on usize, over arrays of special
  values (NaNs of both signs and several payloads, ±0, ±inf, subnormals), duplicates, the orders that stress an
  introsort, and seeded bits. Under total order equal elements have equal bits, so each result is unique;
- population: src/population.rs (M2a part 1), each function transcribed in its operation order with error.rs's
  validators and messages: `logistic_growth`, `logistic_growth_step`, `sir_step`, `r_naught`,
  `herd_immunity_threshold` (class B: + − × ÷ only), `sir_trajectory` (class T: every state of every frame),
  `SirState::new` (A), and SirState's serde JSON, written (A, bytes) and read (A, the value or `E:Deserialize`),
  over special values, the overflow edges and seeded grids;
- influence and group: src/influence.rs and src/group.rs (M2a part 2), transcribed the same way:
  `conformity_threshold` (A, its boolean, with rows at the pressure term and the doubles either side of it, where
  the correctly rounded exp decides), `social_proof_weight`, `bass_diffusion` (B); `social_loafing` (C: its ln),
  `groupthink_risk`, `collective_intelligence` (B), and TuckmanStage's serde JSON (A), its variants read from the
  source;
- opinion and inequality: src/opinion.rs and src/inequality.rs (M2b part 1), transcribed the same way:
  `deffuant_interaction`, `echo_chamber_index` (B), `has_consensus` (A, its boolean, with slices at epsilon's
  boundary and math.rs's overflow fallback), `Opinion::new` and its JSON (A), read in serde_json's order (the number
  by its `parse_number`, then `validate_unit`, then the trailing text); `gini_coefficient` and `lorenz_curve` (B,
  every point), over special values, the scale extremes and seeded slices. A slice is `v:n` then its elements;
- game_theory: src/game_theory.rs (M2b part 2), class A: `Strategy`'s JSON (its variants read from the source),
  `PayoffMatrix::new`, `prisoners_dilemma` (the pinned literals), `find_nash_equilibria` (`v:count`, then each
  equilibrium's players and payoffs, over 1.1.0's games, every payoff at the special values, signed-zero and NaN
  ties and seeded games), PayoffMatrix's and NashEquilibrium's JSON written and read (fixed-length arrays and tuples
  exactly); and class T: `iterated_prisoners_dilemma` between 1.1.0's three strategies and stateful test strategies
  (grim trigger, Pavlov, cycled patterns), both scores and every round's moves;
- network: src/network.rs (M3a), class A unless named: `SocialNetwork::new`, its methods `validate`, `edge_count`,
  `average_degree` (B), `degree` (a `v:` list of nodes, one result each) and `add_edge` (the result, then the whole
  network after), `density` (B), `degree_distribution`, the derived `PartialEq`, its JSON written and read (serde's
  derive of `Raw`, then `validate()`, then `end()`), and `new` followed by `add_edge` sequences with every result
  kept (`SocialNetwork::add_edge*`: bhava's shape among them). A network is `i:node_count v:lists`, then each list as
  `v:len` and its entries' `i:neighbour f:weight`, a usize as the i64 with its bits (ADR-005 row 5). The networks:
  1.1.0's tests', complete graphs, stars, paths, rings, self-loops and parallel edges, weights at the special values,
  malformed ones (shape, bounds, weights, usizes past 2^63) and 120 seeded ones. And (M3b) the seeded generators,
  `watts_strogatz_with_seed`, `barabasi_albert_with_seed` and the unseeded forms, drawn from the Lcg in 1.1.0's
  order: whole networks to 30 nodes, and `fingerprint(…)` rows (the edge count and 1.1.0's test fingerprint) to 10^4
  nodes. 1.1.0's three recorded Barabási-Albert fingerprints, read from its test text, must come out of the model.
  And (M3c part 1) clustering, transcribed with its two paths, `shortest_path` and `average_path_length` (B; the
  paths A): 103 networks, each four ways, and `kind(generator)` rows on generated networks to 10^4 nodes; and (M3c
  part 2) `betweenness_centrality` (B), Brandes transcribed, on the same networks and six generated ones;
- collective: src/collective.rs (M4a part 1), class A: `plurality_vote`, `borda_count`, `condorcet_winner` and
  `majority_rule` over 1.1.0's tests' inputs, the benchmarks', ties, cycles and every kind of invalid ballot, and
  `RankedBallot` and `VoteResult` with their JSON. A winner is `i:` or `n:` (None). And (M4a part 2)
  `wisdom_of_crowds` (B) with each `AggregationMethod` (an `e:` token, its variants read from the source) over 1.1.0's
  tests' inputs, bhava's calls, the benchmark's, signed zeros, overflowing sums, the trim's boundaries and seeded
  crowds, the trimmed mean summed in ascending total order (P12a); `jury_theorem` (C), the log-space sum transcribed
  with MPFR's `ln` and `exp`, over a grid of p and jury sizes, both sides of every check and the usizes no machine can
  allocate; and `AggregationMethod`'s JSON (A).
- coordination: src/coordination.rs (M4b part 1): `PublicGoodsGame` (A: `new`, `validate` and its validating JSON,
  checked before the trailing text), `public_goods_round` (B: the payoffs and the total; the excess message with the
  contribution and the endowment in Rust's Display), `free_rider_equilibrium` and `social_optimum` (A, either side of
  MPCR = 1, player counts to 1,000 and past isize::MAX's words), `sealed_bid_auction` (A, each `AuctionType` an `e:`
  token), `mechanism_efficiency` (B), and `PublicGoodsOutcome`, `AuctionType` and `AuctionResult` with their JSON (A).
  A game is `i:player_count f:multiplier f:endowment`, edited ones among them; an outcome `v:n`, the payoffs, then
  the total; an auction result `i:winner f:price`. And (M4b part 2) `TragedyOfCommons` (A, as the game, its JSON
  validating), `tragedy_of_commons_round` (B, the payoffs: 1.1.0's best-response grid among them, the margin's and a
  payoff's overflow of either sign), `commons_nash_equilibrium` and `commons_social_optimum` (B), `repeated_game_discount`
  (C, MPFR's `powi`, `exp_m1` and `ln_1p` in 1.1.0's three branches, each branch's edges: δ^r at 0.5, rounds at
  i32::MAX and past it, δ at ±0 and one ulp below 1) and `folk_theorem_threshold` (A, its threshold met exactly, and
  differences that overflow). A commons is `i:player_count f:resource_capacity f:extraction_cost`.
- coalition: src/coalition.rs (M5a part 1): `CoalitionGame` (A: `new` and `validate` over each check's edges and their
  order, its validating JSON), `shapley_value` (B, 1.1.0's weight recurrence and increasing subset walk transcribed,
  games to 11 players: 1.1.0's tests' (the majority, glove, dictator and permutation games), the benchmark's |S|²,
  seeded games of every scale and sign, edited games), `coalition_value` (A), `is_core_stable` (A, its status an `e:`
  token: each Shapley value, equal splits, the tolerance's edge, overflowing magnitudes) and `ShapleyValues` and
  `StabilityStatus` with their JSON (A). A game is `i:player_count v:count` and its values. And (M5a part 2)
  `CoalitionStructure` (A: `new` and its JSON), `merge_coalitions` and `split_coalition` (A, every index pair and split
  point of 1.1.0's tests' and seeded structures, out of range as usize::MAX too). A structure is `v:n`, then each
  coalition `v:len` and its members.
- trust: src/trust.rs (M5b part 1): `TrustRelation` (A, `new` and its validating JSON), `TrustNetwork` (A:
  `add_trust` as whole sequences, every result kept, then the network; `get_trust`, `None` as `n:`; `validate` over
  edited networks; its validating JSON), `ReputationScore` with its JSON (A), `trust_decay` (C, MPFR's `exp`),
  `betrayal_impact` (B) and `reputation_aggregate` (B, every list read, edited networks among them). A trust network
  is the social network's tokens: `i:agent_count v:lists`, each list `v:len` and its `i:target f:level` entries.
"""
import decimal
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


def mean(xs):
    """math.rs `mean`: the -0.0-seeded sum over n when finite, else the sum of x / n (n >= 1)."""
    n = float(len(xs))
    s = rsum(xs)
    if math.isfinite(s):
        return s / n
    return rsum([x / n for x in xs])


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

    def choice(self, items):
        return items[self.int(0, len(items) - 1)]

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


# Inline literals the port needs by name (port plan §4 step 6): every exponent-notation float literal in the library
# code (the Cyrius lexer has none), the Lcg's step, the default seed, the clustering mask limit and the prisoner's
# dilemma. Each is read from a pinned snippet of rust-old/src that must occur exactly once.
# (site, Cyrius name, module, [(snippet, literal)], doc)
PINNED = [
    ("coalition::is_core_stable::tolerance_scale", "_SNG_CORE_TOLERANCE_SCALE", "coalition",
     [("let tolerance = 1e-9 * grand_value.abs().max(abs_sum).max(1.0);", "1e-9")],
     "`is_core_stable`: the tolerance is this times max(1, |v(N)|, sum |a_i|)."),
    ("coordination::public_goods_round::endowment_rel", "_SNG_ENDOWMENT_REL_TOLERANCE", "coordination",
     [("if c > game.endowment * (1.0 + 1e-9) + 1e-15 {", "1e-9")],
     "`public_goods_round`: a contribution may exceed the endowment by this relative amount..."),
    ("coordination::public_goods_round::endowment_abs", "_SNG_ENDOWMENT_ABS_TOLERANCE", "coordination",
     [("if c > game.endowment * (1.0 + 1e-9) + 1e-15 {", "1e-15")],
     "... plus this absolute amount."),
    ("contagion::SisState::new::sum_tolerance", "_SNG_SIS_SUM_TOLERANCE", "contagion",
     [("if (total - 1.0).abs() > 1e-6 {", "1e-6")],
     "`SisState::new`: s + i may differ from 1 by at most this."),
    ("math::Lcg::next_u64::multiplier", "_SNG_LCG_MULTIPLIER", "math",
     [(".wrapping_mul(6_364_136_223_846_793_005)", "6_364_136_223_846_793_005")],
     "The Lcg's multiplier (Knuth's MMIX)."),
    ("math::Lcg::next_u64::increment", "_SNG_LCG_INCREMENT", "math",
     [(".wrapping_add(1_442_695_040_888_963_407)", "1_442_695_040_888_963_407")],
     "The Lcg's increment (Knuth's MMIX)."),
    ("network::default_seed", "_SNG_DEFAULT_SEED", "network",
     [("watts_strogatz_with_seed(n, k, beta, 42)", "42"), ("barabasi_albert_with_seed(n, m, 42)", "42")],
     "The seed of `watts_strogatz` and `barabasi_albert` (the unseeded entry points)."),
    ("network::local_clustering::mask_limit", "_SNG_CLUSTERING_MASK_LIMIT", "network",
     [("if k <= 64 {", "64")],
     "`local_clustering`: up to this many neighbours, linked pairs are marked in a u64 mask."),
]

# The prisoner's dilemma's payoff cells, row-major (row = player 1's strategy, Cooperate then Defect), each a
# (player 1, player 2) pair: eight f64s.
PD_ROWS = ["[(3.0, 3.0), (0.0, 5.0)],", "[(5.0, 0.0), (1.0, 1.0)],"]


def pinned_value(module, sites):
    values = {rustsrc.pinned(module, snippet, literal) for snippet, literal in sites}
    if len(values) != 1:
        raise SystemExit(f"gen: {module}.rs: the pinned sites disagree: {sorted(values)}")
    return values.pop()


def prisoners_dilemma():
    cells = []
    for row in PD_ROWS:
        rustsrc.require("game_theory", row)
        cells += [float(x) for x in re.findall(r"\d+\.\d+", row)]
    return cells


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
    # The completeness proof for exponent literals: every one in the library code is a pinned site's.
    pinned_exp = sorted(lit for site in PINNED for _, lit in site[3] if re.search(r"[eE]", lit))
    found = sorted(lit for module in rustsrc.modules() for lit in rustsrc.exponent_literals(module))
    if pinned_exp != found:
        raise SystemExit(f"gen: exponent literals in the source {found}, pinned {pinned_exp}")
    for site, _name, module, sites, doc in PINNED:
        m.row("literal", "A", [g.s(site)], tokens_of(pinned_value(module, sites)), extra=doc)
    m.row("literal", "A", [g.s("game_theory::prisoners_dilemma::payoffs")], tokens_of(prisoners_dilemma()),
          extra="row-major (player 1, player 2) pairs")
    m.row("literal", "A", [g.s("std::f64::EPSILON")], tokens_of(sys.float_info.epsilon),
          extra="Rust's f64::EPSILON (2^-52), used by collective's tie tests")
    return m


# ── src/constants.cyr ──

def positional(x):
    """The shortest round-trip digits of x, written positionally (the Cyrius lexer has no exponent form)."""
    if x != x or math.isinf(x):
        raise ValueError(x)
    r = repr(x)
    if "e" not in r and "E" not in r:
        return r
    d = decimal.Decimal(r)
    text = format(d, "f")
    if "." not in text:
        text += ".0"
    if float(text) != x:
        raise SystemExit(f"gen: {text} does not round-trip to {r}")
    return text


def cy_name(path, public):
    parts = path.split("::")
    if public:
        return "SNG_" + parts[-1]
    return "_SNG_" + "_".join(p.upper() for p in parts[1:])


def cy_value(v):
    if isinstance(v, float):
        if math.isinf(v):
            return "1.0 / 0.0" if v > 0 else "-1.0 / 0.0"
        return positional(v)
    return str(i64(v))


def gen_constants_cyr():
    out = [
        "# sangha — constants",
        "#",
        "# GENERATED from sangha 1.1.0's source (rust-old/, the functional spec, read as text) by",
        "# scripts/oracle/gen.py. Do not edit: regenerate with `python3 -I -B scripts/oracle/gen.py --write .`.",
        "# Checked by scripts/oracle/validate.py; every value is pinned by tests/golden/constants.tsv and replayed by",
        "# tests/parity.tcyr.",
        "#",
        "# Each f64 is the shortest decimal that round-trips to the source's value, written positionally: the Cyrius",
        "# lexer has no exponent notation, and its decimal literals are correctly rounded.",
        "#",
        "# Names: a `pub const NAME` is SNG_NAME; a private top-level const is _SNG_NAME; a const inside a fn is",
        "# _SNG_<FN>_<NAME>; a tuple's elements get _0, _1; an array is a `var` with its length as <NAME>_LEN. An",
        "# inline literal the port needs by name (pinned in gen.py) has the name given there.",
        "",
    ]
    names = set()

    def emit(name, value, comment, rust):
        if name in names:
            raise SystemExit(f"gen: duplicate Cyrius name {name}")
        names.add(name)
        out.extend(f"# {line}" for line in comment)
        out.append(f"# Rust: {rust}")
        if isinstance(value, list):
            kind = "f64" if isinstance(value[0], float) else "i64"
            out.append(f"var {name}: {kind}[{len(value)}] = {{{', '.join(cy_value(x) for x in value)}}};")
            names.add(name + "_LEN")
            out.append(f"const {name}_LEN = {len(value)};")
        else:
            out.append(f"const {name} = {cy_value(value)};")
        out.append("")

    for module in rustsrc.modules():
        for path, ty, expr in rustsrc.const_items(module):
            leaf = path.split("::")[-1]
            public = re.search(rf"^pub const {leaf}:", rustsrc.library(module), re.M) is not None
            value = rustsrc.eval_const(ty, expr)
            scope = path.split("::")
            where = f"inside `{scope[1]}`" if len(scope) == 3 else "at module level"
            doc = rustsrc.doc_paragraph(module, rf"const {leaf}:") or [f"`{expr}`, {where} (no doc comment)."]
            rust = f"sangha::{path}" if public else f"{path} (private)"
            if isinstance(value, tuple):
                for k, x in enumerate(value):
                    emit(f"{cy_name(path, public)}_{k}", x, [f"Element {k} of `{expr}`, {where}."], rust)
            else:
                emit(cy_name(path, public), value, doc, rust)
    for site, name, module, sites, doc in PINNED:
        emit(name, pinned_value(module, sites), [doc], f"{site} (inline literal)")
    emit("_SNG_PRISONERS_DILEMMA", prisoners_dilemma(),
         ["`prisoners_dilemma()`'s payoff cells, row-major (row = player 1's strategy, Cooperate then Defect), each",
          "a (player 1, player 2) pair."], "game_theory::prisoners_dilemma::payoffs (inline literal)")
    emit("_SNG_F64_EPSILON", sys.float_info.epsilon, ["Rust's `f64::EPSILON` (2^-52): collective's tie tests."],
         "std::f64::EPSILON")
    return "\n".join(out).rstrip("\n") + "\n"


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

    # math.rs's own: clamp01 over the pool and the unit interval's edges; mean over non-empty sequences, the
    # overflowing ones taking its Σ(x / n) branch.
    rustsrc.require("math", "pub(crate) fn clamp01(x: f64) -> f64 { x.max(0.0).min(1.0) }")
    for x in pool + [0.25, 1.0 - 2.0 ** -53, 1.0 + 2.0 ** -52, -2.0 ** -1074, 2.0 ** -1074]:
        m.row("math::clamp01", "A", [g.f(x)], [g.f(rmin(rmax(x, 0.0), 1.0))])
    rustsrc.require("math", "let sum: f64 = values.iter().sum(); if sum.is_finite() { sum / n } else "
                            "{ values.iter().map(|&x| x / n).sum() }")
    means = [[1.0, 2.0, 3.0], [1e308, 1e308], [MAX, -MAX, MAX], [MAX, MAX], [MAX] * 7, [-MAX, -MAX, 1.0],
             [HI, HI, HI], [MAX, 1.0, -MAX], [0.1, 0.2, 0.3], [-0.0], [0.0], [-0.0, -0.0], [-0.0, 0.0], [SUB, SUB],
             [TINY, -TINY], [5.0], [1e16, 1.0, -1e16]]
    for _ in range(40):
        n = rng.int(1, 64)
        means.append([rng.binade(-30, 30) * (1 if rng.next() & 1 else -1) for _ in range(n)])
    for _ in range(20):
        n = rng.int(2, 16)
        means.append([rng.binade(1020, 1023) * (1 if rng.next() & 3 else -1) for _ in range(n)])
    for s in means:
        m.row("math::mean", "B", [g.v(len(s))] + [g.f(x) for x in s], [g.f(mean(s))])
    return m


# ── error (rust-old/src/error.rs) ──

# The message templates and Display prefixes, read from error.rs's text (each snippet must occur exactly once).
ERROR_FORMS = {
    "must_be": '"{name} must be {requirement}, got {value}"',
    "must_be_at": '"{name}[{index}] must be {requirement}, got {value}"',
    "node_bounds": '"node index {index} out of bounds for {node_count} nodes"',
    "allocation": '"cannot allocate {len} elements"',
    "not_finite": '"{name} is not finite (overflow), got {value}"',
}
ERROR_PREFIX = {"InvalidNetwork": "invalid network: {0}", "InvalidPopulation": "invalid population: {0}",
                "SimulationFailed": "simulation failed: {0}", "ComputationError": "computation error: {0}"}


def rust_display(x):
    """Rust 1.100's `{}` of an f64: core's shortest digits (an exact tie rounds up), positional, no `.0`."""
    if x != x:
        return "NaN"
    if math.isinf(x):
        return "inf" if x > 0 else "-inf"
    return format(decimal.Decimal(g._rust_shortest(x)).normalize(), "f")


def error_templates():
    for form, snippet in ERROR_FORMS.items():
        rustsrc.require("error", snippet)
    for variant, text in ERROR_PREFIX.items():
        rustsrc.require("error", f'#[error("{text}")] {variant}(String),')
    return {k: v.strip('"') for k, v in ERROR_FORMS.items()}


def error_message(t, form, name="", index=0, req="", value=0.0, count=0):
    return (t[form].replace("{name}", name).replace("{index}", str(index)).replace("{requirement}", req)
            .replace("{value}", rust_display(value)).replace("{node_count}", str(count)).replace("{len}", str(index)))


def gen_error():
    m = g.Module("error")
    t = error_templates()
    rng = Rng(0x6572726F)   # "erro"
    xs = list(SPECIAL) + [0.1, -0.1, 1.5, 2.0, -2.0, 1e-7, 1e21, 1e22, 2.0 ** -25, 1.0000000000000002,
                          0.30000000000000004, 123456.789, -0.0, 5e-324, 1e-5, 1e15, 1e16, 3.0, 0.75]
    xs += [from_bits(rng.next()) for _ in range(150)]
    names = ["x", "p", "weight", "discount_factor"]
    checks = {
        "validate_finite": (lambda v: math.isfinite(v), "finite"),
        "validate_positive": (lambda v: 0.0 < v < INF, "positive"),
        "validate_non_negative": (lambda v: 0.0 <= v < INF, "non-negative"),
        "validate_unit": (lambda v: 0.0 <= v <= 1.0, "in [0, 1]"),
    }
    err = lambda msg: [g.err("ComputationError"), g.s(msg)]   # noqa: E731
    for k, x in enumerate(xs):
        name = names[k % len(names)]
        for fn, (ok, req) in checks.items():
            r = req if math.isfinite(x) else "finite"
            outs = [] if ok(x) else err(error_message(t, "must_be", name=name, req=r, value=x))
            m.row(fn, "A", [g.f(x), g.s(name)], outs)
        idx = (0, 3, 7, 12345, (1 << 63) - 1)[k % 5]
        for fn in ("validate_finite", "validate_non_negative", "validate_unit"):
            ok, req = checks[fn]
            r = req if math.isfinite(x) else "finite"
            outs = [] if ok(x) else err(error_message(t, "must_be_at", name="bids", index=idx, req=r, value=x))
            m.row(fn + "_at", "A", [g.f(x), g.s("bids"), g.i(idx)], outs)
        outs = [g.f(x)] if math.isfinite(x) else err(error_message(t, "not_finite", name="discounted sum", value=x))
        m.row("finite_result", "A", [g.f(x), g.s("discounted sum")], outs)
    for idx in (0, 3, 7, 12345, (1 << 63) - 1):
        for x in (float("inf"), float("-inf"), float("nan"), -2.0, 2.0, 0.5):
            for fn in ("validate_finite", "validate_non_negative", "validate_unit"):
                ok, req = checks[fn]
                r = req if math.isfinite(x) else "finite"
                outs = [] if ok(x) else err(error_message(t, "must_be_at", name="opinions", index=idx, req=r, value=x))
                m.row(fn + "_at", "A", [g.f(x), g.s("opinions"), g.i(idx)], outs)
    # A usize is an i64 carrying its bits (ADR-005 row 5, amended at M3a), so past 2^63 - 1 the token is negative
    # and the message prints the usize.
    for index, count in ((9, 3), (0, 0), (1000000, 50), ((1 << 63) - 1, 1), (5, 5), (M64, 3), (1 << 63, 5),
                         (7, M64), (M64, M64), ((1 << 63) + 9, (1 << 63) + 1)):
        m.row("node_out_of_bounds", "A", [g.i(i64(index)), g.i(i64(count))],
              [g.err("InvalidNetwork"), g.s(error_message(t, "node_bounds", index=index, count=count))])
    for n in (0, 1, 1048576, (1 << 63) - 1, 1 << 63, M64, 10 ** 19):
        m.row("allocation_failed", "A", [g.i(i64(n))],
              [g.err("ComputationError"), g.s(error_message(t, "allocation", index=n))])
    for variant, prefix in ERROR_PREFIX.items():
        for payload in ("test", "", "x must be finite, got NaN", "node index 9 out of bounds for 3 nodes"):
            m.row("SanghaError::fmt", "A", [g.e("SanghaError", variant), g.s(payload)],
                  [g.s(prefix.replace("{0}", payload))])
    return m


# ── json (M1 part 3a): serde_json 1.0.154's bytes for serde's derive shapes (ADR-007) ──

def json_shortest(x):
    """(digits, k) of |x| > 0: zmij's shortest round-trip digits (ties to even, as Python's repr) and the decimal
    exponent of the first digit."""
    r = repr(abs(x))
    m, _, e = r.partition("e")
    e = int(e) if e else 0
    ip, _, fp = m.partition(".")
    if fp == "0":
        fp = ""
    digits = (ip + fp).lstrip("0")
    k = e + len(ip.lstrip("0")) - 1 if ip.lstrip("0") else e - (len(fp) - len(fp.lstrip("0"))) - 1
    return digits.rstrip("0") or "0", k


def json_f64(x):
    """serde_json's f64: positional while k is in -5..=15 (`.0` on an integer), else `d.ddde±k`; null when not
    finite."""
    if math.isnan(x) or math.isinf(x):
        return "null"
    sign = "-" if math.copysign(1.0, x) < 0 else ""
    if x == 0:
        return sign + "0.0"
    d, k = json_shortest(x)
    if -5 <= k <= 15:
        if k >= len(d) - 1:
            return sign + d + "0" * (k - len(d) + 1) + ".0"
        if k >= 0:
            return sign + d[:k + 1] + "." + d[k + 1:]
        return sign + "0." + "0" * (-k - 1) + d
    mant = d[0] + ("." + d[1:] if len(d) > 1 else "")
    return f"{sign}{mant}e{'+' if k > 0 else '-'}{abs(k)}"


JSON_NAMED = {8: "b", 9: "t", 10: "n", 12: "f", 13: "r"}


def json_str(t):
    """serde_json's String: quoted; `"` and `\\` escaped; \\b \\t \\n \\f \\r named; other controls as \\u00xx
    (lowercase hex); every other character as it is."""
    out = ['"']
    for ch in t:
        o = ord(ch)
        if ch in '"\\':
            out.append("\\" + ch)
        elif o in JSON_NAMED:
            out.append("\\" + JSON_NAMED[o])
        elif o < 0x20:
            out.append("\\u%04x" % o)
        else:
            out.append(ch)
    out.append('"')
    return "".join(out)


JSON_STRINGS = ["", "node index 9 out of bounds for 3 nodes", "x must be finite, got NaN", 'quote " and backslash \\',
                "tab\tnewline\ncr\rback\bform\f", "nul \x00 bell \x07 esc \x1b unit \x1f", "del \x7f",
                "ünïcödé — ✓ 中文 😀", "/ slash", "bids[3] must be finite, got inf", "test", "overflow", "bad edge",
                "empty", "diverged", "cannot allocate 9223372036854775807 elements",
                "weight must be in [0, 1], got -0.000001", "</script>", "\u2028 line separator \u2029"]


class Refuse(Exception):
    """serde_json refuses the document."""


def serde_parse(raw):
    """The document's value as serde_json's parser sees it: numbers stay tokens (`("num", text)`), objects are lists
    of (key, value) pairs, duplicates kept. Raises Refuse for what serde_json's grammar refuses: NaN or Infinity, and
    anything Python's strict reader refuses (raw control characters in strings, leading zeros, trailing commas or text,
    ...). serde_json checks a string's UTF-8 and its surrogate escapes only when it reads the string, not when it skips
    one (an unknown member's), and skips nesting of any depth; so the text is decoded with `surrogateescape` (an
    invalid byte becomes a lone surrogate, as a lone `\\uD800` escape does) and `read_str` judges each string read."""
    import json as pyjson
    text = raw.decode("utf-8", "surrogateescape")

    def constant(_):
        raise Refuse()
    try:
        return pyjson.loads(text, parse_constant=constant, parse_int=lambda t: ("num", t),
                            parse_float=lambda t: ("num", t), object_pairs_hook=lambda pairs: ["obj", pairs])
    except (ValueError, RecursionError):
        raise Refuse()


def read_str(v):
    """A string serde reads (a String field, a key it matches against field or variant names): UTF-8 with no lone
    surrogate, or Refuse."""
    if not isinstance(v, str) or any(0xD800 <= ord(ch) <= 0xDFFF for ch in v):
        raise Refuse()
    return v


def read_struct(v, names, optional=()):
    """serde derive's struct: {name: node} from the map form (every key read; unknown members skipped, unread; a field
    named twice refuses, and so does one never named unless it is in `optional`) or the sequence form (exactly
    len(names) values, in order). A missing optional field is an `Option`, which serde's `missing_field` reads as None
    (2.0.1: serde-1.0.229/src/private/de.rs, `MissingFieldDeserializer::deserialize_option` calls `visit_none`)."""
    if isinstance(v, list) and v[:1] == ["obj"]:
        got = {}
        for k, x in v[1]:
            read_str(k)
            if k in names:
                if k in got:
                    raise Refuse()                 # "duplicate field"
                got[k] = x
        for k in names:
            if k not in got:
                if k not in optional:
                    raise Refuse()                 # "missing field"
                got[k] = None
        return got
    if isinstance(v, list) and len(v) == len(names) and v[:1] != ["obj"]:
        return dict(zip(names, v))
    raise Refuse()


def read_f64_node(v):
    """An f64 field: any JSON number in range, correctly rounded."""
    if not is_num(v):
        raise Refuse()
    x = float(serde_number(v)[1])
    if math.isinf(x):
        raise Refuse()
    return x


def int_to_f64(n):
    """An integer correctly rounded to a double, ±inf past the range."""
    try:
        return float(n)
    except OverflowError:
        return INF if n > 0 else -INF


def serde_number(tok):
    """serde_json's number (its `parse_number`): ("u64", n), ("i64", n) or ("f64", x). `-0` and an integer below
    i64's range are f64 ("convert into a float if we underflow, or on `-0`"), so is one past u64's, and so is every
    token with a fraction or an exponent; each correctly rounded, ±inf past the range."""
    t = tok[1]
    if any(c in t for c in ".eE"):
        return ("f64", float(t))
    n = int(t)
    if t.startswith("-"):
        if n == 0:
            return ("f64", -0.0)
        if n < -(1 << 63):
            return ("f64", int_to_f64(n))
        return ("i64", n)
    if n < (1 << 64):
        return ("u64", n)
    return ("f64", int_to_f64(n))


def is_num(v):
    return isinstance(v, tuple) and v[:1] == ("num",)


def read_f64(raw):
    v = serde_parse(raw)
    if not is_num(v):
        raise Refuse()
    kind, x = serde_number(v)
    x = float(x)
    if math.isinf(x):
        raise Refuse()                      # serde_json's "number out of range"
    return x


def read_usize(raw):
    v = serde_parse(raw)
    if not is_num(v):
        raise Refuse()
    kind, n = serde_number(v)
    if kind != "u64":
        raise Refuse()                      # a float, or a negative integer: "invalid type" / "invalid value"
    return n


def read_error(raw):
    v = serde_parse(raw)
    if not (isinstance(v, list) and v[:1] == ["obj"] and len(v[1]) == 1):
        raise Refuse()
    variant, payload = v[1][0]
    if read_str(variant) not in ERROR_PREFIX:
        raise Refuse()
    return variant, read_str(payload)


def gen_json():
    m = g.Module("json")
    # SanghaError derives serde with no attribute that would change its form: externally tagged newtype variants.
    rustsrc.require("error", "#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize, thiserror::Error)] "
                             "#[non_exhaustive] pub enum SanghaError {")
    if "#[serde" in rustsrc.library("error"):
        raise SystemExit("gen: error.rs carries a #[serde] attribute; SanghaError's form must be re-read")
    error_templates()                         # pins each variant's line, so ERROR_PREFIX's names are the spec's
    rng = Rng(0x6A736F6E)                     # "json"
    xs = list(SPECIAL) + [0.1, 0.2, 0.3, 1e-5, 9.999999999999999e-6, 1e15, 1e16, 9007199254740993.0, 1.5e-7,
                          2.0 ** -25, 2.2250738585072014e-308, 2.225073858507201e-308, 123456.789, 0.000123, 100.0,
                          1e21, 1e22, 1e23, 1e-7, 3.0, 5.0, 0.30000000000000004, 1.0000000000000002]
    for k in range(-324, 309):                # each decimal exponent, and the doubles either side
        p = float(f"1e{k}")
        if p == 0.0:
            continue
        xs += [p, math.nextafter(p, INF), math.nextafter(p, -INF), -p]
    xs += [math.ldexp(1.0, e) for e in range(-1074, 1024, 7)]
    xs += [float(n) for n in range(1, 101)] + [n / 1000.0 for n in range(-50, 51)]
    xs += [from_bits(rng.next()) for _ in range(2000)]
    xs += [(rng.int(0, 2000000) - 1000000) / 1000.0 for _ in range(300)]
    for x in xs:
        m.row("json::f64", "A", [g.f(x)], [g.s(json_f64(x))])
    ns = [0, 1, 9, 10, 99, 100, 1000, 1 << 32, (1 << 53) + 1, (1 << 63) - 1] + [rng.next() >> 1 for _ in range(40)]
    for n in ns:
        m.row("json::usize", "A", [g.i(n)], [g.s(str(n))])
    texts = [chr(c) for c in range(128)] + JSON_STRINGS
    texts += ["\x01" * 40 + "\"" * 40, "é" * 300 + "\n" * 300, ("long " + chr(rng.int(0, 31))) * 400]
    for t in texts:
        m.row("json::str", "A", [g.s(t)], [g.s(json_str(t))])
    docs = []
    for variant in ERROR_PREFIX:
        for payload in JSON_STRINGS + ["x" * 2000]:
            doc = "{" + json_str(variant) + ":" + json_str(payload) + "}"
            docs.append(doc.encode("utf-8"))
            m.row("SanghaError::to_json", "A", [g.e("SanghaError", variant), g.s(payload)], [g.s(doc)])
    refuse = [g.err("Deserialize")]
    # Reading an f64: every finite text the writer rows wrote reads back to its double, and the number grammar's edges.
    texts = [json_f64(x).encode() for x in xs if math.isfinite(x)]
    texts += [t.encode() for t in (
        "0", "-0", "0.0", "-0.0", "1", "1.0", "0.1", "1e-7", "1E-7", "1.5e-7", "1e+16", "1E16", "1e16", "100.0",
        "0.00001", "1e-5", "9007199254740993", "9007199254740993.0", "5e-324", "4.9406564584124654e-324",
        "2.4703282292062327e-324", "2.4703282292062328e-324", "2.2250738585072011e-308", "2.2250738585072012e-308",
        "2.2250738585072014e-308", "1.7976931348623157e308", "1.7976931348623158e308", "1.7976931348623159e308",
        "1e308", "123456789012345678901234567890", "-123456789012345678901234567890", "0.30000000000000004",
        "0.3000000000000000444089209850062616169452667236328125",
        "3.141592653589793238462643383279502884197169399375105820974944", "1e0", "1.0e0", "12e-1",
        "0.000000000000000000000000000000000000000000001", "1234567.8901234567e-3", "1e-300", "1e-320", "-1.5e-7",
        "2.5", "1e400", "-1e400", "1e-400", "-1e-400", "1e1000000", "1e-1000000", "-1e-1000000", "0e1000000",
        "1e0000001", "1.5e+0000300", "123.456e-0000005", "9223372036854775807", "9223372036854775808",
        "-9223372036854775808", "-9223372036854775809", "18446744073709551615", "18446744073709551616",
        "1" + "0" * 400, "-" + "9" * 309, " 1 ", "\t1\n", "\r\n 2.5 \t", "",
        " ", "-", "+1", "01", "-01", "00", "1.", ".5", "1e", "1e+", "1e-", "NaN", "-NaN", "Infinity", "-Infinity",
        "null", "true", "false", '"1"', "[1]", "{}", "1 2", "0x10", "1_000", "1,5", "\x0b1", "1\x00", "\u00a01",
        "1/2", "--1", "1ee5", "1.e5", "1.5.5", "٣")]
    for t in texts:
        try:
            outs = [g.f(read_f64(t))]
        except Refuse:
            outs = refuse
        m.row("json::read_f64", "A", [g.sb(t)], outs)
    # Reading a usize: the integers serde accepts for a 64-bit usize (Rust reads up to 2^64 - 1; sangha refuses 2^63
    # and up, ADR-005 row 5), and what it refuses.
    texts = [str(n).encode() for n in ns] + [t.encode() for t in (
        "0", "-0", "1", "42", " 7 ", "9223372036854775807", "9223372036854775808", "18446744073709551615",
        "18446744073709551616", "-1", "1.0", "1e3", "0.0", "-9223372036854775808", "01", "", "null", '"5"', "[5]",
        "5 5", "1" + "0" * 30)]
    for t in texts:
        try:
            n = read_usize(t)
            outs = [g.i(n if n < (1 << 63) else n - (1 << 64))]
        except Refuse:
            outs = refuse
        m.row("json::read_usize", "A", [g.sb(t)], outs)
    # Reading a SanghaError: every document the writer rows wrote reads back, then the forms serde accepts and refuses.
    texts = docs + [t.encode("utf-8") for t in (
        ' { "InvalidNetwork" : "bad\\u0020edge\\n" } ', '{"Computation\\u0045rror":"x"}',
        '{"SimulationFailed":"\\ud83d\\ude00 \\uD83D\\uDE00 \\/ \\u00e9"}', '{"InvalidPopulation":"\\u0000"}',
        '"ComputationError"', '{"ComputationError":5}', '{"ComputationError":null}', '{"ComputationError":["x"]}',
        '{"ComputationError":{"x":"y"}}', '{"computationError":"x"}', '{"OutOfMemory":"x"}', '{"Deserialize":"x"}',
        '{"BufferTooSmall":""}', '{"ComputationError":"x","y":1}', '{"ComputationError":"x","ComputationError":"y"}',
        "{}", '["ComputationError","x"]', '{"ComputationError":"x",}', '{"ComputationError":"x"} x',
        '{"ComputationError":"a\x01b"}', '{"ComputationError":"\\ud800"}', '{"ComputationError":"\\udc00"}',
        '{"ComputationError":"\\x41"}', '{"ComputationError":"x"', "", "null", '{"ComputationError" "x"}',
        "{'ComputationError':'x'}", '{"ComputationError":"x"}\n\t ', '\ufeff{"ComputationError":"x"}')]
    texts += [b'{"ComputationError":"' + raw + b'"}'
              for raw in (b"\xff", b"\xc0\x80", b"\xed\xa0\x80", b"\xf4\x90\x80\x80", b"caf\xc3\xa9")]
    for t in texts:
        try:
            variant, payload = read_error(t)
            outs = [g.e("SanghaError", variant), g.s(payload)]
        except Refuse:
            outs = refuse
        m.row("SanghaError::from_json", "A", [g.sb(t)], outs)
    return m


# ── sort (M1 part 4): total-order sorts and selection ──

SORT_POOL = [from_bits(w) for w in (0x7FF8000000000000, 0xFFF8000000000000, 0x7FF0000000000001, 0xFFF0000000000001,
                                    0x7FFFFFFFFFFFFFFF, 0xFFFFFFFFFFFFFFFF, 0x7FF4000000000000)]
SORT_POOL += [INF, -INF, 0.0, -0.0, SUB, -SUB, TINY, -TINY, MAX, -MAX, 1.0, -1.0, 0.5, -0.5, 3.0, 1e300, -1e-300]


def gen_sort():
    import functools
    m = g.Module("sort")
    rng = Rng(0x736F7274)                    # "sort"
    key = functools.cmp_to_key(total_cmp)
    arrays = [[], [1.0], [-0.0, 0.0], [0.0, -0.0], [NAN, -1.0], [from_bits(0xFFF8000000000000), NAN]]
    for n in list(range(2, 41)) + [64, 100, 257, 500, 1000]:
        arrays.append([SORT_POOL[rng.int(0, len(SORT_POOL) - 1)] for _ in range(n)])
        arrays.append([from_bits(rng.next()) for _ in range(n)])
        if n <= 40:
            arrays.append([float(rng.int(-3, 3)) for _ in range(n)])
    for n in (17, 64, 300):                  # ascending, descending, all equal, organ pipe, sawtooth
        up = [float(i) for i in range(n)]
        arrays += [up, up[::-1], [2.5] * n, up[: n // 2] + up[: n - n // 2][::-1], [float(i % 5) for i in range(n)]]
    for xs in arrays:
        n = len(xs)
        ins = [g.v(n)] + [g.f(x) for x in xs]
        m.row("slice::sort_unstable_by(f64::total_cmp)", "A", ins, [g.v(n)] + [g.f(x) for x in sorted(xs, key=key)])
        if n > 0:
            for k in sorted({0, n // 2, n - 1, rng.int(0, n - 1)}):
                m.row("slice::select_nth_unstable_by(f64::total_cmp)", "A", ins + [g.i(k)],
                      [g.f(sorted(xs, key=key)[k])])
    for n in list(range(0, 33)) + [100, 1000]:
        for vals in ([rng.next() >> 1 for _ in range(n)], [rng.int(0, 4) for _ in range(n)]):
            m.row("slice::sort_unstable", "A", [g.v(n)] + [g.i(v) for v in vals],
                  [g.v(n)] + [g.i(v) for v in sorted(vals)])
    return m


# ── population (M2a part 1) ──

class Fail(Exception):
    """A function's error: its golden tokens (the code and 1.1.0's message)."""

    def __init__(self, toks):
        super().__init__()
        self.toks = toks


def fail(msg, variant="ComputationError"):
    raise Fail([g.err(variant), g.s(msg)])


def v_range(x, name, ok, req, t):
    """error.rs's range validators: Ok when ok(x), else "{name} must be {req}, got {x}" (req "finite" for a
    non-finite x, as range_error picks)."""
    if not ok(x):
        fail(error_message(t, "must_be", name=name, req=req if math.isfinite(x) else "finite", value=x))


def v_finite(x, name, t):
    v_range(x, name, math.isfinite, "finite", t)


def v_positive(x, name, t):
    v_range(x, name, lambda v: 0.0 < v < INF, "positive", t)


def v_non_negative(x, name, t):
    v_range(x, name, lambda v: 0.0 <= v < INF, "non-negative", t)


def finite_result(x, name, t):
    if not math.isfinite(x):
        fail(error_message(t, "not_finite", name=name, value=x))
    return x


def pop_logistic(t, n, r, k):
    v_non_negative(n, "n", t)
    v_finite(r, "r", t)
    v_positive(k, "k", t)
    return finite_result(r * n * (1.0 - n / k), "logistic growth rate", t)


def pop_logistic_step(t, n, r, k, dt):
    dn = pop_logistic(t, n, r, k)
    v_positive(dt, "dt", t)
    return finite_result(n + dn * dt, "population", t)


def pop_sir_step(t, s, i, r, beta, gamma, dt):
    v_non_negative(s, "s", t)
    v_non_negative(i, "i", t)
    v_non_negative(r, "r", t)
    v_positive(beta, "beta", t)
    v_positive(gamma, "gamma", t)
    v_positive(dt, "dt", t)
    ds = -beta * s * i
    di = beta * s * i - gamma * i
    dr = gamma * i
    s1 = rmax(finite_result(s + ds * dt, "s", t), 0.0)
    i1 = rmax(finite_result(i + di * dt, "i", t), 0.0)
    r1 = rmax(finite_result(r + dr * dt, "r", t), 0.0)
    return s1, i1, r1


def pop_r_naught(t, beta, gamma):
    v_positive(beta, "beta", t)
    v_positive(gamma, "gamma", t)
    return finite_result(beta / gamma, "R0", t)


def pop_herd(t, r0):
    v_positive(r0, "r0", t)
    return finite_result(1.0 - 1.0 / r0, "herd immunity threshold", t)


def pop_trajectory(t, s0, i0, r0, beta, gamma, dt, steps):
    pop_sir_step(t, s0, i0, r0, beta, gamma, dt)
    states = [(s0, i0, r0)]
    state = (s0, i0, r0)
    for _ in range(steps):
        state = pop_sir_step(t, state[0], state[1], state[2], beta, gamma, dt)
        states.append(state)
    return states


def pop_rows(m, fn, cls, ins, compute):
    try:
        outs = compute()
    except Fail as f:
        outs = f.toks
    m.row(fn, cls, [g.f(x) for x in ins] if all(isinstance(x, float) for x in ins) else ins, outs)


def sir_doc(s, i, r):
    return '{"s":' + json_f64(s) + ',"i":' + json_f64(i) + ',"r":' + json_f64(r) + "}"


def read_sir(raw):
    got = read_struct(serde_parse(raw), ["s", "i", "r"])
    return tuple(read_f64_node(got[k]) for k in ("s", "i", "r"))


def gen_population():
    m = g.Module("population")
    t = error_templates()
    for snippet in ("pub fn logistic_growth(n: f64, r: f64, k: f64) -> Result<f64> { validate_non_negative(n, \"n\")?;"
                    " validate_finite(r, \"r\")?; validate_positive(k, \"k\")?; finite_result(r * n * (1.0 - n / k),"
                    " \"logistic growth rate\") }",
                    "let ds = -beta * s * i; let di = beta * s * i - gamma * i; let dr = gamma * i;",
                    "s: finite_result(s + ds * dt, \"s\")?.max(0.0), i: finite_result(i + di * dt, \"i\")?.max(0.0),"
                    " r: finite_result(r + dr * dt, \"r\")?.max(0.0),",
                    "finite_result(beta / gamma, \"R0\")",
                    "finite_result(1.0 - 1.0 / r0, \"herd immunity threshold\")",
                    "finite_result(n + dn * dt, \"population\")",
                    "#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)] #[non_exhaustive] pub struct "
                    "SirState { pub s: f64, pub i: f64, pub r: f64, }"):
        rustsrc.require("population", snippet)
    rng = Rng(0x706F7075)                    # "popu"
    sp = list(SPECIAL) + [1e300, 1e-300, 1e10, 2.0, 100.0]
    # logistic_growth and its step: each argument over the special values, the others typical; then seeded grids.
    base = (50.0, 0.5, 100.0, 0.1)
    for arg in range(4):
        for x in sp:
            a = list(base)
            a[arg] = x
            if arg < 3:
                pop_rows(m, "logistic_growth", "B", a[:3], lambda a=a: [g.f(pop_logistic(t, *a[:3]))])
            pop_rows(m, "logistic_growth_step", "B", a, lambda a=a: [g.f(pop_logistic_step(t, *a))])
    for _ in range(400):
        a = [rng.unit() * 1000.0, rng.unit() * 4.0 - 1.0, rng.unit() * 1000.0 + 1e-3, rng.unit() * 2.0 + 1e-6]
        pop_rows(m, "logistic_growth", "B", a[:3], lambda a=a: [g.f(pop_logistic(t, *a[:3]))])
        pop_rows(m, "logistic_growth_step", "B", a, lambda a=a: [g.f(pop_logistic_step(t, *a))])
    for a in ([1e300, 1e10, 1.0], [1e300, -1e10, 1.0], [1e308, 2.0, 1e-308], [0.0, 1e308, 1.0]):
        pop_rows(m, "logistic_growth", "B", a, lambda a=a: [g.f(pop_logistic(t, *a))])
    # sir_step: each of the six arguments over the special values, then seeded compartments and rates.
    base = (0.99, 0.01, 0.0, 0.5, 0.1, 0.01)
    for arg in range(6):
        for x in sp:
            a = list(base)
            a[arg] = x
            pop_rows(m, "sir_step", "B", a, lambda a=a: [g.f(v) for v in pop_sir_step(t, *a)])
    for _ in range(600):
        a = [rng.unit(), rng.unit() * 0.5, rng.unit() * 0.5, rng.unit() * 3.0 + 1e-3, rng.unit() + 1e-3,
             rng.choice([0.001, 0.01, 0.1, 0.5, 1.0, 5.0])]
        pop_rows(m, "sir_step", "B", a, lambda a=a: [g.f(v) for v in pop_sir_step(t, *a)])
    for a in ([1e200, 1e200, 0.0, 1e10, 0.1, 1.0], [0.9, 0.1, 0.0, 0.5, 0.2, 0.1], [0.0, 0.0, 0.0, 0.5, 0.1, 0.1],
              [0.5, 0.5, 0.0, 100.0, 0.1, 1.0], [1e-300, 1e-300, 1e300, 1.0, 1.0, 1.0], [0.0, 1.0, 0.0, 1.0, 1.0, 2.0]):
        pop_rows(m, "sir_step", "B", a, lambda a=a: [g.f(v) for v in pop_sir_step(t, *a)])
    # r_naught and herd_immunity_threshold.
    for x in sp:
        for y in (0.2, x):
            pop_rows(m, "r_naught", "B", [x, y], lambda x=x, y=y: [g.f(pop_r_naught(t, x, y))])
            pop_rows(m, "r_naught", "B", [y, x], lambda x=x, y=y: [g.f(pop_r_naught(t, y, x))])
        pop_rows(m, "herd_immunity_threshold", "B", [x], lambda x=x: [g.f(pop_herd(t, x))])
    for _ in range(300):
        b, c = rng.unit() * 5.0 + 1e-6, rng.unit() * 2.0 + 1e-6
        pop_rows(m, "r_naught", "B", [b, c], lambda b=b, c=c: [g.f(pop_r_naught(t, b, c))])
        pop_rows(m, "herd_immunity_threshold", "B", [b / c], lambda b=b, c=c: [g.f(pop_herd(t, b / c))])
    for a in ([1e300, 1e-300], [5e-324, 1e300]):
        pop_rows(m, "r_naught", "B", a, lambda a=a: [g.f(pop_r_naught(t, *a))])
    for x in (1e-320, 1e-308, 0.5, 1.0, 3.0, 2.5):
        pop_rows(m, "herd_immunity_threshold", "B", [x], lambda x=x: [g.f(pop_herd(t, x))])
    # sir_trajectory (class T): whole trajectories at several dt and lengths, and the validation of the first state.
    def traj_row(a, steps):
        ins = [g.f(x) for x in a] + [g.i(steps)]
        try:
            states = pop_trajectory(t, *a, steps)
            outs = [g.v(len(states))] + [g.f(v) for st in states for v in st]
        except Fail as f:
            outs = f.toks
        m.row("sir_trajectory", "T", ins, outs)
    for dt in (0.001, 0.01, 0.1, 0.5, 1.0):
        for steps in (0, 1, 10, 100, 500):
            traj_row([0.99, 0.01, 0.0, 0.5, 0.1, dt], steps)
    for _ in range(20):
        traj_row([rng.unit(), rng.unit() * 0.2, 0.0, rng.unit() * 2.0 + 0.01, rng.unit() * 0.5 + 0.01,
                  rng.choice([0.01, 0.1, 1.0])], rng.int(0, 200))
    for a in ([NAN, 0.01, 0.0, 0.5, 0.1, 0.01], [0.99, -0.01, 0.0, 0.5, 0.1, 0.01], [0.99, 0.01, 0.0, 0.0, 0.1, 0.01],
              [1e200, 1e200, 0.0, 1e10, 0.1, 1.0], [0.5, 0.5, 0.0, 1e150, 0.1, 1e150]):
        traj_row(a, 3)
    # SirState: new, written, read.
    vals = [(0.9, 0.05, 0.05), (0.99, 0.01, 0.0), (-0.0, 0.0, 1.0), (NAN, INF, -INF), (5e-324, MAX, 1e-7)]
    vals += [(rng.unit(), rng.unit(), rng.unit()) for _ in range(30)]
    for st in vals:
        m.row("SirState::new", "A", [g.f(v) for v in st], [g.f(v) for v in st])
        m.row("SirState::to_json", "A", [g.f(v) for v in st], [g.s(sir_doc(*st))])
    docs = [sir_doc(*st).encode() for st in vals if all(math.isfinite(v) for v in st)]
    docs += [d.encode() for d in (
        "[0.9,0.05,0.05]", '{"r":3,"i":2,"s":1}', ' { "s" : 1e-7 , "i" : -0 , "r" : 18446744073709551616 } ',
        '{"s":1,"i":2,"r":3,"extra":{"a":[1,{"b":null}],"c":"d"}}', '{"s":1,"i":2}', '{"s":1,"i":2,"r":3,"s":4}',
        '{"s":null,"i":2,"r":3}', '{"s":"1","i":2,"r":3}', '{"s":1e400,"i":2,"r":3}', "[1,2]", "[1,2,3,4]",
        '{"S":1,"i":2,"r":3}', "{}", "[]", "null", "1", '"s"', '{"s":1,"i":2,"r":3,}', '{"s":1,"i":2,"r":true}',
        '{"s":1,"i":2,"r":3,"x":"\\u00e9"}', '{"s":1,"i":2,"r":3,"x":"\x01"}', '{"\\u0073":1,"i":2,"r":3}',
        '{"s":1,"i":2,"r":3} trailing')]
    # serde_json skips an unknown member without these checks; bayan refuses them (ADR-005 row 14).
    docs += [('{"s":1,"i":2,"r":3,"x":' + "[" * 200 + "]" * 200 + "}").encode(),
             b'{"s":1,"i":2,"r":3,"x":1,"x":2}', b'{"s":1,"i":2,"r":3,"x":{"a":1,"a":2}}',
             b'{"s":1,"i":2,"r":3,"x":"\\ud800"}', b'{"s":1,"i":2,"r":3,"x":"\xff"}',
             b'{"s":1,"i":2,"r":3,"\xff":0}']
    for d in docs:
        try:
            outs = [g.f(v) for v in read_sir(d)]
        except Refuse:
            outs = [g.err("Deserialize")]
        m.row("SirState::from_json", "A", [g.sb(d)], outs)
    return m


# ── influence and group (M2a part 2) ──

ADOPTERS_SNIPPET = ('fn validate_adopters(adopters: usize, population: usize) -> Result<()> { if population == 0 { return '
                    'Err(SanghaError::InvalidPopulation( "population must be > 0".into(), )); } if adopters > population '
                    '{ return Err(SanghaError::InvalidPopulation(format!( "adopters ({adopters}) cannot exceed '
                    'population ({population})" ))); } Ok(()) }')


def inf_adopters(a, p):
    if p == 0:
        fail("population must be > 0", "InvalidPopulation")
    if a > p:
        fail(f"adopters ({a}) cannot exceed population ({p})", "InvalidPopulation")


def inf_conformity(t, conviction, pressure, size):
    v_finite(conviction, "individual_conviction", t)
    v_finite(pressure, "group_pressure", t)
    size_effect = 1.0 - mpfr.exp(-0.5 * float(size))
    return pressure * size_effect > conviction


def inf_bass(t, a, n, p, q):
    v_non_negative(p, "p", t)
    v_non_negative(q, "q", t)
    inf_adopters(a, n)
    f = float(a) / float(n)
    return finite_result((p + q * f) * (1.0 - f), "adoption rate", t)


def grp_loafing(t, size, effort, loss):
    v_finite(effort, "individual_effort", t)
    v_non_negative(loss, "loss_factor", t)
    if size == 0:
        return 0.0
    return effort * rmax(1.0 - loss * mpfr.ln(float(size)), 0.1)


def grp_groupthink(t, c, ins, lb):
    v_finite(c, "cohesion", t)
    v_finite(ins, "insulation", t)
    v_finite(lb, "leader_bias", t)
    c, ins, lb = rclamp(c, 0.0, 1.0), rclamp(ins, 0.0, 1.0), rclamp(lb, 0.0, 1.0)
    return rclamp(0.4 * c + 0.3 * ins + 0.3 * lb, 0.0, 1.0)


def grp_collective(t, d, i, dec):
    v_finite(d, "diversity", t)
    v_finite(i, "independence", t)
    v_finite(dec, "decentralization", t)
    d, i, dec = rclamp(d, 0.0, 1.0), rclamp(i, 0.0, 1.0), rclamp(dec, 0.0, 1.0)
    return rclamp((d + i + dec) / 3.0, 0.0, 1.0)


def try_row(m, fn, cls, ins, compute):
    try:
        outs = compute()
    except Fail as f:
        outs = f.toks
    m.row(fn, cls, ins, outs)


def gen_influence():
    m = g.Module("influence")
    t = error_templates()
    rustsrc.require("influence", ADOPTERS_SNIPPET)
    for snippet in ("validate_finite(individual_conviction, \"individual_conviction\")?; validate_finite(group_pressure, "
                    "\"group_pressure\")?; let size_effect = 1.0 - exp(-0.5 * group_size as f64); let total_pressure = "
                    "group_pressure * size_effect; Ok(total_pressure > individual_conviction)",
                    "Ok(adopters as f64 / population as f64)",
                    "validate_non_negative(p, \"p\")?; validate_non_negative(q, \"q\")?; validate_adopters(adopters, "
                    "population)?; let f_t = adopters as f64 / population as f64; finite_result((p + q * f_t) * (1.0 - "
                    "f_t), \"adoption rate\")"):
        rustsrc.require("influence", snippet)
    rng = Rng(0x696E666C)                    # "infl"
    sizes = [0, 1, 2, 3, 4, 5, 10, 12, 100, 1000, 1 << 31, (1 << 53) + 1, (1 << 62)]
    sp = list(SPECIAL) + [0.85, 0.999, 1e300]
    for x in sp:
        for size in (3, 5):
            try_row(m, "conformity_threshold", "A", [g.f(x), g.f(0.7), g.i(size)],
                    lambda x=x, s=size: [g.b(inf_conformity(t, x, 0.7, s))])
            try_row(m, "conformity_threshold", "A", [g.f(0.5), g.f(x), g.i(size)],
                    lambda x=x, s=size: [g.b(inf_conformity(t, 0.5, x, s))])
    for size in sizes:
        for pressure in (1.0, 0.7, 0.3, 1e-300, 2.5):
            term = pressure * (1.0 - mpfr.exp(-0.5 * float(size)))
            for conv in (term, math.nextafter(term, -INF), math.nextafter(term, INF), 0.0, 0.85):
                try_row(m, "conformity_threshold", "A", [g.f(conv), g.f(pressure), g.i(size)],
                        lambda c=conv, p=pressure, s=size: [g.b(inf_conformity(t, c, p, s))])
    # Group sizes 0 … 100 with the conviction at the pressure term and either side: the strict `>` at its boundary.
    # (The boolean barely sees the exp's last bit: once e^(−0.5n) < 0.5, an ulp of it is at most half an ulp of 1 − e,
    # and the subtraction absorbs it; a scratch build with the stdlib's exp passed every row.)
    for size in range(0, 101):
        term = 1.0 - mpfr.exp(-0.5 * float(size))
        for conv in (term, math.nextafter(term, -INF), math.nextafter(term, INF)):
            try_row(m, "conformity_threshold", "A", [g.f(conv), g.f(1.0), g.i(size)],
                    lambda c=conv, s=size: [g.b(inf_conformity(t, c, 1.0, s))])
    for _ in range(300):
        conv, pressure, size = rng.unit() * 2.0 - 0.5, rng.unit() * 2.0 - 0.5, rng.int(0, 40)
        try_row(m, "conformity_threshold", "A", [g.f(conv), g.f(pressure), g.i(size)],
                lambda c=conv, p=pressure, s=size: [g.b(inf_conformity(t, c, p, s))])
    pairs = [(0, 0), (1, 0), (0, 1), (25, 100), (100, 100), (101, 100), (1, 3), (2, 3), ((1 << 53) + 1, (1 << 53) + 3),
             ((1 << 62), (1 << 63) - 1), (7, 1 << 62)]
    pairs += [(a, rng.int(a, a + 1000)) for a in (rng.int(0, 1000) for _ in range(200))]
    for a, n in pairs:
        try_row(m, "social_proof_weight", "B", [g.i(a), g.i(n)],
                lambda a=a, n=n: (inf_adopters(a, n), [g.f(float(a) / float(n))])[1])
        for p, q in ((0.03, 0.38), (0.0, 0.0), (1e300, 1e300), (MAX, MAX)):
            try_row(m, "bass_diffusion", "B", [g.i(a), g.i(n), g.f(p), g.f(q)],
                    lambda a=a, n=n, p=p, q=q: [g.f(inf_bass(t, a, n, p, q))])
    for x in sp:
        for args in ((10, 100, x, 0.38), (10, 100, 0.03, x), (0, 0, x, 0.38)):
            try_row(m, "bass_diffusion", "B", [g.i(args[0]), g.i(args[1]), g.f(args[2]), g.f(args[3])],
                    lambda a=args: [g.f(inf_bass(t, *a))])
    for _ in range(200):
        n = rng.int(1, 10 ** 6)
        a = rng.int(0, n)
        p, q = rng.unit() * 0.1, rng.unit()
        try_row(m, "bass_diffusion", "B", [g.i(a), g.i(n), g.f(p), g.f(q)],
                lambda a=a, n=n, p=p, q=q: [g.f(inf_bass(t, a, n, p, q))])
    return m


def tuckman_variants():
    """TuckmanStage's variants, read from group.rs (a unit enum with serde's derive)."""
    body = rustsrc.require("group", "#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Serialize, "
                                    "Deserialize)] #[non_exhaustive] pub enum TuckmanStage { Forming, Storming, "
                                    "Norming, Performing, Adjourning, }")
    return re.findall(r"\b([A-Z][a-z]+),", body.split("{", 1)[1])


def read_tuckman(raw, variants):
    """serde's unit variant: the string "Name" or the object {"Name": null}."""
    v = serde_parse(raw)
    if isinstance(v, str):
        name = read_str(v)
    elif isinstance(v, list) and v[:1] == ["obj"] and len(v[1]) == 1 and v[1][0][1] is None:
        name = read_str(v[1][0][0])
    else:
        raise Refuse()
    if name not in variants:
        raise Refuse()
    return name


def gen_group():
    m = g.Module("group")
    t = error_templates()
    for snippet in ("validate_finite(individual_effort, \"individual_effort\")?; validate_non_negative(loss_factor, "
                    "\"loss_factor\")?; if group_size == 0 { return Ok(0.0); } let reduction = 1.0 - loss_factor * "
                    "ln(group_size as f64); Ok(individual_effort * reduction.max(0.1))",
                    "Ok((0.4 * c + 0.3 * ins + 0.3 * lb).clamp(0.0, 1.0))",
                    "Ok(((d + i + dec) / 3.0).clamp(0.0, 1.0))"):
        rustsrc.require("group", snippet)
    rng = Rng(0x67726F75)                    # "grou"
    sp = list(SPECIAL) + [0.1, 0.5, 2.0, 1e300]
    sizes = [0, 1, 2, 3, 10, 100, 1000, 10 ** 6, 2 ** 31, (1 << 53) + 1, (1 << 63) - 1]
    for size in sizes:
        for effort, loss in ((100.0, 0.1), (100.0, 0.5), (-50.0, 0.1), (1.0, 0.0), (MAX, 0.05), (-0.0, 0.1)):
            try_row(m, "social_loafing", "C", [g.i(size), g.f(effort), g.f(loss)],
                    lambda s=size, e=effort, l=loss: [g.f(grp_loafing(t, s, e, l))])
    for x in sp:
        for args in ((10, x, 0.1), (10, 100.0, x), (0, x, 0.1)):
            try_row(m, "social_loafing", "C", [g.i(args[0]), g.f(args[1]), g.f(args[2])],
                    lambda a=args: [g.f(grp_loafing(t, *a))])
    for _ in range(300):
        size, effort, loss = rng.int(0, 10 ** 6), rng.unit() * 200.0 - 50.0, rng.unit() * 0.3
        try_row(m, "social_loafing", "C", [g.i(size), g.f(effort), g.f(loss)],
                lambda s=size, e=effort, l=loss: [g.f(grp_loafing(t, s, e, l))])
    for fn, model in (("groupthink_risk", grp_groupthink), ("collective_intelligence", grp_collective)):
        for x in sp:
            for args in ((x, 0.5, 0.5), (0.5, x, 0.5), (0.5, 0.5, x)):
                try_row(m, fn, "B", [g.f(v) for v in args], lambda a=args, f=model: [g.f(f(t, *a))])
        for args in ((0.0, 0.0, 0.0), (1.0, 1.0, 1.0), (1.5, -0.5, 2.0), (0.2, 0.1, 0.1), (0.9, 0.9, 0.9),
                     (-0.0, -0.0, -0.0), (0.8, 0.7, 0.9)):
            try_row(m, fn, "B", [g.f(v) for v in args], lambda a=args, f=model: [g.f(f(t, *a))])
        for _ in range(300):
            args = tuple(rng.unit() * 1.4 - 0.2 for _ in range(3))
            try_row(m, fn, "B", [g.f(v) for v in args], lambda a=args, f=model: [g.f(f(t, *a))])
    variants = tuckman_variants()
    for v in variants:
        m.row("TuckmanStage::to_json", "A", [g.e("TuckmanStage", v)], [g.s(json_str(v))])
    docs = [json_str(v) for v in variants] + ['{"%s":null}' % v for v in variants]
    docs += ['"forming"', '"Unknown"', "0", "4", "null", "[]", "{}", '{"Forming":1}', '{"Forming":null,"Norming":null}',
             ' "Storming" ', '"\\u0046orming"', '{"Forming":[]}', '"Forming', '"Forming"x', '"Adjourning"\n',
             '{"\\u0050erforming":null}']
    for d in docs:
        try:
            outs = [g.e("TuckmanStage", read_tuckman(d.encode(), variants))]
        except Refuse:
            outs = [g.err("Deserialize")]
        m.row("TuckmanStage::from_json", "A", [g.s(d)], outs)
    return m


# ── opinion and inequality (M2b part 1) ──

def v_range_at(x, name, idx, ok, req, t):
    """error.rs's `_at` validators: Ok when ok(x), else "{name}[{idx}] must be {req}, got {x}" ("finite" for a
    non-finite x)."""
    if not ok(x):
        fail(error_message(t, "must_be_at", name=name, index=idx, req=req if math.isfinite(x) else "finite", value=x))


def unit_ok(v):
    return 0.0 <= v <= 1.0


def income_ok(v):
    return 0.0 <= v < INF


MU_FORMAT = "mu must be in [0, 0.5], got {mu}"


def op_deffuant(t, o1, o2, th, mu):
    v_finite(o1, "opinion1", t)
    v_finite(o2, "opinion2", t)
    v_non_negative(th, "threshold", t)
    v_finite(mu, "mu", t)
    if not 0.0 <= mu <= 0.5:
        fail(MU_FORMAT.replace("{mu}", rust_display(mu)))
    delta = finite_result(o2 - o1, "opinion difference", t)
    if abs(delta) < th:
        return o1 + mu * delta, o2 - mu * delta
    return o1, o2


def op_echo(t, xs):
    if not xs:
        fail("need at least one opinion")
    total = 0.0
    for k, o in enumerate(xs):
        v_range_at(o, "opinions", k, unit_ok, "in [0, 1]", t)
        total += o
    n = float(len(xs))
    m = total / n
    return rmin((rsum([(o - m) * (o - m) for o in xs]) / n) / 0.25, 1.0)


def op_consensus(t, xs, eps):
    v_positive(eps, "epsilon", t)
    if not xs:
        return True
    for k, o in enumerate(xs):
        v_range_at(o, "opinions", k, math.isfinite, "finite", t)
    m = mean(xs)
    return all(abs(o - m) < eps for o in xs)


def serde_number_end(raw):
    """serde_json's `parse_number` (de.rs 1.0.154, read as text) after the leading whitespace: the index just past
    the number raw starts with. Refuse where serde_json refuses as it reads: no number ("expected value", "invalid
    type"), a digit after a leading 0, a `.` or an exponent marker with no digit after it ("invalid number")."""
    digits = b"0123456789"
    i, n = 0, len(raw)
    while i < n and raw[i] in b" \t\n\r":
        i += 1
    if raw[i:i + 1] == b"-":
        i += 1
    if i >= n or raw[i] not in digits:
        raise Refuse()
    if raw[i:i + 1] == b"0":
        i += 1
        if i < n and raw[i] in digits:
            raise Refuse()
    else:
        while i < n and raw[i] in digits:
            i += 1
    if raw[i:i + 1] == b".":
        i += 1
        if i >= n or raw[i] not in digits:
            raise Refuse()
        while i < n and raw[i] in digits:
            i += 1
    if raw[i:i + 1] in (b"e", b"E"):
        i += 1
        if raw[i:i + 1] in (b"+", b"-"):
            i += 1
        if i >= n or raw[i] not in digits:
            raise Refuse()
        while i < n and raw[i] in digits:
            i += 1
    return i


def read_opinion(t, raw):
    """Opinion's Deserialize under serde_json's `from_str`: the f64 (`Raw::deserialize`), then `validate_unit` (its
    error through `Error::custom`, whose Display is the message alone), then `end()`: only whitespace may follow."""
    end = serde_number_end(raw)
    x = read_f64(raw[:end])
    v_range(x, "opinion", unit_ok, "in [0, 1]", t)
    if raw[end:].strip(b" \t\n\r"):
        raise Refuse()
    return x


def slice_ins(xs, extra=()):
    return [g.v(len(xs))] + [g.f(x) for x in xs] + list(extra)


def gen_opinion():
    m = g.Module("opinion")
    t = error_templates()
    for snippet in ('#[derive(Debug, Clone, Copy, PartialEq, Serialize)] #[non_exhaustive] pub struct '
                    'Opinion(pub f64);',
                    '#[derive(Deserialize)] #[serde(rename = "Opinion")] struct Raw(f64); let Raw(value) = '
                    'Raw::deserialize(deserializer)?; validate_unit(value, "opinion")'
                    '.map_err(serde::de::Error::custom)?; '
                    'Ok(Self(value))',
                    "pub fn new(value: f64) -> Self { Self(clamp01(value)) }",
                    'validate_finite(opinion1, "opinion1")?; validate_finite(opinion2, "opinion2")?; '
                    'validate_non_negative(threshold, "threshold")?; validate_finite(mu, "mu")?; if '
                    '!(0.0..=0.5).contains(&mu) { return Err(SanghaError::ComputationError(format!( "' + MU_FORMAT +
                    '" ))); } let delta = finite_result(opinion2 - opinion1, "opinion difference")?; if delta.abs() < '
                    'threshold { Ok((opinion1 + mu * delta, opinion2 - mu * delta)) } else { Ok((opinion1, '
                    'opinion2)) }',
                    'if opinions.is_empty() { return Err(SanghaError::ComputationError( "need at least one opinion"'
                    '.into(), )); } let mut sum = 0.0; for (i, &o) in opinions.iter().enumerate() { '
                    'validate_unit_at(o, "opinions", i)?; sum += o; } let n = opinions.len() as f64; let mean = sum '
                    '/ n; '
                    'let variance = opinions .iter() .map(|&o| (o - mean) * (o - mean)) .sum::<f64>() / n; '
                    'Ok((variance / 0.25).min(1.0))',
                    'validate_positive(epsilon, "epsilon")?; if opinions.is_empty() { return Ok(true); } for (i, &o) '
                    'in opinions.iter().enumerate() { validate_finite_at(o, "opinions", i)?; } let mean = '
                    'mean(opinions); '
                    'Ok(opinions.iter().all(|&o| (o - mean).abs() < epsilon))'):
        rustsrc.require("opinion", snippet)
    rng = Rng(0x6F70696E)                    # "opin"
    sp = list(SPECIAL) + [0.3, 0.7, 0.25, 2.0, math.nextafter(1.0, INF), math.nextafter(0.0, INF)]
    # Opinion: new (clamp01), written, then read: every value written, then texts at serde_json's edges.
    vals = sp + [rng.unit() for _ in range(40)] + [rng.unit() * 4.0 - 2.0 for _ in range(20)]
    for x in vals:
        m.row("Opinion::new", "A", [g.f(x)], [g.f(rmin(rmax(x, 0.0), 1.0))])
        m.row("Opinion::to_json", "A", [g.f(x)], [g.s(json_f64(x))])
    docs = [json_f64(x).encode() for x in vals if math.isfinite(x)]
    docs += [d.encode() for d in (
        "0", "1", "-0", "0.0", "1.0", "-0.0", "1e-400", "-1e-400", "1e400", "-1e400", "2", "-1", "0.5e1", "5E-1",
        "5e-1", "50e-2", " 0.25 ", "\t\n\r0.75\r\n\t", "1.5 x", "0.5 x", "1.5x", "0.5x", "2.", "2.x", "1.5e", "1.5e+",
        "0.5e-", "1e", "1E+5", "01", "-01", "00", "-", "-x", "+0.5", ".5", "0.5.", "1.5.", "1e5.3", "0.1e1.2", "NaN",
        "Infinity", "-Infinity", "null", "true", '"0.5"', "[0.5]", '{"Opinion":0.5}', "", " ", "0.5,", "0.5 0.5",
        "1 1", "\x0c0.5", "0.5\x0c", "0.5\x00", "1.5\x00", "18446744073709551616", "-18446744073709551616",
        "9223372036854775808", "-9223372036854775809", "1" + "0" * 400, "0." + "0" * 400 + "1",
        "0.999999999999999999999", "1.000000000000000000001", "1.0000000000000001", "1.00000000000000012",
        "-0.0000000000000000000001", "1.5]", "2 }", "0.5 ]", "3\n\n", "1.5 \"x", "-0.5 garbage", "0.5\xff",
        "1.5\xff", "0.25e0", "2.5e-1", "25e-2", "0.0000000000000000000001")]
    for _ in range(60):
        x = rng.unit() * 3.0 - 1.0
        tail = rng.choice(["", " ", " x", "]", "\n", ",1", "e", "."])
        docs.append((repr(x) + tail).encode())
    for d in docs:
        try:
            outs = [g.f(read_opinion(t, d))]
        except Refuse:
            outs = [g.err("Deserialize")]
        except Fail as f:
            outs = f.toks
        m.row("Opinion::from_json", "A", [g.sb(d)], outs)
    # deffuant_interaction: each argument over the special values, the others typical; the strict `<` at the
    # threshold and either side; mu's range; overflowing differences; then seeded pairs.
    base = (0.3, 0.5, 0.5, 0.5)
    for arg in range(4):
        for x in sp + [0.1, 0.2]:
            a = list(base)
            a[arg] = x
            try_row(m, "deffuant_interaction", "B", [g.f(v) for v in a],
                    lambda a=a: [g.f(v) for v in op_deffuant(t, *a)])
    for o1, o2 in ((0.3, 0.6), (0.1, 0.9), (0.0, 1.0), (0.25, 0.75), (0.2, 0.45), (0.7, 0.3)):
        d = abs(o2 - o1)
        for th in (d, math.nextafter(d, INF), math.nextafter(d, -INF), 0.0):
            for mu in (0.0, -0.0, 0.5, math.nextafter(0.5, INF), 0.25, 0.3, SUB, -SUB):
                for a in ((o1, o2, th, mu), (o2, o1, th, mu)):
                    try_row(m, "deffuant_interaction", "B", [g.f(v) for v in a],
                            lambda a=a: [g.f(v) for v in op_deffuant(t, *a)])
    for a in ((-1e308, 1e308, MAX, 0.5), (1e308, -1e308, MAX, 0.5), (MAX, -MAX, MAX, 0.5), (MAX, HI, MAX, 0.5),
              (-0.0, 0.0, 1.0, 0.5), (0.0, -0.0, 1.0, 0.5), (-0.0, -0.0, 1.0, 0.5), (SUB, -SUB, 1.0, 0.5),
              (1e300, math.nextafter(1e300, INF), MAX, 0.5), (-5.0, 5.0, 11.0, 0.1), (3.0, -2.0, 6.0, 0.5),
              (0.1, 0.2, INF, 0.5), (0.1, 0.2, 1.0, 0.0), (0.1, 0.2, 1.0, 0.49999999999999994)):
        try_row(m, "deffuant_interaction", "B", [g.f(v) for v in a],
                lambda a=a: [g.f(v) for v in op_deffuant(t, *a)])
    for _ in range(600):
        a = (rng.unit(), rng.unit(), rng.unit(), rng.unit() * 0.5)
        try_row(m, "deffuant_interaction", "B", [g.f(v) for v in a],
                lambda a=a: [g.f(v) for v in op_deffuant(t, *a)])
    for _ in range(100):
        a = (rng.unit() * 200.0 - 100.0, rng.unit() * 200.0 - 100.0, rng.unit() * 150.0, rng.unit() * 0.5)
        try_row(m, "deffuant_interaction", "B", [g.f(v) for v in a],
                lambda a=a: [g.f(v) for v in op_deffuant(t, *a)])
    # echo_chamber_index and has_consensus over the same slices; has_consensus also over finite values outside
    # [0, 1], where math.rs's mean can overflow to its fallback.
    cases = [[], [0.5], [0.0], [1.0], [-0.0], [0.5] * 4, [0.0, 0.0, 1.0, 1.0], [0.0, 0.5, 1.0], [0.0, 1.0],
             [0.5, NAN], [0.5, 1.5], [0.5, -SUB], [0.5, INF], [0.5, -0.0], [1.0] * 7 + [0.0], [SUB, 1.0],
             [-0.0, -0.0], [0.1, 0.9], [0.5, 0.5, 0.5], [0.3, 0.30000000000000004], [0.0] * 50 + [1.0] * 50]
    for x in sp:
        cases += [[x], [0.5, x], [x, 0.5, 0.25]]
    for _ in range(200):
        cases.append([rng.unit() for _ in range(rng.int(1, 60))])
    for _ in range(40):
        c = rng.unit()
        cases.append([c + (rng.unit() - 0.5) * 0.002 for _ in range(rng.int(2, 30))])
    cases += [[k / 100.0 for k in range(100)], [k / 1000.0 for k in range(1000)],
              [rng.choice([0.0, 1.0]) for _ in range(1000)], [0.25 + rng.unit() * 0.5 for _ in range(2000)]]
    for xs in cases:
        try_row(m, "echo_chamber_index", "B", slice_ins(xs), lambda xs=xs: [g.f(op_echo(t, xs))])
    wide = [[MAX, MAX], [-MAX, MAX], [1e308, 1e308, 1e308], [1e300, -1e300], [5.0, 5.000000000000001],
            [-1e308, -1e308, -1e308, 1e308], [MAX, MAX, MAX, HI], [1e15, 1e15 + 1.0], [-3.0, 3.0], [1e-300, -1e-300]]
    for xs in cases[:60] + wide:
        for eps in (0.01, 0.5):
            try_row(m, "has_consensus", "A", slice_ins(xs, [g.f(eps)]),
                    lambda xs=xs, e=eps: [g.b(op_consensus(t, xs, e))])
    for eps in sp:
        try_row(m, "has_consensus", "A", slice_ins([0.5, 0.6], [g.f(eps)]),
                lambda e=eps: [g.b(op_consensus(t, [0.5, 0.6], e))])
        try_row(m, "has_consensus", "A", slice_ins([], [g.f(eps)]), lambda e=eps: [g.b(op_consensus(t, [], e))])
    for x, eps in ((0.0, 0.25), (0.0, 1.0), (1.0, 0.5), (0.3, 0.1), (0.1, 1e-300)):
        edge = x + 2.0 * eps
        for xs in ([x, edge], [x, math.nextafter(edge, INF)], [x, math.nextafter(edge, -INF)]):
            try_row(m, "has_consensus", "A", slice_ins(xs, [g.f(eps)]),
                    lambda xs=xs, e=eps: [g.b(op_consensus(t, xs, e))])
    for _ in range(150):
        c = rng.unit() * 10.0 - 5.0
        xs = [c + (rng.unit() - 0.5) * 0.02 for _ in range(rng.int(1, 40))]
        eps = rng.choice([0.005, 0.01, 0.02, 0.1])
        try_row(m, "has_consensus", "A", slice_ins(xs, [g.f(eps)]),
                lambda xs=xs, e=eps: [g.b(op_consensus(t, xs, e))])
    return m


def ineq_sorted(t, xs):
    import functools
    if not xs:
        fail("need at least one income value")
    for k, v in enumerate(xs):
        v_range_at(v, "incomes", k, income_ok, "non-negative", t)
    return sorted(xs, key=functools.cmp_to_key(total_cmp))


def ineq_gini(t, xs):
    s = ineq_sorted(t, xs)
    n = len(s)
    top = s[-1]
    if n == 1 or top == 0.0:
        return 0.0
    total = 0.0
    weighted = 0.0
    for i, val in enumerate(s):
        y = val / top
        total += y
        weighted += (float(i) + 1.0) * y
    nf = float(n)
    return rmax((2.0 * weighted) / (nf * total) - (nf + 1.0) / nf, 0.0)


def ineq_lorenz(t, xs):
    s = ineq_sorted(t, xs)
    n = float(len(s))
    top = s[-1]
    scale = top if top > 0.0 else 1.0
    total = rsum([v / scale for v in s])
    points = [(0.0, 0.0)]
    cumulative = 0.0
    for i, val in enumerate(s):
        cumulative += val / scale
        pop = (float(i) + 1.0) / n
        points.append((pop, cumulative / total if total > 0.0 else pop))
    return points


def gen_inequality():
    m = g.Module("inequality")
    t = error_templates()
    for snippet in ('if incomes.is_empty() { return Err(SanghaError::ComputationError( "need at least one income value"'
                    '.into(), )); } for (i, &v) in incomes.iter().enumerate() { validate_non_negative_at(v, "incomes", '
                    'i)?; } let mut sorted = incomes.to_vec(); sorted.sort_unstable_by(f64::total_cmp); Ok(sorted)',
                    "let sorted = sorted_incomes(incomes)?; let n = sorted.len(); let max = sorted[n - 1]; if n == 1 "
                    "|| max == 0.0 { return Ok(0.0); } let mut total = 0.0; let mut sum_weighted = 0.0; for (i, &val) "
                    "in "
                    "sorted.iter().enumerate() { let y = val / max; total += y; sum_weighted += (i as f64 + 1.0) * "
                    "y; } "
                    "let n_f = n as f64; let gini = (2.0 * sum_weighted) / (n_f * total) - (n_f + 1.0) / n_f; "
                    "Ok(gini.max(0.0))",
                    "let sorted = sorted_incomes(incomes)?; let n = sorted.len() as f64; let max = "
                    "sorted[sorted.len() - 1]; let scale = if max > 0.0 { max } else { 1.0 }; let total: f64 = "
                    "sorted.iter().map(|&v| v / "
                    "scale).sum(); let mut points = Vec::with_capacity(sorted.len() + 1); points.push((0.0, 0.0)); let "
                    "mut cumulative = 0.0; for (i, &val) in sorted.iter().enumerate() { cumulative += val / scale; let "
                    "pop_frac = (i as f64 + 1.0) / n; let income_frac = if total > 0.0 { cumulative / total } else { "
                    "pop_frac }; points.push((pop_frac, income_frac)); } Ok(points)"):
        rustsrc.require("inequality", snippet)
    rng = Rng(0x696E6571)                    # "ineq"
    cases = [[100.0] * 5, [0.0, 0.0, 0.0, 0.0, 1000.0], [10.0, 20.0, 30.0, 40.0, 50.0], [], [100.0],
             [10.0, 20.0, 30.0, 40.0], [25.0] * 4, [10.0, -5.0, 20.0], [10.0, NAN], [0.0, 0.0, 0.0],
             [3.0, 1.0, 5.0, 2.0, 4.0], [MAX, MAX, 0.0], [MAX, MAX], [0.0, 0.0], [-0.0, -0.0], [-0.0, 0.0, 1.0],
             [0.0, -0.0], [SUB, SUB], [SUB, 1.0], [TINY, MAX], [1.0, INF], [-INF], [5.0, -SUB], [5.0, -0.0, 2.0],
             [MAX, SUB, TINY, 1.0], [7.0, 7.0, 0.0, 7.0], [1e308, 1e308, 1e308, 1e308]]
    for s in (1e-300, 1e-20, 1e300):
        cases.append([v * s for v in (1.0, 2.0, 3.0, 4.0, 5.0)])
    cases += [[0.1] * n for n in range(2, 50)]
    for x in SPECIAL:
        cases += [[x], [1.0, x], [x, 2.0, 3.0]]
    for _ in range(200):
        cases.append([rng.unit() * 1000.0 for _ in range(rng.int(1, 100))])
    for _ in range(60):
        cases.append([float(rng.int(0, 5)) for _ in range(rng.int(1, 40))])
    for _ in range(30):
        cases.append([rng.binade(-1074, 1023) for _ in range(rng.int(2, 30))])
    cases += [[float((x * 7919) % 1000) for x in range(1000)], [rng.unit() for _ in range(2000)],
              [float(k) for k in range(1, 101)]]
    for xs in cases:
        try_row(m, "gini_coefficient", "B", slice_ins(xs), lambda xs=xs: [g.f(ineq_gini(t, xs))])

        def lorenz(xs=xs):
            pts = ineq_lorenz(t, xs)
            return [g.v(len(pts))] + [g.f(v) for p in pts for v in p]
        try_row(m, "lorenz_curve", "B", slice_ins(xs), lorenz)
    return m

# ── game_theory (M2b part 2) ──

GT_SNIPPETS = (
    "#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)] #[non_exhaustive] pub struct PayoffMatrix { pub "
    "payoffs: [[(f64, f64); 2]; 2], }",
    "#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)] #[non_exhaustive] pub struct NashEquilibrium { pub "
    "player1: Strategy, pub player2: Strategy, pub payoffs: (f64, f64), }",
    "let strategies = [Strategy::Cooperate, Strategy::Defect]; for i in 0..2 { for j in 0..2 { let (p1, p2) = "
    "matrix.payoffs[i][j]; let other_i = 1 - i; let other_j = 1 - j; let p1_alt = matrix.payoffs[other_i][j].0; let "
    "p2_alt = matrix.payoffs[i][other_j].1; if p1 >= p1_alt && p2 >= p2_alt { equilibria.push(NashEquilibrium { "
    "player1: strategies[i], player2: strategies[j], payoffs: (p1, p2), }); } } }",
    "let pd = prisoners_dilemma(); let mut score1 = 0.0; let mut score2 = 0.0; let mut prev1 = None; let mut prev2 = "
    "None; for _ in 0..rounds { let move1 = strategy1(prev2); let move2 = strategy2(prev1); let i = match move1 { "
    "Strategy::Cooperate => 0, Strategy::Defect => 1, }; let j = match move2 { Strategy::Cooperate => 0, "
    "Strategy::Defect => 1, }; let (p1, p2) = pd.payoffs[i][j]; score1 += p1; score2 += p2; prev1 = Some(move1); prev2 "
    "= Some(move2); } (score1, score2)",
    "pub fn tit_for_tat(opponent_last: Option<Strategy>) -> Strategy { opponent_last.unwrap_or(Strategy::Cooperate) }",
    "pub fn always_cooperate(_opponent_last: Option<Strategy>) -> Strategy { Strategy::Cooperate }",
    "pub fn always_defect(_opponent_last: Option<Strategy>) -> Strategy { Strategy::Defect }",
)


def strategy_variants():
    """Strategy's variants, read from game_theory.rs (a unit enum with serde's derive), in declaration order."""
    body = rustsrc.require("game_theory", "#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)] "
                                          "#[non_exhaustive] pub enum Strategy { Cooperate, Defect, }")
    return re.findall(r"\b([A-Z][a-z]+),", body.split("{", 1)[1])


def gt_strategy(spec):
    """A strategy for the IPD rows, called with the opponent's last move (None, 0 or 1), with state of its own: 1.1.0's
    three, and the harness's stateful ones that check the history each player is given (grim trigger, Pavlov, a
    cycled pattern of C and D)."""
    if spec == "tit_for_tat":
        return lambda last: 0 if last is None else last
    if spec == "always_cooperate":
        return lambda last: 0
    if spec == "always_defect":
        return lambda last: 1
    state = [0]
    if spec == "grim":
        def grim(last):
            if last == 1:
                state[0] = 1
            return state[0]
        return grim
    if spec == "pavlov":                         # cooperate when both made the same move last round
        def pavlov(last):
            move = 0 if last is None or state[0] == last else 1
            state[0] = move
            return move
        return pavlov
    if spec.startswith("pattern:"):
        pattern = spec[len("pattern:"):]

        def cycle(last):
            move = 0 if pattern[state[0] % len(pattern)] == "C" else 1
            state[0] += 1
            return move
        return cycle
    raise ValueError(spec)


def gt_ipd(spec1, spec2, rounds):
    """iterated_prisoners_dilemma with fresh strategies: the scores and each round's (move1, move2) as 2·m1 + m2."""
    pd = prisoners_dilemma()
    f1, f2 = gt_strategy(spec1), gt_strategy(spec2)
    score1, score2, prev1, prev2, moves = 0.0, 0.0, None, None, []
    for _ in range(rounds):
        m1 = f1(prev2)
        m2 = f2(prev1)
        at = (m1 * 2 + m2) * 2
        score1 += pd[at]
        score2 += pd[at + 1]
        prev1, prev2 = m1, m2
        moves.append(m1 * 2 + m2)
    return score1, score2, moves


def gt_nash(cells):
    """find_nash_equilibria over cells[i][j] = (p1, p2): (i, j, p1, p2) for each pure equilibrium, in cell order."""
    out = []
    for i in (0, 1):
        for j in (0, 1):
            p1, p2 = cells[i][j]
            if p1 >= cells[1 - i][j][0] and p2 >= cells[i][1 - j][1]:
                out.append((i, j, p1, p2))
    return out


def gt_cells(w):
    return [[(w[0], w[1]), (w[2], w[3])], [(w[4], w[5]), (w[6], w[7])]]


def payoff_doc(w):
    pair = lambda a, b: "[" + json_f64(a) + "," + json_f64(b) + "]"   # noqa: E731
    return ('{"payoffs":[[' + pair(w[0], w[1]) + "," + pair(w[2], w[3]) + "],[" + pair(w[4], w[5]) + "," +
            pair(w[6], w[7]) + "]]}")


def nash_doc(p1, p2, x, y, variants):
    return ('{"player1":' + json_str(variants[p1]) + ',"player2":' + json_str(variants[p2]) + ',"payoffs":[' +
            json_f64(x) + "," + json_f64(y) + "]}")


def read_fixed(v, n):
    """serde's tuple or [T; n]: an array of exactly n values (an object refuses)."""
    if not isinstance(v, list) or v[:1] == ["obj"] or len(v) != n:
        raise Refuse()
    return v


def read_unit_variant(v, variants):
    """serde's unit variant from a node: the string "Name" or the object {"Name": null}."""
    if isinstance(v, str):
        name = read_str(v)
    elif isinstance(v, list) and v[:1] == ["obj"] and len(v[1]) == 1 and v[1][0][1] is None:
        name = read_str(v[1][0][0])
    else:
        raise Refuse()
    if name not in variants:
        raise Refuse()
    return variants.index(name)


def read_payoffs(raw):
    rows = read_fixed(read_struct(serde_parse(raw), ["payoffs"])["payoffs"], 2)
    return [read_f64_node(x) for row in rows for cell in read_fixed(row, 2) for x in read_fixed(cell, 2)]


def read_nash(raw, variants):
    got = read_struct(serde_parse(raw), ["player1", "player2", "payoffs"])
    pay = read_fixed(got["payoffs"], 2)
    return (read_unit_variant(got["player1"], variants), read_unit_variant(got["player2"], variants),
            read_f64_node(pay[0]), read_f64_node(pay[1]))


def gen_game_theory():
    m = g.Module("game_theory")
    for snippet in GT_SNIPPETS:
        rustsrc.require("game_theory", snippet)
    variants = strategy_variants()
    pd = prisoners_dilemma()
    rng = Rng(0x67616D65)                    # "game"
    E = lambda k: g.e("Strategy", variants[k])   # noqa: E731
    # Strategy's JSON.
    for k in range(len(variants)):
        m.row("Strategy::to_json", "A", [E(k)], [g.s(json_str(variants[k]))])
    docs = [json_str(v) for v in variants] + ['{"%s":null}' % v for v in variants]
    docs += ['"cooperate"', '"DEFECT"', "0", "1", "null", "[]", "{}", '{"Defect":1}',
             '{"Defect":null,"Cooperate":null}',
             ' "Defect" ', '"\\u0044efect"', '{"Cooperate":[]}', '"Defect', '"Defect"x', '"Cooperate"\n', '"Tit"']
    for d in docs:
        try:
            outs = [E(read_unit_variant(serde_parse(d.encode()), variants))]
        except Refuse:
            outs = [g.err("Deserialize")]
        m.row("Strategy::from_json", "A", [g.s(d)], outs)
    # The matrices: 1.1.0's tests' games, each payoff over the special values with the others the prisoner's dilemma,
    # signed-zero and NaN ties, then seeded games, many with ties.
    games = [list(pd), [1.0, -1.0, -1.0, 1.0, -1.0, 1.0, 1.0, -1.0], [NAN, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0],
             [2.0, 2.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0], [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0], [1.0] * 8, [0.0] * 8,
             [-0.0, 0.0, 0.0, -0.0, 0.0, -0.0, -0.0, 0.0], [NAN] * 8, [INF, INF, -INF, -INF, INF, -INF, -INF, INF],
             [4.0, 4.0, 1.0, 3.0, 3.0, 1.0, 2.0, 2.0], [3.0, 2.0, 0.0, 0.0, 0.0, 0.0, 2.0, 3.0]]
    for k in range(8):
        for x in SPECIAL:
            w = list(pd)
            w[k] = x
            games.append(w)
    games += [[float(rng.int(0, 3)) for _ in range(8)] for _ in range(300)]
    games += [[rng.unit() * 10.0 - 5.0 for _ in range(8)] for _ in range(100)]
    games += [[rng.choice([NAN, -0.0, 0.0, 1.0, INF]) for _ in range(8)] for _ in range(60)]
    for w in games:
        m.row("PayoffMatrix::new", "A", [g.f(x) for x in w], [g.f(x) for x in w])
        m.row("PayoffMatrix::to_json", "A", [g.f(x) for x in w], [g.s(payoff_doc(w))])
        eqs = gt_nash(gt_cells(w))
        m.row("find_nash_equilibria", "A", [g.f(x) for x in w],
              [g.v(len(eqs))] + [t for i, j, x, y in eqs for t in (E(i), E(j), g.f(x), g.f(y))])
    m.row("prisoners_dilemma", "A", [], [g.f(x) for x in pd])
    docs = [payoff_doc(w).encode() for w in games[:40] if all(math.isfinite(x) for x in w)]
    docs += [d.encode() for d in (
        "[[[[3,3],[0,5]],[[5,0],[1,1]]]]", '{"payoffs":[[[3,3],[0,5]],[[5,0],[1,1]]],"x":[1,{"y":null}]}',
        ' { "payoffs" : [ [ [ -0 , 1e-7 ] , [ 18446744073709551616 , 2 ] ] , [ [ 1E2 , 0.5 ] , [ 1 , 1 ] ] ] } ',
        '{"payoffs":[[[3,3],[0,5]]]}', '{"payoffs":[[[3,3],[0,5]],[[5,0],[1,1]],[[0,0],[0,0]]]}',
        '{"payoffs":[[[3,3],[0,5]],[[5,0],[1,1,2]]]}', '{"payoffs":[[[3,3],[0,5]],[[5,0],[1]]]}',
        '{"payoffs":[[[3,3],[0,5]],[[5,0],[1,null]]]}', '{"payoffs":[[[3,3],[0,5]],[[5,0],[1,1e400]]]}',
        '{"payoffs":[[[3,3],[0,5]],[[5,0],[1,"1"]]]}', '{"payoffs":{"0":[[3,3],[0,5]],"1":[[5,0],[1,1]]}}',
        '{"payoffs":[[[3,3],[0,5]],[[5,0],{"0":1,"1":1}]]}', '{}', "[]", "null",
        '{"Payoffs":[[[1,1],[1,1]],[[1,1],[1,1]]]}',
        '{"payoffs":[[[1,1],[1,1]],[[1,1],[1,1]]],"payoffs":[[[1,1],[1,1]],[[1,1],[1,1]]]}',
        '{"payoffs":[[[1,1],[1,1]],[[1,1],[1,1]]]} x', '[[[[1,1],[1,1]],[[1,1],[1,1]]],0]',
        '{"payoffs":[[[1,1],[1,1]],[[1,1],[1,1],]]}')]
    for d in docs:
        try:
            outs = [g.f(x) for x in read_payoffs(d)]
        except Refuse:
            outs = [g.err("Deserialize")]
        m.row("PayoffMatrix::from_json", "A", [g.sb(d)], outs)
    # NashEquilibrium: new, written, read.
    vals = [(1, 1, 1.0, 1.0), (0, 1, 0.0, 5.0), (0, 0, 3.0, 3.0), (1, 0, -0.0, NAN), (0, 1, INF, -INF),
            (1, 1, SUB, MAX)] + [(rng.int(0, 1), rng.int(0, 1), rng.unit() * 8.0 - 4.0, rng.unit()) for _ in range(20)]
    for p1, p2, x, y in vals:
        toks = [E(p1), E(p2), g.f(x), g.f(y)]
        m.row("NashEquilibrium::new", "A", toks, toks)
        m.row("NashEquilibrium::to_json", "A", toks, [g.s(nash_doc(p1, p2, x, y, variants))])
    docs = [nash_doc(p1, p2, x, y, variants).encode() for p1, p2, x, y in vals if math.isfinite(x) and math.isfinite(y)]
    docs += [d.encode() for d in (
        '["Defect","Cooperate",[1,2]]', '{"payoffs":[1,2],"player2":{"Cooperate":null},"x":0,"player1":"Defect"}',
        '{"player1":"Defect","player2":"Defect"}', '{"player1":"Defect","player2":"Defect","payoffs":[1]}',
        '{"player1":"Defect","player2":"Defect","payoffs":[1,2,3]}', '{"player1":"defect","player2":"Defect",'
        '"payoffs":[1,2]}', '{"player1":0,"player2":"Defect","payoffs":[1,2]}', '{"player1":"Defect","player2":'
        '{"Defect":0},"payoffs":[1,2]}', '{"player1":"Defect","player2":"Defect","payoffs":{"0":1,"1":2}}',
        '{"player1":"Defect","player2":"Defect","payoffs":[null,2]}', '["Defect","Cooperate",[1,2],4]',
        '{"player1":"Defect","player1":"Defect","player2":"Defect","payoffs":[1,2]}',
        '{"player1":"Defect","player2":"Defect","payoffs":[-0,18446744073709551616]}')]
    for d in docs:
        try:
            p1, p2, x, y = read_nash(d, variants)
            outs = [E(p1), E(p2), g.f(x), g.f(y)]
        except Refuse:
            outs = [g.err("Deserialize")]
        m.row("NashEquilibrium::from_json", "A", [g.sb(d)], outs)
    # The iterated prisoner's dilemma (class T): every pairing of 1.1.0's three strategies and the harness's stateful
    # ones, at several lengths; the outputs are both scores and every round's moves.
    specs = ["tit_for_tat", "always_cooperate", "always_defect", "grim", "pavlov", "pattern:CD", "pattern:CCD",
             "pattern:DDC", "pattern:CCCCD"]
    for a in specs:
        for b in specs:
            for rounds in (0, 1, 2, 3, 10, 101):
                s1, s2, moves = gt_ipd(a, b, rounds)
                m.row("iterated_prisoners_dilemma", "T", [g.s(a), g.s(b), g.i(rounds)],
                      [g.f(s1), g.f(s2), g.v(len(moves))] + [g.i(x) for x in moves])
    for a, b in (("tit_for_tat", "always_defect"), ("pavlov", "pattern:CCDCD"), ("grim", "pattern:CCCCCCCCCD")):
        s1, s2, moves = gt_ipd(a, b, 2000)
        m.row("iterated_prisoners_dilemma", "T", [g.s(a), g.s(b), g.i(2000)],
              [g.f(s1), g.f(s2), g.v(len(moves))] + [g.i(x) for x in moves], text=f"{a} against {b}, 2000 rounds")
    return m

# ── network (rust-old/src/network.rs, M3a): the type, its methods, density, degree_distribution and its JSON ──

# Each must occur once in network.rs's library text (comments removed, whitespace collapsed): the shapes transcribed
# below.
NET_SNIPPETS = (
    "#[derive(Debug, Clone, PartialEq, Serialize)] #[non_exhaustive] pub struct SocialNetwork { pub node_count: usize, "
    "pub edges: Vec<Vec<(usize, f64)>>, }",
    "#[derive(Deserialize)] struct Raw { node_count: usize, edges: Vec<Vec<(usize, f64)>>, } "
    "let raw = Raw::deserialize(deserializer)?; let net = SocialNetwork { node_count: raw.node_count, "
    "edges: raw.edges, }; net.validate().map_err(serde::de::Error::custom)?; Ok(net)",
    'SanghaError::InvalidNetwork(format!("edges length {len} != node_count {node_count}"))',
    "if self.edges.len() == self.node_count { Ok(()) } else { Err(shape_mismatch(self.edges.len(), self.node_count)) }",
    "self.check_shape()?; for (i, neighbors) in self.edges.iter().enumerate() { for &(j, w) in neighbors { "
    "if j >= self.node_count { return Err(node_out_of_bounds(j, self.node_count)); } "
    'validate_finite_at(w, "edge weight of node", i)?; } } Ok(())',
    "if a >= self.node_count || b >= self.node_count { return Err(node_out_of_bounds(a.max(b), self.node_count)); } "
    'self.check_shape()?; validate_finite(weight, "weight")?; self.edges[a].push((b, weight)); if a != b { '
    "self.edges[b].push((a, weight)); } Ok(())",
    "if node >= self.node_count { return Err(node_out_of_bounds(node, self.node_count)); } self.check_shape()?; "
    "Ok(self.edges[node].len())",
    "if self.node_count == 0 { return 0.0; } let total: usize = self.edges.iter().map(Vec::len).sum(); "
    "total as f64 / self.node_count as f64",
    "self_loops += neighbors.iter().filter(|&&(nb, _)| nb == node).count(); neighbors.len() }) .sum(); "
    "(total + self_loops) / 2",
    "let n = network.node_count; if n < 2 { return 0.0; } let e = network.edge_count() as f64; "
    "2.0 * e / (n as f64 * (n as f64 - 1.0))",
    "for edges in &network.edges { let deg = edges.len(); if deg >= dist.len() { dist.resize(deg + 1, 0); } "
    "dist[deg] += 1; }",
)
NET_SHAPE = "edges length {len} != node_count {node_count}"
U64_MAX = (1 << 64) - 1


class Net:
    """1.1.0's SocialNetwork: node_count, a usize (0 to 2^64 − 1), and edges, lists of (neighbour, weight) entries,
    the neighbour a usize too."""

    __slots__ = ("node_count", "edges")

    def __init__(self, node_count, edges):
        self.node_count = node_count
        self.edges = edges

    def copy(self):
        return Net(self.node_count, [list(lst) for lst in self.edges])


def net_new(n):
    return Net(n, [[] for _ in range(n)])


def net_toks(net):
    """`i:node_count v:lists`, then each list as `v:len` followed by its entries' `i:neighbour f:weight`; a usize as
    the i64 with its bits."""
    toks = [g.i(i64(net.node_count)), g.v(len(net.edges))]
    for lst in net.edges:
        toks.append(g.v(len(lst)))
        for j, w in lst:
            toks += [g.i(i64(j)), g.f(w)]
    return toks


def net_label(net):
    entries = sum(len(lst) for lst in net.edges)
    shape = "" if len(net.edges) == net.node_count else f", {len(net.edges)} lists"
    return f"net({net.node_count} nodes{shape}, {entries} entries)"


def net_oob(t, j, n):
    fail(error_message(t, "node_bounds", index=j, count=n), "InvalidNetwork")


def net_check_shape(t, net):
    if len(net.edges) != net.node_count:
        fail(error_message(t, "shape", index=len(net.edges), count=net.node_count), "InvalidNetwork")


def net_validate(t, net):
    net_check_shape(t, net)
    for i, lst in enumerate(net.edges):
        for j, w in lst:
            if j >= net.node_count:
                net_oob(t, j, net.node_count)
            v_range_at(w, "edge weight of node", i, math.isfinite, "finite", t)


def net_add_edge(t, net, a, b, w):
    """In place; on a Fail the network is as it was."""
    if a >= net.node_count or b >= net.node_count:
        net_oob(t, max(a, b), net.node_count)
    net_check_shape(t, net)
    v_finite(w, "weight", t)
    net.edges[a].append((b, w))
    if a != b:
        net.edges[b].append((a, w))


def net_degree(t, net, node):
    if node >= net.node_count:
        net_oob(t, node, net.node_count)
    net_check_shape(t, net)
    return len(net.edges[node])


def net_average_degree(net):
    if net.node_count == 0:
        return 0.0
    return float(sum(len(lst) for lst in net.edges)) / float(net.node_count)


def net_edge_count(net):
    loops = sum(1 for i, lst in enumerate(net.edges) for j, _ in lst if j == i)
    return (sum(len(lst) for lst in net.edges) + loops) // 2


def net_density(net):
    n = net.node_count
    if n < 2:
        return 0.0
    e = float(net_edge_count(net))
    return 2.0 * e / (float(n) * (float(n) - 1.0))


def net_distribution(net):
    dist = []
    for lst in net.edges:
        d = len(lst)
        if d >= len(dist):
            dist += [0] * (d + 1 - len(dist))
        dist[d] += 1
    return dist


def net_eq(a, b):
    """The derived PartialEq: the weights as f64s (0.0 == -0.0, a NaN equals nothing), element by element (Python's
    list == would take a NaN object as equal to itself)."""
    if a.node_count != b.node_count or len(a.edges) != len(b.edges):
        return False
    for la, lb in zip(a.edges, b.edges):
        if len(la) != len(lb):
            return False
        for (ja, wa), (jb, wb) in zip(la, lb):
            if ja != jb or not wa == wb:
                return False
    return True


def net_to_json(net):
    lists = ",".join("[" + ",".join(f"[{j},{json_f64(w)}]" for j, w in lst) + "]" for lst in net.edges)
    return f'{{"node_count":{net.node_count},"edges":[{lists}]}}'


def serde_value_end(raw):
    """The byte index just past the JSON value raw starts with (after whitespace), where serde_json's parser ends it:
    Python's `raw_decode` from the first non-whitespace character, its character index mapped back to bytes. Refuse
    when no complete value is there."""
    import json as pyjson
    text = raw.decode("utf-8", "surrogateescape")
    k = len(text) - len(text.lstrip(" \t\n\r"))

    def constant(_):
        raise Refuse()
    dec = pyjson.JSONDecoder(parse_constant=constant, parse_int=lambda s: ("num", s),
                             parse_float=lambda s: ("num", s))
    try:
        _, end = dec.raw_decode(text, k)
    except (ValueError, RecursionError):
        raise Refuse()
    return len(text[:end].encode("utf-8", "surrogateescape"))


def is_seq(v):
    return isinstance(v, list) and v[:1] != ["obj"]


def read_usize_node(v):
    if not is_num(v):
        raise Refuse()
    kind, n = serde_number(v)
    if kind != "u64":
        raise Refuse()
    return n


def read_network(t, raw):
    """SocialNetwork's Deserialize under serde_json's `from_str`: `Raw` by serde's derive (map or sequence form, each
    entry a 2-tuple, a usize and an f64), then `validate()` (its error through `Error::custom`, whose Display is the
    message alone), then `end()`: only whitespace may follow."""
    end = serde_value_end(raw)
    got = read_struct(serde_parse(raw[:end]), ["node_count", "edges"])
    nc = read_usize_node(got["node_count"])
    if not is_seq(got["edges"]):
        raise Refuse()
    lists = []
    for lv in got["edges"]:
        if not is_seq(lv):
            raise Refuse()
        lst = []
        for ev in lv:
            if not (is_seq(ev) and len(ev) == 2):
                raise Refuse()
            lst.append((read_usize_node(ev[0]), read_f64_node(ev[1])))
        lists.append(lst)
    net = Net(nc, lists)
    net_validate(t, net)
    if raw[end:].strip(b" \t\n\r"):
        raise Refuse()
    return net


def net_rows(m, t, net, rng, label):
    """The rows of one network: its methods, density and the distribution; degree at the edges of its range and
    add_edge on a copy (the common cases, then two of the refusals in rotation); the JSON written, and read back as
    written and in one other form; equality with a copy and one changed copy (in rotation)."""
    lab = net_label(net)
    tk = net_toks(net)

    def row(fn, cls, extra_ins, compute, args=""):
        try:
            outs = compute()
        except Fail as f:
            outs = f.toks
        text = f"{fn}({lab}{', ' + args if args else ''}) -> {g.human_list(outs)}"
        if any(o.wire.startswith("v:") for o in outs) and len(outs) > 12:
            text = f"{fn}({lab}{', ' + args if args else ''}) -> [{len(outs)} tokens] [{label}]"
        m.row(fn, cls, tk + extra_ins, outs, text=text)
    row("SocialNetwork::validate", "A", [], lambda: net_validate(t, net) or [])
    row("SocialNetwork::edge_count", "A", [], lambda: [g.i(net_edge_count(net))])
    row("SocialNetwork::average_degree", "B", [], lambda: [g.f(net_average_degree(net))])
    row("density", "B", [], lambda: [g.f(net_density(net))])
    row("degree_distribution", "A", [], lambda: (lambda d: [g.v(len(d))] + [g.i(x) for x in d])(net_distribution(net)))
    nc = net.node_count
    nodes = [0, nc, rng.choice([U64_MAX, 1 << 63, (nc + 1) & U64_MAX])]
    if 0 < nc < (1 << 63):
        nodes += [nc - 1, rng.int(0, nc - 1)]
    nodes = list(dict.fromkeys(nodes))

    def degrees():
        outs = []
        for node in nodes:
            try:
                outs.append(g.i(net_degree(t, net, node)))
            except Fail as f:
                outs += f.toks
        return outs
    row("SocialNetwork::degree", "A", [g.v(len(nodes))] + [g.i(i64(x)) for x in nodes], degrees,
        args=", ".join(str(x) for x in nodes))
    small = nc if nc < 64 else 64
    refusals = [(nc, 0, 1.0), (0, U64_MAX, 0.5), (U64_MAX, 3, 0.5), (1, 1, -0.0), (0, 1, NAN), (0, 1, INF),
                ((nc + 5) & U64_MAX, (nc + 2) & U64_MAX, NAN)]
    ops = [(0, max(small - 1, 0), 1.0), rng.choice(refusals), rng.choice(refusals)]
    if small > 0:
        a = rng.int(0, small - 1)
        ops += [(a, a, 2.5), (a, rng.int(0, small - 1), rng.choice([0.25, -1.5, SUB, MAX, -MAX, 1e-300]))]
    if sum(len(lst) for lst in net.edges) > 120:
        ops = ops[:2]                                       # a large network: its rows are long
    for a, b, w in ops:
        def add(a=a, b=b, w=w):
            c = net.copy()
            net_add_edge(t, c, a, b, w)
            return net_toks(c)

        def add_or_keep(a=a, b=b, w=w):
            try:
                return add()
            except Fail as f:
                return f.toks + net_toks(net)
        row("SocialNetwork::add_edge", "A", [g.i(i64(a)), g.i(i64(b)), g.f(w)], add_or_keep,
            args=f"{a}, {b}, {g.f(w).human}")
    text = net_to_json(net)
    row("SocialNetwork::to_json", "A", [], lambda: [g.s(text)])
    # Read back, unless it holds a usize of 2^63 or more (ADR-005 row 5: the documents below carry those).
    big = nc >= 1 << 63 or any(j >= 1 << 63 for lst in net.edges for j, _ in lst)
    other = rng.choice([text.replace(",", ", ").replace(":", ": "), f"[{nc},{text[text.index('['):-1]}]",
                        " \n" + text + "\t"])
    for doc in (text, other) if not big else ():
        raw = doc.encode()
        try:
            outs = net_toks(read_network(t, raw))
        except Refuse:
            outs = [g.err("Deserialize")]
        except Fail as f:
            outs = f.toks
        m.row("SocialNetwork::from_json", "A", [g.sb(raw)], outs,
              text=f"SocialNetwork::from_json({len(raw)} bytes of {lab}) -> {outs[0].human} [{label}]")
    # Equality: with a copy, and with one change in rotation: -0 for +0 (or back) in one weight, one weight or
    # neighbour changed, node_count changed.
    others = [net.copy()]
    entries = [(i, k) for i, lst in enumerate(net.edges) for k in range(len(lst))]
    changes = ["count"]
    if entries:
        i, k = entries[rng.int(0, len(entries) - 1)]
        j, w = net.edges[i][k]
        changes += ["zero", "weight", "neighbour"]
    c = net.copy()
    change = rng.choice(changes)
    if change == "count":
        c.node_count = (c.node_count + 1) & U64_MAX
    elif change == "zero":
        c.edges[i][k] = (j, -w if w == 0 else w)
    elif change == "weight":
        c.edges[i][k] = (j, math.nextafter(w, INF) if math.isfinite(w) else 0.0)
    else:
        c.edges[i][k] = ((j + 1) & U64_MAX, w)
    others.append(c)
    for o in others:
        m.row("SocialNetwork::eq", "A", tk + net_toks(o), [g.b(net_eq(net, o))],
              text=f"SocialNetwork::eq({lab}, {net_label(o)}) -> {int(net_eq(net, o))} [{label}]")


def net_build(t, n, ops):
    """`SocialNetwork::new(n)` then `add_edge` for each op, every result kept (bhava ignores them): the results'
    tokens (`i:0` for Ok), then the network."""
    net = net_new(n)
    outs = []
    for a, b, w in ops:
        try:
            net_add_edge(t, net, a, b, w)
            outs.append(g.i(0))
        except Fail as f:
            outs += f.toks
    return outs + net_toks(net), net


# ── network's seeded generators (M3b): Watts-Strogatz and Barabási-Albert, transcribed draw for draw (P10, P11) ──

GEN_SNIPPETS = (
    'if n < 4 { return Err(SanghaError::InvalidNetwork("need at least 4 nodes".into())); } '
    'if !k.is_multiple_of(2) || k == 0 { return Err(SanghaError::InvalidNetwork("k must be even and > 0".into())); } '
    'if k >= n { return Err(SanghaError::InvalidNetwork("k must be less than n".into())); } '
    'validate_unit(beta, "beta")?; let mut net = SocialNetwork::try_new(n)?;',
    "let half_k = k / 2; for i in 0..n { for j in 1..=half_k { net.add_edge(i, (i + j) % n, 1.0)?; } }",
    "if beta > 0.0 { let mut rng = Lcg::new(seed); for j in 1..=half_k { for i in 0..n { "
    "if rng.next_f64() >= beta { continue; }",
    "let old = (i + j) % n; if net.edges[i].len() >= n - 1 { continue;",
    "let new = loop { let candidate = rng.next_index(n); "
    "if candidate != i && !net.edges[i].iter().any(|&(nb, _)| nb == candidate) { break candidate; } }; "
    "net.edges[i].retain(|&(nb, _)| nb != old); net.edges[old].retain(|&(nb, _)| nb != i); "
    "net.add_edge(i, new, 1.0)?;",
    'if n < 2 { return Err(SanghaError::InvalidNetwork("need at least 2 nodes".into())); } '
    'if m < 1 { return Err(SanghaError::InvalidNetwork("m must be >= 1".into())); } '
    'if m >= n { return Err(SanghaError::InvalidNetwork("m must be less than n".into())); } '
    "let mut net = SocialNetwork::try_new(n)?; let mut rng = Lcg::new(seed);",
    "for i in 0..m { for j in (i + 1)..m { net.add_edge(i, j, 1.0)?; } }",
    "let stub_count = m .checked_mul(2) .and_then(|two_m| two_m.checked_mul(n)) "
    ".ok_or_else(|| allocation_failed(usize::MAX))?; stubs .try_reserve_exact(stub_count) "
    ".map_err(|_| allocation_failed(stub_count))?; for (i, neighbors) in net.edges.iter().enumerate().take(m) { "
    "stubs.extend(core::iter::repeat_n(i, neighbors.len())); }",
    "targets.clear(); if stubs.is_empty() { targets.push(0); } else { while targets.len() < m { "
    "let target = stubs[rng.next_index(stubs.len())]; if !targets.contains(&target) { targets.push(target); } } }",
    "for &target in &targets { net.add_edge(new_node, target, 1.0)?; stubs.push(new_node); stubs.push(target); }",
    "pub fn watts_strogatz(n: usize, k: usize, beta: f64) -> Result<SocialNetwork> { "
    "watts_strogatz_with_seed(n, k, beta, 42) }",
    "pub fn barabasi_albert(n: usize, m: usize) -> Result<SocialNetwork> { barabasi_albert_with_seed(n, m, 42) }",
    "fn try_new(n: usize) -> Result<Self> { Ok(Self { node_count: n, edges: try_filled_vec(Vec::new(), n)?, }) }",
)
ISIZE_MAX = (1 << 63) - 1


def net_try_new(t, n):
    """`try_new(n)`: `try_filled_vec`'s `try_reserve_exact(n)` of 24-byte `Vec`s. The rows hold sizes that fail on
    every machine (n · 24 past isize::MAX, a capacity overflow, or just under it, an allocation no allocator grants),
    and sizes that succeed on every machine; none between."""
    if n * 24 > ISIZE_MAX or n * 24 > (1 << 62):
        fail(error_message(t, "allocation", index=n))
    return net_new(n)


def gen_ws(t, n, k, beta, seed):
    if n < 4:
        fail("need at least 4 nodes", "InvalidNetwork")
    if k % 2 != 0 or k == 0:
        fail("k must be even and > 0", "InvalidNetwork")
    if k >= n:
        fail("k must be less than n", "InvalidNetwork")
    v_range(beta, "beta", unit_ok, "in [0, 1]", t)
    net = net_try_new(t, n)
    half = k // 2
    for i in range(n):
        for j in range(1, half + 1):
            net_add_edge(t, net, i, (i + j) % n, 1.0)
    if beta > 0.0:
        rng = Lcg(seed)
        for j in range(1, half + 1):
            for i in range(n):
                if rng.next_f64() >= beta:
                    continue
                old = (i + j) % n
                if len(net.edges[i]) >= n - 1:
                    continue
                while True:
                    cand = rng.next_index(n)
                    if cand != i and not any(nb == cand for nb, _ in net.edges[i]):
                        break
                net.edges[i] = [e for e in net.edges[i] if e[0] != old]
                net.edges[old] = [e for e in net.edges[old] if e[0] != i]
                net_add_edge(t, net, i, cand, 1.0)
    return net


def gen_ba(t, n, m, seed):
    if n < 2:
        fail("need at least 2 nodes", "InvalidNetwork")
    if m < 1:
        fail("m must be >= 1", "InvalidNetwork")
    if m >= n:
        fail("m must be less than n", "InvalidNetwork")
    net = net_try_new(t, n)
    rng = Lcg(seed)
    for i in range(m):
        for j in range(i + 1, m):
            net_add_edge(t, net, i, j, 1.0)
    stub_count = 2 * m * n
    if stub_count > M64:
        fail(error_message(t, "allocation", index=M64))
    if stub_count * 8 > ISIZE_MAX:
        fail(error_message(t, "allocation", index=stub_count))
    stubs = [i for i in range(m) for _ in net.edges[i]]
    for new in range(m, n):
        targets = []
        if not stubs:
            targets.append(0)
        else:
            while len(targets) < m:
                target = stubs[rng.next_index(len(stubs))]
                if target not in targets:
                    targets.append(target)
        for target in targets:
            net_add_edge(t, net, new, target, 1.0)
            stubs += [new, target]
    return net


def net_fingerprint(net):
    """1.1.0's test helper `fingerprint` (network.rs's tests): h ← (h ^ ((i << 32) | j)) · 1099511628211 (mod 2^64) from
    1469598103934665603, over every entry in order. Not textbook FNV-1a, though its comment says so (plan §5)."""
    h = 1469598103934665603
    for i, lst in enumerate(net.edges):
        for j, _ in lst:
            h = ((h ^ (((i << 32) & M64) | j)) * 1099511628211) & M64
    return h


def recorded_fingerprints():
    """1.1.0's `test_barabasi_albert_seeded_output_unchanged_from_1_0` table, read from the test text: (n, m, seed,
    edges, fingerprint), recorded from sangha 1.0.0."""
    text = rustsrc.text("network")
    body = text[text.index("fn test_barabasi_albert_seeded_output_unchanged_from_1_0"):]
    body = body[:body.index("for (n, m, seed, edges, fnv) in cases")]
    rows = re.findall(r"\((\d+), (\d+), (\d+), (\d+), (0x[0-9a-f_]+)(?:_u64)?\)", body)
    if len(rows) != 3:
        raise SystemExit(f"gen: network.rs's recorded fingerprints read as {rows}")
    return [tuple(int(x.replace("_", ""), 0) for x in r) for r in rows]


def gen_rows(m, t, fn, ins, compute, label):
    try:
        net = compute()
        outs = net_toks(net)
        text = f"{fn}({label}) -> {net_label(net)}"
    except Fail as f:
        outs = f.toks
        text = f"{fn}({label}) -> {g.human_list(outs)}"
    m.row(fn, "A", ins, outs, text=text)


def gen_fingerprint_row(m, t, fn, ins, compute, label, want=None):
    net = compute()
    edges, fp = net_edge_count(net), net_fingerprint(net)
    if want is not None and (edges, fp) != want:
        raise SystemExit(f"gen: {label} gives ({edges}, {fp:#x}), 1.1.0 recorded ({want[0]}, {want[1]:#x})")
    m.row(f"fingerprint({fn})", "A", ins, [g.i(edges), g.i(i64(fp))],
          text=f"fingerprint({fn}({label})) -> {edges} edges, {fp:#018x}")


def gen_generators(m, t):
    for snippet in GEN_SNIPPETS:
        rustsrc.require("network", snippet)
    rng = Rng(0x67656E73)                     # "gens"
    seeds = [0, 1, 7, 42, 123, 999, M64, 1 << 63, 0xDEADBEEF, 2 ** 32 + 1]
    huge = [M64, 1 << 63, 384307168202282326, 384307168202282325, 1 << 62]

    def ws_row(n, k, beta, seed=None):
        if seed is None:
            gen_rows(m, t, "watts_strogatz", [g.i(i64(n)), g.i(i64(k)), g.f(beta)],
                     lambda: gen_ws(t, n, k, beta, 42), f"{n}, {k}, {g.f(beta).human}")
        else:
            gen_rows(m, t, "watts_strogatz_with_seed", [g.i(i64(n)), g.i(i64(k)), g.f(beta), g.i(i64(seed))],
                     lambda: gen_ws(t, n, k, beta, seed), f"{n}, {k}, {g.f(beta).human}, {seed}")

    def ba_row(n, mm, seed=None):
        if seed is None:
            gen_rows(m, t, "barabasi_albert", [g.i(i64(n)), g.i(i64(mm))], lambda: gen_ba(t, n, mm, 42), f"{n}, {mm}")
        else:
            gen_rows(m, t, "barabasi_albert_with_seed", [g.i(i64(n)), g.i(i64(mm)), g.i(i64(seed))],
                     lambda: gen_ba(t, n, mm, seed), f"{n}, {mm}, {seed}")
    # Watts-Strogatz: the lattice shapes (saturated ones among them) at rewiring probabilities from the smallest
    # double to 1, two seeds each in rotation; 1.1.0's tests' calls; the refusals in their order.
    shapes = [(4, 2), (5, 2), (5, 4), (6, 2), (6, 4), (7, 6), (8, 6), (10, 4), (12, 6), (20, 4), (20, 8), (30, 6),
              (40, 2), (60, 10)]
    betas = [0.0, -0.0, SUB, 1e-300, 0.05, 0.1, 0.3, 0.5, math.nextafter(1.0, 0.0), 1.0]
    for n, k in shapes:
        for beta in betas:
            for _ in range(2 if beta > 0 else 1):
                seed = rng.choice(seeds)
                if n * k <= 300:
                    ws_row(n, k, beta, seed)
                else:                                   # a large network: its fingerprint
                    gen_fingerprint_row(m, t, "watts_strogatz_with_seed",
                                        [g.i(n), g.i(k), g.f(beta), g.i(i64(seed))],
                                        lambda n=n, k=k, beta=beta, seed=seed: gen_ws(t, n, k, beta, seed),
                                        f"{n}, {k}, {g.f(beta).human}, {seed}")
    ws_row(20, 4, 0.0)
    ws_row(20, 4, 0.3)
    ws_row(100, 4, 0.3)
    for args in ((20, 4, 0.3, 123), (20, 4, 0.5, 1), (20, 4, 0.5, 999), (5, 4, 1.0, 3)):
        ws_row(*args)
    for seed in range(20):
        ws_row(10, 4, 1.0, seed)
    for n in (0, 1, 2, 3):
        ws_row(n, 2, 0.0)
    for k in (0, 1, 3, 5, M64, M64 - 1, 10, 12):
        ws_row(10, k, 0.0, 7)
    for beta in (-0.1, 1.1, NAN, INF, -INF, -SUB, math.nextafter(1.0, 2.0), -1.0):
        ws_row(10, 4, beta, 7)
    for n in huge:
        ws_row(n, 2, 0.5, 42)
    ws_row(M64, M64 - 1, 0.5, 42)
    ws_row(M64, 2, NAN, 42)
    ws_row(3, 3, NAN, 42)
    ws_row(4, 4, NAN, 42)
    # Barabási-Albert: trees (m = 1), small cliques, three seeds each in rotation; 1.1.0's tests' calls; the refusals.
    for n, mm in ((2, 1), (3, 1), (3, 2), (5, 1), (5, 2), (5, 4), (10, 1), (10, 3), (20, 1), (20, 2), (30, 2), (30, 5),
                  (50, 3), (60, 1), (40, 6), (12, 11)):
        for _ in range(3):
            ba_row(n, mm, rng.choice(seeds))
    for args in ((20, 1, 42), (50, 3, 42), (30, 2, 123), (30, 2, 1), (30, 2, 999)):
        ba_row(*args)
    ba_row(20, 1)
    ba_row(50, 3)
    for n, mm in ((0, 1), (1, 1), (5, 0), (5, 5), (5, 7), (5, M64), (M64, 1), (M64, M64 - 1), (1 << 63, 3),
                  (384307168202282326, 2), (1 << 62, 1), (0, 0)):
        ba_row(n, mm, 42)
    # Fingerprints of the large networks: 1.1.0's three recorded Barabási-Albert networks (the generator must reproduce
    # them), the benchmarks' inputs, and networks to 10^4 nodes.
    for n, mm, seed, edges, fp in recorded_fingerprints():
        gen_fingerprint_row(m, t, "barabasi_albert_with_seed", [g.i(n), g.i(mm), g.i(seed)],
                            lambda n=n, mm=mm, seed=seed: gen_ba(t, n, mm, seed), f"{n}, {mm}, {seed}", (edges, fp))
    for n, mm, seed in ((100, 3, 42), (200, 3, 42), (500, 3, 42), (120, 3, 9), (1000, 1, 42), (2000, 10, 7),
                        (10000, 3, 42), (3000, 2, M64)):
        gen_fingerprint_row(m, t, "barabasi_albert_with_seed", [g.i(n), g.i(mm), g.i(i64(seed))],
                            lambda n=n, mm=mm, seed=seed: gen_ba(t, n, mm, seed), f"{n}, {mm}, {seed}")
    for n, k, beta, seed in ((1000, 10, 0.1, 42), (1000, 10, 0.3, 42), (200, 6, 1.0, 7), (100, 4, 0.3, 42),
                             (50, 4, 0.3, 42), (10000, 10, 0.3, 42), (10000, 10, 1.0, 1), (10000, 4, 0.1, 42),
                             (2000, 20, 0.5, 5), (100, 98, 1.0, 3), (500, 2, 1.0, 1 << 63)):
        gen_fingerprint_row(m, t, "watts_strogatz_with_seed", [g.i(n), g.i(k), g.f(beta), g.i(i64(seed))],
                            lambda n=n, k=k, beta=beta, seed=seed: gen_ws(t, n, k, beta, seed),
                            f"{n}, {k}, {g.f(beta).human}, {seed}")


# ── network's clustering and paths (M3c part 1) ──

PATH_SNIPPETS = (
    "const SMALL_NEIGHBORHOOD: usize = 16;",
    "let small = adjacency.len() <= SMALL_NEIGHBORHOOD; neighbors.clear(); neighbors.reserve(adjacency.len()); "
    "for &(j, _) in adjacency { if j >= n { return Err(node_out_of_bounds(j, n)); } "
    "if j != node && !(small && neighbors.contains(&j)) { neighbors.push(j); } } "
    "if !small { neighbors.sort_unstable(); neighbors.dedup(); } let k = neighbors.len(); if k < 2 { return Ok(0.0); } "
    "let possible = k as f64 * (k as f64 - 1.0) / 2.0;",
    "let (from, to) = if network.edges[a].len() <= network.edges[b].len() { (a, b) } else { (b, a) }; "
    "if network.edges[from].iter().any(|&(x, _)| x == to) { links += 1; }",
    "if k <= 64 { let mut seen = 0u64; for &(b, _) in &network.edges[a] { if let Ok(pos) = later.binary_search(&b) { "
    "seen |= 1 << pos; } } links += seen.count_ones() as usize; } else { linked.clear(); "
    "for &(b, _) in &network.edges[a] { if later.binary_search(&b).is_ok() { linked.push(b); } } "
    "if linked.len() > 1 { linked.sort_unstable(); linked.dedup(); } links += linked.len(); } } "
    "Ok(links as f64 / possible)",
    "if network.node_count == 0 { return Ok(0.0); } network.check_shape()?; let mut neighbors = Vec::new(); "
    "let mut linked = Vec::new(); let mut sum = 0.0; for i in 0..network.node_count { "
    "sum += local_clustering(network, i, &mut neighbors, &mut linked)?; } Ok(sum / network.node_count as f64)",
    "if source >= n || target >= n { return Err(node_out_of_bounds(source.max(target), n)); } network.check_shape()?; "
    "if source == target { return Ok(Some(vec![source])); }",
    "if *slot != UNREACHED { continue; } *slot = current; if neighbor == target {",
    "let n = network.node_count; if n < 2 { return Ok(0.0); } network.check_shape()?;",
    "for &d in dist.iter().skip(source + 1).filter(|&&d| d != UNREACHED) { total_dist += d as u128; pair_count += 1; }",
    "if pair_count == 0 { Ok(0.0) } else { Ok(total_dist as f64 / pair_count as f64) }",
)


def net_local_clustering(t, net, node):
    """`local_clustering`, both paths, the coefficient as 1.1.0 computes it."""
    n = net.node_count
    adj = net.edges[node]
    small = len(adj) <= 16
    nb = []
    for j, _ in adj:
        if j >= n:
            net_oob(t, j, n)
        if j != node and not (small and j in nb):
            nb.append(j)
    if not small:
        nb = sorted(set(nb))
    k = len(nb)
    if k < 2:
        return 0.0
    possible = float(k) * (float(k) - 1.0) / 2.0
    links = 0
    if small:
        for ia, a in enumerate(nb):
            for b in nb[ia + 1:]:
                fr, to = (a, b) if len(net.edges[a]) <= len(net.edges[b]) else (b, a)
                if any(x == to for x, _ in net.edges[fr]):
                    links += 1
        return float(links) / possible
    for ia, a in enumerate(nb):
        later = nb[ia + 1:]
        if k <= 64:
            seen = 0
            for b, _ in net.edges[a]:
                if b in later:
                    seen |= 1 << later.index(b)
            links += bin(seen).count("1")
        else:
            links += len(sorted(set(b for b, _ in net.edges[a] if b in later)))
    return float(links) / possible


def net_clustering(t, net, node):
    if node >= net.node_count:
        net_oob(t, node, net.node_count)
    net_check_shape(t, net)
    return net_local_clustering(t, net, node)


def net_average_clustering(t, net):
    if net.node_count == 0:
        return 0.0
    net_check_shape(t, net)
    total = 0.0
    for i in range(net.node_count):
        total += net_local_clustering(t, net, i)
    return total / float(net.node_count)


def net_bfs_order(t, net, source):
    """Breadth-first from source, each list in order: (parent, dist) of the reached nodes; Fail at the first neighbour
    out of bounds the search reaches."""
    from collections import deque
    n = net.node_count
    dist = {source: 0}
    queue = deque([source])
    while queue:
        cur = queue.popleft()
        for nb, _ in net.edges[cur]:
            if nb >= n:
                net_oob(t, nb, n)
            if nb not in dist:
                dist[nb] = dist[cur] + 1
                queue.append(nb)
    return dist


def net_shortest_path(t, net, s, tg):
    from collections import deque
    n = net.node_count
    if s >= n or tg >= n:
        net_oob(t, max(s, tg), n)
    net_check_shape(t, net)
    if s == tg:
        return [s]
    parent = {s: s}
    queue = deque([s])
    while queue:
        cur = queue.popleft()
        for nb, _ in net.edges[cur]:
            if nb >= n:
                net_oob(t, nb, n)
            if nb in parent:
                continue
            parent[nb] = cur
            if nb == tg:
                path = [tg]
                while path[-1] != s:
                    path.append(parent[path[-1]])
                return path[::-1]
            queue.append(nb)
    return None


def net_average_path_length(t, net):
    n = net.node_count
    if n < 2:
        return 0.0
    net_check_shape(t, net)
    total = pairs = 0
    for s in range(n):
        dist = net_bfs_order(t, net, s)
        for v in range(s + 1, n):
            if v in dist:
                total += dist[v]
                pairs += 1
    return 0.0 if pairs == 0 else float(total) / float(pairs)


BETWEENNESS_SNIPPETS = (
    "if node >= n { return Err(node_out_of_bounds(node, n)); } network.check_shape()?; if n < 3 { return Ok(0.0); }",
    "for &v in &order { dist[v] = UNREACHED; sigma[v] = 0.0; delta[v] = 0.0; predecessors[v].clear(); } order.clear(); "
    "dist[s] = 0; sigma[s] = 1.0; queue.push_back(s);",
    "if *slot == UNREACHED { *slot = next; queue.push_back(neighbor); } "
    "if *slot == next && predecessors[neighbor].last() != Some(&current) { sigma[neighbor] += sigma[current]; "
    "predecessors[neighbor].push(current); }",
    "for &w in order.iter().rev() { let coefficient = (1.0 + delta[w]) / sigma[w]; for &pred in &predecessors[w] { "
    "delta[pred] += sigma[pred] * coefficient; } } centrality += delta[node];",
    "let norm = (n - 1) as f64 * (n - 2) as f64;",
    'finite_result(centrality / norm, "betweenness centrality")',
)


def net_betweenness(t, net, node):
    """`betweenness_centrality`: Brandes as 1.1.0 transcribes it, every f64 operation in its order."""
    from collections import deque
    n = net.node_count
    if node >= n:
        net_oob(t, node, n)
    net_check_shape(t, net)
    if n < 3:
        return 0.0
    dist = [None] * n
    sigma = [0.0] * n
    delta = [0.0] * n
    preds = [[] for _ in range(n)]
    order = []
    centrality = 0.0
    for s in range(n):
        if s == node:
            continue
        for v in order:
            dist[v], sigma[v], delta[v], preds[v] = None, 0.0, 0.0, []
        order = []
        dist[s], sigma[s] = 0, 1.0
        queue = deque([s])
        while queue:
            cur = queue.popleft()
            order.append(cur)
            nxt = dist[cur] + 1
            for nb, _ in net.edges[cur]:
                if nb >= n:
                    net_oob(t, nb, n)
                if dist[nb] is None:
                    dist[nb] = nxt
                    queue.append(nb)
                if dist[nb] == nxt and (not preds[nb] or preds[nb][-1] != cur):
                    sigma[nb] += sigma[cur]
                    preds[nb].append(cur)
        for w in reversed(order):
            coef = (1.0 + delta[w]) / sigma[w]
            for pred in preds[w]:
                delta[pred] += sigma[pred] * coef
        centrality += delta[node]
    norm = float(n - 1) * float(n - 2)
    return finite_result(centrality / norm, "betweenness centrality", t)


def paths_outs(t, net, kind, queries):
    """The outputs of one clustering or path row: per query its value or refusal."""
    outs = []
    for q in queries:
        try:
            if kind == "clustering_coefficient":
                outs.append(g.f(net_clustering(t, net, q)))
            elif kind == "betweenness_centrality":
                outs.append(g.f(net_betweenness(t, net, q)))
            elif kind == "shortest_path":
                p = net_shortest_path(t, net, q[0], q[1])
                outs += [g.NONE] if p is None else [g.v(len(p))] + [g.i(x) for x in p]
            elif kind == "average_clustering_coefficient":
                outs.append(g.f(net_average_clustering(t, net)))
            else:
                outs.append(g.f(net_average_path_length(t, net)))
        except Fail as f:
            outs += f.toks
    return outs


PATH_CLASS = {"clustering_coefficient": "B", "average_clustering_coefficient": "B", "shortest_path": "A",
              "average_path_length": "B", "betweenness_centrality": "B"}


def paths_queries(net, rng):
    """Nodes to cluster and pairs to join: every node of a small network, else the first, the last, a few at random
    and past the end; pairs among them, a node with itself, usize::MAX."""
    nc = net.node_count
    if nc == 0 or nc >= 1 << 63:
        nodes = [0, U64_MAX]
    elif nc <= 8:
        nodes = list(range(nc)) + [nc]
    else:
        nodes = sorted(set([0, nc - 1] + [rng.int(0, nc - 1) for _ in range(5)])) + [nc]
    inside = [x for x in nodes if x < nc] or [0]
    pairs = [(inside[0], inside[-1]), (inside[-1], inside[0]), (inside[0], inside[0])]
    for _ in range(3):
        pairs.append((rng.choice(inside), rng.choice(inside)))
    pairs.append((inside[0], (nc + 1) & U64_MAX))
    pairs.append((U64_MAX, inside[0]))
    return nodes, list(dict.fromkeys(pairs))


def paths_rows(m, t, net, rng, label):
    tk = net_toks(net)
    lab = net_label(net)
    nodes, pairs = paths_queries(net, rng)
    for kind, ins, queries in (
            ("clustering_coefficient", [g.v(len(nodes))] + [g.i(i64(x)) for x in nodes], nodes),
            ("average_clustering_coefficient", [], [None]),
            ("shortest_path", [g.v(len(pairs))] + [g.i(i64(x)) for p in pairs for x in p], pairs),
            ("average_path_length", [], [None]),
            ("betweenness_centrality", [g.v(len(nodes))] + [g.i(i64(x)) for x in nodes], nodes)):
        outs = paths_outs(t, net, kind, queries)
        m.row(kind, PATH_CLASS[kind], tk + ins, outs,
              text=f"{kind}({lab}, {len(queries)} queries) -> [{len(outs)} tokens] [{label}]")


def clustering_nets(t):
    """1.1.0's clustering tests' networks, hubs either side of the small path's 16 and the mask's 64, one-way links
    among a hub's neighbours (the paths test different directions), and the paths tests' networks."""
    out = []

    def build(label, n, edges):
        net = net_new(n)
        for a, b, w in edges:
            net_add_edge(t, net, a, b, w)
        out.append((label, net))
        return net
    ring = [(0, i, 1.0) for i in range(1, 101)]
    for i in range(1, 101):
        nxt = 1 if i == 100 else i + 1
        ring += [(i, nxt, 1.0), (i, nxt, 1.0)]
    build("test_clustering_large_neighborhood_with_parallel_edges", 101, ring)
    build("test_clustering_small_and_large_paths_agree, 20", 21,
          [(0, i, 1.0) for i in range(1, 21)] + [(i, i + 1, 1.0) for i in range(1, 21, 2)])
    build("test_clustering_small_and_large_paths_agree, 12", 13,
          [(0, i, 1.0) for i in range(1, 13)] + [(i, i + 1, 1.0) for i in range(1, 13, 2) for _ in range(2)])
    for k in (15, 16, 17, 63, 64, 65, 66):
        edges = [(0, i, 0.5) for i in range(1, k + 1)] + [(i, i + 3, 1.0) for i in range(1, k - 2, 2)]
        edges += [(0, 1, 0.5), (0, 0, 1.0), (2, 5, 1.0)]
        net = build(f"hub of {k}", k + 1, edges)
        one_way = net.copy()
        for i in range(1, k - 4, 4):
            one_way.edges[i].append((i + 4, 1.0))
            one_way.edges[i + 2] = [e for e in one_way.edges[i + 2] if e[0] != i + 5]
        out.append((f"hub of {k}, one-way links", one_way))
    build("test_average_path_length_line", 4, [(0, 1, 1.0), (1, 2, 1.0), (2, 3, 1.0)])
    build("test_average_path_length_disconnected", 4, [(0, 1, 1.0), (2, 3, 1.0)])
    build("test_shortest_path_takes_shortcut", 6, [(i, (i + 1) % 6, 1.0) for i in range(6)])
    build("two triangles and an isolate", 7, [(0, 1, 1.0), (1, 2, 1.0), (2, 0, 1.0), (3, 4, 1.0), (4, 5, 1.0),
                                               (5, 3, 1.0)])
    build("grid 4x4", 16, [(r * 4 + c, r * 4 + c + 1, 1.0) for r in range(4) for c in range(3)] +
          [(r * 4 + c, r * 4 + c + 4, 1.0) for r in range(3) for c in range(4)])
    return out


def gen_paths(m, t, nets, rng):
    for snippet in PATH_SNIPPETS + BETWEENNESS_SNIPPETS:
        rustsrc.require("network", snippet)
    chosen = [(label, net) for label, net in nets if not label.startswith("seeded")]
    seeded = [(label, net) for label, net in nets if label.startswith("seeded")]
    chosen += seeded[::3]
    chosen += clustering_nets(t)
    for label, net in chosen:
        paths_rows(m, t, net, rng, label)
    # Generated networks, named by their generator's arguments: the benchmarks' inputs and 1.1.0's tests' calls, then
    # larger ones (hubs past 64 neighbours, a 10^4-node network's paths).
    specs = [
        ("watts_strogatz_with_seed", (50, 4, 0.0, 42), ["clustering_coefficient"], [0, 1, 25, 49]),
        ("watts_strogatz_with_seed", (20, 4, 0.0, 42), ["average_clustering_coefficient", "average_path_length"], None),
        ("watts_strogatz_with_seed", (50, 4, 0.3, 42), ["average_path_length", "average_clustering_coefficient"], None),
        ("watts_strogatz_with_seed", (100, 4, 0.3, 42), ["shortest_path"], [(0, 50), (50, 0), (3, 97), (99, 1)]),
        ("watts_strogatz_with_seed", (1000, 10, 0.1, 42), ["average_clustering_coefficient", "average_path_length"],
         None),
        ("watts_strogatz_with_seed", (300, 70, 0.2, 5), ["average_clustering_coefficient", "clustering_coefficient"],
         [0, 150, 299]),
        ("watts_strogatz_with_seed", (100, 98, 1.0, 3), ["average_clustering_coefficient", "average_path_length"],
         None),
        ("barabasi_albert_with_seed", (500, 3, 42), ["average_clustering_coefficient", "clustering_coefficient"],
         [0, 1, 2, 3, 4, 250, 499]),
        ("barabasi_albert_with_seed", (120, 3, 9), ["average_clustering_coefficient"], None),
        ("barabasi_albert_with_seed", (100, 3, 42), ["average_path_length"], None),
        ("barabasi_albert_with_seed", (20, 1, 42), ["shortest_path"], [(0, v) for v in range(1, 20)]),
        ("barabasi_albert_with_seed", (1000, 1, 42), ["average_path_length", "average_clustering_coefficient"], None),
        ("barabasi_albert_with_seed", (2000, 10, 7), ["average_clustering_coefficient", "clustering_coefficient"],
         [0, 1, 2, 10, 1999]),
        ("barabasi_albert_with_seed", (10000, 3, 42), ["shortest_path"], [(0, 9999), (9999, 5000), (17, 4242)]),
        # Betweenness (M3c part 2): the benchmark's input, 1.1.0's tests' generators, a lattice, hubs and leaves.
        ("watts_strogatz_with_seed", (50, 4, 0.3, 42), ["betweenness_centrality"], [0, 1, 17, 25, 49]),
        ("watts_strogatz_with_seed", (20, 4, 0.0, 42), ["betweenness_centrality"], [0, 7]),
        ("watts_strogatz_with_seed", (200, 6, 0.1, 7), ["betweenness_centrality"], [0, 199]),
        ("barabasi_albert_with_seed", (100, 3, 42), ["betweenness_centrality"], [0, 1, 2, 3, 50, 99]),
        ("barabasi_albert_with_seed", (60, 1, 5), ["betweenness_centrality"], [0, 1, 30, 59]),
        ("barabasi_albert_with_seed", (120, 3, 9), ["betweenness_centrality"], [0, 119]),
    ]
    for gen_fn, args, kinds, queries in specs:
        net = gen_ws(t, *args) if gen_fn.startswith("watts") else gen_ba(t, *args)
        arg_toks = [g.i(args[0]), g.i(args[1])] + ([g.f(args[2]), g.i(args[3])] if gen_fn.startswith("watts")
                                                   else [g.i(args[2])])
        for kind in kinds:
            if kind in ("clustering_coefficient", "betweenness_centrality"):
                q, ins = queries, [g.v(len(queries))] + [g.i(x) for x in queries]
            elif kind == "shortest_path":
                q, ins = queries, [g.v(len(queries))] + [g.i(x) for p in queries for x in p]
            else:
                q, ins = [None], []
            outs = paths_outs(t, net, kind, q)
            m.row(f"{kind}({gen_fn})", PATH_CLASS[kind], arg_toks + ins, outs,
                  text=f"{kind}({gen_fn}{args}, {len(q)} queries) -> {g.human_list(outs[:12])}")


def gen_network():
    m = g.Module("network")
    t = dict(error_templates())
    for snippet in NET_SNIPPETS:
        rustsrc.require("network", snippet)
    t["shape"] = NET_SHAPE
    rng = Rng(0x6E657477)                     # "netw"
    for n in (0, 1, 2, 3, 5, 10, 64, 100):
        m.row("SocialNetwork::new", "A", [g.i(n)], net_toks(net_new(n)), text=f"SocialNetwork::new({n})")
    nets = []

    def built(label, n, edges):
        net = net_new(n)
        for a, b, w in edges:
            net_add_edge(t, net, a, b, w)
        nets.append((label, net))
        return net

    def complete(n):
        return [(i, j, 1.0) for i in range(n) for j in range(i + 1, n)]
    # 1.1.0's tests' networks.
    built("empty 10", 10, [])
    built("empty 0", 0, [])
    built("single", 1, [])
    built("test_add_edge", 5, [(0, 1, 1.0)])
    built("test_degree_distribution", 4, [(0, 1, 1.0), (0, 2, 1.0)])
    built("test_network_serde_roundtrip", 3, [(0, 1, 0.5), (2, 2, -1.5)])
    built("test_self_loop_edge_count", 3, [(0, 0, 1.0), (0, 1, 1.0)])
    for n in range(2, 8):
        built(f"complete {n}", n, complete(n))
    built("star", 6, [(0, i, 1.0) for i in range(1, 6)])
    built("path", 5, [(i, i + 1, 1.0) for i in range(4)])
    built("ring", 6, [(i, (i + 1) % 6, 1.0) for i in range(6)])
    built("noisy triangle", 4, [(0, 1, 1.0), (0, 2, 1.0), (1, 2, 1.0), (0, 3, 1.0), (0, 0, 1.0), (0, 1, 1.0),
                                (1, 2, 1.0)])
    finite = [x for x in SPECIAL if math.isfinite(x)]
    built("special weights", len(finite) + 1, [(i, i + 1, w) for i, w in enumerate(finite)])
    built("hub of 100", 101, [(0, i, 1.0) for i in range(1, 101)])
    # Malformed by hand (1.1.0's public fields), each a shape, bound or weight refusal, and their order.
    hand = [
        ("too few lists", Net(3, [[(1, 1.0)], [(0, 1.0)]])),
        ("too many lists", Net(2, [[], [], []])),
        ("lists for no nodes", Net(0, [[]])),
        ("usize::MAX nodes", Net(U64_MAX, [[(1, 1.0)], [(0, 1.0)]])),
        ("2^63 nodes", Net(1 << 63, [])),
        ("dangling n", Net(3, [[(1, 1.0)], [(0, 1.0), (3, 1.0)], []])),
        ("dangling usize::MAX", Net(2, [[(U64_MAX, 0.5)], []])),
        ("dangling 2^63", Net(2, [[], [(1 << 63, 0.5)]])),
        ("NaN weight", Net(3, [[(1, 1.0)], [(0, NAN)], []])),
        ("inf weight", Net(2, [[(1, INF)], [(0, 1.0)]])),
        ("-inf then dangling", Net(3, [[(1, -INF)], [(9, 1.0)], []])),
        ("dangling then NaN", Net(3, [[(9, NAN)], [(0, NAN)], []])),
        ("one-way", Net(3, [[(1, 1.0), (2, 2.0)], [], []])),
        ("self-loops only", Net(3, [[(0, 1.0)], [(1, 1.0), (1, 1.0)], [(2, 1.0)]])),
    ]
    nets += hand
    # Seeded networks: n up to 40, edges added through add_edge (self-loops and parallel edges among them), and a
    # fifth hand-edited after (a raw push, or node_count changed).
    weights = [1.0, 0.5, -1.5, 0.25, 0.0, -0.0, 2.0, 1e-300, MAX, SUB, 0.1]
    for k in range(120):
        n = rng.int(0, 24)
        ops = []
        for _ in range(rng.int(0, 2 * n)):
            a = rng.int(0, n - 1)
            b = a if rng.int(0, 9) == 0 else rng.int(0, n - 1)
            w = rng.choice(weights) if rng.int(0, 3) else rng.binade(-20, 20) * (1 if rng.int(0, 1) else -1)
            ops.append((a, b, w))
        net = built(f"seeded {k}", n, ops) if n else built(f"seeded {k}", 0, [])
        if rng.int(0, 4) == 0:
            c = net.copy()
            if rng.int(0, 1) and c.edges:
                c.edges[rng.int(0, len(c.edges) - 1)].append((rng.int(0, n + 2), rng.choice([1.0, NAN, INF])))
            else:
                c.node_count = rng.choice([n + 1, max(n - 1, 0), U64_MAX])
            nets.append((f"seeded {k}, edited", c))
    for label, net in nets:
        net_rows(m, t, net, rng, label)
    # new + add_edge sequences, every result kept: bhava's shape (`SocialNetwork::new(edges.len())`, then add_edge for
    # each entry with i <= j, its errors ignored), and sequences of valid and refused ops.
    seqs = []
    for k in range(40):
        n = rng.int(0, 12)
        edges = [[(rng.int(0, n + 1), rng.choice([0.5, 1.0, -0.25, NAN, 0.0])) for _ in range(rng.int(0, 4))]
                 for _ in range(n)]
        seqs.append((f"bhava {k}", n, [(i, j, w) for i, lst in enumerate(edges) for j, w in lst if i <= j]))
    seqs.append(("bhava doc", 3, [(0, 1, 1.0), (0, 2, 1.0), (1, 2, 1.0)]))
    for k in range(40):
        n = rng.int(0, 20)
        ops = [(rng.choice([rng.int(0, n), U64_MAX, n + 3]) if rng.int(0, 5) == 0 else rng.int(0, max(n - 1, 0)),
                rng.int(0, max(n - 1, 0)), rng.choice([1.0, 0.5, NAN, -INF, -0.0, 3.0]))
               for _ in range(rng.int(0, 30))]
        seqs.append((f"sequence {k}", n, ops))
    for label, n, ops in seqs:
        outs, net = net_build(t, n, ops)
        ins = [g.i(n), g.v(len(ops))] + [x for a, b, w in ops for x in (g.i(i64(a)), g.i(i64(b)), g.f(w))]
        m.row("SocialNetwork::add_edge*", "A", ins, outs,
              text=f"SocialNetwork::new({n}) + {len(ops)} add_edge -> {net_label(net)} [{label}]")
    # Documents: the forms serde accepts, what serde_json refuses, the validation's refusals, the order of
    # validation and trailing text (`end()` after `Deserialize`), and Rust's usizes past 2^63 (ADR-005 row 5).
    ok = '{"node_count":1,"edges":[[[0,1.0]]]}'
    docs = [
        '{"node_count":0,"edges":[]}', ' {"node_count":0,"edges":[]} ', '{"edges":[],"node_count":0}',
        '[0,[]]', '[1,[[]]]', '[2,[[[1,0.5]],[[0,0.5]]]]', ' [ 2 , [ [ [ 1 , 0.5 ] ] , [ ] ] ] ',
        '{"node_count":1,"edges":[[]],"extra":1}', '{"node_count":1,"x":{"y":[[[]]],"z":"]"},"edges":[[]]}',
        '{"node_count":1}', '{"edges":[]}', '{}', '[]', '[1]', '[1,[[]],2]', '[1,[[]]]x',
        '{"node_count":1,"edges":[[]],"node_count":1}', '{"node_count":-1,"edges":[]}',
        '{"node_count":1.0,"edges":[[]]}', '{"node_count":1e0,"edges":[[]]}', '{"node_count":"1","edges":[[]]}',
        '{"node_count":null,"edges":[]}', '{"node_count":1,"edges":null}', '{"node_count":1,"edges":{}}',
        '{"node_count":1,"edges":[{}]}', '{"node_count":1,"edges":[[[0]]]}', '{"node_count":1,"edges":[[[0,1,2]]]}',
        '{"node_count":1,"edges":[[{"0":1}]]}', '{"node_count":1,"edges":[[[0,null]]]}',
        '{"node_count":1,"edges":[[[0,"1"]]]}', '{"node_count":1,"edges":[[[-0,1]]]}',
        '{"node_count":1,"edges":[[[0.0,1]]]}', '{"node_count":1,"edges":[[[0,1e400]]]}',
        '{"node_count":1,"edges":[[[0,-1e400]]]}', '{"node_count":1,"edges":[[[0,1e-400]]]}',
        '{"node_count":1,"edges":[[[0,18446744073709551616]]]}', '{"node_count":1,"edges":[[[0,-0]]]}',
        '{"node_count":1,"edges":[[[0,-9223372036854775809]]]}', '{"node_count":1,"edges":[[[0,4.9e-324]]]}',
        '{"node_count":3,"edges":[[],[]]}', '{"node_count":2,"edges":[[[5,1.0]],[]]}',
        '{"node_count":2,"edges":[[],[],[]]}', '{"node_count":2,"edges":[[[1,1.0]],[[2,1.0]]]}',
        '{"node_count":3,"edges":[[],[]]} x', '{"node_count":3,"edges":[[],[]]}}', '{"node_count":3,"edges":[]} {',
        '{"node_count":2,"edges":[[[5,1.0]],[]]}]', '{"node_count":3,"edges":[]}\x00',
        '{"node_count":0,"edges":[]} x', '{"node_count":0,"edges":[]}}', '{"node_count":0,"edges":[]}\n\t\r ',
        '{"node_count":0,"edges":[]}\x00', '{"node_count":0,"edges":[]', '', '   ', 'null', '3', '"x"', 'true',
        '{"node_count":0,"edges":[],"x":tru}', '{"node_count":0,"edges":[],}', '{"node_count":0,"edges":[1,]}',
        '{"node_count":0 "edges":[]}', "{'node_count':0,'edges':[]}", '{"node_count":0,"edges":[]}\xc3\xa9',
        ok, ok + ok, ok[:-1] + ',"s":"]}\\"]"}', ok[:-1] + ',"s":"\\u0041\\n"}', ok[:-1] + ',"s":"\\ud800"}',
        ok[:-1] + ',"s":"\\ud83d\\ude00"}', ok[:-1] + ',"s":"\\x"}', ok[:-1] + ',"s":"a\tb"}',
        '{"node_count":0,"edges":[],"x":' + "[" * 200 + "]" * 200 + "}",
        '{"node_count":0,"edges":[],"x":' + "[" * 120 + "]" * 120 + "}",
        '{"node_count":9223372036854775807,"edges":[]}', '{"node_count":9223372036854775808,"edges":[]}',
        '{"node_count":18446744073709551615,"edges":[]}', '{"node_count":18446744073709551616,"edges":[]}',
        '{"node_count":1,"edges":[[[18446744073709551615,1.0]]]}',
        '{"node_count":1,"edges":[[[9223372036854775808,1]]]}', '{"node_count":1,"edges":[[[9223372036854775807,1]]]}',
    ]
    for d in docs:
        raw = d.encode("latin-1") if any(0x80 <= ord(c) <= 0xFF for c in d) else d.encode()
        try:
            outs = net_toks(read_network(t, raw))
        except Refuse:
            outs = [g.err("Deserialize")]
        except Fail as f:
            outs = f.toks
        m.row("SocialNetwork::from_json", "A", [g.sb(raw)], outs)
    gen_generators(m, t)
    gen_paths(m, t, nets, Rng(0x70617468))       # "path"
    return m


# ── collective (rust-old/src/collective.rs, M4a part 1): the voting ──

COL_SNIPPETS = (
    "#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)] #[non_exhaustive] pub struct RankedBallot { "
    "pub ranking: Vec<usize>, }",
    "#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)] #[non_exhaustive] pub struct VoteResult { "
    "pub winner: Option<usize>, pub scores: Vec<f64>, }",
    'if ballot.ranking.len() != candidate_count { return Err(SanghaError::ComputationError(format!( '
    '"ballot length {} != candidate_count {candidate_count}", ballot.ranking.len() ))); }',
    'if c >= candidate_count { return Err(SanghaError::ComputationError(format!( '
    '"candidate index {c} out of bounds for {candidate_count} candidates" ))); } if seen[c] { '
    'return Err(SanghaError::ComputationError(format!( "duplicate candidate index {c} in ballot" ))); }',
    'if votes.is_empty() { return Err(SanghaError::ComputationError("no votes cast".into())); } '
    'if candidate_count == 0 { return Err(SanghaError::ComputationError( "candidate_count must be > 0".into(), )); } '
    "let mut scores = try_filled_vec(0.0, candidate_count)?; for &v in votes { if v >= candidate_count { "
    'return Err(SanghaError::ComputationError(format!( "vote index {v} out of bounds for {candidate_count} candidates" '
    "))); } scores[v] += 1.0; } let max_score = scores.iter().cloned().fold(f64::NEG_INFINITY, f64::max); "
    "let winners: Vec<usize> = scores .iter() .enumerate() .filter(|&(_, &s)| (s - max_score).abs() < f64::EPSILON) "
    ".map(|(i, _)| i) .collect();",
    'pub fn borda_count(ballots: &[RankedBallot], candidate_count: usize) -> Result<VoteResult> { '
    'if ballots.is_empty() { return Err(SanghaError::ComputationError("no ballots cast".into())); } '
    'if candidate_count == 0 { return Err(SanghaError::ComputationError( "candidate_count must be > 0".into(), )); }',
    'pub fn condorcet_winner(ballots: &[RankedBallot], candidate_count: usize) -> Result<Option<usize>> { '
    'if ballots.is_empty() { return Err(SanghaError::ComputationError("no ballots cast".into())); } '
    'if candidate_count == 0 { return Err(SanghaError::ComputationError( "candidate_count must be > 0".into(), )); }',
    "for ballot in ballots { validate_ballot(ballot, candidate_count)?; } let mut scores = try_filled_vec(0.0, "
    "candidate_count)?; let n = candidate_count as f64; for ballot in ballots { for (rank, &candidate) in "
    "ballot.ranking.iter().enumerate() { scores[candidate] += n - 1.0 - rank as f64; } } "
    "let max_score = scores.iter().cloned().fold(f64::NEG_INFINITY, f64::max); let winners: Vec<usize> = scores "
    ".iter() .enumerate() .filter(|&(_, &s)| (s - max_score).abs() < f64::EPSILON) .map(|(i, _)| i) .collect();",
    "for ballot in ballots { validate_ballot(ballot, n)?; } if n == 1 { return Ok(Some(0)); }",
    "let cells = n .checked_mul(n) .ok_or_else(|| allocation_failed(usize::MAX))?; "
    "let mut pairwise = try_filled_vec(0usize, cells)?;",
    ".all(|(j, &wins)| j == w || wins * 2 > total_voters)",
    "let yes_count = votes.iter().filter(|&&v| v).count(); Ok(yes_count * 2 > votes.len())",
    # M4a part 2: the wisdom of crowds and the jury theorem.
    'pub fn wisdom_of_crowds(estimates: &[f64], method: AggregationMethod) -> Result<f64> { if estimates.is_empty() { '
    'return Err(SanghaError::ComputationError( "no estimates provided".into(), )); } for (i, &e) in '
    'estimates.iter().enumerate() { validate_finite_at(e, "estimates", i)?; }',
    "let n = estimates.len(); match method { AggregationMethod::Mean => Ok(mean(estimates)), AggregationMethod::Median "
    "=> { let mut values = estimates.to_vec(); let (lower, &mut upper, _) = values.select_nth_unstable_by(n / 2, "
    "f64::total_cmp); if n % 2 == 1 { Ok(upper) } else { let below = "
    "lower.iter().copied().fold(f64::NEG_INFINITY, f64::max); Ok(below.midpoint(upper)) } }",
    "AggregationMethod::TrimmedMean => { let trim = n / 10; if trim == 0 { return Ok(mean(estimates)); } let mut "
    "values = estimates.to_vec(); values.select_nth_unstable_by(trim, f64::total_cmp); let rest = &mut "
    "values[trim..]; let keep = rest.len() - trim; rest.select_nth_unstable_by(keep, f64::total_cmp); "
    "Ok(mean(&rest[..keep])) }",
    'pub fn jury_theorem(p: f64, jury_size: usize) -> Result<f64> { validate_finite(p, "p")?; if p <= 0.5 || p >= 1.0 '
    '{ return Err(SanghaError::ComputationError( "p must be in (0.5, 1.0) for the jury theorem to hold".into(), )); } '
    'if jury_size == 0 { return Err(SanghaError::ComputationError( "jury_size must be > 0".into(), )); }',
    "let n = jury_size; let threshold = n / 2 + 1; let mut ln_fact = Vec::new(); ln_fact "
    ".try_reserve_exact(n.saturating_add(1)) .map_err(|_| SanghaError::ComputationError(format!(\"jury_size {n} is "
    "too large\")))?; ln_fact.push(0.0_f64); let mut acc = 0.0; for i in 1..=n { acc += ln(i as f64); "
    "ln_fact.push(acc); } let ln_p = ln(p); let ln_q = ln(1.0 - p); let mut prob = 0.0; for k in threshold..=n { "
    "let ln_binom = ln_fact[n] - ln_fact[k] - ln_fact[n - k]; let ln_term = ln_binom + k as f64 * ln_p + (n - k) as "
    "f64 * ln_q; prob += exp(ln_term); } Ok(prob.min(1.0))",
)


def col_try_filled(t, n, elem):
    """`try_filled_vec(x, n)` of `elem`-byte values: refused (ComputationError) when n · elem passes isize::MAX, a
    capacity overflow; the rows hold no size between that and what any machine grants."""
    if n * elem > ISIZE_MAX:
        fail(error_message(t, "allocation", index=n))


def col_validate_ballot(ranking, cc):
    if len(ranking) != cc:
        fail(f"ballot length {len(ranking)} != candidate_count {cc}")
    seen = set()
    for c in ranking:
        if c >= cc:
            fail(f"candidate index {c} out of bounds for {cc} candidates")
        if c in seen:
            fail(f"duplicate candidate index {c} in ballot")
        seen.add(c)


def col_winner(scores):
    top = -INF
    for s in scores:
        top = rmax(top, s)
    winners = [i for i, s in enumerate(scores) if abs(s - top) < 2.0 ** -52]
    return winners[0] if len(winners) == 1 else None


def col_plurality(t, votes, cc):
    if not votes:
        fail("no votes cast")
    if cc == 0:
        fail("candidate_count must be > 0")
    col_try_filled(t, cc, 8)
    scores = [0.0] * cc
    for v in votes:
        if v >= cc:
            fail(f"vote index {v} out of bounds for {cc} candidates")
        scores[v] += 1.0
    return col_winner(scores), scores


def col_borda(t, ballots, cc):
    if not ballots:
        fail("no ballots cast")
    if cc == 0:
        fail("candidate_count must be > 0")
    for b in ballots:
        col_validate_ballot(b, cc)
    col_try_filled(t, cc, 8)
    scores = [0.0] * cc
    n = float(cc)
    for b in ballots:
        for rank, c in enumerate(b):
            scores[c] += n - 1.0 - float(rank)
    return col_winner(scores), scores


def col_condorcet(t, ballots, cc):
    if not ballots:
        fail("no ballots cast")
    if cc == 0:
        fail("candidate_count must be > 0")
    for b in ballots:
        col_validate_ballot(b, cc)
    if cc == 1:
        return 0
    if cc * cc > M64:
        fail(error_message(t, "allocation", index=M64))
    col_try_filled(t, cc * cc, 8)
    pair = [[0] * cc for _ in range(cc)]
    for b in ballots:
        for pa, a in enumerate(b):
            for x in b[pa + 1:]:
                pair[a][x] += 1
    for w in range(cc):
        if all(j == w or pair[w][j] * 2 > len(ballots) for j in range(cc)):
            return w
    return None


def col_majority(votes):
    if not votes:
        fail("no votes cast")
    return sum(1 for v in votes if v) * 2 > len(votes)


def col_result_toks(winner, scores):
    return [g.NONE if winner is None else g.i(i64(winner)), g.v(len(scores))] + [g.f(x) for x in scores]


def ballots_toks(ballots):
    out = [g.v(len(ballots))]
    for b in ballots:
        out += [g.v(len(b))] + [g.i(i64(x)) for x in b]
    return out


def ballot_doc(b):
    return '{"ranking":[' + ",".join(str(x) for x in b) + "]}"


def vote_doc(winner, scores):
    return ('{"winner":' + ("null" if winner is None else str(winner)) + ',"scores":[' +
            ",".join(json_f64(x) for x in scores) + "]}")


def read_ballot(raw):
    got = read_struct(serde_parse(raw), ["ranking"])
    if not is_seq(got["ranking"]):
        raise Refuse()
    return [read_usize_node(x) for x in got["ranking"]]


def read_vote_result(raw):
    got = read_struct(serde_parse(raw), ["winner", "scores"], optional=("winner",))
    w = got["winner"]
    winner = None if w is None else read_usize_node(w)
    if not is_seq(got["scores"]):
        raise Refuse()
    return winner, [read_f64_node(x) for x in got["scores"]]


def aggregation_variants():
    """AggregationMethod's variants, read from collective.rs (a unit enum with serde's derive), in declaration
    order."""
    body = rustsrc.require("collective", "#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)] "
                                         "#[non_exhaustive] pub enum AggregationMethod { Mean, Median, TrimmedMean, }")
    return re.findall(r"\b([A-Z][A-Za-z]+),", body.split("{", 1)[1])


def col_wisdom(t, xs, method):
    """`wisdom_of_crowds`: method 0 (Mean), 1 (Median) or 2 (TrimmedMean), in variant order. The median and the
    trimmed mean on the estimates in total order; the trimmed mean sums what it keeps ascending (P12a)."""
    import functools
    if not xs:
        fail("no estimates provided")
    for k, x in enumerate(xs):
        v_range_at(x, "estimates", k, math.isfinite, "finite", t)
    n = len(xs)
    if method == 0:
        return mean(xs)
    s = sorted(xs, key=functools.cmp_to_key(total_cmp))
    if method == 1:
        upper = s[n // 2]
        if n % 2 == 1:
            return upper
        below = -INF
        for x in s[:n // 2]:
            below = rmax(below, x)
        return midpoint(below, upper)
    trim = n // 10
    if trim == 0:
        return mean(xs)
    return mean(s[trim:n - trim])


def col_jury(t, p, n):
    """`jury_theorem(p, n)`, n a usize: the checks, the log-factorials' reservation (refused when (n + 1) · 8 passes
    isize::MAX, a capacity overflow; the rows hold no size between that and what any machine grants), then the
    log-space sum with MPFR's ln and exp."""
    v_finite(p, "p", t)
    if p <= 0.5 or p >= 1.0:
        fail("p must be in (0.5, 1.0) for the jury theorem to hold")
    if n == 0:
        fail("jury_size must be > 0")
    if min(n + 1, M64) * 8 > ISIZE_MAX:
        fail(f"jury_size {n} is too large")
    ln_fact = [0.0]
    acc = 0.0
    for i in range(1, n + 1):
        acc = acc + mpfr.ln(float(i))
        ln_fact.append(acc)
    ln_p = mpfr.ln(p)
    ln_q = mpfr.ln(1.0 - p)
    prob = 0.0
    for k in range(n // 2 + 1, n + 1):
        ln_binom = ln_fact[n] - ln_fact[k] - ln_fact[n - k]
        ln_term = ln_binom + float(k) * ln_p + float(n - k) * ln_q
        prob = prob + mpfr.exp(ln_term)
    return rmin(prob, 1.0)


def gen_collective():
    m = g.Module("collective")
    t = dict(error_templates())
    for snippet in COL_SNIPPETS:
        rustsrc.require("collective", snippet)
    rng = Rng(0x766F7465)                     # "vote"

    def row(fn, cls, ins, compute, text):
        try:
            outs = compute()
        except Fail as f:
            outs = f.toks
        m.row(fn, cls, ins, outs, text=f"{text} -> {g.human_list(outs[:14])}")

    def perm(n):
        p = list(range(n))
        for k in range(n - 1, 0, -1):
            j = rng.int(0, k)
            p[k], p[j] = p[j], p[k]
        return p
    # plurality_vote: 1.1.0's tests' calls, ties of every width, a vote out of bounds at each position and as
    # usize::MAX, no votes, no candidates, candidate counts no machine can allocate, then seeded ballots.
    plur = [([0, 0, 1, 0, 2], 3), ([0, 1, 0, 1], 2), ([2], 3), ([], 3), ([5], 3), ([0], 0), ([0], M64),
            ([0, 1, 2], 3), ([0, 0, 1, 1, 2, 2], 3), ([3, 3, 3], 4), ([], 0), ([0, 7, M64], 3), ([0, M64], 3),
            ([0], 1 << 63), ([1], (1 << 60) + 1), ([0] * 50, 1), ([1, 0], 2), ([9], 10)]
    for k in range(60):
        cc = rng.int(1, 12)
        n = rng.int(1, 40)
        votes = [rng.int(0, cc - 1) for _ in range(n)]
        if rng.int(0, 7) == 0:
            votes[rng.int(0, n - 1)] = rng.choice([cc, cc + 3, M64])
        plur.append((votes, cc))
    for votes, cc in plur:
        row("plurality_vote", "A", [g.v(len(votes))] + [g.i(i64(v)) for v in votes] + [g.i(i64(cc))],
            lambda votes=votes, cc=cc: col_result_toks(*col_plurality(t, votes, cc)),
            f"plurality_vote({len(votes)} votes, {cc})")
    # Ballots for Borda and Condorcet: 1.1.0's tests', the benchmarks' inputs, cycles, pairwise ties, invalid ballots
    # of each kind at each position, then seeded profiles.
    sets = [([[0, 1, 2], [1, 0, 2], [0, 2, 1]], 3), ([[0, 1], [1, 0]], 2), ([[0, 1, 2], [1, 2, 0], [2, 0, 1]], 3),
            ([[0]], 1), ([[3]], 1), ([[0, 0, 1]], 3), ([[1, 1, 2]], 3), ([[0, 1]], 3), ([], 3), ([[]], 0),
            ([[0]], M64), ([[0, 1, 2], [2, 1, 0], [2, 1, 0]], 3), ([[0, 1, 2], [0, 2, 1], [1, 0, 2]], 3),
            ([[i % 5, (i + 1) % 5, (i + 2) % 5, (i + 3) % 5, (i + 4) % 5] for i in range(50)], 5),
            ([[(i + k) % 10 for k in range(10)] for i in range(50)], 10),
            ([[0, 1, 2], [2, 5, 0], [1, 1, 0]], 3), ([[0, 1, 2], [0, 1, M64]], 3), ([[0, 1, 2], [0, 1]], 3),
            ([[0, 1], [0, 1], [1, 0]], 2), ([[1, 0], [1, 0], [0, 1], [0, 1]], 2)]
    for k in range(80):
        cc = rng.int(1, 8)
        nb = rng.int(1, 15)
        ballots = [perm(cc) for _ in range(nb)]
        flaw = rng.int(0, 9)
        if flaw == 0:
            ballots[rng.int(0, nb - 1)] = perm(cc)[:-1] if cc > 1 else []
        elif flaw == 1:
            b = ballots[rng.int(0, nb - 1)]
            b[rng.int(0, cc - 1)] = rng.choice([cc, cc + 7, M64])
        elif flaw == 2 and cc > 1:
            b = ballots[rng.int(0, nb - 1)]
            b[0] = b[1]
        sets.append((ballots, cc))
    for ballots, cc in sets:
        ins = ballots_toks(ballots) + [g.i(i64(cc))]
        label = f"{len(ballots)} ballots, {cc}"
        row("borda_count", "A", ins, lambda b=ballots, cc=cc: col_result_toks(*col_borda(t, b, cc)),
            f"borda_count({label})")

        def condorcet(b=ballots, cc=cc):
            w = col_condorcet(t, b, cc)
            return [g.NONE if w is None else g.i(w)]
        row("condorcet_winner", "A", ins, condorcet, f"condorcet_winner({label})")
    # majority_rule: 1.1.0's tests' calls, then seeded.
    maj = [[1, 1, 0], [0, 0, 1], [1, 0], [], [1], [0], [1, 1], [1, 0, 1, 0, 1]]
    for k in range(30):
        maj.append([rng.int(0, 1) for _ in range(rng.int(1, 20))])
    for votes in maj:
        row("majority_rule", "A", [g.v(len(votes))] + [g.i(v) for v in votes],
            lambda v=votes: [g.b(col_majority(v))], f"majority_rule({votes})")
    # The types: new copies its vector; the JSON written and read back, and documents in every form.
    for b in ([2, 0, 1], [], [0], [M64, 1 << 63, 5]):
        m.row("RankedBallot::new", "A", [g.v(len(b))] + [g.i(i64(x)) for x in b], [g.v(len(b))] +
              [g.i(i64(x)) for x in b], text=f"RankedBallot::new({b})")
        if all(x < 1 << 63 for x in b):
            m.row("RankedBallot::to_json", "A", [g.v(len(b))] + [g.i(x) for x in b], [g.s(ballot_doc(b))])
    for w, sc in ((1, [3.0, 5.0, 2.0]), (None, [2.0, 2.0]), (0, []), (None, []), (4, [-0.0, SUB, MAX, NAN, INF]),
                  (2, [0.1, 1e300, -1.5])):
        toks = col_result_toks(w, sc)
        m.row("VoteResult::new", "A", toks, toks, text=f"VoteResult::new({w}, {len(sc)} scores)")
        m.row("VoteResult::to_json", "A", toks, [g.s(vote_doc(w, sc))])
    docs = ['{"ranking":[2,0,1]}', ' [[3,1,2]] ', '{"ranking":[]}', '{"ranking":[1,-1]}', '{"ranking":[1.0]}',
            '{"ranking":[9223372036854775808]}', '{"ranking":[9223372036854775807]}', '{}', '[]', '{"ranking":null}',
            '{"ranking":[0],"ranking":[1]}', '{"x":1,"ranking":[0]}', '{"ranking":[0]} x', '[[0],1]', '"x"']
    for d in docs:
        raw = d.encode()
        try:
            b = read_ballot(raw)
            outs = [g.v(len(b))] + [g.i(i64(x)) for x in b]
        except Refuse:
            outs = [g.err("Deserialize")]
        m.row("RankedBallot::from_json", "A", [g.sb(raw)], outs)
    vdocs = ['{"winner":1,"scores":[3.0,5.0,2.0]}', '{"winner":null,"scores":[2.0,2.0]}', '[null,[1,-0.5e1]]',
             '{"scores":[],"winner":0}', '{"winner":0,"scores":[null]}', '{"scores":[]}', '{"winner":1.5,"scores":[]}',
             '{"winner":-1,"scores":[]}', '{"winner":9223372036854775808,"scores":[]}', '{"winner":0,"scores":{}}',
             '{"winner":null,"scores":[]} x', '{"winner":0,"scores":[1e400]}', '{"winner":0,"scores":[-0,1e-400]}',
             '{"winner":0,"scores":[1],"x":[{}]}', '[1,[2],3]', '{"scores":[1.5]}', '{"scores":[],"x":7}',
             '{"winner":2}', '{}', '[[1.5]]', '{"scores":[2],"winner":null}']
    for d in vdocs:
        raw = d.encode()
        try:
            outs = col_result_toks(*read_vote_result(raw))
        except Refuse:
            outs = [g.err("Deserialize")]
        m.row("VoteResult::from_json", "A", [g.sb(raw)], outs)
    gen_wisdom_jury(m, t, row)
    return m


def gen_wisdom_jury(m, t, row):
    """M4a part 2's rows: AggregationMethod's JSON, wisdom_of_crowds and jury_theorem."""
    variants = aggregation_variants()
    rng = Rng(0x7769736A)                     # "wisj"
    E = lambda k: g.e("AggregationMethod", variants[k])   # noqa: E731
    for k in range(len(variants)):
        m.row("AggregationMethod::to_json", "A", [E(k)], [g.s(json_str(variants[k]))])
    docs = [json_str(v) for v in variants] + ['{"%s":null}' % v for v in variants]
    docs += ['"mean"', '"MEDIAN"', '"Trimmed"', '"TrimmedMean "', ' "Median" ', "0", "2", "null", "[]", "{}",
             '{"Mean":0}', '{"Mean":null,"Median":null}', '"\\u004dean"', '"Median', '"Mean"x', '["Mean"]',
             '{"TrimmedMean":[]}']
    for d in docs:
        try:
            outs = [E(read_unit_variant(serde_parse(d.encode()), variants))]
        except Refuse:
            outs = [g.err("Deserialize")]
        m.row("AggregationMethod::from_json", "A", [g.s(d)], outs)
    # wisdom_of_crowds: 1.1.0's tests' inputs (its sorted-reference test's xorshift crowds among them), bhava's calls,
    # the benchmark's crowd, non-finite estimates at each place, signed zeros, sums that overflow, subnormals, every
    # size across the trim's steps, ties, then seeded crowds of every scale.
    crowds = [[10.0, 20.0, 30.0], [10.0, 30.0, 20.0], [10.0, 20.0, 30.0, 40.0], [], [1.0, NAN],
              [7.0, -3.0, 12.0, 1.0, 5.0, 9.0], [7.0, -3.0, 12.0, 1.0, 5.0], [MAX, MAX], [42.0],
              [1000.0] + [float(x) for x in range(2, 20)] + [-1000.0],
              [42.0, 45.0, 38.0, 50.0, 40.0],
              [float((x * 7919) % 1001) * 0.37 for x in range(1001)]]
    x = 0x9E3779B97F4A7C15
    for n in (1, 2, 9, 10, 11, 19, 20, 21, 100, 101):
        est = []
        for _ in range(n):
            x ^= (x << 13) & M64
            x ^= x >> 7
            x ^= (x << 17) & M64
            est.append(float(x % 10000) / 7.0 - 500.0)
        crowds.append(est)
    for v in SPECIAL:
        if not math.isfinite(v):
            crowds += [[v], [1.0, v], [v, 2.0, 3.0], [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, v]]
    crowds += [[-0.0], [0.0], [-0.0, -0.0], [0.0, -0.0], [-0.0, 0.0], [-0.0, 0.0, -0.0, 0.0], [0.0, 0.0, -0.0, -0.0],
               [-0.0] * 10, [-0.0] * 9 + [0.0], [0.0] + [-0.0] * 10 + [0.0], [-0.0, 1.0, -1.0, 0.0],
               [MAX, MAX, MAX], [MAX, -MAX], [-MAX, -MAX], [-MAX, MAX, MAX, MAX], [MAX] * 20, [MAX] * 19 + [-MAX],
               [HI, HI], [HI, MAX], [-HI, -MAX], [MAX, HI, 1.0, -HI], [SUB, SUB], [SUB, -SUB], [SUB, 0.0, -SUB, -0.0],
               [TINY, SUB], [SUB] * 21, [1e308, 1e308, -1e308, 1e308], [0.1] * 30, [0.1, 0.2, 0.3] * 7,
               [1.0, 1e16, -1e16] * 4]
    for n in range(1, 42):
        crowds.append([float(rng.int(-50, 50)) for _ in range(n)])
    for _ in range(40):
        crowds.append([float(rng.int(0, 3)) for _ in range(rng.int(1, 40))])
    for _ in range(60):
        crowds.append([(rng.unit() - 0.5) * 2000.0 for _ in range(rng.int(1, 120))])
    for _ in range(30):
        sign = lambda: -1.0 if rng.int(0, 1) else 1.0   # noqa: E731
        crowds.append([sign() * rng.binade(-1074, 1023) for _ in range(rng.int(2, 40))])
    crowds += [[rng.unit() for _ in range(2000)], [float(k) for k in range(1, 101)], [float(-k) for k in range(250)]]
    for xs in crowds:
        for k in range(len(variants)):
            row("wisdom_of_crowds", "B", slice_ins(xs, [E(k)]), lambda xs=xs, k=k: [g.f(col_wisdom(t, xs, k))],
                f"wisdom_of_crowds({len(xs)} estimates, {variants[k]})")
    # jury_theorem: 1.1.0's tests' and the benchmark's calls, every check's edges (p at 0.5, 1 and their neighbours,
    # the special values, no jurors, usizes no machine can allocate), a grid of p by size, then seeded calls.
    calls = [(0.9, 101), (0.7, 1), (0.6, 3), (0.5, 10), (0.3, 10), (1.0, 10), (0.7, 0), (0.7, 4), (0.6, 5),
             (0.6, 11), (0.6, 101), (0.7, 101)]
    calls += [(0.55, n) for n in range(1, 60, 2)]
    for v in SPECIAL + [0.5000000000000001, 0.49999999999999994, 0.9999999999999999, 1.0000000000000002]:
        calls += [(v, 1), (v, 4), (v, 0)]
    calls += [(0.7, M64), (0.7, M64 - 1), (0.7, 1 << 63), (0.7, (1 << 60) - 1), (0.7, 1 << 62), (NAN, M64),
              (0.5, M64), (0.6, (1 << 60) + 5)]
    grid_p = [0.5000000000000001, 0.501, 0.51, 0.55, 0.6, 2.0 / 3.0, 0.7, 0.75, 0.9, 0.99, 0.999999,
              0.9999999999999999]
    for p in grid_p:
        calls += [(p, n) for n in list(range(1, 26)) + [50, 51, 99, 100, 101, 500, 1000, 1001]]
    calls += [(0.5000000000000001, 5000), (0.55, 5000), (0.999, 5000), (0.51, 2001)]
    for _ in range(80):
        calls.append((0.5 + rng.unit() * 0.5, rng.int(1, 300)))
    for p, n in calls:
        row("jury_theorem", "C", [g.f(p), g.i(i64(n))], lambda p=p, n=n: [g.f(col_jury(t, p, n))],
            f"jury_theorem({p!r}, {n})")


# ── coordination (rust-old/src/coordination.rs, M4b part 1): the public goods game and the auctions ──

COORD_SNIPPETS = (
    "#[derive(Debug, Clone, PartialEq, Serialize)] #[non_exhaustive] pub struct PublicGoodsGame { pub player_count: "
    "usize, pub multiplier: f64, pub endowment: f64, }",
    "#[derive(Deserialize)] struct Raw { player_count: usize, multiplier: f64, endowment: f64, } let raw = "
    "Raw::deserialize(deserializer)?; PublicGoodsGame::new(raw.player_count, raw.multiplier, raw.endowment) "
    ".map_err(serde::de::Error::custom)",
    'pub fn new(player_count: usize, multiplier: f64, endowment: f64) -> Result<Self> { if player_count == 0 { '
    'return Err(SanghaError::ComputationError( "player_count must be > 0".into(), )); } validate_finite(multiplier, '
    '"multiplier")?; if multiplier <= 1.0 { return Err(SanghaError::ComputationError( "multiplier must be > 1.0 for '
    'a social dilemma".into(), )); } validate_positive(endowment, "endowment")?;',
    "#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)] #[non_exhaustive] pub struct PublicGoodsOutcome { pub "
    "payoffs: Vec<f64>, pub total_contribution: f64, }",
    "#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)] #[non_exhaustive] pub enum AuctionType { "
    "FirstPrice, SecondPrice, }",
    "#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)] #[non_exhaustive] pub struct AuctionResult { pub "
    "winner: usize, pub price: f64, }",
    'game.validate()?; if contributions.len() != game.player_count { return Err(SanghaError::ComputationError(format!( '
    '"contributions length {} != player_count {}", contributions.len(), game.player_count ))); } let n = '
    'game.player_count as f64; let mut total = 0.0; for (i, &c) in contributions.iter().enumerate() { '
    'validate_non_negative_at(c, "contributions", i)?; if c > game.endowment * (1.0 + 1e-9) + 1e-15 { return '
    'Err(SanghaError::ComputationError(format!( "contributions[{i}] = {c} exceeds endowment {}", game.endowment ))); } '
    'total += c; } let public_share = finite_result(game.multiplier * total / n, "public share")?; let payoffs: '
    'Vec<f64> = contributions .iter() .map(|&c| (game.endowment - c) + public_share) .collect(); '
    'Ok(PublicGoodsOutcome::new(payoffs, total))',
    "game.validate()?; let mpcr = game.multiplier / game.player_count as f64; if mpcr >= 1.0 { "
    "try_filled_vec(game.endowment, game.player_count) } else { try_filled_vec(0.0, game.player_count) }",
    "game.validate()?; try_filled_vec(game.endowment, game.player_count)",
    'if bids.is_empty() { return Err(SanghaError::ComputationError("no bids provided".into())); } for (i, &b) in '
    'bids.iter().enumerate() { validate_non_negative_at(b, "bids", i)?; } let mut winner = 0; let mut highest = '
    'bids[0]; let mut second_highest = 0.0_f64; for (i, &b) in bids.iter().enumerate().skip(1) { if b > highest { '
    'second_highest = highest; highest = b; winner = i; } else if b > second_highest { second_highest = b; } } let '
    'price = match auction_type { AuctionType::FirstPrice => highest, AuctionType::SecondPrice => second_highest, };',
    'validate_finite(actual_welfare, "actual_welfare")?; validate_positive(optimal_welfare, "optimal_welfare")?; '
    'Ok((actual_welfare / optimal_welfare).clamp(0.0, 1.0))',
)


def auction_variants():
    """AuctionType's variants, read from coordination.rs, in declaration order."""
    body = rustsrc.require("coordination", COORD_SNIPPETS[4])
    return re.findall(r"\b([A-Z][A-Za-z]+),", body.split("{", 1)[1])


def pgg_check(t, pc, m, e):
    """PublicGoodsGame::new's (and validate's) checks, in order."""
    if pc == 0:
        fail("player_count must be > 0")
    v_finite(m, "multiplier", t)
    if m <= 1.0:
        fail("multiplier must be > 1.0 for a social dilemma")
    v_positive(e, "endowment", t)


def coord_try_filled(t, n):
    """`try_filled_vec(x, n)` of f64s: refused when n · 8 passes isize::MAX (a capacity overflow); the rows hold no
    count between 1,000 and that, which only a machine's allocator would refuse."""
    if n * 8 > ISIZE_MAX:
        fail(error_message(t, "allocation", index=n))


def coord_round(t, pc, m, e, cs):
    """public_goods_round: the game, the length, each contribution (its range, then the excess), the share, the
    payoffs; Σc from +0 in order."""
    pgg_check(t, pc, m, e)
    if len(cs) != pc:
        fail(f"contributions length {len(cs)} != player_count {pc}")
    total = 0.0
    for i, c in enumerate(cs):
        v_range_at(c, "contributions", i, lambda v: 0.0 <= v < INF, "non-negative", t)
        if c > e * (1.0 + 1e-9) + 1e-15:
            fail(f"contributions[{i}] = {rust_display(c)} exceeds endowment {rust_display(e)}")
        total = total + c
    share = finite_result(m * total / float(pc), "public share", t)
    return [(e - c) + share for c in cs], total


def coord_free_rider(t, pc, m, e):
    pgg_check(t, pc, m, e)
    each = e if m / float(pc) >= 1.0 else 0.0
    coord_try_filled(t, pc)
    return [each] * pc


def coord_optimum(t, pc, m, e):
    pgg_check(t, pc, m, e)
    coord_try_filled(t, pc)
    return [e] * pc


def coord_auction(t, bids, kind):
    """sealed_bid_auction: (winner, price); kind 0 FirstPrice, 1 SecondPrice."""
    if not bids:
        fail("no bids provided")
    for i, b in enumerate(bids):
        v_range_at(b, "bids", i, lambda v: 0.0 <= v < INF, "non-negative", t)
    winner, highest, second = 0, bids[0], 0.0
    for i in range(1, len(bids)):
        b = bids[i]
        if b > highest:
            second, highest, winner = highest, b, i
        elif b > second:
            second = b
    return winner, (highest if kind == 0 else second)


def coord_efficiency(t, a, o):
    v_finite(a, "actual_welfare", t)
    v_positive(o, "optimal_welfare", t)
    return rclamp(a / o, 0.0, 1.0)


def game_toks(pc, m, e):
    return [g.i(i64(pc)), g.f(m), g.f(e)]


def game_doc(pc, m, e):
    return '{"player_count":' + str(pc) + ',"multiplier":' + json_f64(m) + ',"endowment":' + json_f64(e) + "}"


def outcome_toks(pay, total):
    return [g.v(len(pay))] + [g.f(x) for x in pay] + [g.f(total)]


def outcome_doc(pay, total):
    return '{"payoffs":[' + ",".join(json_f64(x) for x in pay) + '],"total_contribution":' + json_f64(total) + "}"


def read_game(t, raw):
    """PublicGoodsGame's Deserialize under serde_json's `from_str`: `Raw` by serde's derive, then `new` (its error
    through `Error::custom`), then `end()`."""
    end = serde_value_end(raw)
    got = read_struct(serde_parse(raw[:end]), ["player_count", "multiplier", "endowment"])
    pc = read_usize_node(got["player_count"])
    m = read_f64_node(got["multiplier"])
    e = read_f64_node(got["endowment"])
    pgg_check(t, pc, m, e)
    if raw[end:].strip(b" \t\n\r"):
        raise Refuse()
    return pc, m, e


def read_outcome(raw):
    got = read_struct(serde_parse(raw), ["payoffs", "total_contribution"])
    if not is_seq(got["payoffs"]):
        raise Refuse()
    return [read_f64_node(x) for x in got["payoffs"]], read_f64_node(got["total_contribution"])


def read_auction_result(raw):
    got = read_struct(serde_parse(raw), ["winner", "price"])
    return read_usize_node(got["winner"]), read_f64_node(got["price"])


def gen_coordination():
    m = g.Module("coordination")
    t = error_templates()
    for snippet in COORD_SNIPPETS:
        rustsrc.require("coordination", snippet)
    kinds = auction_variants()
    E = lambda k: g.e("AuctionType", kinds[k])   # noqa: E731
    rng = Rng(0x636F6F72)                     # "coor"

    def row(fn, cls, ins, compute, text):
        try:
            outs = compute()
        except Fail as f:
            outs = f.toks
        m.row(fn, cls, ins, outs, text=f"{text} -> {g.human_list(outs[:12])}")
    # PublicGoodsGame: each check's edges, alone and with the later ones failing too (the order), usize counts.
    nxt1 = 1.0000000000000002
    games = [(4, 2.0, 10.0), (3, 0.5, 10.0), (3, 1.0, 10.0), (0, 2.0, 10.0), (3, 5.0, 10.0), (3, 3.0, 10.0),
             (5, 1.5, 20.0), (100, 2.0, 10.0), (1, nxt1, SUB), (M64, 2.0, 1.0), (1 << 63, 2.0, 1.0), (0, NAN, -1.0),
             (3, NAN, 0.0), (3, 1.0, -1.0), (2, MAX, MAX), (3, 2.0, 0.0), (3, 2.0, -0.0), (7, INF, 1.0)]
    for x in SPECIAL + [nxt1, 0.9999999999999999, 2.0, 5.0]:
        games += [(3, x, 10.0), (3, 2.0, x)]
    for pc, mu, en in games:
        row("PublicGoodsGame::new", "A", game_toks(pc, mu, en),
            lambda pc=pc, mu=mu, en=en: pgg_check(t, pc, mu, en) or game_toks(pc, mu, en),
            f"PublicGoodsGame::new({pc}, {mu!r}, {en!r})")
        row("PublicGoodsGame::validate", "A", game_toks(pc, mu, en), lambda pc=pc, mu=mu, en=en:
            pgg_check(t, pc, mu, en) or [], f"PublicGoodsGame::validate({pc}, {mu!r}, {en!r})")
    for pc, mu, en in [(3, 2.0, 10.0), (M64, 2.5, 0.1), (1, NAN, INF), (0, -0.0, 1e300), (100, nxt1, SUB)]:
        m.row("PublicGoodsGame::to_json", "A", game_toks(pc, mu, en), [g.s(game_doc(pc, mu, en))])
    docs = ['{"player_count":3,"multiplier":2.0,"endowment":10.0}', ' [4, 2.5, 1e1] ',
            '{"player_count":3,"multiplier":0.5,"endowment":10.0}', '{"player_count":0,"multiplier":2.0,"endowment":1}',
            '{"player_count":0,"multiplier":2.0,"endowment":1} x', '{"player_count":1,"multiplier":2.0,"endowment":1} x',
            '{"player_count":1,"multiplier":2.0}', '{"player_count":1,"multiplier":2.0,"endowment":-0.0}',
            '{"player_count":9223372036854775808,"multiplier":2.0,"endowment":1.0}',
            '{"player_count":18446744073709551615,"multiplier":2.0,"endowment":1.0}',
            '{"player_count":9223372036854775807,"multiplier":2.0,"endowment":1.0}',
            '{"player_count":-1,"multiplier":2.0,"endowment":1.0}', '{"player_count":2.0,"multiplier":2,"endowment":1}',
            '{"player_count":2,"multiplier":null,"endowment":1}', '{"player_count":2,"multiplier":1e400,"endowment":1}',
            '{"x":[1,{}],"endowment":3,"multiplier":1.25,"player_count":2}', '[1,1.5]', '[1,1.5,2,3]', '{}', '[]',
            '{"player_count":1,"multiplier":1,"endowment":1} [', '{"player_count":1,"multiplier":1.0,"endowment":1',
            '{"player_count":2,"player_count":2,"multiplier":2,"endowment":1}', '"x"', 'null']
    for d in docs:
        raw = d.encode()
        try:
            outs = game_toks(*read_game(t, raw))
        except Refuse:
            outs = [g.err("Deserialize")]
        except Fail as f:
            outs = f.toks
        m.row("PublicGoodsGame::from_json", "A", [g.sb(raw)], outs)
    # public_goods_round: 1.1.0's tests' calls, the benchmark's, each refusal at each place, the tolerance's edge
    # (endowment · (1 + 1e-9) + 1e-15 accepted, the next double refused), signed zeros, a share that overflows, edited
    # games, then seeded rounds.
    lim = 10.0 * (1.0 + 1e-9) + 1e-15
    above = struct.unpack("<d", struct.pack("<Q", bits(lim) + 1))[0]
    rounds = [((4, 2.0, 10.0), [10.0] * 4), ((4, 2.0, 10.0), [0.0, 10.0, 10.0, 10.0]), ((3, 2.0, 10.0), [0.0] * 3),
              ((3, 2.0, 10.0), [5.0, 5.0]), ((3, 2.0, 10.0), [-1.0, 5.0, 5.0]), ((3, 2.0, 10.0), [11.0, 5.0, 5.0]),
              ((100, 2.0, 10.0), [float(i % 11) for i in range(100)]), ((3, 2.0, 10.0), [lim, 0.0, 0.0]),
              ((3, 2.0, 10.0), [0.0, above, 0.0]), ((3, 2.0, 10.0), [1.0, 10.5, NAN]), ((3, 2.0, 10.0), [-0.0] * 3),
              ((2, MAX, MAX), [MAX, MAX]), ((2, 2.0, MAX), [MAX, MAX]), ((3, 0.5, 10.0), [1.0] * 3),
              ((3, 2.0, 10.0), []), ((0, 2.0, 10.0), []), ((M64, 2.0, 1.0), [1.0] * 3), ((1, 2.0, 1e-300), [1e-300]),
              ((2, 1.5, SUB), [SUB, 0.0]), ((2, 1.5, 1.0), [SUB, 1.0]), ((3, 2.0, 0.1), [0.1, 0.2, 0.3])]
    for x in SPECIAL:
        rounds += [((3, 2.0, 10.0), [x, 1.0, 1.0]), ((3, 2.0, 10.0), [1.0, 1.0, x])]
    for _ in range(80):
        pc = rng.int(1, 30)
        mu = 1.0 + rng.unit() * 4.0
        en = rng.unit() * 100.0 + 1e-3
        cs = [rng.unit() * en for _ in range(pc)]
        pick = rng.int(0, 9)
        if pick == 0:
            cs[rng.int(0, pc - 1)] = en * 1.5
        elif pick == 1:
            cs[rng.int(0, pc - 1)] = en
        rounds.append(((pc, mu, en), cs))
    for (pc, mu, en), cs in rounds:
        def play(pc=pc, mu=mu, en=en, cs=cs):
            pay, total = coord_round(t, pc, mu, en, cs)
            return outcome_toks(pay, total)
        row("public_goods_round", "B", game_toks(pc, mu, en) + slice_ins(cs), play,
            f"public_goods_round(({pc}, {mu!r}, {en!r}), {len(cs)} contributions)")
    # The equilibria: either side of MPCR = 1 (a multiplier one ulp each way of the count), counts to 1,000 and past
    # isize::MAX's words, edited games.
    eqs = [(4, 2.0, 10.0), (3, 5.0, 10.0), (3, 3.0, 10.0), (5, 1.5, 20.0), (1, nxt1, 7.5), (2, 2.0, SUB),
           (2, 1.9999999999999998, 1.0), (2, 2.0000000000000004, 1.0), (1000, 999.9999999999999, 1.0),
           (1000, 1000.0, 3.0), (M64, 2.0, 1.0), (1 << 63, 2.0, 1.0), ((1 << 60) + 1, 2.0, 1.0), (1 << 61, 5e18, 1.0),
           (3, 0.5, 10.0), (0, 2.0, 1.0), (3, 2.0, NAN), (7, MAX, MAX), (10, 10.0, 0.1)]
    for _ in range(20):
        pc = rng.int(1, 60)
        eqs.append((pc, 1.0 + rng.unit() * 2.0 * pc, rng.unit() * 50.0 + 0.5))
    for pc, mu, en in eqs:
        row("free_rider_equilibrium", "A", game_toks(pc, mu, en), lambda pc=pc, mu=mu, en=en:
            [g.v(pc)] + [g.f(x) for x in coord_free_rider(t, pc, mu, en)], f"free_rider_equilibrium({pc}, {mu!r})")
        row("social_optimum", "A", game_toks(pc, mu, en), lambda pc=pc, mu=mu, en=en:
            [g.v(pc)] + [g.f(x) for x in coord_optimum(t, pc, mu, en)], f"social_optimum({pc}, {mu!r})")
    # sealed_bid_auction: 1.1.0's tests' calls, the benchmark's, ties at every rank, signed zeros, each refusal at
    # each place, then seeded bids with many ties.
    auctions = [[10.0, 30.0, 20.0], [100.0], [50.0, 50.0], [], [10.0, -5.0], [40.0, 70.0, 70.0, 10.0],
                [float(i) * 1.5 for i in range(100)], [-0.0, 0.0, -0.0], [0.0, -0.0], [-0.0], [5.0, 3.0, 4.0, 9.0],
                [1.0, 2.0, 3.0], [3.0, 2.0, 1.0], [2.0, 2.0, 2.0], [1.0, 3.0, 2.0, 3.0], [MAX, MAX], [SUB, 0.0, SUB],
                [1.0, NAN], [INF], [1.0, 2.0, -INF], [7.0, 7.0, 9.0, 9.0, 8.0]]
    for x in SPECIAL:
        auctions += [[x], [1.0, x, 2.0]]
    for _ in range(50):
        auctions.append([float(rng.int(0, 6)) for _ in range(rng.int(1, 20))])
    for _ in range(20):
        auctions.append([rng.unit() * 1000.0 for _ in range(rng.int(1, 40))])
    for bids in auctions:
        for k in range(len(kinds)):
            row("sealed_bid_auction", "A", slice_ins(bids, [E(k)]), lambda bids=bids, k=k:
                (lambda w, pr: [g.i(w), g.f(pr)])(*coord_auction(t, bids, k)),
                f"sealed_bid_auction({len(bids)} bids, {kinds[k]})")
    # mechanism_efficiency: 1.1.0's tests' calls, each side of each check, the clamp's ends and −0, overflow.
    effs = [(100.0, 100.0), (50.0, 100.0), (50.0, 0.0), (-10.0, 100.0), (200.0, 100.0), (-0.0, 3.0), (0.0, 3.0),
            (MAX, SUB), (-MAX, SUB), (1.0, 3.0), (2.0, 3.0), (SUB, MAX), (0.3, 0.1), (0.1, 0.3)]
    for x in SPECIAL:
        effs += [(x, 7.0), (7.0, x), (x, x)]
    for _ in range(40):
        effs.append(((rng.unit() - 0.2) * 150.0, rng.unit() * 100.0 + 1e-9))
    for a, o in effs:
        row("mechanism_efficiency", "B", [g.f(a), g.f(o)], lambda a=a, o=o: [g.f(coord_efficiency(t, a, o))],
            f"mechanism_efficiency({a!r}, {o!r})")
    # The types: new and the JSON, written and read in every form.
    for pay, total in (([15.0, 15.0], 20.0), ([], 0.0), ([-0.0, SUB, MAX, NAN, INF], -1.5), ([0.1, 1e300], 3.0)):
        toks = outcome_toks(pay, total)
        m.row("PublicGoodsOutcome::new", "A", toks, toks, text=f"PublicGoodsOutcome::new({len(pay)} payoffs)")
        m.row("PublicGoodsOutcome::to_json", "A", toks, [g.s(outcome_doc(pay, total))])
    odocs = ['{"payoffs":[15.0,15.0],"total_contribution":20.0}', '[[1,-0.5e1],2]', '{"payoffs":[],"total_contribution":0}',
             '{"payoffs":[null],"total_contribution":0}', '{"payoffs":[1],"total_contribution":null}',
             '{"payoffs":{},"total_contribution":0}', '{"payoffs":[1e400],"total_contribution":0}',
             '{"total_contribution":-0,"payoffs":[1e-400]}', '{"payoffs":[1]}', '{"payoffs":[1],"total_contribution":2} x',
             '[[1],2,3]', '{"payoffs":[1],"total_contribution":2,"x":[{}]}']
    for d in odocs:
        raw = d.encode()
        try:
            outs = outcome_toks(*read_outcome(raw))
        except Refuse:
            outs = [g.err("Deserialize")]
        m.row("PublicGoodsOutcome::from_json", "A", [g.sb(raw)], outs)
    for k in range(len(kinds)):
        m.row("AuctionType::to_json", "A", [E(k)], [g.s(json_str(kinds[k]))])
    adocs = [json_str(v) for v in kinds] + ['{"%s":null}' % v for v in kinds]
    adocs += ['"firstPrice"', '"SECONDPRICE"', '"Vickrey"', "0", "1", "null", "[]", "{}", '{"FirstPrice":0}',
              '{"FirstPrice":null,"SecondPrice":null}', ' "SecondPrice" ', '"\\u0046irstPrice"', '"FirstPrice',
              '"FirstPrice"x']
    for d in adocs:
        try:
            outs = [E(read_unit_variant(serde_parse(d.encode()), kinds))]
        except Refuse:
            outs = [g.err("Deserialize")]
        m.row("AuctionType::from_json", "A", [g.s(d)], outs)
    for w, pr in ((2, 50.0), (0, 0.0), (M64, NAN), (1 << 63, -0.0), (7, 1e300)):
        toks = [g.i(i64(w)), g.f(pr)]
        m.row("AuctionResult::new", "A", toks, toks, text=f"AuctionResult::new({w}, {pr!r})")
        m.row("AuctionResult::to_json", "A", toks, [g.s('{"winner":' + str(w) + ',"price":' + json_f64(pr) + "}")])
    rdocs = ['{"winner":2,"price":50.0}', '[7, 1.5]', '{"winner":-1,"price":1}', '{"winner":1.0,"price":1}',
             '{"winner":9223372036854775808,"price":1}', '{"winner":9223372036854775807,"price":-0.0}',
             '{"winner":1,"price":null}', '{"price":1,"winner":0}', '{"winner":1}', '[1]', '{"winner":1,"price":1} x',
             '{"winner":1,"price":1e400}']
    for d in rdocs:
        raw = d.encode()
        try:
            w, pr = read_auction_result(raw)
            outs = [g.i(i64(w)), g.f(pr)]
        except Refuse:
            outs = [g.err("Deserialize")]
        m.row("AuctionResult::from_json", "A", [g.sb(raw)], outs)
    gen_commons_discount(m, t, row)
    return m


COORD2_SNIPPETS = (
    "#[derive(Debug, Clone, PartialEq, Serialize)] #[non_exhaustive] pub struct TragedyOfCommons { pub player_count: "
    "usize, pub resource_capacity: f64, pub extraction_cost: f64, }",
    'pub fn new(player_count: usize, resource_capacity: f64, extraction_cost: f64) -> Result<Self> { if player_count == 0 '
    '{ return Err(SanghaError::ComputationError( "player_count must be > 0".into(), )); } '
    'validate_positive(resource_capacity, "resource_capacity")?; validate_non_negative(extraction_cost, '
    '"extraction_cost")?; if extraction_cost >= resource_capacity { return Err(SanghaError::ComputationError( '
    '"extraction_cost must be < resource_capacity".into(), )); }',
    "#[derive(Deserialize)] struct Raw { player_count: usize, resource_capacity: f64, extraction_cost: f64, } let raw = "
    "Raw::deserialize(deserializer)?; TragedyOfCommons::new(raw.player_count, raw.resource_capacity, "
    "raw.extraction_cost) .map_err(serde::de::Error::custom)",
    'game.validate()?; if extractions.len() != game.player_count { return Err(SanghaError::ComputationError(format!( '
    '"extractions length {} != player_count {}", extractions.len(), game.player_count ))); } let mut total = 0.0; for '
    '(i, &e) in extractions.iter().enumerate() { validate_non_negative_at(e, "extractions", i)?; total += e; } let '
    'margin = finite_result( game.resource_capacity - total - game.extraction_cost, "unit margin", )?; extractions '
    '.iter() .map(|&e| finite_result(e * margin, "payoff")) .collect()',
    "game.validate()?; let e_star = (game.resource_capacity - game.extraction_cost) / (game.player_count as f64 + "
    "1.0); try_filled_vec(e_star, game.player_count)",
    "game.validate()?; let e_opt = (game.resource_capacity - game.extraction_cost) / (2.0 * game.player_count as "
    "f64); try_filled_vec(e_opt, game.player_count)",
    'validate_finite(payoff, "payoff")?; validate_finite(discount_factor, "discount_factor")?; if '
    '!(0.0..=1.0).contains(&discount_factor) { return Err(SanghaError::ComputationError(format!( "discount_factor '
    'must be in [0, 1], got {discount_factor}" ))); } if rounds == 0 { return '
    'Err(SanghaError::ComputationError("rounds must be > 0".into())); } let delta = discount_factor; if delta == 1.0 '
    '{ return finite_result(payoff * rounds as f64, "discounted sum"); }',
    "let one_minus_delta_pow = match i32::try_from(rounds).map(|r| powi(delta, r)) { Ok(p) if p <= 0.5 => 1.0 - p, _ "
    "=> -exp_m1(rounds as f64 * ln_1p(delta - 1.0)), }; finite_result( payoff * one_minus_delta_pow / (1.0 - delta), "
    '"discounted sum", )',
    'validate_finite(temptation, "temptation")?; validate_finite(reward, "reward")?; validate_finite(punishment, '
    '"punishment")?; validate_finite(discount, "discount")?; if temptation <= reward { return '
    'Err(SanghaError::ComputationError( "temptation must be > reward".into(), )); } if reward <= punishment { return '
    'Err(SanghaError::ComputationError( "reward must be > punishment".into(), )); } if !(0.0..=1.0).contains(&discount) '
    '{ return Err(SanghaError::ComputationError(format!( "discount must be in [0, 1], got {discount}" ))); } let '
    'threshold = (temptation - reward) / (temptation - punishment); Ok(discount >= threshold)',
)


def toc_check(t, pc, cap, cost):
    """TragedyOfCommons::new's (and validate's) checks, in order."""
    if pc == 0:
        fail("player_count must be > 0")
    v_positive(cap, "resource_capacity", t)
    v_non_negative(cost, "extraction_cost", t)
    if cost >= cap:
        fail("extraction_cost must be < resource_capacity")


def toc_round(t, pc, cap, cost, es):
    """tragedy_of_commons_round: the game, the length, each extraction, Σe from +0 in order, the margin
    (K − E) − c, then each payoff e · margin, each checked finite."""
    toc_check(t, pc, cap, cost)
    if len(es) != pc:
        fail(f"extractions length {len(es)} != player_count {pc}")
    total = 0.0
    for i, e in enumerate(es):
        v_range_at(e, "extractions", i, lambda v: 0.0 <= v < INF, "non-negative", t)
        total = total + e
    margin = finite_result(cap - total - cost, "unit margin", t)
    return [finite_result(e * margin, "payoff", t) for e in es]


def toc_fill(t, pc, cap, cost, nash):
    toc_check(t, pc, cap, cost)
    each = (cap - cost) / (float(pc) + 1.0) if nash else (cap - cost) / (2.0 * float(pc))
    coord_try_filled(t, pc)
    return [each] * pc


def rep_discount(t, payoff, rounds, delta):
    """repeated_game_discount, transcribed: the checks, then δ = 1, then `powi` when rounds fits an i32 and the power is
    at most 0.5, else `−exp_m1(rounds · ln_1p(δ − 1))`; MPFR for each primitive."""
    v_finite(payoff, "payoff", t)
    v_finite(delta, "discount_factor", t)
    if not 0.0 <= delta <= 1.0:
        fail(f"discount_factor must be in [0, 1], got {rust_display(delta)}")
    if rounds == 0:
        fail("rounds must be > 0")
    if delta == 1.0:
        return finite_result(payoff * float(rounds), "discounted sum", t)
    gap = None
    if rounds <= (1 << 31) - 1:
        pw = mpfr.powi(delta, rounds)
        if pw <= 0.5:
            gap = 1.0 - pw
    if gap is None:
        gap = -mpfr.expm1(float(rounds) * mpfr.ln_1p(delta - 1.0))
    return finite_result(payoff * gap / (1.0 - delta), "discounted sum", t)


def folk(t, temptation, reward, punishment, discount):
    for x, name in ((temptation, "temptation"), (reward, "reward"), (punishment, "punishment"),
                    (discount, "discount")):
        v_finite(x, name, t)
    if temptation <= reward:
        fail("temptation must be > reward")
    if reward <= punishment:
        fail("reward must be > punishment")
    if not 0.0 <= discount <= 1.0:
        fail(f"discount must be in [0, 1], got {rust_display(discount)}")
    return discount >= (temptation - reward) / (temptation - punishment)


def commons_toks(pc, cap, cost):
    return [g.i(i64(pc)), g.f(cap), g.f(cost)]


def commons_doc(pc, cap, cost):
    return ('{"player_count":' + str(pc) + ',"resource_capacity":' + json_f64(cap) + ',"extraction_cost":' +
            json_f64(cost) + "}")


def read_commons(t, raw):
    end = serde_value_end(raw)
    got = read_struct(serde_parse(raw[:end]), ["player_count", "resource_capacity", "extraction_cost"])
    pc = read_usize_node(got["player_count"])
    cap = read_f64_node(got["resource_capacity"])
    cost = read_f64_node(got["extraction_cost"])
    toc_check(t, pc, cap, cost)
    if raw[end:].strip(b" \t\n\r"):
        raise Refuse()
    return pc, cap, cost


def gen_commons_discount(m, t, row):
    """M4b part 2's rows: TragedyOfCommons and its functions, the discount and the folk theorem."""
    for snippet in COORD2_SNIPPETS:
        rustsrc.require("coordination", snippet)
    rng = Rng(0x636F6D6D)                     # "comm"
    # TragedyOfCommons: each check's edges, alone and with later ones failing too, usize counts.
    games = [(5, 1000.0, 10.0), (0, 1000.0, 10.0), (5, -1.0, 10.0), (5, 1000.0, 1000.0), (2, 100.0, 5.0),
             (2, 100.0, 0.0), (3, 100.0, 500.0), (M64, 100.0, 1.0), (1 << 63, 100.0, 1.0), (0, NAN, NAN),
             (2, -0.0, NAN), (2, 1.0, INF), (2, 1.0, 1.0), (2, 1.0, 0.9999999999999999), (1, SUB, 0.0), (1, SUB, SUB),
             (4, MAX, -0.0), (4, MAX, MAX)]
    for x in SPECIAL:
        games += [(3, x, 1.0), (3, 100.0, x)]
    for pc, cap, cost in games:
        row("TragedyOfCommons::new", "A", commons_toks(pc, cap, cost),
            lambda pc=pc, cap=cap, cost=cost: toc_check(t, pc, cap, cost) or commons_toks(pc, cap, cost),
            f"TragedyOfCommons::new({pc}, {cap!r}, {cost!r})")
        row("TragedyOfCommons::validate", "A", commons_toks(pc, cap, cost),
            lambda pc=pc, cap=cap, cost=cost: toc_check(t, pc, cap, cost) or [],
            f"TragedyOfCommons::validate({pc}, {cap!r}, {cost!r})")
    for pc, cap, cost in [(5, 1000.0, 10.0), (M64, 0.5, -0.0), (1, NAN, INF), (2, 1e300, 1e-300)]:
        m.row("TragedyOfCommons::to_json", "A", commons_toks(pc, cap, cost), [g.s(commons_doc(pc, cap, cost))])
    docs = ['{"player_count":5,"resource_capacity":1000.0,"extraction_cost":10.0}', ' [2, 1e2, 0] ',
            '{"player_count":3,"resource_capacity":100.0,"extraction_cost":200.0}',
            '{"player_count":2,"resource_capacity":1,"extraction_cost":1} [',
            '{"player_count":2,"resource_capacity":2,"extraction_cost":1} [',
            '{"player_count":0,"resource_capacity":2,"extraction_cost":1}',
            '{"player_count":2,"resource_capacity":-0.0,"extraction_cost":0}',
            '{"player_count":2,"resource_capacity":2,"extraction_cost":-1e-300}',
            '{"player_count":9223372036854775808,"resource_capacity":2,"extraction_cost":1}',
            '{"player_count":1,"resource_capacity":2}', '{"extraction_cost":0,"player_count":1,"resource_capacity":3}',
            '{"player_count":1,"resource_capacity":1e400,"extraction_cost":0}', '[1,2]', '{}', 'null',
            '{"player_count":1,"resource_capacity":2,"extraction_cost":0,"x":{"y":[]}}']
    for d in docs:
        raw = d.encode()
        try:
            outs = commons_toks(*read_commons(t, raw))
        except Refuse:
            outs = [g.err("Deserialize")]
        except Fail as f:
            outs = f.toks
        m.row("TragedyOfCommons::from_json", "A", [g.sb(raw)], outs)
    # tragedy_of_commons_round: 1.1.0's tests' calls, its best-response grid, the benchmark's, each refusal at each
    # place, the margin's and a payoff's overflow (either sign), signed zeros, edited games, seeded rounds.
    nash5 = [(1000.0 - 10.0) / 6.0] * 5
    rounds = [((2, 100.0, 5.0), [10.0, 20.0]), ((3, 100.0, 5.0), [0.0] * 3), ((2, 100.0, 0.0), [80.0, 80.0]),
              ((3, 100.0, 5.0), [10.0, 20.0]), ((100, 1000.0, 10.0), [i * 0.1 for i in range(100)]),
              ((3, 100.0, 5.0), [1.0, -2.0, NAN]), ((3, 100.0, 5.0), [MAX, MAX, 0.0]), ((3, 100.0, 5.0), [MAX, 0.0, 1.0]),
              ((3, 100.0, 5.0), [MAX, 0.0, 0.0]), ((2, MAX, 0.0), [MAX, 0.0]), ((2, 10.0, 1.0), [-0.0, -0.0]),
              ((2, 10.0, 9.0), [0.5, 0.5]), ((3, 100.0, 500.0), [1.0] * 3), ((M64, 100.0, 1.0), [1.0] * 3),
              ((1, SUB, 0.0), [SUB]), ((1, 1.0, 0.0), [1e300])]
    for step in range(0, 401, 25):
        rounds.append(((5, 1000.0, 10.0), [float(step)] + nash5[1:]))
    rounds.append(((5, 1000.0, 10.0), nash5))
    for x in SPECIAL:
        rounds += [((3, 100.0, 5.0), [x, 1.0, 1.0]), ((3, 100.0, 5.0), [1.0, 1.0, x])]
    for _ in range(60):
        pc = rng.int(1, 30)
        cap = rng.unit() * 1000.0 + 1.0
        cost = rng.unit() * cap * 0.9
        rounds.append(((pc, cap, cost), [rng.unit() * cap / pc * 2.0 for _ in range(pc)]))
    for (pc, cap, cost), es in rounds:
        row("tragedy_of_commons_round", "B", commons_toks(pc, cap, cost) + slice_ins(es),
            lambda pc=pc, cap=cap, cost=cost, es=es: [g.v(len(es))] + [g.f(x) for x in toc_round(t, pc, cap, cost, es)],
            f"tragedy_of_commons_round(({pc}, {cap!r}, {cost!r}), {len(es)} extractions)")
    # The equilibria: 1.1.0's games, counts past isize::MAX's words, edited games, seeded games.
    eqs = [(5, 1000.0, 10.0), (4, 200.0, 20.0), (10, 1000.0, 5.0), (1, 1.0, 0.0), (1000, 3.0, 1.0),
           (M64, 100.0, 1.0), (1 << 63, 100.0, 1.0), ((1 << 60) + 1, 2.0, 1.0), (3, 100.0, 500.0), (0, 1.0, 0.0),
           (7, MAX, 0.0), (2, SUB, 0.0), (3, 0.1, 0.30000000000000004)]
    for _ in range(25):
        cap = rng.unit() * 1e4 + 1e-3
        eqs.append((rng.int(1, 60), cap, rng.unit() * cap))
    for pc, cap, cost in eqs:
        for fn, nash in (("commons_nash_equilibrium", True), ("commons_social_optimum", False)):
            row(fn, "B", commons_toks(pc, cap, cost), lambda pc=pc, cap=cap, cost=cost, nash=nash:
                [g.v(pc)] + [g.f(x) for x in toc_fill(t, pc, cap, cost, nash)], f"{fn}({pc}, {cap!r}, {cost!r})")
    # repeated_game_discount (C): 1.1.0's tests' and benchmarks' calls, each check's edges, each branch's edges (the
    # power at 0.5 exactly and one ulp past, rounds at i32::MAX and past it), δ at ±0, 0.5 and one ulp below 1, sums that
    # overflow, then a grid of δ by rounds and seeded calls.
    i32max = (1 << 31) - 1
    below1 = 0.9999999999999999
    calls = [(10.0, 1, 0.9), (10.0, 5, 0.9), (10.0, 100, 1.0), (10.0, 100, 0.0), (1.0, 1000, 1.0 - 1e-12),
             (1.0, i32max + 10, 0.9), (1.0, i32max + 10, 0.25), (1e308, 100, 1.0), (10.0, 0, 0.9), (10.0, 5, 1.5),
             (10.0, 5, -0.1), (10.0, 100, 0.95), (10.0, 1000, 0.999999), (1.0, 1, 0.5), (1.0, 1, 0.5000000000000001),
             (1.0, 2, 0.7071067811865476), (1.0, 2, 0.7071067811865475), (3.0, i32max, 0.999), (3.0, i32max + 1, 0.999),
             (2.0, M64, 0.5), (2.0, 1 << 63, below1), (2.0, M64, 0.0), (2.0, 7, -0.0), (-3.0, 7, -0.0), (1.0, 1, below1),
             (1.0, 1 << 52, below1), (1.0, 1 << 53, below1), (MAX, 3, 0.5), (MAX, 1, 0.5), (-MAX, 2, 0.5), (SUB, 9, 0.5),
             (0.0, 9, 0.5), (-0.0, 9, 0.9), (1.0, 1, 1.0000000000000002), (1.0, 1, -SUB), (NAN, 0, NAN), (1.0, 0, INF),
             (1.0, 1, NAN), (INF, 3, 0.5), (1.0, 3, SUB), (1e300, 1 << 40, 1.0)]
    for x in SPECIAL:
        calls += [(x, 3, 0.5), (1.0, 3, x)]
    for d in (0.1, 0.25, 0.5, 0.6, 0.75, 0.9, 0.95, 0.99, 0.999, 0.999999, 1.0 - 1e-12, below1):
        for r in (1, 2, 3, 10, 100, 1000, 10 ** 6, i32max, i32max + 1, 10 ** 12):
            calls.append((7.5, r, d))
    for _ in range(80):
        calls.append(((rng.unit() - 0.3) * 100.0, rng.int(1, 5000), rng.unit()))
    for pay, r, d in calls:
        row("repeated_game_discount", "C", [g.f(pay), g.i(i64(r)), g.f(d)],
            lambda pay=pay, r=r, d=d: [g.f(rep_discount(t, pay, r, d))], f"repeated_game_discount({pay!r}, {r}, {d!r})")
    # folk_theorem_threshold (A): 1.1.0's tests' calls, the threshold met exactly and missed by an ulp, each check's
    # edges and order, differences that overflow, seeded calls.
    folks = [(5.0, 3.0, 1.0, 0.9), (5.0, 3.0, 1.0, 0.3), (5.0, 3.0, 1.0, 0.5), (3.0, 5.0, 1.0, 0.9),
             (5.0, 1.0, 3.0, 0.9), (5.0, 3.0, 1.0, 0.49), (5.0, 3.0, 1.0, 0.49999999999999994), (5.0, 3.0, 1.0, 1.0),
             (5.0, 3.0, 1.0, 0.0), (5.0, 3.0, 1.0, -0.0), (5.0, 3.0, 1.0, 1.0000000000000002), (5.0, 3.0, 1.0, -SUB),
             (MAX, 0.0, -MAX, 0.0), (MAX, -MAX + 1e292, -MAX, 0.5), (1.0, 1.0, 0.0, 0.5), (2.0, 1.0, 1.0, 0.5),
             (NAN, 1.0, NAN, 2.0), (1.0, 1.0, NAN, 2.0), (1.0, NAN, 0.0, 0.5), (1.0, 0.5, 0.0, NAN), (1.0, 0.5, 0.0, INF),
             (SUB * 3, SUB * 2, SUB, 0.5), (0.3, 0.2, 0.1, 0.5), (10.0, 6.0, 2.0, 0.5), (4.0, 3.0, -1.0, 0.2)]
    for x in SPECIAL:
        folks += [(x, 3.0, 1.0, 0.5), (5.0, x, 1.0, 0.5), (5.0, 3.0, x, 0.5), (5.0, 3.0, 1.0, x)]
    for _ in range(60):
        pp = (rng.unit() - 0.5) * 10.0
        rr = pp + rng.unit() * 5.0
        tt = rr + rng.unit() * 5.0
        folks.append((tt, rr, pp, rng.unit()))
    for tt, rr, pp, dd in folks:
        row("folk_theorem_threshold", "A", [g.f(tt), g.f(rr), g.f(pp), g.f(dd)],
            lambda tt=tt, rr=rr, pp=pp, dd=dd: [g.b(folk(t, tt, rr, pp, dd))],
            f"folk_theorem_threshold({tt!r}, {rr!r}, {pp!r}, {dd!r})")


# ── coalition (rust-old/src/coalition.rs, M5a part 1): the game, the Shapley value, the core ──

COAL_SNIPPETS = (
    "#[derive(Debug, Clone, PartialEq, Serialize)] #[non_exhaustive] pub struct CoalitionGame { pub player_count: "
    "usize, pub values: Vec<f64>, }",
    "#[derive(Deserialize)] struct Raw { player_count: usize, values: Vec<f64>, } let raw = "
    "Raw::deserialize(deserializer)?; CoalitionGame::new(raw.player_count, raw.values).map_err(serde::de::Error::custom)",
    'fn check_shape(&self) -> Result<()> { if self.player_count > MAX_PLAYERS { return '
    'Err(SanghaError::ComputationError(format!( "player_count must be <= {MAX_PLAYERS} (bitmask limit), got {}", '
    'self.player_count ))); } let expected_len = 1usize << self.player_count; if self.values.len() != expected_len { '
    'return Err(SanghaError::ComputationError(format!( "values length {} != 2^{} = {expected_len}", '
    'self.values.len(), self.player_count ))); } Ok(()) }',
    'pub fn validate(&self) -> Result<()> { self.check_shape()?; for (i, &v) in self.values.iter().enumerate() { '
    'validate_finite_at(v, "values", i)?; } Ok(()) }',
    "#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)] #[non_exhaustive] pub struct ShapleyValues { pub "
    "values: Vec<f64>, }",
    "#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)] #[non_exhaustive] pub enum "
    "StabilityStatus { Stable, Unstable, }",
    "game.check_shape()?; let n = game.player_count; if n == 0 { return Ok(ShapleyValues::new(vec![])); } let mut "
    "weight = vec![0.0_f64; n]; weight[0] = 1.0 / n as f64; for size in 1..n { weight[size] = weight[size - 1] * "
    "size as f64 / (n - size) as f64; } let mut phi = vec![0.0; n]; let full = (1usize << n) - 1;",
    "let i_bit = 1usize << i; let mask_without_i = full ^ i_bit; let mut s = 0usize; loop { let marginal = "
    "game.values[s | i_bit] - game.values[s]; *phi_i += weight[s.count_ones() as usize] * marginal; if s == "
    "mask_without_i { break; } s = s.wrapping_sub(mask_without_i) & mask_without_i; }",
    'game.check_shape()?; let mut mask = 0usize; for &m in members { if m >= game.player_count { return '
    'Err(SanghaError::ComputationError(format!( "player index {m} out of bounds for {} players", game.player_count '
    '))); } mask |= 1 << m; } Ok(game.values[mask])',
    'game.check_shape()?; let n = game.player_count; if allocation.len() != n { return '
    'Err(SanghaError::ComputationError(format!( "allocation length {} != player_count {n}", allocation.len() ))); } '
    'for (i, &a) in allocation.iter().enumerate() { validate_finite_at(a, "allocation", i)?; } let grand_mask = '
    '(1usize << n) - 1; let grand_value = game.values[grand_mask];',
    'let abs_sum: f64 = allocation.iter().map(|a| a.abs()).sum(); if !abs_sum.is_finite() { return '
    'Err(SanghaError::ComputationError( "allocation magnitudes overflow when summed".into(), )); } let tolerance = '
    '1e-9 * grand_value.abs().max(abs_sum).max(1.0); let alloc_sum: f64 = allocation.iter().sum(); if (alloc_sum - '
    'grand_value).abs() > tolerance { return Ok(StabilityStatus::Unstable); }',
    "let mut sums = vec![0.0_f64; grand_mask + 1]; for mask in 1..=grand_mask { let lowest = mask.trailing_zeros() as "
    "usize; let sum = sums[mask & (mask - 1)] + allocation[lowest]; sums[mask] = sum; if sum < game.values[mask] - "
    "tolerance { return Ok(StabilityStatus::Unstable); } } Ok(StabilityStatus::Stable)",
)


def coal_shape(pc, count):
    if pc > 20:
        fail(f"player_count must be <= 20 (bitmask limit), got {pc}")
    if count != 1 << pc:
        fail(f"values length {count} != 2^{pc} = {1 << pc}")


def coal_check(t, pc, vals):
    coal_shape(pc, len(vals))
    for i, v in enumerate(vals):
        v_range_at(v, "values", i, math.isfinite, "finite", t)


def coal_shapley(pc, vals):
    """shapley_value, transcribed: the weights by 1.1.0's ratio, then each player's subsets of the others by its
    `(s − mask) & mask` walk."""
    coal_shape(pc, len(vals))
    n = pc
    if n == 0:
        return []
    weight = [0.0] * n
    weight[0] = 1.0 / float(n)
    for size in range(1, n):
        weight[size] = weight[size - 1] * float(size) / float(n - size)
    phi = [0.0] * n
    full = (1 << n) - 1
    for i in range(n):
        bit = 1 << i
        others = full ^ bit
        s = 0
        while True:
            phi[i] = phi[i] + weight[bin(s).count("1")] * (vals[s | bit] - vals[s])
            if s == others:
                break
            s = (s - others) & others
    return phi


def coal_value(pc, vals, members):
    coal_shape(pc, len(vals))
    mask = 0
    for m in members:
        if m >= pc:
            fail(f"player index {m} out of bounds for {pc} players")
        mask |= 1 << m
    return vals[mask]


def coal_core(t, pc, vals, alloc):
    """is_core_stable: 0 Stable, 1 Unstable."""
    coal_shape(pc, len(vals))
    if len(alloc) != pc:
        fail(f"allocation length {len(alloc)} != player_count {pc}")
    for i, a in enumerate(alloc):
        v_range_at(a, "allocation", i, math.isfinite, "finite", t)
    grand_mask = (1 << pc) - 1
    grand = vals[grand_mask]
    abs_sum = rsum([abs(a) for a in alloc])
    if not math.isfinite(abs_sum):
        fail("allocation magnitudes overflow when summed")
    tolerance = 1e-9 * rmax(rmax(abs(grand), abs_sum), 1.0)
    if abs(rsum(alloc) - grand) > tolerance:
        return 1
    sums = [0.0] * (grand_mask + 1)
    for mask in range(1, grand_mask + 1):
        lowest = (mask & -mask).bit_length() - 1
        sums[mask] = sums[mask & (mask - 1)] + alloc[lowest]
        if sums[mask] < vals[mask] - tolerance:
            return 1
    return 0


def coal_toks(pc, vals):
    return [g.i(i64(pc)), g.v(len(vals))] + [g.f(x) for x in vals]


def coal_doc(pc, vals):
    return '{"player_count":' + str(pc) + ',"values":[' + ",".join(json_f64(x) for x in vals) + "]}"


def read_coal(t, raw):
    end = serde_value_end(raw)
    got = read_struct(serde_parse(raw[:end]), ["player_count", "values"])
    pc = read_usize_node(got["player_count"])
    if not is_seq(got["values"]):
        raise Refuse()
    vals = [read_f64_node(x) for x in got["values"]]
    coal_check(t, pc, vals)
    if raw[end:].strip(b" \t\n\r"):
        raise Refuse()
    return pc, vals


def gen_coalition():
    m = g.Module("coalition")
    t = error_templates()
    for snippet in COAL_SNIPPETS:
        rustsrc.require("coalition", snippet)
    kinds = re.findall(r"\b([A-Z][A-Za-z]+),", COAL_SNIPPETS[5].split("{", 1)[1])
    S = lambda k: g.e("StabilityStatus", kinds[k])   # noqa: E731
    rng = Rng(0x636F616C)                     # "coal"

    def row(fn, cls, ins, compute, text):
        try:
            outs = compute()
        except Fail as f:
            outs = f.toks
        m.row(fn, cls, ins, outs, text=f"{text} -> {g.human_list(outs[:12])}")

    def game(n, f):
        return [float(f(mask)) for mask in range(1 << n)]
    majority = game(3, lambda s: 1 if bin(s).count("1") >= 2 else 0)
    glove = [0.0, 0.0, 0.0, 1.0, 0.0, 1.0, 0.0, 1.0]
    dictator = game(3, lambda s: s & 1)
    perm5 = [0.0] + [float(bin(s).count("1") ** 2 + (s * 7) % 11) for s in range(1, 32)]
    bench = game(10, lambda s: bin(s).count("1") ** 2)
    additive = [0.0, 1.0, 2.0, 3.0, 3.0, 4.0, 5.0, 6.0]
    games = [(3, majority), (3, glove), (3, dictator), (5, perm5), (10, bench), (3, additive), (1, [0.0, 5.0]),
             (0, [0.0]), (0, [-3.5]), (2, [0.0] * 4), (3, [0.0] * 8 + []), (2, [0.0, MAX, MAX, MAX]),
             (2, [0.0, -MAX, MAX, -0.0]), (1, [SUB, -SUB]), (4, game(4, lambda s: 1.0 if s == 15 else 0.0)),
             (6, game(6, lambda s: bin(s).count("1") ** 3 - 2 * bin(s).count("1"))),
             (11, game(11, lambda s: (s * 2654435761) % 1000 / 7.0)), (3, [1e300, -1e300, 1e-300, 0.1, 0.2, 0.3, 1e16, 1.0])]
    for n in range(0, 9):
        games.append((n, [rng.unit() * 100.0 - 30.0 for _ in range(1 << n)]))
    for n in (2, 3, 4, 5, 7):
        games.append((n, [float(rng.int(-5, 20)) for _ in range(1 << n)]))
    # CoalitionGame::new and validate: each check's edges and their order, values at the special values.
    bad = [(3, [0.0] * 5), (21, [0.0] * 5), (20, [0.0] * 3), (70, majority), (M64, [0.0]), (1 << 63, [0.0]),
           (1, [0.0, NAN]), (2, [0.0, INF, NAN, 1.0]), (21, [NAN]), (0, []), (0, [0.0, 0.0]), (3, majority[:7])]
    for x in SPECIAL:
        bad.append((2, [0.0, 1.0, x, 2.0]))
    for pc, vals in games + bad:
        toks = coal_toks(pc, vals)
        row("CoalitionGame::new", "A", toks, lambda pc=pc, vals=vals: coal_check(t, pc, vals) or coal_toks(pc, vals),
            f"CoalitionGame::new({pc}, {len(vals)} values)")
        row("CoalitionGame::validate", "A", toks, lambda pc=pc, vals=vals: coal_check(t, pc, vals) or [],
            f"CoalitionGame::validate({pc}, {len(vals)} values)")
    # shapley_value (B): every game, valid or edited (only the shape is checked, so a NaN value flows through).
    for pc, vals in games + bad:
        row("shapley_value", "B", coal_toks(pc, vals),
            lambda pc=pc, vals=vals: [g.v(pc)] + [g.f(x) for x in coal_shapley(pc, vals)],
            f"shapley_value({pc}, {len(vals)} values)")
    # coalition_value (A): member lists, repeats, out of range (as usize::MAX too), empty.
    lists = [[0, 1], [], [5], [0, 0, 2], [2, 1, 0], [M64], [1 << 63], [0, 70], [1], [0, 1, 2, 3]]
    for pc, vals in [(3, majority), (3, glove), (5, perm5), (0, [0.0]), (70, majority), (3, majority[:7]),
                     (4, games[14][1])]:
        for mem in lists:
            row("coalition_value", "A", coal_toks(pc, vals) + [g.v(len(mem))] + [g.i(i64(x)) for x in mem],
                lambda pc=pc, vals=vals, mem=mem: [g.f(coal_value(pc, vals, mem))],
                f"coalition_value({pc}, {mem})")
    # is_core_stable (A): 1.1.0's tests' allocations, each game's Shapley value and equal split, the tolerance's edge,
    # overflowing magnitudes, refusals, seeded allocations.
    third = 1.0 / 3.0
    big = 1e8
    tol_game = [0.0] * 7 + [big]
    cores = [(3, majority, [third] * 3), (3, additive, [1.0, 2.0, 3.0]), (3, majority, [0.5] * 3),
             (3, majority, [0.5, 0.5]), (3, glove, [1.0, 0.0, 0.0]), (3, glove, [0.9, 0.05, 0.05]),
             (3, tol_game, [big / 3.0, big / 3.0, big - 2.0 * (big / 3.0) + 1e-7]), (2, [0.0] * 4, [MAX, -MAX]),
             (2, [0.0] * 4, [MAX / 4.0, -MAX / 4.0]), (3, majority, [NAN, 0.0, 0.0]), (3, majority, [0.0, 0.0, -INF]),
             (10, bench, [10.0] * 10), (10, bench, [9.0] * 9 + [19.0]), (0, [0.0], []), (0, [5.0], []),
             (0, [1e-10], []), (1, [0.0, 1.0], [1.0]), (1, [0.0, 1.0], [1.0 + 2e-9]), (1, [0.0, 1.0], [1.0 + 5e-10]),
             (3, majority[:7], [0.0] * 3), (70, majority, [0.0] * 3), (3, majority, [MAX, MAX, 0.0]),
             (2, [0.0, 2.0, NAN, 3.0], [1.0, 2.0]), (2, [0.0, 0.0, 0.0, NAN], [0.0, 0.0])]
    for pc, vals in games[:18]:
        if pc <= 11:
            try:
                sv = coal_shapley(pc, vals)
                cores.append((pc, vals, sv))
                if pc:
                    cores.append((pc, vals, [vals[(1 << pc) - 1] / pc] * pc))
            except Fail:
                pass
    for _ in range(30):
        n = rng.int(1, 6)
        vals = [0.0] + [float(rng.int(0, 9)) for _ in range((1 << n) - 1)]
        cores.append((n, vals, [rng.unit() * 10.0 for _ in range(n)]))
    for pc, vals, alloc in cores:
        row("is_core_stable", "A", coal_toks(pc, vals) + slice_ins(alloc),
            lambda pc=pc, vals=vals, alloc=alloc: [S(coal_core(t, pc, vals, alloc))],
            f"is_core_stable({pc}, {len(alloc)} allocations)")
    # The types: new and the JSON, written and read in every form.
    for pc, vals in [(3, majority), (0, [0.0]), (1, [-0.0, NAN]), (2, [SUB, MAX, INF, 0.1])]:
        m.row("CoalitionGame::to_json", "A", coal_toks(pc, vals), [g.s(coal_doc(pc, vals))])
    docs = ['{"player_count":3,"values":[0.0,0.0,0.0,1.0,0.0,1.0,1.0,1.0]}', ' [1, [0, 2.5]] ',
            '{"player_count":2,"values":[0.0,1.0]}', '{"player_count":1,"values":[0]} x', '{"player_count":0,"values":[7]} x',
            '{"player_count":9223372036854775808,"values":[]}', '{"player_count":0,"values":[null]}',
            '{"player_count":0,"values":[1e400]}', '{"values":[1],"player_count":0}', '{"player_count":0}',
            '{"player_count":21,"values":[]}', '{"player_count":0,"values":[1],"x":{}}', '[0]', '{}', 'null',
            '{"player_count":1,"values":{}}']
    for d in docs:
        raw = d.encode()
        try:
            outs = coal_toks(*read_coal(t, raw))
        except Refuse:
            outs = [g.err("Deserialize")]
        except Fail as f:
            outs = f.toks
        m.row("CoalitionGame::from_json", "A", [g.sb(raw)], outs)
    for vals in ([1.0, 2.0, 3.0], [], [-0.0, SUB, NAN, INF], [0.1, 1e300]):
        toks = [g.v(len(vals))] + [g.f(x) for x in vals]
        m.row("ShapleyValues::new", "A", toks, toks, text=f"ShapleyValues::new({len(vals)} values)")
        m.row("ShapleyValues::to_json", "A", toks, [g.s('{"values":[' + ",".join(json_f64(x) for x in vals) + "]}")])
    sdocs = ['{"values":[1.0,2.0,3.0]}', '[[1,-0.5e1]]', '{"values":[]}', '{"values":[null]}', '{"values":1}',
             '{"values":[1e400]}', '{"values":[1]} x', '{}', '[[1],2]', '{"values":[1],"values":[2]}']
    for d in sdocs:
        raw = d.encode()
        try:
            got = read_struct(serde_parse(raw), ["values"])
            if not is_seq(got["values"]):
                raise Refuse()
            vals = [read_f64_node(x) for x in got["values"]]
            outs = [g.v(len(vals))] + [g.f(x) for x in vals]
        except Refuse:
            outs = [g.err("Deserialize")]
        m.row("ShapleyValues::from_json", "A", [g.sb(raw)], outs)
    for k in range(len(kinds)):
        m.row("StabilityStatus::to_json", "A", [S(k)], [g.s(json_str(kinds[k]))])
    stdocs = [json_str(v) for v in kinds] + ['{"%s":null}' % v for v in kinds]
    stdocs += ['"stable"', '"STABLE"', '"Core"', "0", "null", "[]", "{}", '{"Stable":1}', '{"Stable":null,"Unstable":null}',
               ' "Unstable" ', '"\\u0053table"', '"Stable', '"Stable"x']
    for d in stdocs:
        try:
            outs = [S(read_unit_variant(serde_parse(d.encode()), kinds))]
        except Refuse:
            outs = [g.err("Deserialize")]
        m.row("StabilityStatus::from_json", "A", [g.s(d)], outs)
    gen_structures(m, row)
    return m


COAL2_SNIPPETS = (
    "#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)] #[non_exhaustive] pub struct CoalitionStructure { "
    "pub coalitions: Vec<Vec<usize>>, }",
    'if i >= structure.coalitions.len() || j >= structure.coalitions.len() { return Err(SanghaError::ComputationError( '
    '"coalition index out of bounds".into(), )); } if i == j { return Err(SanghaError::ComputationError( "cannot merge '
    'a coalition with itself".into(), )); } let (lo, hi) = if i < j { (i, j) } else { (j, i) }; let mut '
    'new_coalitions: Vec<Vec<usize>> = structure.coalitions.clone(); let removed = new_coalitions.remove(hi); '
    'new_coalitions[lo].extend(removed);',
    'if coalition_idx >= structure.coalitions.len() { return Err(SanghaError::ComputationError( "coalition index out of '
    'bounds".into(), )); } let coalition = &structure.coalitions[coalition_idx]; if split_point == 0 || split_point >= '
    'coalition.len() { return Err(SanghaError::ComputationError( "split_point must be in (0, coalition.len())".into(), '
    ')); } let mut new_coalitions = structure.coalitions.clone(); let right = '
    'new_coalitions[coalition_idx].split_off(split_point); new_coalitions.push(right);',
)


def cs_merge(cs, i, j):
    if i >= len(cs) or j >= len(cs):
        fail("coalition index out of bounds")
    if i == j:
        fail("cannot merge a coalition with itself")
    lo, hi = (i, j) if i < j else (j, i)
    out = [list(c) for c in cs]
    removed = out.pop(hi)
    out[lo].extend(removed)
    return out


def cs_split(cs, idx, point):
    if idx >= len(cs):
        fail("coalition index out of bounds")
    if point == 0 or point >= len(cs[idx]):
        fail("split_point must be in (0, coalition.len())")
    out = [list(c) for c in cs]
    right = out[idx][point:]
    del out[idx][point:]
    out.append(right)
    return out


def cs_doc(cs):
    return '{"coalitions":[' + ",".join("[" + ",".join(str(x) for x in c) + "]" for c in cs) + "]}"


def gen_structures(m, row):
    """M5a part 2's rows: CoalitionStructure, merge_coalitions and split_coalition."""
    for snippet in COAL2_SNIPPETS:
        rustsrc.require("coalition", snippet)
    rng = Rng(0x73747275)                     # "stru"
    structs = [[[0, 1], [2, 3], [4]], [[0], [1]], [[0]], [[0, 1, 2, 3]], [[0, 1, 2]], [[0, 1], [2]], [], [[]],
               [[], [5, 6], []], [[M64, 1 << 63], [7]], [[10, 11, 12], [], [13], [14, 15]]]
    for _ in range(12):
        structs.append([[rng.int(0, 30) for _ in range(rng.int(0, 5))] for _ in range(rng.int(1, 5))])
    for cs in structs:
        toks = ballots_toks(cs)
        m.row("CoalitionStructure::new", "A", toks, toks, text=f"CoalitionStructure::new({len(cs)} coalitions)")
        if all(x < 1 << 63 for c in cs for x in c):
            m.row("CoalitionStructure::to_json", "A", toks, [g.s(cs_doc(cs))])
        n = len(cs)
        idx = sorted(set(list(range(n + 1)) + [M64, 1 << 63]))
        for i in idx:
            for j in idx:
                if n > 4 and (i > 1 and j > 1) and i != j:
                    continue
                row("merge_coalitions", "A", toks + [g.i(i64(i)), g.i(i64(j))],
                    lambda cs=cs, i=i, j=j: ballots_toks(cs_merge(cs, i, j)), f"merge_coalitions({cs}, {i}, {j})")
        for i in idx:
            size = len(cs[i]) if i < n else 0
            for point in sorted(set([0, 1, size - 1, size, size + 1, M64])):
                if point < 0:
                    continue
                row("split_coalition", "A", toks + [g.i(i64(i)), g.i(i64(point))],
                    lambda cs=cs, i=i, point=point: ballots_toks(cs_split(cs, i, point)),
                    f"split_coalition({cs}, {i}, {point})")
    docs = ['{"coalitions":[[0,1],[2]]}', ' [[[3, 1], [], [9223372036854775807]]] ', '{"coalitions":[]}',
            '{"coalitions":[[1],2]}', '{"coalitions":[[1,-1]]}', '{"coalitions":[[1.0]]}', '{"coalitions":[[9223372036854775808]]}',
            '{"coalitions":[[18446744073709551615]]}', '{"coalitions":{}}', '{}', '[]', '{"coalitions":[[0]],"x":[[]]}',
            '{"coalitions":[[0]]} x', '{"coalitions":null}', '{"coalitions":[[0]],"coalitions":[[1]]}', '[[[0],[1]],2]']
    for d in docs:
        raw = d.encode()
        try:
            got = read_struct(serde_parse(raw), ["coalitions"])
            if not is_seq(got["coalitions"]):
                raise Refuse()
            cs = []
            for c in got["coalitions"]:
                if not is_seq(c):
                    raise Refuse()
                cs.append([read_usize_node(x) for x in c])
            outs = ballots_toks(cs)
        except Refuse:
            outs = [g.err("Deserialize")]
        m.row("CoalitionStructure::from_json", "A", [g.sb(raw)], outs)


# ── trust (rust-old/src/trust.rs, M5b part 1): the types and the scalar models ──

TRUST_SNIPPETS = (
    'fn validate_trust_level(level: f64, name: &str) -> Result<()> { validate_finite(level, name)?; if '
    '(-1.0..=1.0).contains(&level) { Ok(()) } else { Err(SanghaError::ComputationError(format!( "{name} must be in '
    '[-1, 1], got {level}" ))) } }',
    'fn agent_out_of_bounds(index: usize, agent_count: usize) -> SanghaError { SanghaError::ComputationError(format!( '
    '"agent index {index} out of bounds for {agent_count} agents" )) }',
    "#[derive(Debug, Clone, Copy, PartialEq, Serialize)] #[non_exhaustive] pub struct TrustRelation { pub truster: "
    "usize, pub trustee: usize, pub trust_level: f64, }",
    "TrustRelation::new(raw.truster, raw.trustee, raw.trust_level) .map_err(serde::de::Error::custom)",
    "#[derive(Debug, Clone, PartialEq, Serialize)] #[non_exhaustive] pub struct TrustNetwork { pub agent_count: usize, "
    "pub relations: Vec<Vec<(usize, f64)>>, }",
    "let net = TrustNetwork { agent_count: raw.agent_count, relations: raw.relations, }; "
    "net.validate().map_err(serde::de::Error::custom)?; Ok(net)",
    'fn check_shape(&self) -> Result<()> { if self.relations.len() == self.agent_count { Ok(()) } else { '
    'Err(SanghaError::ComputationError(format!( "relations length {} != agent_count {}", self.relations.len(), '
    'self.agent_count ))) } }',
    "if truster >= self.agent_count || trustee >= self.agent_count { return Err("
    "agent_out_of_bounds(truster.max(trustee), self.agent_count)); } self.check_shape()",
    'self.check_pair(truster, trustee)?; validate_trust_level(trust_level, "trust_level")?; let relations = &mut '
    'self.relations[truster]; match relations.iter_mut().find(|(t, _)| *t == trustee) { Some(existing) => existing.1 = '
    'trust_level, None => relations.push((trustee, trust_level)), } Ok(())',
    'self.check_shape()?; for (i, neighbors) in self.relations.iter().enumerate() { for &(target, level) in neighbors '
    '{ if target >= self.agent_count { return Err(SanghaError::ComputationError(format!( "relations[{i}] has target '
    '{target} out of bounds" ))); } validate_trust_level(level, "trust_level")?; } } Ok(())',
    "#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)] #[non_exhaustive] "
    "pub struct ReputationScore { pub agent: usize, pub score: f64, }",
    'validate_trust_level(trust_level, "trust_level")?; validate_non_negative(time_steps, "time_steps")?; '
    'validate_non_negative(decay_rate, "decay_rate")?; Ok(trust_level * exp(-decay_rate * time_steps))',
    'validate_trust_level(current_trust, "current_trust")?; validate_finite(severity, "severity")?; if '
    '!(0.0..=1.0).contains(&severity) { return Err(SanghaError::ComputationError(format!( "severity must be in [0, 1], '
    'got {severity}" ))); } Ok((current_trust - severity * current_trust.abs()).max(-1.0))',
    'if target >= network.agent_count { return Err(SanghaError::ComputationError( "target agent index out of '
    'bounds".into(), )); } let mut weighted_sum = 0.0; let mut weight_total = 0.0; for neighbors in &network.relations '
    '{ for &(t, level) in neighbors { if t == target { let w = level.abs(); weighted_sum += level * w; weight_total += '
    'w; } } } let score = if weight_total > 0.0 { weighted_sum / weight_total } else { 0.0 };',
)


# trust_propagation (M5b part 2), pinned whole but its comments: the checks, the signed scan, the layers.
TRUST_PROP_SNIPPETS = (
    'network.check_pair(source, target)?; if max_hops == 0 { return Err(SanghaError::ComputationError("max_hops must '
    'be > 0".into())); } validate_finite(decay, "decay")?; if !(0.0..=1.0).contains(&decay) || decay == 0.0 { return '
    'Err(SanghaError::ComputationError(format!( "decay must be in (0, 1], got {decay}" ))); } if source == target { '
    'return Ok(1.0); } let n = network.agent_count;',
    "let signed = network.relations.iter().flatten().any(|&(_, t)| t < 0.0);",
    "const UNSEEN: (f64, f64) = (f64::NEG_INFINITY, f64::INFINITY); let mut best = vec![UNSEEN; n]; best[source] = "
    "(1.0, 1.0);",
    "let mut layer = vec![UNSEEN; n]; let mut touched: Vec<usize> = Vec::new();",
    "let mut frontier: Vec<(usize, f64)> = vec![(source, 1.0)]; for _ in 0..max_hops { for &(node, value) in "
    "&frontier { for &(neighbor, edge_trust) in &network.relations[node] { let slot = layer .get_mut(neighbor) "
    ".ok_or_else(|| agent_out_of_bounds(neighbor, n))?; if *slot == UNSEEN { touched.push(neighbor); } let candidate "
    "= value * edge_trust * decay; slot.0 = slot.0.max(candidate); if signed { slot.1 = slot.1.min(candidate); } } }",
    "frontier.clear(); for &v in &touched { let (hi, lo) = core::mem::replace(&mut layer[v], UNSEEN); let committed = "
    "&mut best[v]; let raises_max = hi > committed.0; let lowers_min = signed && lo < committed.1; if raises_max { "
    "committed.0 = hi; frontier.push((v, hi)); } if lowers_min { committed.1 = lo; if !(raises_max && lo == hi) { "
    "frontier.push((v, lo)); } } } touched.clear(); if frontier.is_empty() { break; } } let result = best[target].0; "
    "if result == f64::NEG_INFINITY { Ok(0.0) } else { Ok(result) }",
)

def tr_level(t, level, name):
    v_finite(level, name, t)
    if not -1.0 <= level <= 1.0:
        fail(f"{name} must be in [-1, 1], got {rust_display(level)}")


def tr_shape(net):
    if len(net.edges) != net.node_count:
        fail(f"relations length {len(net.edges)} != agent_count {net.node_count}")


def tr_pair(net, a, b):
    if a >= net.node_count or b >= net.node_count:
        fail(f"agent index {max(a, b)} out of bounds for {net.node_count} agents")
    tr_shape(net)


def tr_add(t, net, a, b, w):
    tr_pair(net, a, b)
    tr_level(t, w, "trust_level")
    lst = net.edges[a]
    for k, (target, _) in enumerate(lst):
        if target == b:
            lst[k] = (b, w)
            return
    lst.append((b, w))


def tr_get(net, a, b):
    tr_pair(net, a, b)
    for target, w in net.edges[a]:
        if target == b:
            return w
    return None


def tr_validate(t, net):
    tr_shape(net)
    for i, lst in enumerate(net.edges):
        for target, w in lst:
            if target >= net.node_count:
                fail(f"relations[{i}] has target {target} out of bounds")
            tr_level(t, w, "trust_level")


def tr_decay(t, level, steps, rate):
    tr_level(t, level, "trust_level")
    v_non_negative(steps, "time_steps", t)
    v_non_negative(rate, "decay_rate", t)
    return level * mpfr.exp(-rate * steps)


def tr_betrayal(t, cur, sev):
    tr_level(t, cur, "current_trust")
    v_finite(sev, "severity", t)
    if not 0.0 <= sev <= 1.0:
        fail(f"severity must be in [0, 1], got {rust_display(sev)}")
    return rmax(cur - sev * abs(cur), -1.0)


def tr_reputation(net, target):
    if target >= net.node_count:
        fail("target agent index out of bounds")
    ws, wt = 0.0, 0.0
    for lst in net.edges:
        for tg, level in lst:
            if tg == target:
                w = abs(level)
                ws = ws + level * w
                wt = wt + w
    return target, (ws / wt if wt > 0.0 else 0.0)


def tr_propagation(t, net, source, target, hops, decay):
    """1.1.0's `trust_propagation`, transcribed: its checks in order, then the layered search over (max, min) slots,
    `touched` in first-visit order with its repeats, and the commit."""
    tr_pair(net, source, target)
    if hops == 0:
        fail("max_hops must be > 0")
    v_finite(decay, "decay", t)
    if not 0.0 <= decay <= 1.0 or decay == 0.0:
        fail(f"decay must be in (0, 1], got {rust_display(decay)}")
    if source == target:
        return 1.0
    n = net.node_count
    signed = any(level < 0.0 for lst in net.edges for _, level in lst)
    unseen = (-INF, INF)
    best = [unseen] * n
    best[source] = (1.0, 1.0)
    layer = [unseen] * n
    touched = []
    frontier = [(source, 1.0)]
    hop = 0
    while hop < hops:
        hop += 1
        for node, value in frontier:
            for neighbor, edge_trust in net.edges[node]:
                if neighbor >= n:
                    fail(f"agent index {neighbor} out of bounds for {n} agents")
                slot = layer[neighbor]
                if slot == unseen:
                    touched.append(neighbor)
                candidate = value * edge_trust * decay
                layer[neighbor] = (rmax(slot[0], candidate), rmin(slot[1], candidate) if signed else slot[1])
        frontier = []
        for v in touched:
            hi, lo = layer[v]
            layer[v] = unseen
            c_hi, c_lo = best[v]
            raises_max = hi > c_hi
            lowers_min = signed and lo < c_lo
            if raises_max:
                c_hi = hi
                frontier.append((v, hi))
            if lowers_min:
                c_lo = lo
                if not (raises_max and lo == hi):
                    frontier.append((v, lo))
            best[v] = (c_hi, c_lo)
        touched = []
        if not frontier:
            break
    result = best[target][0]
    return 0.0 if result == -INF else result


def tr_xorshift_nets(count):
    """`test_propagation_matches_brute_force_on_signed_graphs`'s first `count` networks: its xorshift from
    0x2545f4914f6cdd1d, 6 agents, a relation a → b (a ≠ b) when a draw is 0 mod 3, its level the next draw mod 21,
    over 10, less 1."""
    x = 0x2545F4914F6CDD1D

    def rnd():
        nonlocal x
        x ^= (x << 13) & M64
        x ^= x >> 7
        x ^= (x << 17) & M64
        return x
    nets = []
    for _ in range(count):
        net = net_new(6)
        for a in range(6):
            for b in range(6):
                if a != b and rnd() % 3 == 0:
                    net.edges[a].append((b, (rnd() % 21) / 10.0 - 1.0))
        nets.append(net)
    return nets

def tr_doc(net):
    return ('{"agent_count":' + str(net.node_count) + ',"relations":[' + ",".join(
        "[" + ",".join("[" + str(j) + "," + json_f64(w) + "]" for j, w in lst) + "]" for lst in net.edges) + "]}")


def read_trust_net(t, raw):
    end = serde_value_end(raw)
    got = read_struct(serde_parse(raw[:end]), ["agent_count", "relations"])
    nc = read_usize_node(got["agent_count"])
    if not is_seq(got["relations"]):
        raise Refuse()
    lists = []
    for lv in got["relations"]:
        if not is_seq(lv):
            raise Refuse()
        lst = []
        for ev in lv:
            if not (is_seq(ev) and len(ev) == 2):
                raise Refuse()
            lst.append((read_usize_node(ev[0]), read_f64_node(ev[1])))
        lists.append(lst)
    net = Net(nc, lists)
    tr_validate(t, net)
    if raw[end:].strip(b" \t\n\r"):
        raise Refuse()
    return net


def read_trust_relation(t, raw):
    end = serde_value_end(raw)
    got = read_struct(serde_parse(raw[:end]), ["truster", "trustee", "trust_level"])
    a, b = read_usize_node(got["truster"]), read_usize_node(got["trustee"])
    level = read_f64_node(got["trust_level"])
    tr_level(t, level, "trust_level")
    if raw[end:].strip(b" \t\n\r"):
        raise Refuse()
    return a, b, level


def gen_trust():
    m = g.Module("trust")
    t = error_templates()
    for snippet in TRUST_SNIPPETS + TRUST_PROP_SNIPPETS:
        rustsrc.require("trust", snippet)
    rng = Rng(0x74727573)                     # "trus"

    def row(fn, cls, ins, compute, text):
        try:
            outs = compute()
        except Fail as f:
            outs = f.toks
        m.row(fn, cls, ins, outs, text=f"{text} -> {g.human_list(outs[:12])}")
    rel = lambda a, b, w: [g.i(i64(a)), g.i(i64(b)), g.f(w)]   # noqa: E731
    # TrustRelation: the level at its edges and at the special values; agents as usizes.
    rels = [(0, 1, 0.5), (0, 1, 1.5), (0, 1, -1.5), (0, 1, NAN), (0, 1, 1.0), (0, 1, -1.0), (0, 1, 0.0), (0, 1, -0.0),
            (M64, 1 << 63, 0.25), (5, 5, 1.0000000000000002), (2, 3, -1.0000000000000002), (7, 0, SUB)]
    for x in SPECIAL:
        rels.append((1, 2, x))
    for a, b, w in rels:
        row("TrustRelation::new", "A", rel(a, b, w),
            lambda a=a, b=b, w=w: tr_level(t, w, "trust_level") or rel(a, b, w), f"TrustRelation::new({a}, {b}, {w!r})")
    for a, b, w in [(0, 1, 0.7), (M64, 3, -1.0), (2, 2, NAN), (1, 0, -0.0)]:
        m.row("TrustRelation::to_json", "A", rel(a, b, w),
              [g.s('{"truster":' + str(a) + ',"trustee":' + str(b) + ',"trust_level":' + json_f64(w) + "}")])
    rdocs = ['{"truster":0,"trustee":1,"trust_level":0.7}', ' [3, 4, -0.25] ',
             '{"truster":0,"trustee":1,"trust_level":2.0}', '{"truster":0,"trustee":1,"trust_level":2.0} x',
             '{"truster":0,"trustee":1,"trust_level":1} x',
             '{"truster":9223372036854775808,"trustee":1,"trust_level":1}', '{"truster":0,"trustee":1}',
             '{"truster":-1,"trustee":1,"trust_level":0}',
             '{"truster":0,"trustee":1,"trust_level":null}', '{"trust_level":-1,"trustee":2,"truster":1,"x":[{}]}',
             '[0,1]', '{}', '{"truster":0,"trustee":1,"trust_level":1e400}']
    for d in rdocs:
        raw = d.encode()
        try:
            outs = rel(*read_trust_relation(t, raw))
        except Refuse:
            outs = [g.err("Deserialize")]
        except Fail as f:
            outs = f.toks
        m.row("TrustRelation::from_json", "A", [g.sb(raw)], outs)
    # add_trust sequences from new(n): every result kept, then the network.
    seqs = [(3, [(0, 1, 0.8)]), (3, [(0, 5, 0.5)]), (3, [(0, 1, 0.9)]), (2, [(0, 1, 0.9), (0, 1, 0.2)]),
            (4, [(0, 3, 0.8), (1, 3, 0.8), (2, 3, 0.8)]), (3, [(0, 2, 0.9), (1, 2, -0.3)]),
            (3, [(0, 1, 0.5), (2, 0, -1.0)]),
            (3, [(1, M64, NAN), (4, 9, 0.5), (0, 1, INF), (0, 0, -0.0), (2, 1, 1.0), (2, 1, -1.0)]), (0, [(0, 0, 0.5)])]
    for _ in range(30):
        n = rng.int(1, 10)
        ops = []
        for _ in range(rng.int(0, 25)):
            a = rng.int(0, n - 1) if rng.int(0, 6) else rng.choice([n, n + 2, M64])
            ops.append((a, rng.int(0, n - 1), rng.choice([0.5, -0.5, 1.0, -1.0, 0.25, 1.5, NAN, -0.0, 0.0])))
        seqs.append((n, ops))
    for n, ops in seqs:
        net = net_new(n)
        outs = []
        for a, b, w in ops:
            try:
                tr_add(t, net, a, b, w)
                outs.append(g.i(0))
            except Fail as f:
                outs += f.toks
        ins = [g.i(n), g.v(len(ops))] + [x for a, b, w in ops for x in (g.i(i64(a)), g.i(i64(b)), g.f(w))]
        m.row("TrustNetwork::add_trust*", "A", ins, outs + net_toks(net),
              text=f"TrustNetwork::new({n}) + {len(ops)} add_trust -> {net_label(net)}")
    # Networks for get_trust, validate, the JSON and reputation: built ones, 1.1.0's benchmark's, edited ones.
    nets = []
    for n, ops in seqs[:12]:
        net = net_new(n)
        for a, b, w in ops:
            try:
                tr_add(t, net, a, b, w)
            except Fail:
                pass
        nets.append(net)
    bench = net_new(100)
    for i in range(99):
        tr_add(t, bench, i, 99, i / 50.0 - 1.0)
    nets.append(bench)
    for _ in range(15):
        n = rng.int(1, 9)
        net = net_new(n)
        for a in range(n):
            for b in range(n):
                if rng.int(0, 2) == 0:
                    tr_add(t, net, a, b, float(rng.int(0, 20)) / 10.0 - 1.0)
        nets.append(net)
    edited = [Net(3, [[(1, 0.5)], []]), Net(2, [[(7, 0.5)], []]), Net(2, [[(1, 1.5)], []]), Net(2, [[(1, NAN)], []]),
              Net(M64, [[]]), Net(2, [[(M64, 0.5)], [(0, -1.0)]]), Net(3, [[(1, 0.5)], [(9, 0.5)], [], []]),
              Net(1, [[(0, 2.0), (0, -0.5)]]), Net(0, [])]
    for net in nets + edited:
        tk = net_toks(net)
        lab = net_label(net)
        row("TrustNetwork::validate", "A", tk, lambda net=net: tr_validate(t, net) or [],
            f"TrustNetwork::validate({lab})")
        if net.node_count < 200:
            for a, b in [(0, 1), (1, 0), (0, 0), (2, 1), (net.node_count, 0), (0, M64), (M64, 1 << 63)]:
                def get(net=net, a=a, b=b):
                    w = tr_get(net, a, b)
                    return [g.NONE if w is None else g.f(w)]
                row("TrustNetwork::get_trust", "A", tk + [g.i(i64(a)), g.i(i64(b))], get,
                    f"TrustNetwork::get_trust({lab}, {a}, {b})")
            for target in sorted(set([0, 1, 2, max(net.node_count - 1, 0), net.node_count, M64, 99])):
                row("reputation_aggregate", "B", tk + [g.i(i64(target))],
                    lambda net=net, target=target: (lambda a, s: [g.i(i64(a)), g.f(s)])(*tr_reputation(net, target)),
                    f"reputation_aggregate({lab}, {target})")
    for net in nets[:6] + edited[:3] + [Net(1, [[(0, NAN)]]), Net(M64, [])]:
        m.row("TrustNetwork::to_json", "A", net_toks(net), [g.s(tr_doc(net))])
    ndocs = ['{"agent_count":3,"relations":[[[1,0.5]],[],[[0,-1.0]]]}', '[2, [[[1, 0.5], [0, -1]], []]]',
             '{"agent_count":3,"relations":[[],[]]}', '{"agent_count":2,"relations":[[[7,0.5]],[]]}',
             '{"agent_count":2,"relations":[[[1,1.5]],[]]}', '{"agent_count":2,"relations":[[[7,0.5]],[]]} [',
             '{"agent_count":1,"relations":[[]]} [', '{"agent_count":1,"relations":[[[0,null]]]}',
             '{"agent_count":9223372036854775808,"relations":[]}',
             '{"agent_count":1,"relations":[[[9223372036854775808,1]]]}',
             '{"agent_count":1,"relations":[[[0,1,2]]]}', '{"agent_count":1,"relations":[[0]]}', '{"relations":[]}',
             '{"agent_count":0,"relations":[],"x":{"y":[]}}', '{"agent_count":1,"relations":[[[0,-0.0]]]}', '{}', '[]']
    for d in ndocs:
        raw = d.encode()
        try:
            outs = net_toks(read_trust_net(t, raw))
        except Refuse:
            outs = [g.err("Deserialize")]
        except Fail as f:
            outs = f.toks
        m.row("TrustNetwork::from_json", "A", [g.sb(raw)], outs)
    # ReputationScore: new and the JSON.
    for a, sc in [(2, 0.75), (0, 0.0), (M64, NAN), (1 << 63, -0.0), (7, 1e300)]:
        toks = [g.i(i64(a)), g.f(sc)]
        m.row("ReputationScore::new", "A", toks, toks, text=f"ReputationScore::new({a}, {sc!r})")
        m.row("ReputationScore::to_json", "A", toks, [g.s('{"agent":' + str(a) + ',"score":' + json_f64(sc) + "}")])
    sdocs = ['{"agent":2,"score":0.75}', '[7, -0.5e0]', '{"agent":-1,"score":1}', '{"agent":1.0,"score":1}',
             '{"agent":9223372036854775808,"score":1}', '{"agent":1,"score":null}', '{"score":1,"agent":0}',
             '{"agent":1}',
             '[1]', '{"agent":1,"score":1} x', '{"agent":1,"score":1e400}']
    for d in sdocs:
        raw = d.encode()
        try:
            got = read_struct(serde_parse(raw), ["agent", "score"])
            outs = [g.i(i64(read_usize_node(got["agent"]))), g.f(read_f64_node(got["score"]))]
        except Refuse:
            outs = [g.err("Deserialize")]
        m.row("ReputationScore::from_json", "A", [g.sb(raw)], outs)
    # trust_decay (C): 1.1.0's tests' and benchmark's calls, each check's edges and order, a grid, seeded calls.
    decays = [(0.8, 0.0, 0.5), (0.8, 10.0, 0.1), (-0.5, 5.0, 0.2), (0.5, 1.0, -0.1), (NAN, -1.0, -1.0),
              (0.5, -1.0, -1.0), (0.5, 1.0, INF), (1.5, 0.0, 0.0), (-0.0, 3.0, 0.5), (1.0, 0.0, 0.0),
              (-1.0, 1e300, 1e300), (1.0, 700.0, 1.0), (1.0, 745.0, 1.0), (0.25, SUB, SUB), (1.0, MAX, 0.0),
              (1.0, 0.0, MAX)]
    for x in SPECIAL:
        decays += [(x, 1.0, 0.5), (0.5, x, 0.5), (0.5, 1.0, x)]
    for lv in (-1.0, -0.3, 0.0, 0.6, 1.0):
        for ts in (0.0, 0.5, 2.0, 30.0):
            for rate in (0.0, 0.05, 0.7, 3.0):
                decays.append((lv, ts, rate))
    for _ in range(60):
        decays.append((rng.unit() * 2.0 - 1.0, rng.unit() * 50.0, rng.unit() * 2.0))
    for lv, ts, rate in decays:
        row("trust_decay", "C", [g.f(lv), g.f(ts), g.f(rate)],
            lambda lv=lv, ts=ts, rate=rate: [g.f(tr_decay(t, lv, ts, rate))], f"trust_decay({lv!r}, {ts!r}, {rate!r})")
    # betrayal_impact (B): 1.1.0's tests' calls (its 21 × 11 grid among them), each check's edges, signed zeros.
    betrayals = [(0.8, 1.0), (0.8, 0.0), (0.8, 0.5), (0.5, 1.5), (0.5, -0.1), (-0.5, 0.5), (-0.8, 1.0), (0.0, 1.0),
                 (-0.0, 0.5), (-0.0, 0.0), (1.5, NAN), (0.5, NAN), (-1.0, 1.0), (1.0, 1.0), (-1.0, 0.0), (SUB, 1.0),
                 (-SUB, 0.5), (0.3, 0.1)]
    for i in range(-10, 11):
        for j in range(0, 11):
            betrayals.append((i / 10.0, j / 10.0))
    for x in SPECIAL:
        betrayals += [(x, 0.5), (0.5, x)]
    for cur, sev in betrayals:
        row("betrayal_impact", "B", [g.f(cur), g.f(sev)], lambda cur=cur, sev=sev: [g.f(tr_betrayal(t, cur, sev))],
            f"betrayal_impact({cur!r}, {sev!r})")
    gen_trust_propagation(m, t, row)
    return m


def gen_trust_propagation(m, t, row):
    """trust_propagation's rows (M5b part 2), class B: 1.1.0's tests' and benchmarks' calls, each check's edges and
    order, edited networks and seeded signed ones. A row is the network's tokens, then source, target, max_hops and
    decay."""
    rng = Rng(0x70726F70)                     # "prop"

    def prop(net, s_, tg, hops, d):
        row("trust_propagation", "B", net_toks(net) + [g.i(i64(s_)), g.i(i64(tg)), g.i(i64(hops)), g.f(d)],
            lambda: [g.f(tr_propagation(t, net, s_, tg, hops, d))],
            f"trust_propagation({net_label(net)}, {s_}, {tg}, {hops}, {d!r})")

    def build(n, ops):
        net = net_new(n)
        for a, b, w in ops:
            tr_add(t, net, a, b, w)
        return net
    chain3 = build(3, [(0, 1, 0.8), (1, 2, 0.8)])
    chain4 = build(4, [(0, 1, 0.8), (1, 2, 0.8), (2, 3, 0.8)])
    # 1.1.0's tests: direct, two hops, no path, the hop limit, self, the four refusals, the best path, the signed
    # order (both orders), only distrust, and the integration test's chain.
    prop(build(3, [(0, 1, 0.8)]), 0, 1, 3, 0.9)
    prop(chain3, 0, 2, 3, 1.0)
    prop(net_new(3), 0, 2, 5, 0.9)
    prop(chain4, 0, 3, 2, 0.9)
    prop(chain4, 0, 3, 3, 0.9)
    prop(net_new(3), 1, 1, 3, 0.9)
    for s_, tg, hops, d in [(0, 5, 3, 0.9), (0, 1, 0, 0.9), (0, 1, 3, 0.0), (0, 1, 3, 1.5)]:
        prop(net_new(3), s_, tg, hops, d)
    prop(build(3, [(0, 2, 0.1), (0, 1, 0.9), (1, 2, 0.9)]), 0, 2, 3, 0.9)
    for first, second in [(1, 2), (2, 1)]:
        prop(build(5, [(0, first, 1.0), (0, second, 1.0), (1, 3, 0.1), (2, 3, -0.9), (3, 4, -1.0)]), 0, 4, 5, 0.9)
    prop(build(2, [(0, 1, -0.6)]), 0, 1, 3, 0.5)
    chain_09 = build(4, [(0, 1, 0.9), (1, 2, 0.9), (2, 3, 0.9)])
    prop(chain_09, 0, 1, 5, 0.9)
    prop(chain_09, 0, 3, 5, 0.9)
    # test_propagation_layer_width_is_bounded's layered network: 20 levels of 8, fully joined level to level.
    levels, width = 20, 8
    n = levels * width + 1
    dag = net_new(n)
    for lv in range(levels - 1):
        for a in range(width):
            for b in range(width):
                w = -0.9 if (a + b + lv) % 3 == 0 else 0.5 + 0.05 * b
                tr_add(t, dag, lv * width + a, (lv + 1) * width + b, w)
    for a in range(width):
        tr_add(t, dag, n - 1, a, 1.0)
    prop(dag, n - 1, n - 2, levels + 1, 0.95)
    prop(dag, n - 1, 3 * width + 2, 4, 0.95)
    # test_propagation_matches_brute_force_on_signed_graphs: its first 40 networks, hops 1 to 4.
    for net in tr_xorshift_nets(40):
        for hops in range(1, 5):
            prop(net, 0, 5, hops, 0.8)
    # The benchmarks: the 100-agent chain and the dense signed 50.
    bench_chain = build(100, [(i, i + 1, 0.8) for i in range(99)])
    prop(bench_chain, 0, 50, 60, 0.9)
    bench_signed = net_new(50)
    for a in range(50):
        for k in range(1, 5):
            b = (a * 7 + k * 13) % 50
            if a != b:
                tr_add(t, bench_signed, a, b, ((a * 31 + k * 17) % 21) / 10.0 - 1.0)
    prop(bench_signed, 0, 49, 4, 0.9)
    # Each check's edges and order: the agents (the larger named, as usizes), the shape before max_hops, max_hops
    # before the decay, the decay at the special values and its edges, the self case after the checks.
    signed3 = build(3, [(0, 1, 0.5), (1, 2, -0.5)])
    short = Net(3, [[(1, 0.5)], []])
    for s_, tg in [(3, 0), (0, 3), (5, 7), (M64, 0), (1 << 63, 1), (2, M64)]:
        prop(signed3, s_, tg, 3, 0.9)
    prop(short, 0, 1, 3, 0.9)
    prop(short, 5, 1, 3, 0.9)
    prop(short, 0, 1, 0, NAN)
    prop(signed3, 0, 1, 0, NAN)
    for d in SPECIAL + [1.0000000000000002, 0.9999999999999999, 0.1]:
        prop(signed3, 0, 2, 3, d)
    prop(signed3, 2, 2, 3, NAN)
    prop(signed3, 2, 2, 3, 0.5)
    for hops in [1, 2, 3, M64, 1 << 63]:
        prop(signed3, 0, 2, hops, 0.9)
        prop(chain_09, 0, 3, hops, 1.0)
    # Edited networks (1.1.0's public fields): a target out of range the search reaches, and one it doesn't; NaN,
    # infinite and growing levels; signed zeros; a node first reached by a NaN candidate, then by a value, in one layer.
    oob = Net(3, [[(1, 0.5)], [(9, 0.5)], []])
    prop(oob, 0, 2, 3, 0.9)
    prop(oob, 0, 1, 1, 0.9)
    prop(oob, 2, 0, 3, 0.9)
    prop(Net(2, [[(M64, 0.5)], []]), 0, 1, 2, 0.9)
    prop(Net(3, [[(1, NAN), (2, 0.5)], [(2, 0.5)], []]), 0, 2, 3, 0.9)
    nan_first = Net(4, [[(1, 1.0), (2, 1.0)], [(3, NAN)], [(3, 0.5)], []])
    prop(nan_first, 0, 3, 3, 0.9)
    prop(Net(4, [[(1, 1.0), (2, -1.0)], [(3, NAN)], [(3, 0.5)], []]), 0, 3, 3, 0.9)
    prop(Net(4, [[(1, -1.0), (2, 1.0)], [(3, NAN)], [(3, -0.5)], [(1, 0.5)]]), 0, 3, 4, 0.9)
    prop(Net(3, [[(1, INF)], [(2, 0.0)], []]), 0, 2, 3, 1.0)
    prop(Net(3, [[(1, INF)], [(2, 0.5)], []]), 0, 2, 3, 1.0)
    prop(Net(3, [[(1, -INF), (2, 0.5)], [(2, -1.0)], []]), 0, 2, 3, 0.5)
    prop(Net(3, [[(1, 1.0), (2, MAX)], [(2, MAX)], []]), 0, 2, 3, 1.0)
    grow = Net(2, [[(1, 2.0)], [(0, 2.0)]])
    prop(grow, 0, 1, 3000, 1.0)
    prop(grow, 0, 1, 7, 0.75)
    prop(Net(2, [[(1, -2.0)], [(0, 2.0)]]), 0, 1, 3000, 1.0)
    prop(Net(2, [[(1, -2.0)], [(0, 2.0)]]), 1, 0, 9, 0.5)
    prop(build(3, [(0, 1, 0.0), (1, 2, -0.5)]), 0, 2, 3, 0.9)
    prop(build(3, [(0, 1, -0.0), (1, 2, 0.5)]), 0, 2, 3, 0.9)
    prop(build(4, [(0, 1, 0.5), (0, 2, -0.5), (1, 3, 0.0), (2, 3, 0.0)]), 0, 3, 3, 0.9)
    prop(build(4, [(0, 2, -0.5), (0, 1, 0.5), (2, 3, 0.0), (1, 3, 0.0)]), 0, 3, 3, 0.9)
    prop(build(3, [(0, 1, SUB), (1, 2, SUB)]), 0, 2, 3, 1.0)
    cycle = build(3, [(0, 1, 1.0), (1, 0, 1.0), (1, 2, -1.0), (2, 0, -1.0)])
    prop(cycle, 1, 0, M64, 1.0)
    prop(cycle, 0, 2, 6, 1.0)
    prop(build(2, [(0, 0, 0.5), (0, 1, -0.6), (1, 1, 0.5)]), 0, 1, 12, 0.9)
    # Seeded signed networks: 30 of 2 to 12 agents, levels on a grid with signed zeros and seeded ones, three queries
    # each over hops 1 to 8 and four decays.
    grid = [1.0, -1.0, 0.5, -0.5, 0.9, -0.9, 0.0, -0.0, 0.25, -0.75]
    for _ in range(30):
        n = rng.int(2, 12)
        net = net_new(n)
        for a in range(n):
            for b in range(n):
                if rng.int(0, 3) == 0:
                    w = rng.choice(grid) if rng.int(0, 1) else round(rng.unit() * 2.0 - 1.0, 3)
                    tr_add(t, net, a, b, w)
        for _ in range(3):
            prop(net, rng.int(0, n - 1), rng.int(0, n - 1), rng.int(1, 8), rng.choice([1.0, 0.9, 0.5, 0.3]))


# ── contagion (M6 part 1): the types and the steps, transcribed from contagion.rs ──

CONTAGION_SNIPPETS = (
    'SanghaError::InvalidNetwork(format!("neighbor index {j} out of bounds for {n} agents"))',
    'validate_finite(valence, "valence")?; validate_finite(susceptibility, "susceptibility")?; if '
    '!(0.0..=1.0).contains(&valence) { return Err(SanghaError::ComputationError(format!( "valence must be in [0, 1], '
    'got {valence}" ))); } if !(0.0..=1.0).contains(&susceptibility) { return '
    'Err(SanghaError::ComputationError(format!( "susceptibility must be in [0, 1], got {susceptibility}" ))); } '
    'Ok(Self { valence, susceptibility, })',
    'validate_finite(self.valence, "valence")?; validate_finite(self.susceptibility, "susceptibility")?; if '
    '!(0.0..=1.0).contains(&self.valence) {',
    'validate_non_negative(s, "s")?; validate_non_negative(i, "i")?; let total = s + i; if (total - 1.0).abs() > 1e-6 '
    '{ return Err(SanghaError::ComputationError(format!( "s + i must equal 1.0, got {total}" ))); } Ok(Self { s, i })',
    'validate_non_negative(mimicry_rate, "mimicry_rate")?; validate_non_negative(feedback_strength, '
    '"feedback_strength")?; Ok(Self {',
    'validate_non_negative(self.mimicry_rate, "mimicry_rate")?; validate_non_negative(self.feedback_strength, '
    '"feedback_strength") }',
    'validate_positive(dt, "dt")?; config.validate()?; if states.len() != adjacency.len() { return '
    'Err(SanghaError::ComputationError(format!( "states length {} != adjacency length {}", states.len(), '
    'adjacency.len() ))); } for state in states { state.validate()?; }',
    'let mut weight_sum = 0.0; let mut weighted_valence = 0.0; for &(j, w) in neighbors { let neighbor = '
    'states.get(j).ok_or_else(|| neighbor_out_of_bounds(j, n))?; validate_finite_at(w, "adjacency weight of agent", '
    'i)?; weight_sum += w; weighted_valence += w * neighbor.valence; } let influence_sum = weighted_valence - '
    'state.valence * weight_sum; let mimicry = state.susceptibility * config.mimicry_rate * influence_sum; let '
    'expressed = if weight_sum > 0.0 { weighted_valence / weight_sum } else { state.valence }; let feedback = '
    'config.feedback_strength * (expressed - state.valence); let dv = mimicry + feedback; let new_valence = '
    'finite_result(state.valence + dt * dv, "valence")?.clamp(0.0, 1.0);',
    'validate_non_negative(s, "s")?; validate_non_negative(i, "i")?; validate_positive(beta, "beta")?; '
    'validate_positive(gamma, "gamma")?; validate_positive(dt, "dt")?; let ds = -beta * s * i + gamma * i; let di = '
    'beta * s * i - gamma * i; let new_s = finite_result(s + ds * dt, "s")?.max(0.0); let new_i = finite_result(i + di '
    '* dt, "i")?.max(0.0); let total = new_s + new_i; if total > 0.0 { Ok(SisState { s: new_s / total, i: new_i / '
    'total, }) } else { Ok(SisState { s: 1.0, i: 0.0 }) }',
    'validate_positive(beta, "beta")?; validate_positive(gamma, "gamma")?; if beta > gamma { Ok(1.0 - gamma / beta) } '
    'else { Ok(0.0) }',
    'validate_non_negative(decay, "decay")?; validate_positive(dt, "dt")?; if moods.len() != adjacency.len() { return '
    'Err(SanghaError::ComputationError(format!( "moods length {} != adjacency length {}", moods.len(), adjacency.len() '
    '))); } let n = moods.len(); for (i, &mood) in moods.iter().enumerate() { validate_finite_at(mood, "moods", i)?; }',
    'let mut diffusion = 0.0; for &(j, w) in neighbors { let other = *moods.get(j).ok_or_else(|| '
    'neighbor_out_of_bounds(j, n))?; validate_finite_at(w, "adjacency weight of agent", i)?; diffusion += w * (other - '
    'mood); } let decay_term = decay * (mood - 0.5); let new_mood = finite_result(mood + dt * diffusion - dt * '
    'decay_term, "mood")?; new_moods.push(new_mood.clamp(0.0, 1.0));',
    'validate_positive(epsilon, "epsilon")?; if states.len() <= 1 { return Ok(true); } let mean: f64 = '
    'states.iter().map(|s| s.valence).sum::<f64>() / states.len() as f64; Ok(states.iter().all(|s| (s.valence - '
    'mean).abs() < epsilon))',
)


def ct_es_check(t, v, su):
    v_finite(v, "valence", t)
    v_finite(su, "susceptibility", t)
    if not 0.0 <= v <= 1.0:
        fail(f"valence must be in [0, 1], got {rust_display(v)}")
    if not 0.0 <= su <= 1.0:
        fail(f"susceptibility must be in [0, 1], got {rust_display(su)}")


def ct_sis_check(t, s, i, tol):
    v_non_negative(s, "s", t)
    v_non_negative(i, "i", t)
    total = s + i
    if abs(total - 1.0) > tol:
        fail(f"s + i must equal 1.0, got {rust_display(total)}")


def ct_hc_check(t, rate, strength):
    v_non_negative(rate, "mimicry_rate", t)
    v_non_negative(strength, "feedback_strength", t)


def ct_oob(j, n):
    fail(f"neighbor index {j} out of bounds for {n} agents", "InvalidNetwork")


def ct_hatfield(t, states, adj, cfg, dt):
    """hatfield_contagion_step, transcribed: the checks in order, then one pass per agent."""
    v_positive(dt, "dt", t)
    ct_hc_check(t, *cfg)
    if len(states) != len(adj):
        fail(f"states length {len(states)} != adjacency length {len(adj)}")
    for v, su in states:
        ct_es_check(t, v, su)
    n = len(states)
    out = []
    for i, ((v, su), neighbors) in enumerate(zip(states, adj)):
        weight_sum, weighted = 0.0, 0.0
        for j, w in neighbors:
            if j >= n:
                ct_oob(j, n)
            v_range_at(w, "adjacency weight of agent", i, math.isfinite, "finite", t)
            weight_sum = weight_sum + w
            weighted = weighted + w * states[j][0]
        influence = weighted - v * weight_sum
        mimicry = su * cfg[0] * influence
        expressed = weighted / weight_sum if weight_sum > 0.0 else v
        feedback = cfg[1] * (expressed - v)
        dv = mimicry + feedback
        out.append((rclamp(finite_result(v + dt * dv, "valence", t), 0.0, 1.0), su))
    return out


def ct_sis_step(t, s, i, beta, gamma, dt):
    v_non_negative(s, "s", t)
    v_non_negative(i, "i", t)
    v_positive(beta, "beta", t)
    v_positive(gamma, "gamma", t)
    v_positive(dt, "dt", t)
    ds = -beta * s * i + gamma * i
    di = beta * s * i - gamma * i
    new_s = rmax(finite_result(s + ds * dt, "s", t), 0.0)
    new_i = rmax(finite_result(i + di * dt, "i", t), 0.0)
    total = new_s + new_i
    if total > 0.0:
        return new_s / total, new_i / total
    return 1.0, 0.0


def ct_endemic(t, beta, gamma):
    v_positive(beta, "beta", t)
    v_positive(gamma, "gamma", t)
    return 1.0 - gamma / beta if beta > gamma else 0.0


def ct_mood(t, moods, adj, decay, dt):
    v_non_negative(decay, "decay", t)
    v_positive(dt, "dt", t)
    if len(moods) != len(adj):
        fail(f"moods length {len(moods)} != adjacency length {len(adj)}")
    n = len(moods)
    for i, m in enumerate(moods):
        v_range_at(m, "moods", i, math.isfinite, "finite", t)
    out = []
    for i, (mood, neighbors) in enumerate(zip(moods, adj)):
        diffusion = 0.0
        for j, w in neighbors:
            if j >= n:
                ct_oob(j, n)
            v_range_at(w, "adjacency weight of agent", i, math.isfinite, "finite", t)
            diffusion = diffusion + w * (moods[j] - mood)
        decay_term = decay * (mood - 0.5)
        out.append(rclamp(finite_result(mood + dt * diffusion - dt * decay_term, "mood", t), 0.0, 1.0))
    return out


def ct_converged(t, states, eps):
    v_positive(eps, "epsilon", t)
    if len(states) <= 1:
        return True
    mean = rsum([v for v, _ in states]) / float(len(states))
    return all(abs(v - mean) < eps for v, _ in states)


def ct_states_toks(states):
    return [g.v(len(states))] + [x for v, su in states for x in (g.f(v), g.f(su))]


def ct_adj_toks(adj):
    toks = [g.v(len(adj))]
    for lst in adj:
        toks.append(g.v(len(lst)))
        for j, w in lst:
            toks += [g.i(i64(j)), g.f(w)]
    return toks


def ct_pair_doc(k0, x, k1, y):
    return '{"' + k0 + '":' + json_f64(x) + ',"' + k1 + '":' + json_f64(y) + "}"


def read_ct_pair(t, raw, k0, k1, check):
    end = serde_value_end(raw)
    got = read_struct(serde_parse(raw[:end]), [k0, k1])
    a, b = read_f64_node(got[k0]), read_f64_node(got[k1])
    check(a, b)
    if raw[end:].strip(b" \t\n\r"):
        raise Refuse()
    return a, b


def ct_ring(n, w=1.0):
    return [[((i + 1) % n, w), ((i + n - 1) % n, w)] for i in range(n)]


def gen_contagion():
    m = g.Module("contagion")
    t = error_templates()
    for snippet in CONTAGION_SNIPPETS:
        rustsrc.require("contagion", snippet)
    tol = rustsrc.pinned("contagion", "if (total - 1.0).abs() > 1e-6 {", "1e-6")
    rng = Rng(0x636F6E74)                     # "cont"

    def row(fn, cls, ins, compute, text):
        try:
            outs = compute()
        except Fail as f:
            outs = f.toks
        m.row(fn, cls, ins, outs, text=f"{text} -> {g.human_list(outs[:12])}")

    def from_json(fn, docs, keys, check):
        for d in docs:
            raw = d.encode()
            try:
                a, b = read_ct_pair(t, raw, keys[0], keys[1], check)
                outs = [g.f(a), g.f(b)]
            except Refuse:
                outs = [g.err("Deserialize")]
            except Fail as f:
                outs = f.toks
            m.row(fn, "A", [g.sb(raw)], outs)

    # EmotionalState: each check's edges and order, the special values in each field.
    pairs = [(0.5, 0.8), (1.5, 0.5), (0.5, -0.1), (NAN, 0.5), (0.5, NAN), (1.5, NAN), (NAN, 1.5), (-0.5, 1.5),
             (0.0, 1.0), (1.0, 0.0), (-0.0, -0.0), (1.0000000000000002, 0.5), (0.5, 1.0000000000000002),
             (-SUB, 0.5), (0.5, -SUB), (SUB, SUB), (0.7, 0.3)]
    for x in SPECIAL:
        pairs += [(x, 0.5), (0.5, x)]
    for v, su in pairs:
        row("EmotionalState::new", "A", [g.f(v), g.f(su)],
            lambda v=v, su=su: ct_es_check(t, v, su) or [g.f(v), g.f(su)], f"EmotionalState::new({v!r}, {su!r})")
        row("EmotionalState::validate", "A", [g.f(v), g.f(su)], lambda v=v, su=su: ct_es_check(t, v, su) or [],
            f"EmotionalState::validate({v!r}, {su!r})")
    for v, su in [(0.7, 0.3), (NAN, 0.5), (-0.0, 1.0), (1e300, -INF)]:
        m.row("EmotionalState::to_json", "A", [g.f(v), g.f(su)], [g.s(ct_pair_doc("valence", v, "susceptibility", su))])
    from_json("EmotionalState::from_json",
              ['{"valence":0.7,"susceptibility":0.3}', ' [0.25, 1] ', '{"valence":1.5,"susceptibility":0.5}',
               '{"valence":1.5,"susceptibility":0.5} x', '{"valence":0.5,"susceptibility":0.5} x',
               '{"susceptibility":0.5,"valence":0,"x":[1,{}]}', '{"valence":-0.0,"susceptibility":1e0}',
               '{"valence":0.5}', '{"valence":null,"susceptibility":0.5}', '{"valence":1e400,"susceptibility":0.5}',
               '{"valence":0.5,"susceptibility":-1e-320}', '[0.5]', '{}', '"x"'],
              ("valence", "susceptibility"), lambda a, b: ct_es_check(t, a, b))
    # SisState: each check, the sum's tolerance either side, an overflowing sum.
    sis = [(0.9, 0.1), (0.5, 0.6), (-0.1, 1.1), (NAN, 0.5), (0.5, NAN), (1.0, 0.0), (0.0, 1.0), (-0.0, 1.0),
           (0.5, 0.500001), (0.5, 0.5000011), (1.0, 0.000001), (1.0, 0.0000010000000001), (0.4999995, 0.5),
           (0.4999989, 0.5), (MAX, MAX), (MAX, 0.0), (0.0, 0.0), (0.3, 0.7), (0.1, 0.2)]
    for x in SPECIAL:
        sis += [(x, 0.5), (0.5, x)]
    for s_, i_ in sis:
        row("SisState::new", "A", [g.f(s_), g.f(i_)],
            lambda s_=s_, i_=i_: ct_sis_check(t, s_, i_, tol) or [g.f(s_), g.f(i_)], f"SisState::new({s_!r}, {i_!r})")
    for s_, i_ in [(0.9, 0.1), (NAN, INF), (-0.0, 1.0), (0.25, 0.75)]:
        m.row("SisState::to_json", "A", [g.f(s_), g.f(i_)], [g.s(ct_pair_doc("s", s_, "i", i_))])
    from_json("SisState::from_json",
              ['{"s":0.9,"i":0.1}', ' [1, 0] ', '{"s":0.5,"i":0.8}', '{"s":0.5,"i":0.8} [', '{"s":0.5,"i":0.5} [',
               '{"i":0.75,"s":0.25,"r":3}', '{"s":-0.0,"i":1}', '{"s":-0.1,"i":1.1}', '{"s":0.5}', '{"s":1,"i":null}',
               '{"s":1e400,"i":0}', '[0.5,0.5,0]', '{}'],
              ("s", "i"), lambda a, b: ct_sis_check(t, a, b, tol))
    # HatfieldConfig: each check's edges and order, the special values in each field.
    cfgs = [(0.5, 0.3), (-0.5, 0.1), (0.5, -0.1), (NAN, -1.0), (0.0, 0.0), (-0.0, -0.0), (MAX, MAX), (INF, 0.0),
            (0.0, INF), (-SUB, 0.0), (SUB, SUB)]
    for x in SPECIAL:
        cfgs += [(x, 0.5), (0.5, x)]
    for r_, f_ in cfgs:
        row("HatfieldConfig::new", "A", [g.f(r_), g.f(f_)],
            lambda r_=r_, f_=f_: ct_hc_check(t, r_, f_) or [g.f(r_), g.f(f_)], f"HatfieldConfig::new({r_!r}, {f_!r})")
        row("HatfieldConfig::validate", "A", [g.f(r_), g.f(f_)], lambda r_=r_, f_=f_: ct_hc_check(t, r_, f_) or [],
            f"HatfieldConfig::validate({r_!r}, {f_!r})")
    for r_, f_ in [(0.5, 0.3), (NAN, -1.0), (0.0, 1e-300)]:
        m.row("HatfieldConfig::to_json", "A", [g.f(r_), g.f(f_)],
              [g.s(ct_pair_doc("mimicry_rate", r_, "feedback_strength", f_))])
    from_json("HatfieldConfig::from_json",
              ['{"mimicry_rate":0.5,"feedback_strength":0.3}', ' [2, 0] ',
               '{"mimicry_rate":-0.5,"feedback_strength":0.1}',
               '{"mimicry_rate":-0.5,"feedback_strength":0.1} x', '{"mimicry_rate":0.5,"feedback_strength":0.1} x',
               '{"feedback_strength":0,"mimicry_rate":1e308}', '{"mimicry_rate":-0.0,"feedback_strength":-0}',
               '{"mimicry_rate":0.5}', '{"mimicry_rate":1e400,"feedback_strength":0}', '[1]', 'null'],
              ("mimicry_rate", "feedback_strength"), lambda a, b: ct_hc_check(t, a, b))

    # hatfield_contagion_step (B): 1.1.0's tests' and benchmark's calls, the integration test's run, each check's
    # order, out-of-range neighbours and non-finite weights at each agent, negative and cancelling weights, overflow
    # before a later refusal, edited states and configs, and seeded networks.
    def hat(states, adj, cfg, dt, label=None):
        ins = ct_states_toks(states) + ct_adj_toks(adj) + [g.f(cfg[0]), g.f(cfg[1]), g.f(dt)]

        def compute():
            out = ct_hatfield(t, states, adj, cfg, dt)
            return [g.v(len(out))] + [x for v, su in out for x in (g.f(v), g.f(su))]
        row("hatfield_contagion_step", "B", ins, compute,
            label or f"hatfield_contagion_step({len(states)} agents, {sum(len(x) for x in adj)} links, {cfg}, {dt!r})")
    two = [[(1, 1.0)], [(0, 1.0)]]
    hat([(0.8, 1.0), (0.2, 1.0)], two, (0.5, 0.0), 0.1)
    hat([(0.5, 1.0)], [[]], (0.5, 0.0), 0.1)
    hat([(0.8, 0.0), (0.2, 1.0)], two, (1.0, 0.0), 0.1)
    hat([(0.5, 1.0)] * 3, [[(1, 1.0), (2, 1.0)], [(0, 1.0)], [(0, 1.0)]], (0.5, 0.0), 0.1)
    hat([(0.5, 1.0)], [[], []], (0.5, 0.0), 0.1)
    hat([(0.5, 1.0)], [[(5, 1.0)]], (0.5, 0.0), 0.1)
    hat([(0.5, 1.0)], [[]], (0.5, 0.0), 0.0)
    hat([(0.2, 1.0), (0.8, 1.0)], two, (0.5, 0.0), 0.1)
    hat([(0.2, 1.0), (0.8, 1.0)], two, (0.5, 0.5), 0.1)
    ref = [(0.2, 0.8), (0.9, 0.5), (0.4, 0.5)]
    hat(ref, [[(1, 2.0), (2, 0.5)], [], []], (0.3, 0.6), 0.1)
    hat([(0.2, 0.8), (0.9, 0.5)], [[(1, NAN)], []], (0.3, 0.6), 0.1)
    hat([(0.2, 0.8)], [[]], (-1.0, 0.6), 0.1)
    hat([(NAN, 0.8)], [[]], (0.3, 0.6), 0.1)
    ring = [(i / 100.0, 0.8) for i in range(100)]
    hat(ring, ct_ring(100), (0.5, 0.0), 0.01, "hatfield_contagion_step(the benchmark's 100-agent ring)")
    states = [(0.9, 1.0), (0.1, 1.0)]
    for k in range(200):
        if k in (0, 1, 50, 199):
            hat(states, two, (0.5, 0.0), 0.1, f"hatfield_contagion_step(the integration run, step {k})")
        states = ct_hatfield(t, states, two, (0.5, 0.0), 0.1)
    # The checks' order: dt, then the config, then the lengths, then each state; neighbours and weights in turn.
    hat([(NAN, 2.0)], [[], []], (NAN, -1.0), NAN)
    hat([(NAN, 2.0)], [[], []], (NAN, -1.0), 0.1)
    hat([(NAN, 2.0)], [[], []], (0.5, -1.0), 0.1)
    hat([(NAN, 2.0)], [[], []], (0.5, 0.0), 0.1)
    hat([(0.5, 0.5), (1.5, 0.5), (NAN, 0.5)], [[], [], []], (0.5, 0.0), 0.1)
    hat([(0.5, 0.5), (0.5, 0.5), (0.5, 0.5)], [[(1, 1.0)], [(0, INF), (7, 1.0)], [(M64, 1.0)]], (0.5, 0.0), 0.1)
    hat([(0.5, 0.5), (0.5, 0.5), (0.5, 0.5)], [[(1, 1.0)], [(7, NAN)], [(M64, 1.0)]], (0.5, 0.0), 0.1)
    hat([(0.5, 0.5), (0.5, 0.5)], [[(1, -INF)], [(9, 1.0)]], (0.5, 0.0), 0.1)
    hat([(0.5, 0.5), (0.5, 0.5)], [[(1 << 63, 1.0)], []], (0.5, 0.0), 0.1)
    for dt in [SUB, 1e-300, 1.0, 10.0, MAX, -0.0, -1.0, INF]:
        hat([(0.2, 1.0), (0.8, 1.0)], two, (0.5, 0.5), dt)
    # Weights: negative, cancelling to 0, huge (an overflow at agent 0 before a refusal at agent 1), subnormal.
    hat([(0.2, 1.0), (0.8, 1.0), (0.5, 0.5)], [[(1, -1.0), (2, 1.0)], [(0, -2.0)], [(0, 1.0), (1, -1.0)]],
        (0.5, 0.5), 0.1)
    hat([(0.2, 1.0), (0.8, 1.0)], [[(1, 1e308), (1, 1e308)], [(5, 1.0)]], (0.5, 0.5), 0.1)
    hat([(0.2, 1.0), (0.8, 1.0)], [[(1, 1e308)], [(0, 1e308)]], (MAX, 0.0), 1.0)
    hat([(0.2, 1.0), (0.8, 1.0)], [[(1, SUB)], [(0, -SUB)]], (0.5, 0.5), 0.1)
    hat([(0.0, 1.0), (1.0, 1.0)], two, (1e300, 1e300), 1e300)
    hat([(-0.0, 1.0), (0.0, 1.0)], two, (0.5, 0.5), 0.1)
    hat([], [], (0.5, 0.5), 0.1)
    hat([(0.3, 0.6), (0.7, 0.2), (0.1, 0.9)], [[(0, 1.0), (0, 0.5)], [(1, 2.0)], [(0, 0.25), (1, 0.25), (2, 0.25)]],
        (0.4, 0.2), 0.05)
    for _ in range(40):
        n = rng.int(1, 12)
        st = [(rng.choice([0.0, 1.0, 0.5, rng.unit()]), rng.choice([0.0, 1.0, rng.unit()])) for _ in range(n)]
        adj = [[(rng.int(0, n - 1), rng.choice([1.0, 0.5, -0.5, 2.0, rng.unit() * 3.0 - 1.0]))
                for _ in range(rng.int(0, 4))] for _ in range(n)]
        hat(st, adj, (rng.choice([0.0, 0.5, 1.0, rng.unit()]), rng.choice([0.0, 0.3, rng.unit()])),
            rng.choice([0.01, 0.1, 1.0, rng.unit()]))
    # sis_step (B): 1.1.0's tests' and benchmark's calls, each check's order, the clamp and renormalisation, the
    # empty state, overflow, signed zeros, a grid and seeded calls.

    def sis_row(args):
        row("sis_step", "B", [g.f(x) for x in args], lambda: [g.f(x) for x in ct_sis_step(t, *args)],
            f"sis_step{tuple(args)!r}")
    calls = [(0.9, 0.1, 0.5, 0.2, 0.01), (0.9, 0.1, 0.1, 0.5, 0.1), (0.01, 0.99, 0.5, 10.0, 1.0),
             (0.0, 0.0, 1.0, 1.0, 1.0), (NAN, -1.0, 0.0, 0.0, 0.0), (0.5, -1.0, 0.0, 0.0, 0.0),
             (0.5, 0.5, 0.0, 0.0, 0.0), (0.5, 0.5, 1.0, -0.0, 0.0), (0.5, 0.5, 1.0, 1.0, INF),
             (-0.0, -0.0, 1.0, 1.0, 1.0), (1.0, 0.0, 1.0, 1.0, 1.0), (0.0, 1.0, 1.0, 1.0, 1.0),
             (0.5, 0.5, MAX, 1.0, MAX), (1e300, 1e300, 1e300, 1.0, 1.0), (0.5, 0.5, 1.0, 1e300, 1e10),
             (0.999, 0.001, 3.0, 0.1, 0.5), (SUB, SUB, SUB, SUB, SUB)]
    for x in SPECIAL:
        calls += [(x, 0.1, 0.5, 0.2, 0.01), (0.9, x, 0.5, 0.2, 0.01), (0.9, 0.1, x, 0.2, 0.01),
                  (0.9, 0.1, 0.5, x, 0.01), (0.9, 0.1, 0.5, 0.2, x)]
    for s_ in (0.0, 0.3, 1.0):
        for b in (0.1, 2.0):
            for gm in (0.05, 1.5):
                for dt in (0.01, 1.0):
                    calls.append((s_, 1.0 - s_, b, gm, dt))
    for _ in range(40):
        s_ = rng.unit()
        calls.append((s_, 1.0 - s_, rng.unit() * 3.0, rng.unit() * 3.0, rng.unit()))
    for c in calls:
        sis_row(c)
    # sis_endemic_equilibrium (B): 1.1.0's tests', β = γ and either side, each check, the special values, seeded.
    eqs = [(0.5, 0.2), (0.2, 0.5), (0.5, 0.5), (0.5000000000000001, 0.5), (MAX, SUB), (SUB, MAX), (1e-300, 1e-301),
           (NAN, -1.0), (0.5, -0.0), (-0.0, 0.5)]
    for x in SPECIAL:
        eqs += [(x, 0.5), (0.5, x)]
    for _ in range(30):
        eqs.append((rng.unit() * 2.0, rng.unit() * 2.0))
    for b, gm in eqs:
        row("sis_endemic_equilibrium", "B", [g.f(b), g.f(gm)], lambda b=b, gm=gm: [g.f(ct_endemic(t, b, gm))],
            f"sis_endemic_equilibrium({b!r}, {gm!r})")

    # mood_propagation (B): 1.1.0's tests' and benchmark's calls, each check's order, neighbours and weights at each
    # agent, the clamp, overflow, signed zeros and seeded networks.
    def mood(moods, adj, decay, dt, label=None):
        ins = [g.v(len(moods))] + [g.f(x) for x in moods] + ct_adj_toks(adj) + [g.f(decay), g.f(dt)]

        def compute():
            out = ct_mood(t, moods, adj, decay, dt)
            return [g.v(len(out))] + [g.f(x) for x in out]
        row("mood_propagation", "B", ins, compute,
            label or f"mood_propagation({len(moods)} moods, {sum(len(x) for x in adj)} links, {decay!r}, {dt!r})")
    mood([0.8, 0.2], two, 0.0, 0.1)
    mood([0.9], [[]], 1.0, 0.1)
    mood([0.5, 0.5, 0.5], [[(1, 1.0)], [(0, 1.0), (2, 1.0)], [(1, 1.0)]], 0.0, 0.1)
    mood([0.5], [[(5, 1.0)]], 0.0, 0.1)
    mood([0.7], [[]], 0.0, 0.1)
    mood([0.2, 0.8], [[(1, INF)], []], 0.0, 0.1)
    mood([i / 100.0 for i in range(100)], ct_ring(100), 0.1, 0.01, "mood_propagation(the benchmark's 100-agent ring)")
    mood([NAN, 0.5], [[], []], NAN, NAN)
    mood([NAN, 0.5], [[], []], 0.1, NAN)
    mood([NAN, 0.5], [[], [], []], 0.1, 0.1)
    mood([0.5, INF], [[], []], 0.1, 0.1)
    mood([0.5, 0.5, 0.5], [[(1, 1.0)], [(0, NAN), (7, 1.0)], [(M64, 1.0)]], 0.1, 0.1)
    mood([0.5, 0.5], [[(1 << 63, 1.0)], []], 0.1, 0.1)
    mood([0.0, 1.0], [[(1, 1e308), (1, 1e308)], [(9, 1.0)]], 0.0, 1.0)
    mood([0.0, 1.0], two, MAX, MAX)
    mood([1e300, -1e300], two, 0.5, 0.1)
    mood([-0.0, 0.5], [[], []], 0.0, 0.1)
    mood([0.5, -0.0], [[(1, -1.0)], [(0, 2.0)]], 1.0, 0.5)
    mood([], [], 0.1, 0.1)
    for decay, dt in [(-0.0, SUB), (-SUB, 0.1), (0.0, -0.0), (1e308, 1e308), (INF, 1.0), (0.5, INF)]:
        mood([0.3, 0.6], two, decay, dt)
    for _ in range(40):
        n = rng.int(1, 12)
        ms = [rng.choice([0.0, 1.0, 0.5, rng.unit(), rng.unit() * 4.0 - 2.0]) for _ in range(n)]
        adj = [[(rng.int(0, n - 1), rng.choice([1.0, 0.5, -0.5, 2.0, rng.unit() * 3.0 - 1.0]))
                for _ in range(rng.int(0, 4))] for _ in range(n)]
        mood(ms, adj, rng.choice([0.0, 0.1, 1.0, rng.unit()]), rng.choice([0.01, 0.1, 1.0, rng.unit()]))

    # emotional_convergence (A, its boolean): 1.1.0's tests', the strict `<` at epsilon, the checks, unchecked states.
    def conv(states, eps, label=None):
        row("emotional_convergence", "A", ct_states_toks(states) + [g.f(eps)],
            lambda: [g.i(1 if ct_converged(t, states, eps) else 0)],
            label or f"emotional_convergence({states[:3]}{'…' if len(states) > 3 else ''}, {eps!r})")
    conv([(0.5, 1.0), (0.5, 0.5)], 0.01)
    conv([(0.1, 1.0), (0.9, 1.0)], 0.01)
    conv([(0.5, 1.0)], 0.01)
    conv([(0.5, 1.0)], 0.0)
    conv([], 0.01)
    conv([], NAN)
    conv(states, 0.01, "emotional_convergence(the integration run after 200 steps, 0.01)")
    conv([(0.25, 1.0), (0.75, 1.0)], 0.25)
    conv([(0.25, 1.0), (0.75, 1.0)], 0.25000000000000006)
    conv([(0.1, 1.0), (0.2, 1.0), (0.3, 1.0)], 0.1)
    conv([(NAN, 1.0), (0.5, 1.0)], 1.0)
    conv([(2.0, -1.0), (2.0, 5.0)], 0.5)
    conv([(MAX, 1.0), (MAX, 1.0)], 1.0)
    conv([(-0.0, 1.0), (0.0, 1.0)], SUB)
    for eps in SPECIAL:
        conv([(0.4, 1.0), (0.6, 1.0)], eps)
    for _ in range(30):
        n = rng.int(2, 9)
        base = rng.unit()
        conv([(base + rng.unit() * 0.02, rng.unit()) for _ in range(n)], rng.choice([0.01, 0.02, 0.05]))
    gen_threshold(m, t, row)
    return m


# contagion_threshold (M6 part 2), pinned whole but its comments: the checks, the retry, the power iteration.
THRESHOLD_SNIPPETS = (
    'let n = adjacency.len(); if n == 0 { return Err(SanghaError::ComputationError("empty network".into())); } let mut '
    'max_row_sum = 0.0_f64; for (i, neighbors) in adjacency.iter().enumerate() { let mut row_sum = 0.0; for &(j, w) in '
    'neighbors { if j >= n { return Err(neighbor_out_of_bounds(j, n)); } validate_non_negative_at(w, "adjacency weight '
    'of agent", i)?; row_sum += w; } max_row_sum = max_row_sum.max(row_sum); } if max_row_sum == 0.0 { return '
    'Err(zero_spectral_radius()); } if !max_row_sum.is_finite() { return Err(SanghaError::SimulationFailed( "adjacency '
    'row sums overflow".into(), )); }',
    'let mut v = vec![1.0 / sqrt(n as f64); n]; let mut w = vec![0.0; n]; let lambda = match '
    'power_iteration(adjacency, 0.0, &mut v, &mut w)? { Some(lambda) => lambda, None => { v.fill(1.0 / sqrt(n as '
    'f64)); let shifted = power_iteration(adjacency, max_row_sum, &mut v, &mut w)?.ok_or_else(|| { '
    'SanghaError::SimulationFailed( "power iteration did not converge after 1000 iterations".into(), ) })?; shifted - '
    'max_row_sum } }; if lambda <= 0.0 { return Err(zero_spectral_radius()); } Ok(1.0 / lambda)',
    'SanghaError::SimulationFailed("adjacency matrix has zero spectral radius".into())',
    'const MAX_ITER: usize = 1000; const TOL: f64 = 1e-10; let mut lambda = 0.0; for _ in 0..MAX_ITER { for ((wi, '
    'neighbors), &vi) in w.iter_mut().zip(adjacency).zip(v.iter()) { *wi = shift * vi + neighbors .iter() '
    '.map(|&(j, weight)| weight * v[j]) .sum::<f64>(); } let norm = sqrt(w.iter().map(|&x| x * x).sum::<f64>()); if '
    'norm == 0.0 { return Err(zero_spectral_radius()); } if !norm.is_finite() { return '
    'Err(SanghaError::SimulationFailed( "power iteration overflowed".into(), )); } for x in w.iter_mut() { *x /= norm; '
    '} if (norm - lambda).abs() <= TOL * norm { return Ok(Some(norm)); } lambda = norm; core::mem::swap(v, w); } '
    'Ok(None)',
)
ZERO_RADIUS = "adjacency matrix has zero spectral radius"


def ct_power(adj, shift, v, w, tol, max_iter):
    """power_iteration, transcribed: (the converged norm or None, v, w), v and w swapped as 1.1.0 swaps them."""
    lam = 0.0
    for _ in range(max_iter):
        for i, links in enumerate(adj):
            w[i] = shift * v[i] + rsum([weight * v[j] for j, weight in links])
        norm = ieee_sqrt(rsum([x * x for x in w]))
        if norm == 0.0:
            fail(ZERO_RADIUS, "SimulationFailed")
        if not math.isfinite(norm):
            fail("power iteration overflowed", "SimulationFailed")
        for i in range(len(w)):
            w[i] = w[i] / norm
        if abs(norm - lam) <= tol * norm:
            return norm, v, w
        lam = norm
        v, w = w, v
    return None, v, w


def ct_threshold(t, adj, tol, max_iter):
    """contagion_threshold, transcribed: the row checks, the plain iteration, then the shifted retry."""
    n = len(adj)
    if n == 0:
        fail("empty network")
    top = 0.0
    for i, links in enumerate(adj):
        row = 0.0
        for j, w in links:
            if j >= n:
                ct_oob(j, n)
            v_range_at(w, "adjacency weight of agent", i, lambda x: 0.0 <= x < INF, "non-negative", t)
            row = row + w
        top = rmax(top, row)
    if top == 0.0:
        fail(ZERO_RADIUS, "SimulationFailed")
    if not math.isfinite(top):
        fail("adjacency row sums overflow", "SimulationFailed")
    unit = 1.0 / ieee_sqrt(float(n))
    v, w = [unit] * n, [0.0] * n
    lam, v, w = ct_power(adj, 0.0, v, w, tol, max_iter)
    if lam is None:
        for i in range(n):
            v[i] = unit
        shifted, v, w = ct_power(adj, top, v, w, tol, max_iter)
        if shifted is None:
            fail("power iteration did not converge after 1000 iterations", "SimulationFailed")
        lam = shifted - top
    if lam <= 0.0:
        fail(ZERO_RADIUS, "SimulationFailed")
    return 1.0 / lam


def gen_threshold(m, t, row):
    """contagion_threshold's rows (M6 part 2), class B: 1.1.0's tests' and benchmark's networks, each check's order,
    known spectra, periodic and nilpotent matrices, the scale's extremes, slow and overflowing iterations, seeded
    networks. A row is the adjacency's tokens."""
    for snippet in THRESHOLD_SNIPPETS:
        rustsrc.require("contagion", snippet)
    tol = rustsrc.pinned("contagion", "const TOL: f64 = 1e-10;", "1e-10")
    max_iter = 1000
    rustsrc.require("contagion", f"const MAX_ITER: usize = {max_iter};")
    rng = Rng(0x7468726573)                   # "thres"

    def thr(adj, label):
        row("contagion_threshold", "B", ct_adj_toks(adj), lambda: [g.f(ct_threshold(t, adj, tol, max_iter))],
            f"contagion_threshold({label})")

    def full(n, w=1.0):
        return [[(j, w) for j in range(n) if j != i] for i in range(n)]

    def ring(n, w=1.0):
        return [[((i + 1) % n, w), ((i + n - 1) % n, w)] for i in range(n)]

    def star(leaves, w=1.0):
        adj = [[] for _ in range(leaves + 1)]
        for leaf in range(1, leaves + 1):
            adj[0].append((leaf, w))
            adj[leaf].append((0, w))
        return adj
    # 1.1.0's tests: the complete graph, empty, disconnected, out of range, the star and the ring, the three scales,
    # the periodic pair and 3-cycle, a negative weight, the zero matrix and a nilpotent one.
    thr(full(4), "the complete graph K4")
    thr([], "the empty network")
    thr([[(1, 1.0)], [(0, 1.0)], []], "an edge and an isolated node")
    thr([[(5, 1.0)]], "a neighbour out of range")
    thr(star(4), "the star with 4 leaves")
    thr(ring(6), "the ring of 6")
    for scale in (1e-12, 1.0, 1e9):
        thr(full(4, scale), f"K4 at weight {scale!r}")
    thr([[(1, 1.0)], [(0, 0.25)]], "the periodic pair [[0, 1], [0.25, 0]]")
    thr([[(1, 2.0)], [(2, 3.0)], [(0, 0.5)]], "the directed 3-cycle 2, 3, 0.5")
    thr([[(1, -1.0)], [(0, 1.0)]], "a negative weight")
    thr([[(1, 0.0)], [(0, 0.0)]], "the zero matrix")
    thr([[(1, 1.0)], []], "a nilpotent pair")
    # The benchmark's network: watts_strogatz(200, 6, 0.1), seed 42.
    thr(gen_ws(t, 200, 6, 0.1, 42).edges, "watts_strogatz(200, 6, 0.1)")
    # Each check's order: a neighbour out of range before a later row's weight, a weight before a later neighbour, the
    # special values as weights, usize neighbours.
    thr([[(1, 1.0), (7, 1.0)], [(0, -1.0)]], "a neighbour out of range before a later row's weight")
    thr([[(1, -1.0), (7, 1.0)], [(0, 1.0)]], "a weight before a later neighbour")
    thr([[(M64, 1.0)], []], "neighbour usize::MAX")
    thr([[(1 << 63, 1.0)], []], "neighbour 2⁶³")
    for x in SPECIAL:
        thr([[(1, 1.0)], [(0, x)]], f"weight {x!r} on a pair")
    # Overflow, underflow and the scale's extremes.
    thr([[(1, MAX), (1, MAX)], [(0, 1.0)]], "row sums that overflow")
    thr([[(1, 1e200)], [(0, 1e200)]], "an iteration that overflows")
    thr([[(1, 1e-300)], [(0, 1e-300)]], "weights whose squares underflow")
    thr([[(1, SUB)], [(0, SUB)]], "subnormal weights")
    thr(full(4, 1e150), "K4 at 1e150")
    thr(full(3, 1e-150), "K3 at 1e-150")
    # Shapes: self-loops, parallel edges, zero weights beside positive ones, a single node, components with equal
    # radii, directed cycles of 2 to 6 nodes, bipartite graphs, a slow shifted retry.
    thr([[(0, 2.0)]], "one node with a self-loop of 2")
    thr([[]], "one node, no links")
    thr([[(0, 0.5), (0, 0.25)]], "parallel self-loops")
    thr([[(1, 1.0), (1, 2.0)], [(0, 3.0), (0, 0.0)]], "parallel edges and a zero weight")
    thr([[(1, 1.0)], [(0, 1.0)], [(3, 1.0)], [(2, 1.0)]], "two equal components")
    thr([[(1, 1.0)], [(0, 1.0)], [(3, 2.0)], [(2, 2.0)]], "two components, the second dominant")
    for k in range(2, 7):
        thr([[((i + 1) % k, 1.0)] for i in range(k)], f"the directed {k}-cycle")
    thr([[((i + 1) % 4, float(i + 1))] for i in range(4)], "the directed 4-cycle 1, 2, 3, 4")
    thr([[(1, 1e6)], [(0, 1e-6)]], "the periodic pair 1e6, 1e-6 (a slow retry)")
    thr([[(1, 1000.0)], [(2, 0.001)], [(0, 1.0)]], "a 3-cycle with a dominant row")
    thr([[(2, 1.0), (3, 1.0)], [(2, 1.0), (3, 1.0)], [(0, 1.0), (1, 1.0)], [(0, 1.0), (1, 1.0)]], "K2,2")
    thr(star(9, 0.5), "the star with 9 leaves at 0.5")
    thr(ring(7, 0.3), "the ring of 7 at 0.3")
    thr([[(1, 1.0)], [(2, 1.0)], [(0, 1.0), (3, 1.0)], []], "a 3-cycle with a tail")
    thr([[(1, 1.0)], [(2, 1.0)], [(3, 1.0)], []], "a directed path (nilpotent)")
    for _ in range(36):
        n = rng.int(1, 12)
        sym = rng.int(0, 2) == 0
        adj = [[] for _ in range(n)]
        for a in range(n):
            for b in range(n):
                if (b > a or not sym) and rng.int(0, 2) == 0:
                    w = rng.choice([1.0, 0.5, 2.0, 0.0, rng.unit() * 3.0])
                    adj[a].append((b, w))
                    if sym and b != a:
                        adj[b].append((a, w))
        thr(adj, f"seeded {'symmetric' if sym else 'directed'} network of {n}")

GENERATORS = {"constants": gen_constants, "error": gen_error, "lcg": gen_lcg, "math": gen_math, "json": gen_json,
              "sort": gen_sort, "population": gen_population, "influence": gen_influence, "group": gen_group,
              "opinion": gen_opinion, "inequality": gen_inequality,
              "game_theory": gen_game_theory, "network": gen_network, "collective": gen_collective,
              "coordination": gen_coordination, "coalition": gen_coalition, "trust": gen_trust,
              "contagion": gen_contagion}


def render_all():
    """Every file gen.py owns, by path relative to the root, and each golden module's row count."""
    mods = {name: fn() for name, fn in GENERATORS.items()}
    files = {f"tests/golden/{name}.tsv": mod.render(mpfr.VERSION, REGENERATE) for name, mod in mods.items()}
    files["tests/golden/modules.txt"] = "# sangha golden corpus: one module per line; tests/parity.tcyr replays " \
        "each\n" + "".join(f"{name}\n" for name in GENERATORS)
    files["src/constants.cyr"] = gen_constants_cyr()
    files["src/collective_data.cyr"] = gen_collective_data()
    files["src/influence_data.cyr"] = gen_influence_data()
    files["src/group_data.cyr"] = gen_group_data()
    files["docs/examples/basic.expected"] = example_basic()
    return files, {name: len(mod) for name, mod in mods.items()}


# ── the example (M7): rust-old/examples/basic.rs's output ──
#
# The program's calls on the models above, each value formatted as Rust's: `{:.p}` the double's exact value rounded
# half to even at p decimals (Rust since 1.67, and Python's `f` format, round the same way); `{:?}` of an f64 its
# shortest round-trip digits with ".0" on an integer; `{:?}` of an `Option<usize>` `Some(i)` or `None`; `{}` of a
# bool `true` or `false`. Every line the model reproduces is pinned to the example's text.

BASIC_TEXT = (
    'let net = sangha::network::barabasi_albert_with_seed(100, 3, 42).unwrap();',
    'println!("BA network (100 nodes): density={d:.3}, avg path={avg_path:.2}");',
    'let ws = sangha::network::watts_strogatz(100, 4, 0.1).unwrap();',
    'println!("WS network: clustering={cc:.3}");',
    'println!("\\nPrisoner\'s dilemma Nash equilibria: {}", eq.len());',
    'sangha::game_theory::tit_for_tat, sangha::game_theory::always_defect, 100,',
    'println!("TFT vs Always-Defect (100 rounds): {s1:.0} vs {s2:.0}");',
    'let pgg = sangha::coordination::PublicGoodsGame::new(10, 2.0, 10.0).unwrap();',
    '"\\nPublic goods: Nash contribution={:.1}, optimal={:.1}", nash[0], opt[0]',
    'let commons = sangha::coordination::TragedyOfCommons::new(10, 1000.0, 5.0).unwrap();',
    '"Commons: Nash extraction={:.1}/player, optimal={:.1}/player", nash_e[0], opt_e[0]',
    'let coop = sangha::coordination::folk_theorem_threshold(5.0, 3.0, 1.0, 0.9).unwrap();',
    'println!("Folk theorem (delta=0.9): cooperation sustainable = {coop}");',
    'values[0b011] = 1.0; values[0b101] = 1.0; values[0b110] = 1.0; values[0b111] = 1.0;',
    'println!("\\nShapley values (3-player majority): {:?}", sv.values);',
    'sangha::collective::RankedBallot::new(vec![0, 1, 2]), sangha::collective::RankedBallot::new(vec![1, 0, 2]), '
    'sangha::collective::RankedBallot::new(vec![0, 2, 1]),',
    '"\\nBorda count winner: {:?}, scores: {:?}", borda.winner, borda.scores',
    'let prob = sangha::collective::jury_theorem(0.6, 101).unwrap();',
    'println!("Jury theorem (p=0.6, n=101): P(correct)={prob:.4}");',
    'trust_net.add_trust(0, 1, 0.9).unwrap(); trust_net.add_trust(1, 2, 0.8).unwrap(); trust_net.add_trust(2, 3, '
    '0.7).unwrap(); let indirect = sangha::trust::trust_propagation(&trust_net, 0, 3, 5, 0.9).unwrap(); '
    'println!("\\nTrust 0->3 via chain: {indirect:.4}");',
    'let decayed = sangha::trust::trust_decay(0.9, 30.0, 0.05).unwrap(); println!("Trust after 30 time steps '
    '(decay=0.05): {decayed:.4}");',
    'let post_betrayal = sangha::trust::betrayal_impact(0.9, 0.7).unwrap(); println!("Trust after betrayal '
    '(severity=0.7): {post_betrayal:.4}");',
    'sangha::contagion::EmotionalState::new(0.9, 1.0).unwrap(), sangha::contagion::EmotionalState::new(0.1, '
    '1.0).unwrap(),',
    'let adj = vec![vec![(1, 1.0)], vec![(0, 1.0)]]; let config = sangha::contagion::HatfieldConfig::new(0.5, '
    '0.2).unwrap(); let after = sangha::contagion::hatfield_contagion_step(&states, &adj, &config, 0.1).unwrap();',
    '"\\nHatfield step: [{:.3}, {:.3}] -> [{:.3}, {:.3}]", states[0].valence, states[1].valence, after[0].valence, '
    'after[1].valence',
    'let r0 = sangha::population::r_naught(0.5, 0.2).unwrap(); let h = '
    'sangha::population::herd_immunity_threshold(r0).unwrap(); println!("\\nR0={r0:.1}, herd immunity '
    'threshold={:.1}%", h * 100.0);',
    'let incomes = vec![20.0, 30.0, 50.0, 100.0, 200.0]; let g = '
    'sangha::inequality::gini_coefficient(&incomes).unwrap(); println!("\\nGini coefficient: {g:.3}");',
)


def rust_debug_f64(x):
    """`{:?}` of an f64 in this example's range (10⁻⁴ ≤ |x| < 10¹⁶, or 0): the shortest round-trip digits, ".0" on an
    integer."""
    if x != 0.0 and not 1e-4 <= abs(x) < 1e16:
        raise SystemExit(f"gen: the example's {x!r} is outside the modelled Debug range")
    text = repr(x)
    return text if any(c in text for c in ".e") else text + ".0"


def example_basic():
    text = (rustsrc.ROOT / "rust-old/examples/basic.rs").read_text()
    squashed = "".join(text.split())
    for line in BASIC_TEXT:
        if "".join(line.split()) not in squashed:
            raise SystemExit(f"gen: examples/basic.rs no longer holds the modelled line {line!r}")
    t = error_templates()
    ba = gen_ba(t, 100, 3, 42)
    d, avg_path = net_density(ba), net_average_path_length(t, ba)
    cc = net_average_clustering(t, gen_ws(t, 100, 4, 0.1, 42))
    eq = gt_nash(gt_cells(prisoners_dilemma()))
    s1, s2, _ = gt_ipd("tit_for_tat", "always_defect", 100)
    nash, opt = coord_free_rider(t, 10, 2.0, 10.0), coord_optimum(t, 10, 2.0, 10.0)
    nash_e, opt_e = toc_fill(t, 10, 1000.0, 5.0, True), toc_fill(t, 10, 1000.0, 5.0, False)
    coop = folk(t, 5.0, 3.0, 1.0, 0.9)
    values = [0.0] * 8
    for mask in (0b011, 0b101, 0b110, 0b111):
        values[mask] = 1.0
    sv = coal_shapley(3, values)
    winner, scores = col_borda(t, [[0, 1, 2], [1, 0, 2], [0, 2, 1]], 3)
    prob = col_jury(t, 0.6, 101)
    trust_net = net_new(4)
    for a, b, w in ((0, 1, 0.9), (1, 2, 0.8), (2, 3, 0.7)):
        tr_add(t, trust_net, a, b, w)
    indirect = tr_propagation(t, trust_net, 0, 3, 5, 0.9)
    decayed = tr_decay(t, 0.9, 30.0, 0.05)
    post_betrayal = tr_betrayal(t, 0.9, 0.7)
    states = [(0.9, 1.0), (0.1, 1.0)]
    after = ct_hatfield(t, states, [[(1, 1.0)], [(0, 1.0)]], (0.5, 0.2), 0.1)
    r0 = pop_r_naught(t, 0.5, 0.2)
    h = pop_herd(t, r0)
    g_ = ineq_gini(t, [20.0, 30.0, 50.0, 100.0, 200.0])

    def debug_list(xs):
        return "[" + ", ".join(rust_debug_f64(x) for x in xs) + "]"
    out = [f"BA network (100 nodes): density={d:.3f}, avg path={avg_path:.2f}",
           f"WS network: clustering={cc:.3f}",
           "", f"Prisoner's dilemma Nash equilibria: {len(eq)}",
           f"TFT vs Always-Defect (100 rounds): {s1:.0f} vs {s2:.0f}",
           "", f"Public goods: Nash contribution={nash[0]:.1f}, optimal={opt[0]:.1f}",
           f"Commons: Nash extraction={nash_e[0]:.1f}/player, optimal={opt_e[0]:.1f}/player",
           f"Folk theorem (delta=0.9): cooperation sustainable = {'true' if coop else 'false'}",
           "", f"Shapley values (3-player majority): {debug_list(sv)}",
           "", f"Borda count winner: {'None' if winner is None else f'Some({winner})'}, scores: {debug_list(scores)}",
           f"Jury theorem (p=0.6, n=101): P(correct)={prob:.4f}",
           "", f"Trust 0->3 via chain: {indirect:.4f}",
           f"Trust after 30 time steps (decay=0.05): {decayed:.4f}",
           f"Trust after betrayal (severity=0.7): {post_betrayal:.4f}",
           "", f"Hatfield step: [{states[0][0]:.3f}, {states[1][0]:.3f}] -> [{after[0][0]:.3f}, {after[1][0]:.3f}]",
           "", f"R0={r0:.1f}, herd immunity threshold={h * 100.0:.1f}%",
           "", f"Gini coefficient: {g_:.3f}"]
    return "\n".join(out) + "\n"

JURY_TABLE = 1025       # log-factorials 0 … 1024: every jury of up to 1,024 reads them (M4's review)


def gen_collective_data():
    """src/collective_data.cyr: `jury_theorem`'s running log-factorials as 1.1.0's loop builds them (Σ ln i from +0,
    in order, with MPFR's correctly rounded ln), so a jury of up to 1,024 reads the same bits instead of computing
    them; the loop still runs past that."""
    acc = 0.0
    words = [0]
    for i in range(1, JURY_TABLE):
        acc = acc + mpfr.ln(float(i))
        words.append(bits(acc))
    out = [
        "# collective_data.cyr — `jury_theorem`'s running log-factorials (M4's milestone-end review; ADR-006 amended).",
        "#",
        "# GENERATED by scripts/oracle/gen.py from MPFR's correctly rounded ln: do not edit. Regenerate with",
        "# `python3 -I -B scripts/oracle/gen.py --write .`. scripts/oracle/validate.py recomputes every word.",
        "#",
        "# Word k is the bits of 1.1.0's `ln_fact[k]`: Σ ln i over i = 1 … k, summed from +0 in order with correctly",
        "# rounded ln (P11), so the table and 1.1.0's loop give the same bits. `sng_jury_theorem` reads it for a jury of",
        "# up to _SNG_JURY_LN_FACT_LEN − 1 and runs the loop past that.",
        "#",
    ] + TABLE_FORM + table_literal("_SNG_JURY_LN_FACT", words) + [
        "", "# The table's length: log-factorials 0 … 1024.", f"const _SNG_JURY_LN_FACT_LEN = {JURY_TABLE};", ""]
    return "\n".join(out)


SMALL_N_TABLE = 1025    # n = 0 … 1024: every group of up to 1,024 reads its value (2.0.1's performance review)


# 2.0.2: each table is a `const` string literal in kimiya 2.0.2's form (its scripts/oracle/mathx_tables.py `_table`).
TABLE_FORM = [
    "# The table is a `const` string literal (2.0.2), not a `var` array: a const has no storage, so its bytes are",
    "# read-only, and the compiler counts no string literal as static data. Its little-endian 64-bit words, every",
    "# byte a `\\xHH` escape, on one line (`#skip-lint` exempts it from the 120-column limit); word n is",
    "# `load64(NAME + 8·n)`, read without `&`, which cyrius refuses on a const.",
]


def table_literal(name, words):
    """A generated i64 table's lines (2.0.2): its byte count, then `const name = "\\xHH…";   #skip-lint`, the words
    little-endian, every byte escaped with kimiya's hex case, on one line."""
    assert all(0 <= w < 1 << 64 for w in words)
    data = b"".join(struct.pack("<Q", w) for w in words)
    return [f"# {len(data):,} bytes: {len(words):,} little-endian 64-bit words, word n = load64({name} + 8·n).",
            f"const {name} = \"" + "".join(f"\\x{b:02X}" for b in data) + "\";   #skip-lint"]


def gen_influence_data():
    """src/influence_data.cyr: exp(−0.5 · n) for n = 0 … 1024, MPFR's correctly rounded exp of the exact product, so
    `conformity_threshold` reads the bits `_sng_exp` would give."""
    words = [bits(mpfr.exp(-0.5 * float(n))) for n in range(SMALL_N_TABLE)]
    out = [
        "# influence_data.cyr — `conformity_threshold`'s e^(−0.5·n) (2.0.1's performance review; ADR-006 amended).",
        "#",
        "# GENERATED by scripts/oracle/gen.py from MPFR's correctly rounded exp: do not edit. Regenerate with",
        "# `python3 -I -B scripts/oracle/gen.py --write .`. scripts/oracle/validate.py recomputes every word.",
        "#",
        "# Word n is the bits of exp(−0.5 · n), correctly rounded: −0.5 · n is exact, and a correctly rounded value is",
        "# unique, so the word is the bits `_sng_exp` gives. `sng_conformity_threshold` reads it for a group of up to",
        "# _SNG_EXP_HALF_N_LEN − 1 and calls `_sng_exp` past that.",
        "#",
    ] + TABLE_FORM + table_literal("_SNG_EXP_HALF_N", words) + [
        "", "# The table's length: n = 0 … 1024.", f"const _SNG_EXP_HALF_N_LEN = {SMALL_N_TABLE};", ""]
    return "\n".join(out)


def gen_group_data():
    """src/group_data.cyr: ln n for n = 0 … 1024 (−inf at 0), MPFR's correctly rounded ln, so `social_loafing` reads
    the bits `_sng_ln` would give."""
    words = [bits(mpfr.ln(float(n))) for n in range(SMALL_N_TABLE)]
    out = [
        "# group_data.cyr — `social_loafing`'s ln n (2.0.1's performance review; ADR-006 amended).",
        "#",
        "# GENERATED by scripts/oracle/gen.py from MPFR's correctly rounded ln: do not edit. Regenerate with",
        "# `python3 -I -B scripts/oracle/gen.py --write .`. scripts/oracle/validate.py recomputes every word.",
        "#",
        "# Word n is the bits of ln n, correctly rounded (−inf for n = 0, which no caller reads): a correctly rounded",
        "# value is unique, so the word is the bits `_sng_ln` gives. `sng_social_loafing` reads it for a group of",
        "# up to _SNG_LN_N_LEN − 1 and calls `_sng_ln` past that.",
        "#",
    ] + TABLE_FORM + table_literal("_SNG_LN_N", words) + [
        "", "# The table's length: n = 0 … 1024.", f"const _SNG_LN_N_LEN = {SMALL_N_TABLE};", ""]
    return "\n".join(out)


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
    rustsrc.set_root(argv[2])
    files, counts = render_all()
    bad = 0
    for rel, content in files.items():
        path = pathlib.Path(argv[2]) / rel
        if argv[1] == "--write":
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)
        elif not path.exists() or not same_corpus(path.read_text(), content):
            print(f"gen: {rel} is not what gen.py writes")
            bad += 1
    summary = ", ".join(f"{k} {v}" for k, v in counts.items())
    verb = "wrote" if argv[1] == "--write" else ("current" if not bad else "STALE")
    print(f"gen: {verb}: {summary} rows ({sum(counts.values())}), MPFR {mpfr.VERSION}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
