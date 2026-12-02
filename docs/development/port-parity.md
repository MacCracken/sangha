# sangha port parity — measured baselines

Measurements behind the port plan's parity policy (§5) and probes (§4 step 9): what the Cyrius toolchain does where
sangha 1.1.0 relies on Rust's semantics, and what each probe found. Newest sections are appended; nothing is rewritten.

## 0. Math check (M0 step 4, 2026-12-02)

**Probe 1** (`scripts/probes/p1_math.cyr`, reference `p1_math.py`, runner `scripts/probes/run.sh`). The reference
computes every line in Python from Rust 1.100's source text (rust-lang/rust tag `1.100.0`: `core/src/num/f64.rs`,
`core/src/iter/traits/accum.rs`) and sangha 1.1.0's `rust-old/src/math.rs`, read and never run. Result: **1,173 of
1,173 lines identical on x86_64 ELF, aarch64 (qemu) and x86_64 PE (wine)**, no warning on any build, run time 0.4 s
(ELF), 1.7 s (qemu).

### 0.1 The Lcg (P10)

`s ← s · 6364136223846793005 + 1442695040888963407` in plain i64 `*` and `+` wraps mod 2⁶⁴. `next_f64`'s `(s >> 11)`
and `next_index`'s `(s >> 33)` need a **logical** shift, which Cyrius's `>>` is (`>>>` is the arithmetic one). After
`>> 33` the value is below 2³¹, so the signed `%` gives Rust's `(s >> 33) as usize % n`.

Checked: four raw words, one `next_f64` and seven `next_index` draws (n = 1, 2, 3, 100, 1000, 2³¹ − 1, 2³¹) for eight
seeds (0, 1, 7, 42, 123, 0xDEADBEEF, 2⁶³, 2⁶⁴ − 1); FNV-1a digests of 10⁶ words for five seeds. All identical.
`next_f64` is exact: `(s >> 11)` is below 2⁵³, so `f64_from` converts it exactly, and the scale `1.0 / 2⁵³` is a power
of two.

### 0.2 Integer → f64

`f64_from` is Rust's `as f64` from i64: round to nearest, ties to even (2⁵³ + 1 → 2⁵³, 2⁵³ + 3 → 2⁵³ + 4, 2⁶³ − 1 →
2⁶³). sangha's 36 `as f64` sites convert counts far below 2⁶³ (ADR-005 row 5 refuses larger ones).

### 0.3 min / max / clamp, total order, sums, midpoint

Rust 1.100 (`f64.rs`): `max`/`min` are IEEE 754-2019 maximumNumber/minimumNumber. A NaN operand gives the other
operand, and "if the inputs compare equal (such as for the case of `+0.0` and `-0.0`), either input may be returned
non-deterministically". The port fixes that zero by P12b: `max(−0, +0) = +0`, `min(−0, +0) = −0`. `clamp` is two
comparisons, so NaN stays NaN and a zero keeps its sign. Float `Sum` starts at **−0.0** (`accum.rs`). `midpoint` is
`(a + b) * 0.5`, or `a * 0.5 + b * 0.5` when either magnitude exceeds `HI = f64::MAX * 0.5`. These are only two
branches; there is no underflow branch.

The probe's helpers (`p1_max`, `p1_min`, `p1_clamp`, `p1_total_cmp`, `p1_sum`, `p1_midpoint`, M1's
`_sng_max`/`_sng_min`/`_sng_clamp`/`_sng_total_cmp`/`_sng_midpoint` in waiting) match the reference over every pair
of 16 special values: NaN, ±∞, ±MAX, ±1, ±MIN_POSITIVE, ±the smallest subnormal, ±0, 1.5, HI and the double above HI.
The total-order key is `w ^ ((w >>> 63) >> 1)`.

**The stdlib's own `f64_max`/`f64_min` differ from Rust** (recorded, not compared), so sangha never calls them:

| Call | stdlib 6.7.18 | Rust 1.100 |
|---|---|---|
| `max(NaN, 1)` | 1 | 1 |
| `max(1, NaN)` | **NaN** | 1 |
| `min(1, NaN)` | **NaN** | 1 |
| `max(−0, +0)` / `max(+0, −0)` | +0 / **−0** (the second operand) | either (P12b: +0) |
| `min(−0, +0)` / `min(+0, −0)` | **+0** / −0 (the second operand) | either (P12b: −0) |

The same on aarch64 (cyrius issue `f64-min-max-drop-nan-only-as-first-operand`).

### 0.4 A NaN's sign differs by target

`∞ + (−∞)` (inside `midpoint(−∞, +∞)`) gives the CPU's default NaN: negative (`fff8…`) on x86_64 and in Python there,
positive (`7ff8…`) on aarch64. The golden format's class A matches any NaN with any NaN, and `scripts/probes/compare.py`
compares probe lines the same way. sangha's guards reject or replace NaN before a result is formed (`finite_result`,
`clamp01`), so no golden output should carry a NaN except where a row tests that path.

## 1. The reference tooling (M0 step 5, part 2a, 2026-12-02)

`scripts/oracle/` (README there): `golden.py` (rasayan's format-1 codec), `mpfr.py` (ctypes to MPFR 4.2.2: `exp`,
`log`, `expm1`, `log1p`, `pow`), `rustsrc.py` (gen.py's reader of `rust-old/src`), `gen.py` and `validate.py`. The
tooling is Python's standard library plus `libmpfr.so.6`; no Rust is compiled or run.

| Module | Rows | Classes |
|---|---|---|
| `constants` | 8 | A: every `const` item of `rust-old/src` (4 inside fn bodies, one of them a method), with a completeness proof |
| `lcg` | 262 | A: 40 × 256 raw words, 40 × 32 `next_f64`, 176 × 32 `next_index`, 6 FNV-1a digests of 10⁶ words |
| `math` | 24,518 | C: `exp` 5,028, `ln` 5,917, `exp_m1` 2,021, `ln_1p` 2,522, `powi` 1,347. A: `sqrt` 1,029, `max`/`min`/`total_cmp` 1,600 each, `clamp` 160, `abs` 40. B: `midpoint` 1,600, `sum` 54 |

The corpus is 3.0 MB, committed (P3's budget is 20 MB). `gen.py --write` takes 20 s, and most of that is the FNV
digests in pure Python. `gen.py --check` regenerates every file byte for byte.

**Two readings agree.** `validate.py` shares no code with gen.py:
- its own token reader;
- its own Rust reader (brace-depth scoping and Python's `ast`, where gen.py uses indentation and recursive descent);
- its own MPFR binding (fresh variables per call, `check_range` then `subnormalize`);
- its own statements of Rust's f64 semantics and of the `Lcg`.

All 24,788 rows agree (9 s). The two readers disagreed once while it was being written: validate.py's first scoper
missed a fn whose signature spans lines (`power_iteration`). That is the class of misreading the second model exists
to catch.

**The validator fails when it should.** On a scratch copy with one `exp(1)` output's last bit flipped, one LCG word
off by one, one constant changed and a stale row count, it reports all four and exits 1.

**MPFR's version is provenance, not part of the check.** Every MPFR 4.x rounds correctly, so `gen.py --check` and
validate.py compare a header with any 4.x version as equal. CI installs the distribution's `libmpfr6`, which need not
be this machine's 4.2.2. A header recording 4.2.1 passes both.

Not yet: `exact.py` (each row's distance from the exact answer) arrives at M1 with the first module rows. For the
class-C and class-A rows of part 2a the distance is 0 by construction (one correctly rounded operation, or exact);
the `midpoint` and `sum` rows round more than once, and their distance is the first thing it will report.

## 2. Generated constants and the parity harness (M0 steps 6–7, part 2b, 2026-12-02)

**`src/constants.cyr`** is written by `gen.py` from the Rust text. It holds 8 `const` items and 10 inline literals:
the core tolerance's `1e-9`, the endowment check's `1e-9` and `1e-15`, the SIS sum's `1e-6`, the Lcg's multiplier
and increment, the default seed 42 (both call sites read, and required to agree), the clustering mask limit 64, the
prisoner's dilemma's eight cells, and `f64::EPSILON`. Each literal comes from a pinned snippet that must occur
exactly once in the source, or generation stops. f64s are written positionally from their shortest round-trip
digits; the infinities as `±1.0 / 0.0`.

Two completeness proofs, one in each model:
- every `const` item has a row;
- every exponent-notation float literal in the library code is a pinned row's value. The scan found 4: the plan
  listed 2, and the endowment check's two were not on it.

A mutation test added `* 1e-3` to a scratch copy of `group.rs`; both models refused it. validate.py also refuses a
wrong value in the constants file and any `.cr.tsv` correction file.

The test found a defect, now fixed: `gen.py --check` read the spec beside the script rather than under its root
argument, so the scratch copy's change went unseen. `rustsrc.set_root` now takes the argument.

**The harness** (`tests/parity.tcyr`, with rasayan's `parity_core.cyr` and `ulp.cyr`). `ulp.cyr` is unchanged;
`parity_core.cyr` differs only in its header and summary line. rasayan's corrected-oracle path stays inert: no
`.cr.tsv` exists or may exist. At M0 it answers the `const` and `literal` rows from `src/constants.cyr`, and
`f64::sqrt` and `f64::abs` from the IEEE builtins.

| Target | Result |
|---|---|
| x86_64 ELF (`cyrius test`) | 1,087 ok, 0 failed, 0 measured, 23,711 pending, 0 accepted |
| x86_64 ELF, bounds-checked (`--bounds`) | the same |
| aarch64 (`--aarch64`, qemu) | the same |
| x86_64 PE (`--win`, wine) | the same |

`sqrt` matches the accurate value on all 1,029 rows on every target, so the builtin is the IEEE correctly rounded
`sqrt` everywhere, as port plan §7.1 assumed. The harness fails when it should: on a scratch copy with one constant
changed and one golden `sqrt` bit flipped, it reported both rows and exited 2, one per failing module.
`cr_verify.py` (the vendored primitives against MPFR) arrives at M1 with the vendoring (ADR-006).
