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

## 3. Probes 2–5 (M0 step 9, part 3a, 2026-12-02)

All are run by `scripts/probes/run.sh` on x86_64 ELF, aarch64 (qemu) and PE (wine): each builds warning-free and
passes on all three. The timings below are ELF, under a shared machine's load (7–9), and are measured, not gated.

### Probe 2: the adjacency representation (`p2_adjacency.cyr`; ADR-008 amendment)

Two forms on the freelist, the same operations:
- **A, per-node arrays:** one `{data, len, cap}` record per node; 16-byte entries in a block that starts at 4
  entries and doubles.
- **B, packed chains:** one entry array for the graph, `{neighbour, weight, next}`, with per-node head, tail and
  degree words.

`add_edge` is all-or-nothing in both (room is reserved before anything is written).

| Pinned, two runs | A | B |
|---|---|---|
| build, BA-like (n = 10⁴, m = 3; 20 builds) | 4.4 ms | 5.4–5.6 ms |
| build, ring (n = 10⁴, k = 10) | 7.3–7.4 ms | 8.2–9.0 ms |
| BFS, BA-like (50 sources) | 0.90 ms | 1.33–1.37 ms |
| BFS, ring | 0.78–0.79 ms | 0.90 ms |
| build + drop, n = 50, m = 3 (10⁵ cycles) | 20 µs | 44 µs |

The two forms agree on every BFS: the same distance sums (2,532,386 and 250,200,000) and the same visit-order hash.
After 10³ warm-up cycles, 10⁵ build/drop cycles left the bump heap, the freelist arena (chunk and position) and the
live-block count unchanged, for both forms and on all three targets. **A is taken.**

The first run had two flaws of the probe's own, fixed before the numbers above:
- the soak's timer was created after the heap reading, which showed a spurious "+72 B";
- A's BFS called a function per neighbour while B's loop was inline, which made A look 2× slower on the ring.

### Probe 3: fallible allocation and checked sizes (`p3_alloc.cyr`; ADR-008 amendment)

24 checks, all pass:
- **The checked helpers:**
  - n² fits at n = 3,037,000,499 and is −1 at 3,037,000,500;
  - `2 · m · n` is exact at the 2⁶³ − 1 edge and −1 one step past it;
  - a negative count, and a sum past 2⁶³ − 1, are refused.
- **The freelist:** `fl_alloc` returns 0 for 2⁴⁰, 2⁶², 2⁶³ − 1, 0 and −8 bytes, on every target (Linux's overcommit
  heuristic refuses 2⁴⁰).
- **Fault injection:** a counted wrapper refuses its k-th allocation, for each k of the 87 a 50-node build makes.
  Every build is refused, and none leaks a block.
- **`add_edge` all-or-nothing:** with node 1 having room and node 0 needing a new block that is refused, it returns −1,
  and both lists' digests and degrees are unchanged.

### Probe 4: sorting and selection by total order (`p4_sort.cyr`, reference `p4_sort.py`)

sangha sorts f64 by `total_cmp`, under which equal elements have equal bits. Any correct sort therefore gives one
sequence and needs no stability rule; pramana's `sort.cyr` orders by `<` and needs one. So the stand-in is sangha's
own:
- a merge sort (insertion-sorted runs of 24) on the key `w ^ ((w >>> 63) >> 1)`;
- a median-of-three quickselect on a copy of the keys;
- the same merge sort on plain integers for the `usize` neighbour lists.

78 lines identical to Python's `sorted` on all three targets: digests of 12 sorted arrays (0 to 10⁶ elements), their
k-th elements, and 12 integer sorts. The arrays mix ±0, NaNs of both signs, ±∞, subnormals and many duplicates.
Timings: 10⁶ f64 sorted in **610 ms** (a call and two key computations per comparison: slow, and noted for M2's Gini
and Lorenz port, whose benchmarks are 100 and 1,000 elements); a median selected in 23 ms.

### Probe 5: u128 sums and their conversion to f64 (`p5_u128.cyr`, reference `p5_u128.py`)

`average_path_length`'s u128 totals are two words:
- **Addition** carries through an unsigned compare: `(a ^ 2⁶³) < (b ^ 2⁶³)`.
- **`as f64`** is written out. Below 2⁶³ it is `f64_from` (already round to nearest, ties to even). Above, it keeps the
  top 53 bits, compares the rest with half an ulp, and writes the exponent and fraction as bits.

337 lines identical to Python's `float(int)` on all three targets:
- 33 fixed cases (every tie at 2⁵⁴, 2⁶³ and 2⁶⁴, 2¹⁰⁰ and its ties, 2¹²⁷ and 2¹²⁸ − 1);
- 300 random 128-bit values;
- four carrying sums of up to 10⁶ words, with the mean `total / pairs`.

## 4. The gates and the three-target baseline (M0 step 8, part 3a, 2026-12-02)

`scripts/gates.sh` (rasayan's six stages) runs every check one target at a time, with logs in `build/gates/`.
First full run: **all steps exited 0, 80 s** (55 s of it the probes on three targets).

- **Reference:** the MPFR self-checks, `gen.py --check` (10 s), `validate.py` (10 s).
- **Build:** 0 warning lines.
- **Parity:** one identical summary line on ELF, `--bounds`, PE and aarch64 (1,087 ok, 0 failed, 23,711 pending), and
  identical per-function output.
- **Hygiene:** bench, `fuzz --poison --bounds`, fmt/lint/doc per file (0 failures), vet, `deps --locked`, audit.
- **The probes.**

Six steps print SKIP with the milestone that brings their tooling: `cr_verify.py` and `exact.py` (M1); `distlib
--check` (M1, `[lib]`); coverage (M1, the first public fn); the example (M7); `surface_parity.py` and
`rust_test_ledger.py` (M1).

## 5. Probes 6, 8–11 (M0 step 9, part 3b, 2026-12-02)

All run by `scripts/probes/run.sh` on x86_64 ELF, aarch64 (qemu) and PE (wine): each builds warning-free and passes on
all three, except probe 10, which builds once and is meant to warn. The whole run takes 56 s.

### Probe 6: strategies as function pointer + context (`p6_strategies.cyr`, reference `p6_strategies.py`)

`iterated_prisoners_dilemma`'s `FnMut(Option<Strategy>) -> Strategy` becomes `fncall2(fp, ctx, opponent_last)`, with
`None` as −1. Six strategies were tested:
- 1.1.0's three: tit-for-tat, always cooperate, always defect;
- three stateful ones keeping their state in the context, as a closure would: grim trigger, alternation, and an
  Lcg-driven random choice, each fresh per game.

All 36 pairings at 0, 1, 2, 10, 100 and 1,000 rounds (216 games) match the reference on both scores' bits and the
move-history digest. The reference includes 1.1.0's test that tit-for-tat against always-defect scores 9 : 14 over 10
rounds. The scores return as a declared `(f64, f64)`. One round with two indirect calls costs 25 ns.

### Probe 8: the error record and 1.1.0's messages (`p8_messages.cyr`, reference `p8_messages.py`)

`src/fmtf.cyr` was vendored first: `scripts/vendor_fmtf.py` copies impetus's at its pinned hash (`1d925be3…`, commit
`809ea0f`), renamed. `--check-rasayan` proves it is rasayan's copy with `_ry_` read as `_sng_`.

The reference models Rust's `{}` on an f64: `golden.py`'s shortest digits (core's tie rule: on an exact tie, the
upper candidate), written positionally with no `.0`, `-0`, `NaN`, `inf`. It renders 1.1.0's `error.rs` forms with
their Display prefixes. 1,646 lines are identical on three targets:
- 1,629 Display renderings: specials, the subnormals, `f64::MAX` written out in full, the powers of ten and two,
  2⁻²⁵ (core's tie), and 1,500 random bit patterns;
- error.rs's 17 message forms, including the texts 1.1.0's tests assert (`bids[3] must be finite, got inf`,
  `opinions[7] must be in [0, 1], got 2`, `p[2] must be finite, got NaN`).

**The record** is a six-word `SngError` (kind, form, name, index, requirement, value bits), filled through a trailing
`err: *SngError = 0`. Calls with `err` omitted, given positionally and given by name all behave as designed.
ADR-005's row 1 is amended accordingly.

### Probe 9: result shapes (`p9_results.cyr`, self-checking)

18 checks pass:
- `Result` carries an f64's exact bits as its `Ok` payload: ±0, a NaN payload, the smallest subnormal, ±∞, −MAX.
- An `Err` code comes back intact, and `?` propagates it, or continues on `Ok`.
- A declared `(i64, f64, f64)` return carries a code and two f64s: Deffuant at μ = 0.5 and 0.25, the refusal's code,
  and signed zeros. For −0 inputs the pair is (+0, −0), as IEEE gives: `delta = −0 − (−0) = +0`. My first expectation
  of (−0, −0) was wrong, not the toolchain.
- A constructor fills the caller's struct and returns a code, and a refused one leaves the struct untouched.
- A by-value struct is a copy.

**The field-store miscompile reproduces at 6.7.18** (recorded, not gated): `a = half(b)` stores `b`, not `half(b)`.
The workaround (bind the call to a local first) is checked and correct, so CLAUDE.md's rule stands.

`Result` compiled although `result` wasn't in `[deps] stdlib`, because `io` (listed) includes `lib/result.cyr`, which
`cyrius deps` had vendored and locked since part 1. *Corrected at part 3c:* part 3b's write-up blamed the open issue
`unlisted-stdlib-include-resolves-from-the-toolchain`; that was wrong, nothing resolved from the toolchain. `result` is
listed now anyway, as the code calls it directly.

### Probe 10: f64 hygiene (`p10_f64_hygiene.cyr`, rasayan's probe 12)

The same answers as rasayan's at the same pin. The build gives exactly 8 diagnostics, for traps 1–6 and both
diagnosed halves of 9, and an exponent literal is a compile error. The unflagged traps behave as CLAUDE.md's rules
assume:
- `if (x)` on −0.0 takes the branch;
- `0.0 − (+0)` is +0 where Rust's `−x` is −0;
- a hex `const` lands in an f64 slot as its integer bits.

### Probe 11: names and the bundle (`p11_names.py`, `p11_bundle.cyr`)

`p11_names.py` collects every top-level name of sangha's library files (39 today). It checks them against 74,476
names in 310 files: the pinned stdlib (`~/.cyrius/lib`), sangha's vendored `lib/`, and every sibling bundle
(`~/Repos/*/dist/*.cyr`, 173 files). Every sangha name carries the prefix; none is defined elsewhere; and no other
file defines a name with sangha's prefix.

A first run read no stdlib at all, because `~/.cyrius/current` is a file holding the version, not a directory. A
sanity check caught it (`fl_alloc` was not found), and the path is now `~/.cyrius/lib`; the plan's header is
corrected too. `p11_bundle.cyr` compiles `src/constants.cyr` and `src/fmtf.cyr` with every stdlib module the
manifest lists: warning-free, its values as generated, on three targets.

## 6. Probe 7, JSON, and the upstream drafts (M0 step 9 and step 10, part 3c, 2026-12-02)

### Probe 7: serde_json's bytes, and reading them back (`p7_json.cyr`, reference `p7_json.py`)

The reference reads every serde type from `rust-old/src` as text:
- the 20 structs' fields in order (with a bracket-aware splitter for `Vec<Vec<(usize, f64)>>` and
  `[[(f64, f64); 2]; 2]`);
- the `Opinion` newtype;
- the 4 unit enums;
- `SanghaError`'s 4 newtype variants.

It writes 40 seeded documents per type (1,040), as serde_json 1.0.154 writes them. The values cover:
- specials (±0, ±∞, NaN, the subnormals, MAX, the form thresholds `1e-5`, `1e15`, `1e16`, 2⁻²⁵);
- random bit patterns, and usizes up to 2⁶³ − 1;
- strings with every escape, DEL and non-ASCII.

For each document, the probe:
- **writes it from its leaves** through the pieces ADR-007's codecs are made of: fmtf's `_sng_fmt_f64_json`, the
  stdlib's `str_builder_add_json_str` escaper, integers, `null`, and unit variants as strings;
- **parses serde_json's bytes with bayan** and walks the tree against the leaves.

Results, the same on x86_64, aarch64 and PE:
- **every document written byte-identical, and every one read back exactly, for all 26 types**;
- the stdlib escaper matches serde_json's (`\b \f \n \r \t`, other controls as lowercase `\u00xx`; DEL and non-ASCII
  verbatim), so the port needs no escaper of its own.

**Number texts.** 44 tricky texts were parsed alone, against Python's correctly rounded `float`. Two differed at first,
both bayan gaps that rasayan and pramana have recorded:
- the integer `-0` read as +0, where serde_json gives −0.0;
- `123456789012345678901234567890` refused, where serde_json reads `1.2345678901234568e29`.

pramana's pre-pass (`_pmn_json_lift`, its ledger L11), cut to what sangha's readers need, closes both: `-0` and any
integer of 2⁶³ or more get `.0` appended before bayan parses. With it all 44 are identical:
- the subnormal and normal boundary cases (`5e-324`, `2.4703282292062327e-324`, `2.2250738585072011e-308`);
- `1.7976931348623158e308`;
- a 61-digit π;
- `1e±1000000`.

The pre-pass is the readers' stand-in (ADR-007), recorded in the §8 ledger, with an addendum drafted for bayan.
`bayan` is now in `[deps] stdlib` (42 deps locked).

### Step 10: the upstream drafts (`docs/development/issues/`)

Two new issues and seven addenda, none filed (the maintainer files them).
- **New (cyrius feature requests):**
  - checked arithmetic that reports overflow instead of exiting (probe 3);
  - a u128 → f64 conversion (probe 5).
- **Addenda:**
  - cyrius, `f64_min`/`f64_max` (probe 1, with the ±0 case);
  - cyrius, no stable sort (probe 4: a total-order slice sort, and the stand-in's 610 ms);
  - cyrius, `vec` aborts (probes 2–3);
  - cyrius, `cyrius port` overwriting project docs (also `docs/adr/README.md` and `template.md`);
  - cyrius, the field-store miscompile (still reproduces);
  - ganita, the correctly rounded tier (sangha would be the seventh private copy);
  - bayan, the integer gaps (probe 7).

Each target's open and archived issues were searched first, and every addendum's issue is open with no sangha
section.

## 7. M1 part 1: the error layer (2026-12-02)

**`src/error.cyr`** ports `rust-old/src/error.rs`:
- the `SNG_ERR_*` codes (1.1.0's four variants, then the Cyrius-only `OUT_OF_MEMORY`, `BUFFER_TOO_SMALL` and
  `DESERIALIZE`);
- the `SngError` record (ADR-005 row 1);
- the seven validators, `finite_result`, `node_out_of_bounds` and `allocation_failed`, each with 1.1.0's check (one
  comparison, so NaN and ±∞ fail it) and its message parts recorded only on failure;
- `sng_error_name` and `sng_error_message`.

The message renderer writes into the caller's buffer and allocates nothing. The f64 goes through fmtf into a 400-byte
stack builder, which never grows (the longest Display is 327 characters). Then every part is bounds-checked into the
buffer. `SNG_ERROR_MESSAGE_MAX` (1,024) always suffices; a smaller buffer gets `SNG_ERR_BUFFER_TOO_SMALL` and nothing
past its end is written.

**Golden `error` rows: 1,603.** Every validator over the special values, Display-heavy values (ties, powers of ten,
`-0.1`, `1.0000000000000002`) and 150 random bit patterns, plus the indexed forms at five indices up to 2⁶³ − 1,
`finite_result`, `node_out_of_bounds`, `allocation_failed`, and `SanghaError`'s Display for each variant. A failure is
its `E:` code and the message text.

The two Python models build the text independently:
- `gen.py` fills the templates it reads from `error.rs` by pinned snippet, with `golden.py`'s shortest digits;
- `validate.py` fills the templates it reads by its own regexes, with its own Display algorithm. That algorithm keeps,
  at each precision, the bracketing decimals of the exact value that read back to it, the closer winning and an exact
  tie going to the larger, as core does.

The two agree on all 1,603 rows. The harness replays them against the Cyrius functions: **1,603 ok on x86_64 ELF,
`--bounds`, aarch64 and PE**, every code and every message byte for byte.

**Tests:** 9 of `error.rs`'s 11 tests port to `tests/error.tcyr` (49 assertions, warning-free), plus the port's own
checks of the record and the buffer. `test_error_serde_roundtrip` waits for the JSON codecs (part 3) and
`test_try_filled_vec` for the pool (part 4); the ledger lists both as waiting.

**Bookkeeping, from this part:**
- `[lib]` and `dist/sangha.cyr` (817 lines; its stdlib leaves are `str` and `result`);
- `scripts/rust_test_ledger.py` (425 Rust tests: 9 ported, 0 due and unported);
- `scripts/surface_parity.py` (error: 7 of 9 public items, 2 waiting for part 3);
- `cyrius coverage --exec --min 80` (2 of 2 public functions executed).

All are in the gates, which ran green in 147 s.

## 8. M1 part 2a: math's helpers, the `Lcg`, `mean` (2026-12-02)

**`src/math.cyr`** ports `rust-old/src/math.rs`, all of it crate-private as in 1.1.0. The correctly rounded shims
are part 2b. It holds:
- the Rust-semantics helpers probe 1 checked: `_sng_max` and `_sng_min` (a NaN operand gives the other, in either
  position; IEEE 754-2019 zeros), `_sng_clamp` (two comparisons), `_sng_total_cmp`, `_sng_midpoint` (Rust 1.100's
  overflow branch), `_sng_sum` (folded from −0.0), and `_sng_is_nan` / `_sng_is_finite` (bit tests);
- `_sng_clamp01` (`x.max(0.0).min(1.0)`) and `_sng_mean`, with its Σ(x / n) branch for a sum that overflows;
- `SngLcg` with `_sng_lcg_new`, `_next_u64`, `_next_f64` and `_next_index`. The constants come from
  `src/constants.cyr`, generated from the Rust text. `next_index(n ≤ 0)` gives 0 instead of SIGFPE, and still steps.

**Golden rows.** The `lcg` module (262) and the `math` A/B rows replay for the first time. Two functions were added
to `math`, each read from a pinned snippet of `math.rs` in both models:
- `math::clamp01`, 45 rows, class A: the pool, the unit interval's edges, ±0 and the smallest subnormals;
- `math::mean`, 77 rows, class B: 1.1.0's test sequences, signed zeros, sequences whose sum overflows (`[MAX, MAX]`,
  seven `MAX`, mixed-sign giants), and 40 seeded ones.

Both models agree on all 26,523 rows. The replay, on x86_64 ELF, `--bounds`, aarch64 and PE, one identical line:

| Module | Rows | Result |
|---|---:|---|
| `constants` | 18 | 18 ok |
| `error` | 1,603 | 1,603 ok |
| `lcg` | 262 | 262 ok (40 × 256 raw words, 40 × 32 `next_f64`, 176 × 32 `next_index`, 6 digests of 10⁶ words) |
| `math` | 24,640 | 7,805 ok at 0 ulp (`midpoint`, `sum`, `mean` included); 16,835 class-C rows pending for part 2b |
| **Total** | **26,523** | **9,688 ok, 0 failed, 16,835 pending** |

**The harness catches a wrong helper.** Flipping `_sng_max`'s zero rule and seeding the sum at +0 failed 8 rows: 2
`max`, 3 `sum`, 1 `clamp01` and 2 `mean`, each in the zero-sign bucket. Every signed-zero mistake surfaces, even where
it reaches `clamp01` and `mean` second-hand.

**Tests:** `tests/math.tcyr` ports 4 of `math.rs`'s 7 tests (`clamp01_sanitizes`, `mean_avoids_overflow`,
`lcg_is_deterministic_and_in_range`, `lcg_uniform_spans_unit_interval`), plus the port's own checks of the helpers'
NaN and zero rules and of `next_index`'s guard: 36 assertions, warning-free. The other three (`matches_reference_values`,
`std_and_libm_paths_agree`, `special_values_propagate`) call the primitives; the ledger lists them as waiting for
part 2b.

**Benchmarks** (Cyrius only; 1.1.0 has none of these):
- `Lcg` draws: 5 ns raw, 8 ns `f64`, 8 ns index;
- `mean_1000`: 2.64 µs;
- `clamp01`: 13 ns. It was 24 ns before `_sng_max` / `_sng_min` tested a NaN with `x != x` instead of calling
  `_sng_is_nan`; every row stayed bit-identical on four targets.

**Upstream ledger:**
- `scripts/upstream_ledger.py --check` joins the gates and CI with the first note: L2's, on `src/math.cyr`.
- It checks:
  - every note names an open row and that row's issue;
  - every existing stand-in file is marked;
  - every request has its draft in `docs/development/issues/`;
  - every addendum's original exists in the sibling repository (unverified where it isn't checked out).
- A self-test with a wrong row, an unmarked stand-in, a note naming no issue and a missing draft failed on all four.

**Gates:** all steps exit 0 in 105 s.


## 9. M1 part 2b: the correctly rounded primitives (2026-12-02)

**`src/crmath.cyr` and `src/crmath_data.cyr`** are pramana 2.0.1's correctly rounded `exp`, `expm1`, `ln`, `pow`
(kimiya 2.0.1's) and `log1p` (pramana's own), vendored from pramana's git tag by `scripts/vendor_crmath.py` (ADR-006,
amended). The copy is the dependency closure of 15 entry points, each function with its `_fast` and `_acc` forms: 44
functions, 1 constant and 32 tables, renamed `_sng_cr_*` / `_sng_km_*` / `_SNG_KM_*`, with ledger L1's note on both
files. `--check` proves the files are what the tag gives. `src/math.cyr` adds 1.1.0's shims over them: `_sng_exp`,
`_sng_exp_m1`, `_sng_ln`, `_sng_ln_1p`, `_sng_powi` (the correctly rounded `pow(x, n)`, ADR-005 row 8) and `_sng_sqrt`.

**The tables against MPFR.** `scripts/oracle/crmath_tables.py` recomputes all 32 items from MPFR (400 bits) and exact
rationals. It uses rasayan's generator, asserting the bounds the error analysis needs. All 4,217 words equal the
vendored ones, and the items are exactly the ones `src/crmath.cyr` reads. A copy with one table word and one scalar
flipped fails on both, and a copy missing an item fails on it.

**The functions against MPFR.** `scripts/oracle/cr_verify.py` runs a Cyrius driver on every target. It compares each
result with MPFR's correctly rounded value bit for bit, the fast path with the full result wherever its rounding test
passes, and every target with the first. Its argument families:
- rasayan's, unchanged with their seeds;
- pramana's for log1p: the small-|x| core, the −1 end, every binade, the ±2⁻¹⁰ and ±2⁻⁶⁰ switches, any bits;
- sangha's call sites: the jury theorem's ln(i), ln p, ln(1 − p) and its log-binomial exp, social loafing's
  ln(size), trust decay, conformity, and `repeated_game_discount`'s powi, ln_1p and exp_m1, including δ within ulps
  of 1 and δʳ either side of its 0.5 switch;
- every class-C golden argument.

The full run (MPFR 4.2.2; x86_64 ELF, aarch64 under qemu, x86_64 PE under wine; 123 s):

| Function | Arguments | Accurate path forced | Mismatches | Fast path falls back |
|---|---:|---:|---:|---|
| `exp` | 1,305,483 | 105,073 | 0 | 318 (2.44·10⁻⁴) |
| `expm1` | 1,231,073 | 102,066 | 0 | 6,352 (5.16·10⁻³: 6,128 of them at the overflow end, by design) |
| `ln` | 1,385,120 | 105,956 | 0 | 108 (7.80·10⁻⁵) |
| `log1p` | 1,317,560 | 102,558 | 0 | 33 (2.50·10⁻⁵) |
| `pow` | 1,507,453 | 101,884 | 0 | 254 (1.68·10⁻⁴) |
| **Total** | **6,746,689** | **517,537** | **0** | |

The bits and fast-path flags are identical on all three targets, and the fast path never disagrees with the full
result. On the special values and published hard cases, ours matches MPFR everywhere. glibc misrounds 7 of them:
- `exp(2⁻⁵³)`;
- `expm1(1)`;
- `log1p(2)` and `log1p(307)`;
- two of Hubrecht, Jeannerod and Zimmermann's `pow` cases.

`--tamper log1p` flips one result's last bit, and the run fails as it should, with exit 1. It reports one mismatch,
one accurate-path mismatch, one fast/full difference and one special value. The gates run `--quick`: 690,449
arguments per target, on all three targets.

**Golden rows.** The 16,835 class-C `math` rows (`exp` 5,028, `ln` 5,917, `exp_m1` 2,021, `ln_1p` 2,522, `powi`
1,347; `powi`'s exponent is an `i:` input) now replay, gated at 0 ulp. Every row of the corpus passes, on x86_64 ELF,
`--bounds`, aarch64 and PE, one identical line:

| Module | Rows | Result |
|---|---:|---|
| `constants` | 18 | 18 ok |
| `error` | 1,603 | 1,603 ok |
| `lcg` | 262 | 262 ok |
| `math` | 24,640 | 24,640 ok, class C at 0 ulp |
| **Total** | **26,523** | **26,523 ok, 0 failed, 0 pending** |

**The gate catches a primitive that is only within 1 ulp.** A scratch copy of `src/math.cyr` with the stdlib's
`f64_exp` and `f64_ln` in place of the correctly rounded `exp` and `ln` failed 118 `exp` rows, each 1 ulp off. On this
corpus the x86_64 `ln` builtin happens to round correctly every time. The builtins are close, but neither correctly
rounded nor the same on every target (ADR-006's context).

**Tests:** `tests/math.tcyr` now carries all 7 of `math.rs`'s tests, 61 assertions, warning-free. The 3 new ones:
- `matches_reference_values`: 1.1.0's tolerances, plus `exp(1)` equal to `E`'s bits;
- `std_and_libm_paths_agree`: 1.1.0 compared its two paths, the std intrinsic and libm. The port has one path, so its
  other path is the stdlib's: `f64_exp`, `f64_ln`, and `exp − 1`, `ln(1 + x)` and `x·x·x` where the stdlib has no
  function. The comparison uses 1.1.0's `close`, 8 ε relative;
- `special_values_propagate`: plus the signs of zero `exp_m1` and `ln_1p` keep, and `powi(NaN, 0) = 1`.

**Benchmarks** (Cyrius only; `taskset -c 2`, two runs): `exp` 46 ns (the stdlib builtin 16 ns), `exp_m1` 52 ns, `ln`
57 ns (the builtin 38 ns), `ln_1p` 94 ns, `powi` 133 ns. Correct rounding costs 1.5–3× the builtins here, which ADR-006
accepted. Speed is measured, not gated.

**Split off as part 2c:** `scripts/oracle/exact.py`, the accuracy report (port plan §5.1). No sibling has one, so
it is new work; its gate stays a SKIP naming part 2c.

**Gates:** all steps exit 0 in 165 s. The new steps are `vendor_crmath.py --check` (0.1 s), `crmath_tables.py`
(0.2 s) and `cr_verify.py --quick` on three targets (60 s). Two SKIPs remain: `exact.py` (part 2c) and the example
(M7).

## 10. M1 part 2c: the accuracy report (2026-12-02)

**`scripts/oracle/exact.py`** is the third check ADR-004 names (port plan §5.1). gen.py and validate.py compute each
row as 1.1.0's algorithm in binary64. exact.py instead computes what the function is meant to compute, from its
mathematical definition (1.1.0's documentation, IEEE 754) with no binary64 rounding:
- exact rationals for `sum`, `mean`, `midpoint`, the selections and the `Lcg`'s `(s >> 11) / 2⁵³`;
- MPFR at 256 bits for `exp`, `exp_m1`, `ln`, `ln_1p`, `powi` and `sqrt`. It has its own binding with MPFR's widest
  exponent range, so `powi(δ, 2³¹ − 1)` neither underflows nor overflows before it is measured.

It measures each float output's distance from that answer in ulps of the exact value, and writes
`docs/development/accuracy-report.md`. A misreading of the Rust text that all three implementations shared would
show here as a distance.

**First reading** (MPFR 4.2.2): 16 functions, 23,263 rows, 24,503 float outputs.
- All 16,835 transcendental outputs are correctly rounded (max 0.500 ulp). This also cross-checks the two MPFR
  bindings: the 256-bit values, rounded, are the 53-bit golden ones on every row.
- So are every `sqrt` and `midpoint` output, every selection (`max`, `min`, `clamp`, `clamp01`, `abs`),
  `finite_result` and all 1,280 `Lcg::next_f64` draws. The last would catch the 1.0 bug the Lcg's regression test
  names, a uniform divided by `u32::MAX`.
- The 65 that are not are all 1.1.0's left-to-right sums: 26 of 54 `iter::sum` outputs and 39 of 77 `math::mean`
  outputs. Most are within 1–30 ulp on the seeded sequences with mixed magnitudes. Under cancellation they are
  without bound: `sum(1e16, 1, −1e16) = 0` is 4.5·10¹⁵ ulp from the exact 1, and `mean` of the same is 6.0·10¹⁵ ulp
  from ⅓.

That is a property of the algorithm, which the port reproduces bit for bit (P11). It is now a 2.1.x item on the
roadmap: correctly rounded sums and means, as the plan's §9 anticipated.

**Not measured:** the 9 float `const` and `literal` rows. They are values, not computations, and validate.py checks
each against the Rust text.

**What gates:** `exact.py . --check` fails when the report is stale, when a function with float outputs has no model,
or when a model's output count differs from a row's. It never fails on a distance. On a scratch copy of the corpus:
- one `exp` output moved 1 ulp read 0.674 ulp, and its function's correctly rounded count dropped by one;
- one `sum` output with a flipped bit read 1.1·10¹² ulp;
- a float row of an unknown function, and a row with two outputs where its model gives one, each failed the run with
  exit 1.

It runs in 1.2 s, in the gates and in CI's reference job.

**Gates:** all steps exit 0 in 155 s; `exact.py . --check` takes 0.9 s. One SKIP remains: the example (M7).

## 11. M1 part 3a: the JSON writers (2026-12-02)

**`src/json.cyr`** (writer half; ADR-007, amended) appends serde_json 1.0.154's text to the caller's `str_builder`:
- f64s through fmtf's serde_json form;
- usizes in decimal;
- strings through the stdlib's escaper, which is serde_json's;
- struct keys, unit variants, newtype variants and `null`.

Each piece reserves its room first, so a failed grow returns `SNG_ERR_OUT_OF_MEMORY`. A 2⁶² reservation does exactly
that on x86_64, aarch64 and PE, and leaves the builder's text as it was. The reservation is ledger row L10's stand-in,
with a cyrius addendum drafted: `str_builder_putc` and `str_builder_add_json_str` abort on a failed grow and have no
non-aborting form.

`sng_error_to_json` writes a record as 1.1.0's `SanghaError` serializes, `{"<Variant>":"<payload>"}`, reserving the
whole document first. A Cyrius-only code is refused with nothing written (ADR-005 row 1, amended). The error record
gains form 7, a counted text that may hold NUL, which the readers will fill.

**Golden rows.** A new `json` module, class A:

| Function | Rows | What |
|---|---:|---|
| `json::f64` | 5,369 | special values, every decimal exponent from −323 to 308 with its neighbours and negation, powers of two every 7th binade, integers, millesimals, 2,000 seeded bit patterns |
| `json::usize` | 50 | edges to 2⁶³ − 1, seeded |
| `json::str` | 150 | every ASCII character, the escapes, UTF-8, `</script>`, U+2028/9, texts up to 2,400 bytes |
| `SanghaError::to_json` | 80 | each of the 4 variants with 20 payloads (NUL, quotes, controls, UTF-8, 2,000 bytes) |

The two models are written separately:
- **gen.py's f64** is probe 7's model, built on Python's `repr`. **validate.py's** searches each length's two
  candidate decimals with exact decimal arithmetic. That search matters at powers of two, where the gap below a double
  is half the gap above. A plain "fewest digits that read back" loop can miss a shortest decimal there.
- **gen.py's escaper** is an explicit table; **validate.py's** is Python's `json.dumps`.
- `SanghaError`'s derive line is pinned in both, and both prove error.rs has no `#[serde]` attribute.

Both agree on all 5,649 rows. A changed f64 text and a changed escape each made validate.py fail.

**Replay.** Every `json` row is byte-identical on x86_64 ELF, `--bounds`, aarch64 and PE: 32,172 ok in all, 0 failed,
0 pending. Two scratch-copy tampers failed as they should:
- printing f64s in Rust's Display form failed 4,841 of 5,369 `json::f64` rows. The other 528 are values whose two
  forms agree;
- dropping the closing brace failed all 80 error documents.

**Tests:** `tests/json.tcyr`, 50 assertions, warning-free:
- the validators' records (forms 1–6) serialize with their messages;
- `SNG_ERR_NONE`, the three Cyrius-only codes, a non-code and null arguments are refused with nothing written;
- a counted text keeps a NUL and serializes 3,000 bytes whole, while its message needs more than
  `SNG_ERROR_MESSAGE_MAX`;
- the writers build a struct's shape, and an impossible reservation reports itself and leaves the text alone.

error.rs's `test_error_serde_roundtrip` reads documents back, so the ledger lists it for part 3b.

**Benchmarks** (Cyrius only): an f64 written as JSON 7.05 µs, an error document 4.67 µs (re-measured at part 3b, §12:
3.04 and 2.08 µs; these two were taken under heavier load). Both are fmtf's exact
bignum printer, which pramana measured at 135–650× serde_json's table-driven zmij. It is recorded, not changed: the
printer is impetus's file, vendored by hash.

**Part 3 split.** The readers need scratch memory for bayan's tree, and ADR-008 puts it in the pool. So part 3b brings
the pool forward from part 4, with the pre-pass, the arena-backed tree, the serde-rule readers,
`sng_error_from_json`, the round-trip test and the reader fuzz harness.

**Gates:** all steps exit 0 in 141 s; the five test files pass on x86_64 ELF, `--bounds`, PE and aarch64, coverage
3 of 3 public functions, the upstream ledger 10 rows and 4 notes. One SKIP remains: the example (M7).

## 12. M1 part 3b: the pool and the JSON readers (2026-12-02)

**`src/pool.cyr`** (ADR-008, amended) has four parts:
- the checked sizes (L5);
- the counted freelist allocator, `_sng_alloc` / `_sng_free`, with its fault-injection hook;
- pramana's eight-slot scratch pool, claimed by compare-and-swap, with a bump allocator over a claim;
- 1.1.0's `try_filled_vec`, as `_sng_try_filled`.

`tests/pool.tcyr` (50 assertions) covers:
- the sizes' overflow edges;
- the allocator refusing 2⁴⁰, 2⁶² and 2⁶³ − 1 bytes without aborting;
- the hook refusing exactly the allocation it names;
- slot reuse, and growth that frees the outgrown buffer;
- the ninth and tenth concurrent claims overflowing into blocks freed on release;
- a failed claim leaving nothing claimed;
- the bump allocator through the stdlib's `alloc_via`;
- error.rs's `test_try_filled_vec`.

**`src/json.cyr`'s readers** (ADR-007, amended). bayan's tree differs from serde_json in four ways, and each was
measured directly before it was worked around (a scratch probe):
- it reads `-0` as +0;
- it refuses integers of magnitude 2⁶³ or more;
- it accepts a raw control byte in a string;
- through the stdlib parser, it reads `0.` + 999,700 zeros + `1e1000000` as 0.0, not 1e299.

The pre-pass covers all four (L7, L11). bayan also accepts invalid UTF-8 in a string, so the String reader checks it.
Lone surrogates, bad escapes, `NaN`, leading zeros, trailing commas and trailing text it already refuses, as serde_json
does.

The tree goes into a pool-claimed arena, with a size guard ahead of bayan's aborting `vec` (L4). The readers are the
f64, the usize (0 to 2⁶³ − 1), the String (UTF-8) and the newtype variant, and on them sits `sng_error_from_json`.

**Golden rows.** The `json` module gains 5,652 read rows:

| Function | Rows | Accepted | Refused |
|---|---:|---:|---:|
| `json::read_f64` | 5,466 | 5,425 | 41 |
| `json::read_usize` | 71 | 57 | 14 |
| `SanghaError::from_json` | 115 | 86 | 29 |

The two models are separate. gen.py uses Python's json module with hooks for serde_json's differences: `-0` and an
underflowing integer are floats, and `NaN` and lone surrogates refuse. validate.py uses a strict parser written by hand
from serde_json's grammar, with `Decimal` for the numbers. They agree on all 37,824 rows.

The replay is identical on x86_64 ELF, `--bounds`, aarch64 and PE: 37,822 ok and 2 accepted. The two accepted rows are
`json::read_usize` at 2⁶³ and at 2⁶⁴ − 1, which Rust reads and sangha refuses (ADR-005 row 5). A scratch-copy tamper
that dropped the `-0` lift and the UTF-8 check failed 6 rows:
- the −0.0 read, in the zero-sign bucket;
- a usize `-0`;
- 4 invalid-UTF-8 payloads.

`exact.py` measures every number read against the decimal it spells: all 5,425 are correctly rounded, at most 0.500
ulp, on the `9007199254740993` tie.

**Tests and soaks.** `tests/json.tcyr` grows to 84 assertions:
- error.rs's `test_error_serde_roundtrip`;
- the reader's argument and buffer refusals, with the record left untouched;
- the 1 MB number read as 1e299 bit for bit, and refused 100 orders of magnitude higher;
- a refused allocation at each of 40 points of a decode, each surfacing as `SNG_ERR_OUT_OF_MEMORY` or a clean success,
  with nothing leaked or claimed;
- 2 × 10⁵ decodes that move neither the bump heap, the freelist's arena, the live blocks nor the pool.

A one-off 10⁶-decode soak showed the same (2.3 s). The fuzz harness, `tests/sangha.fcyr`, mutates documents from 12
seeds and runs 20,000 of them twice, plain and under `--poison --bounds`. Every refusal was an allowed code, and 4,947
documents a pass were accepted and round-tripped to the same bytes. The second pass gave the same counts and digest
and moved no memory. error.rs's 11 tests are now all ported (18 of the 18 due).

**Benchmarks** (Cyrius only; the lowest of five interleaved runs, load 4–5):

| Operation | Time |
|---|---|
| reading an error document | 1.91 µs |
| reading an f64 document | 1.02 µs |
| a pool claim and release | 20 ns |
| writing an f64 (re-measured) | 3.04 µs |
| writing an error document (re-measured) | 2.08 µs |

The two writes replace part 3a's 7.05 and 4.67 µs, which were taken under heavier load.

**Upstream:**
- L11 is new: the parser's dropped exponent digits, with a cyrius addendum drafted.
- L4, L5 and L7 now name their stand-ins in `src/`, and their drafts gained the new findings.
- The ledger has 11 rows and 9 notes.

**Gates:** all steps exit 0 in 198 s. Test output is identical on x86_64 ELF, `--bounds`, PE and aarch64; coverage is 4
of 4 public functions; the fuzz harness and the ledgers pass. The first run failed one step: under wine, the
allocator test's refused 2⁴⁰-byte request made wine print its own `err:virtual` lines, so PE's output differed from
ELF's although every test passed. The gates now run the tests with `WINEDEBUG=-all`, as `cr_verify.py` already ran
wine. One SKIP remains: the example (M7).

## 13. M1 part 4: the adjacency and the sort, completing M1 (2026-12-02)

**`src/adjacency.cyr`** (ADR-008, amended) is probe 2's per-node arrays on the counted allocator. It is storage only:
- reads by index;
- `push`, and `add_edge`'s pair of pushes, reserved all-or-nothing;
- `find` and `set_weight`, for `add_trust`'s upsert;
- `remove_all`, for the generators' `retain`, keeping order;
- the derived equality and clone.

The validation 1.1.0 does around it stays with `network` and `trust`. `tests/adjacency.tcyr` (160 assertions) covers:
- **Insertion order and growth:** 100 pushes stay in order, in one block of 128 entries, with every outgrown block
  freed.
- **Self-loops:** one counts once.
- **The derived equality:** 0.0 equals −0.0, and a NaN weight equals nothing.
- **Clone:** independent of the original.
- **Fault injection:** a 50-node build makes 101 allocations. Refusing each in turn refused the build, and nothing
  leaked. A refused second reservation left both lists of a pair bit for bit, and a refused clone left nothing.
- **Soak:** 10⁵ build/drop cycles after a warm-up moved neither the bump heap, the freelist's arena nor the live
  blocks.

**`src/sort.cyr`** (L3) maps each double to its total-order key in place. That key is its own inverse and orders as a
signed integer. The keys go through an introsort or introselect: Hoare partitions around a median of three, an
insertion sort below 16 elements, and a heapsort past 2·log₂ n partitions. Then the keys are mapped back. Nothing is
allocated, so the only failure is a k outside the slice, which is refused with the slice untouched. The usize sort is
the same integer sort.

**Golden rows:** a new `sort` module, class A.

| Function | Rows |
|---|---:|
| `slice::sort_unstable_by(f64::total_cmp)` | 148 |
| `slice::select_nth_unstable_by(f64::total_cmp)` | 546 |
| `slice::sort_unstable` (usize) | 70 |

The inputs are special values (NaNs of both signs and several payloads, ±0, ±inf, subnormals), duplicates, sorted,
reversed, equal, organ-pipe and sawtooth orders, and seeded bits, up to 1,000 elements. Both models agree, gen.py's
from its `total_cmp` and validate.py's from its own, on all 38,588 rows. The replay is identical on four targets. A
scratch copy that skipped the sign fold failed 287 rows. `exact.py` finds every sorted and selected output to be
exactly the input it should be.

The harness matches a NaN with any NaN, so `tests/sort.tcyr` (20 assertions) covers what that hides, plus the paths
the corpus can't reach:
- 12 specials in the exact total order, bit for bit: −NaN (largest payload) < −qNaN < −sNaN < −∞ < … < +∞ < +sNaN <
  +qNaN < +NaN;
- every array size to 300 against a reference insertion sort;
- selections at many k, each the sorted order's element with nothing larger before it and nothing smaller after;
- the refusals;
- the heapsort fallback alone;
- 10⁵ elements sorted, reversed, all equal, organ pipe and sawtooth.

**Benchmarks** (the lowest of six runs at load 5–6; the shared machine gave up to twice these):

| Benchmark | Time | Comparison |
|---|---|---|
| 10⁶ doubles sorted | 129 ms | probe 4's stand-in took 614 ms on its own array, where this sort takes 152 ms, measured together |
| the median of 10⁶ | 20.8 ms | 23 ms on probe 4's array, the same as the probe |
| 1,000 doubles sorted | 129 µs | |
| a 10⁴-node BA-like build | 4.06 ms | probe 2: 4.4 ms |
| a 50-node build and drop | 14.8 µs | probe 2: 20 µs |

The counted allocator's atomic adds cost 3% of the build and drop, measured interleaved against plain increments.

**M1 is done.** The foundation layer ADR-004 names is in `src/`:
- `error`, `math` with `crmath`, `json` with `fmtf`, `pool`, `adjacency`, `sort` and `constants`;
- error.rs and math.rs fully ported: 18 of their 18 tests, and every public item;
- 38,588 golden rows in six modules, ok on x86_64 ELF, `--bounds`, aarch64 and PE, with 2 accepted under ADR-005 row 5;
- the accuracy report, the MPFR sweep and the table check;
- 11 upstream ledger rows with 11 notes.

Two things wait for M2 and M3's first types, by the third-instance rule. One is the struct and unit-variant JSON
readers, with serde's answers for duplicate keys and deep nesting in ignored members. The other is the vector codecs.
Probe 7 already proved those shapes byte for byte.

**Gates:** all steps exit 0 in 218 s. That is longer than part 3b's 198 s because some benchmark runs overlapped it.
The eight test files pass on x86_64 ELF, `--bounds`, PE and aarch64 with identical output. The parity summary is one
line on all four, the fuzz harness and coverage (4 of 4) pass, and the upstream ledger has 11 rows and 11 notes. One
SKIP remains: the example (M7).

## 14. M2a part 1: population (2026-12-02)

**`src/population.cyr`** ports population.rs. It has:
- the functions `logistic_growth`, `logistic_growth_step`, `sir_step`, `r_naught`, `herd_immunity_threshold` and
  `sir_trajectory`;
- `SirState` with `new` and its serde JSON.

Each function checks its arguments in 1.1.0's order with error.rs's messages, and computes in 1.1.0's operation
order: `(−β·S)·I`, `β·S·I − γ·I`, and each compartment clamped by `max(·, 0.0)`, which turns −0 into +0. Scalars come
back as value-form Results, `sir_step` fills the caller's `SngSirState`, and `sir_trajectory` fills a caller buffer of
`steps + 1` states (ADR-005 row 3). A negative `steps` is refused (row 5). A short buffer is
`SNG_ERR_BUFFER_TOO_SMALL`; where 1.1.0 said "cannot allocate {steps} steps", the caller's buffer is the allocation.

**The struct reader.** `SirState` is the first struct, so `src/json.cyr` gains serde derive's struct reader (ADR-007
amended): the map form (keys read, unknown members skipped, a field twice or missing refused) and the sequence form.
Reading serde_json 1.0.154's source as text settled what it does with an unknown member. `ignore_value` walks it with
no depth limit, `ignore_escape` takes `\uXXXX` unchecked, and a repeated unknown key is not a duplicate field. bayan
checks all three, so sangha refuses such documents. That is ADR-005 row 14. The harness accepts a row under it only
when bayan's own error is "nesting too deep", "duplicate key" or one of its four surrogate messages.

**Golden rows:** a new `population` module of 2,597 rows.

| Function | Class | Rows | Result |
|---|---|---:|---|
| `logistic_growth` | B | 470 | ok at 0 ulp (438 values, 32 errors) |
| `logistic_growth_step` | B | 488 | ok at 0 ulp |
| `sir_step` | B | 738 | ok at 0 ulp |
| `r_naught` | B | 390 | ok at 0 ulp |
| `herd_immunity_threshold` | B | 328 | ok at 0 ulp |
| `sir_trajectory` | T | 50 | ok: 14,313 states, every frame bit for bit |
| `SirState::new` | A | 35 | ok |
| `SirState::to_json` | A | 35 | ok, the bytes |
| `SirState::from_json` | A | 63 | 59 ok, 4 accepted (row 14) |

Each argument is swept over the special values with the others typical, alongside seeded grids, the overflow edges and
errors with 1.1.0's messages. gen.py pins population.rs's snippets: the formulas, the clamps, `SirState`'s derive.
validate.py states the formulas separately, and both agree on all 41,185 rows.

To read structs, both models gained the distinction serde makes between a string it reads and one it skips:
- gen.py decodes with `surrogateescape` and checks only the strings it reads;
- validate.py's parser marks each string's validity and stops enforcing depth;
- the earlier `json` rows regenerated byte for byte under both.

The replay is identical on x86_64 ELF, `--bounds`, PE and aarch64: 41,179 ok and 6 accepted (rows 5 and 14).

**The accuracy report** now measures the models against their exact definitions, in exact rationals, or 400-digit
decimals for the trajectories. Of 3,833 non-trajectory outputs, 3,164 are correctly rounded. The rest lose
accuracy to cancellation:
- `logistic_growth`, up to 97 ulp near N = K;
- `sir_step`'s `βSI − γI`, up to 168 ulp;
- `herd_immunity_threshold`, up to 16 ulp near R₀ = 1.

Over a 500-frame trajectory, errors build up to about 33 ulp. These are 1.1.0's algorithms, which the port
reproduces bit for bit (P11), so they go to the roadmap as 2.1.x candidates.

**Tests:** `tests/population.tcyr`, 57 assertions. It carries population.rs's 21 tests, with their tolerances, and
the 3 integration tests that use only `population` (the ledger: 42 of 425). The port's own tests cover:
- the trajectory's buffer refusals;
- an overflow on the second step, through R building past the largest double, with the states before it written;
- the JSON forms;
- row 14's refusal.

**Benchmarks**, the first Rust twins: `population/sir_step` 89 ns (Rust 7.84 ns, 11.4×) and
`population/logistic_growth` 33 ns (Rust 3.46 ns, 9.5×). Each call makes six validator calls where rustc inlines the
comparisons. An inline in-range test ahead of the validators measured 25 % faster, interleaved. It would duplicate
every function's checks, so it is left for the milestone-end review.

**Gates:** all steps exit 0 in 235 s, at load 5–6:
- the nine test files pass on four targets with identical output;
- coverage is 13 of 13 public functions;
- surface parity shows `population` with 10 of 10 items;
- the ledgers and the fuzz harness pass.

The first run failed in the probes, not in anything this part changed. p1_math's PE run, untouched since M0, exited 0
with no output, wine's known truncation under load. The probe runner now retries such a run once and prints the retry,
as `cr_verify.py` does; a rerun was green with no retry needed.

## 15. M2a part 2: influence and group, completing M2a (2026-12-02)

**`src/influence.cyr`** has `conformity_threshold`, `social_proof_weight` and `bass_diffusion`. **`src/group.cyr`**
has:
- `TuckmanStage`: values in declaration order, so the derived ordering is the values', append-only; its name; its
  serde JSON;
- `social_loafing`, `groupthink_risk` and `collective_intelligence`.

1.1.0's checks, messages and operation order are kept. The exp and ln are the correctly rounded ones (ADR-006), and the
clamps are Rust's (`f64::clamp`, `max`).

The error record gains two append-only forms:
- **Form 8:** influence.rs's "adopters ({a}) cannot exceed population ({p})". "population must be > 0" is a fixed text.
- **Form 9:** "{name} must be non-negative, got {n}", the one message for a negative count where 1.1.0 takes a usize
  (ADR-005 row 5). It is checked before anything else, as Rust's type would be, and `sir_trajectory` now uses it too.

The JSON layer gains serde's unit-variant reader: `"Name"` or `{"Name": null}`. Any other case, a variant index, a
non-null member or a second member refuses.

**Golden rows**, both models in agreement on all 44,708 rows:

| Module | Function | Class | Rows |
|---|---|---|---:|
| `influence` | `conformity_threshold` | A | 1,008 |
| `influence` | `social_proof_weight` | B | 211 |
| `influence` | `bass_diffusion` | B | 1,104 |
| `group` | `social_loafing` | C (ln, 0 ulp) | 429 |
| `group` | `groupthink_risk` | B | 370 |
| `group` | `collective_intelligence` | B | 370 |
| `group` | `TuckmanStage::to_json` / `::from_json` | A | 5 / 26 |

The replay is identical on x86_64 ELF, `--bounds`, PE and aarch64: 44,702 ok and 6 accepted (rows 5 and 14). The
TuckmanStage variants are read from group.rs's enum in both models.

**What `conformity_threshold`'s rows can and can't see.** Rows put the conviction at the pressure term and at the
doubles either side of it, for every group size from 0 to 100, to test the strict `>`. They can't test the exp's last
bit through the boolean. A scratch build with the stdlib's exp passed every row, even with sizes to 1,500. Once
e^(−0.5n) < 0.5, an ulp of it is at most half an ulp of `1 − e`, which the subtraction absorbs, so only size 1 could
show it, and there the stdlib happens to round correctly. The rows were cut back to 0–100. The correctly rounded exp
is still the one used (ADR-006); `cr_verify.py` checks it, not these rows.

**The accuracy report** now covers 32 functions:
- `social_loafing`: up to 2.2 ulp from the exact definition;
- the weighted sums: 1.2 ulp, since the weights 0.4 and 0.3 aren't exact in binary;
- `social_proof_weight`: up to 2 ulp once the counts pass 2⁵³;
- `bass_diffusion` at 2⁵³ + 1 adopters of 2⁵³ + 3: 7·10¹⁵ ulp. Both counts round to the same double, so F = 1 and the
  rate is 0. That is 1.1.0's `as f64`, ported as it is, and it goes on the roadmap.

**Tests:** `tests/influence.tcyr` (23 assertions) and `tests/group.tcyr` (32) carry the modules' 15 and 16 tests. The
port's own tests cover the negative counts, both new messages, the validation order (p before the adopters, as in
1.1.0), and the stage names, the map form and the refusals. The Rust-test ledger stands at 73 of 425.

**The Rust twins:**

| Twin | Cyrius | Rust | Ratio |
|---|---|---|---|
| `conformity_threshold` | 83 ns | 9.98 ns | 8.3× |
| `bass_diffusion` | 42 ns | 4.95 ns | 8.5× |
| `social_loafing` | 109 ns | 8.06 ns | 13.5× |

`social_loafing` carries the correctly rounded ln. Remeasured with them, `sir_step` takes 85 ns and
`logistic_growth` 31 ns.

**Gates:** all steps exit 0 in 237 s at load 5–6, with no probe retry needed:
- the eleven test files pass on four targets with identical output;
- coverage is 22 of 22 public functions;
- surface parity covers five modules ported (`influence` 3 of 3 items, `group` 11 of 11);
- the ledgers, the fuzz harness and the probes pass.

## 16. M2b part 1: opinion and inequality (2026-12-02)

**`src/opinion.cyr`** has:
- `Opinion`, an f64 in the port (port plan §6). `sng_opinion_new` is `clamp01`, with NaN going to 0 and −0 to +0
  (ADR-005 row 10). Its JSON is a bare number, and its reader validates (below);
- `deffuant_interaction`, which returns a declared `(code, f64, f64)`: probe 9's shape, in its first public use;
- `echo_chamber_index` and `has_consensus`, over a slice.

**`src/inequality.cyr`** has:
- `gini_coefficient`, which sorts a copy of the incomes claimed from the scratch pool;
- `lorenz_curve`, which writes n + 1 points into the caller's buffer and sorts the incomes inside it, behind the
  points (ADR-008 amended). It allocates nothing.

Both sort through `src/sort.cyr`, which now first measures the run its input starts with, as Rust's sort does. An
input already ascending takes one pass, and one strictly descending is reversed.

**The first validating reader.** 1.1.0's `Opinion` deserializes an f64, then runs `validate_unit(value, "opinion")`
and passes a failure to `serde::de::Error::custom`. Read as text, serde_json 1.0.154 gives that error no position,
so its Display is the `SanghaError`'s. `from_str` checks for trailing text only after the value deserializes, so
`1.5 x` refuses for its range, not as JSON. A number refuses while it is read only where its grammar breaks: `2.`,
`1.5e`, `01`. The port finds the leading number's end by that grammar (`_sng_json_number_end`). It reads text[0, end)
through the usual path, validates, then checks the tail. A range refusal returns the validation's code and record
(ADR-005 row 15), and its message is 1.1.0's text byte for byte. gen.py transcribes `parse_number`; validate.py
matches a regex and judges the byte after it. The fuzz harness now runs the reader on every mutated document. A whole
number reads as itself when in range and refuses for its range otherwise. Text after a number refuses as JSON unless
the number is out of range, and an accepted opinion round-trips.

**Slices** are a pointer and an i64 length. A negative length refuses first, naming it (`opinions.len() must be
non-negative, got -2`); so does a null pointer with elements (ADR-005 row 5, amended).

**Golden rows**, both models in agreement on all 47,821 rows:

| Module | Function | Class | Rows |
|---|---|---|---:|
| `opinion` | `Opinion::new` / `::to_json` / `::from_json` | A | 83 / 83 / 220 |
| `opinion` | `deffuant_interaction` | B | 1,198 |
| `opinion` | `echo_chamber_index` | B | 334 |
| `opinion` | `has_consensus` | A | 351 |
| `inequality` | `gini_coefficient` | B | 422 |
| `inequality` | `lorenz_curve` | B (every point) | 422 |

The replay is identical on x86_64 ELF, `--bounds`, PE and aarch64: 47,815 ok and 6 accepted (rows 5 and 14). One
disagreement came up while building the models, and validate.py was wrong: its `Opinion::new` model kept −0, where
`clamp01`'s `max(−0, +0)` gives +0 (row 10).

**The accuracy report** now covers 38 functions (96,151 float outputs, 72,298 correctly rounded):
- `deffuant_interaction`: within 8 ulp of the exact step, except for 15 rows where the threshold test decides
  differently. The `<` compares the rounded difference: 0.9 − 0.1 rounds to 0.8, but the doubles differ by
  0.8000000000000000166, so at threshold 0.8 they should interact and don't;
- `echo_chamber_index`: the rounded mean of two opinions one ulp apart lands on one of them, doubling the index
  (6.2·10⁻³³ against 3.1·10⁻³³). Over 1,000 opinions at the poles the sums lose 131 ulp;
- `gini_coefficient` up to 18 ulp, `lorenz_curve` up to 17.9 ulp: their running sums;
- `Opinion::from_json` reads every accepted number correctly rounded.

All are 1.1.0's algorithms, kept by the port, and go on the roadmap.

**Tests:** `tests/opinion.tcyr` (55 assertions) and `tests/inequality.tcyr` (39) carry the modules' 23 and 18 tests
and `test_gini_equal` from `tests/integration.rs`. Rust's `test_opinion_deserializes_as_newtype_struct` drives the
reader through a format that encodes the newtype. JSON reads a newtype as its content, so it ports as: the content is
read and validated. The port's own tests cover:
- the messages, and the slice refusals with their order;
- the reader's order;
- Lorenz's buffer: too small, untouched past n + 1, a refused income writing nothing, scrambled input equal to the
  same incomes pre-sorted;
- Gini's refused scratch claim, and the sort's new run paths.

The Rust-test ledger stands at 115 of 425.

**`memcpy`** moves a byte per iteration: 27.8 µs for 8,000 bytes against 3.5 µs a word at a time, interleaved. The
copies use `_sng_copy_words`. It is ledger row L12, with an addendum to cyrius's open issue drafted.

**The Rust twins**, measured at load 20 from other work on the machine (pinned, the lowest of three runs):

| Twin | Cyrius | Rust | Ratio |
|---|---|---|---|
| `deffuant_interaction` | 88 ns | 7.28 ns | 12.1× |
| `echo_chamber_index_100` | 2.23 µs | 156 ns | 14.3× |
| `gini_coefficient_100` | 4.73 µs | 321 ns | 14.7× |
| `lorenz_curve_1000` | 116 µs | 14.9 µs | 7.8× |

In the same runs the M2a twins took 1.6–2.2× their load-5 figures, so these ratios are high by about that much. They
are re-measured at M2's milestone-end review. The sort's run check took Gini's ascending input from 6.1 µs to 4.7 µs
at that load. An A/B pinned and interleaved three times: 100 sorted doubles 3.5 → 2.2 µs, 100 descending 4.2 →
2.9 µs, 1,000 scrambled unchanged within noise.

**Gates:** all steps exit 0 in 479 s at load 20, with no probe retry needed:
- the thirteen test files pass on four targets with identical output;
- coverage is 30 of 30 public functions;
- surface parity covers seven modules ported (`opinion` 7 of 7 items, `Opinion` mapped to its f64 functions;
  `inequality` 2 of 2);
- the ledgers (115 of 425 Rust tests; 12 upstream rows, 12 notes), the fuzz harness and the probes pass.

## 17. M2b part 2: game_theory, completing M2 (2026-12-02)

**`src/game_theory.cyr`** has:
- `SngStrategy` (Cooperate 0, Defect 1, append-only), with `SNG_STRATEGY_NONE` (−1) for `Option::None`;
- `SngPayoffMatrix`: eight f64 fields in row-major order, `a<i><j>` for player 1 and `b<i><j>` for player 2. It comes
  with `sng_payoff_matrix_new` and `sng_prisoners_dilemma`, from the generated constants;
- `SngNashEquilibrium` (two players, `payoff1`, `payoff2`), with `sng_nash_equilibrium_new`;
- `sng_find_nash_equilibria`, into the caller's array of up to `SNG_NASH_MAX`;
- the iterated prisoner's dilemma, with 1.1.0's three strategies;
- serde JSON for all three types.

**Strategies** are `fn(opponent_last, ctx): move`, probe 6's design with the arguments swapped so the context can
default to 0. The built-in three then work both as 1.1.0's plain functions and through a pointer. The game calls
strategy1, then strategy2, each with the other's last move (`SNG_STRATEGY_NONE` first), as 1.1.0 does. It refuses
what Rust's types rule out: negative rounds, a null strategy, a move that is no strategy (ADR-005 rows 2, 3, 7 and
11, amended).

**JSON:** serde's tuples and fixed arrays take an array of exactly their length, never an object (ADR-007 amended).
The fuzz harness now runs the three new readers on every mutated document and round-trips what they accept.

**Golden rows**, both models in agreement on all 50,298 rows:

| Function | Class | Rows |
|---|---|---:|
| `Strategy::to_json` / `::from_json` | A | 2 / 20 |
| `PayoffMatrix::new` / `::to_json` | A | 608 / 608 |
| `prisoners_dilemma` | A | 1 |
| `PayoffMatrix::from_json` | A | 52 |
| `find_nash_equilibria` | A | 608 |
| `NashEquilibrium::new` / `::to_json` / `::from_json` | A | 26 / 26 / 37 |
| `iterated_prisoners_dilemma` | T (every round's moves) | 489 |

The IPD rows pair 1.1.0's three strategies with stateful test strategies: grim trigger, Pavlov, and cycled patterns
of C and D. Every round's moves, `2·move1 + move2`, are compared with both models. That checks what each strategy is
given, not only the scores. The two models write Pavlov independently:
- gen.py: "cooperate when both moves matched";
- validate.py: win-stay, lose-shift on the payoffs.

The parity harness wraps each strategy in one that logs its moves. The replay is identical on x86_64 ELF, `--bounds`,
PE and aarch64: 50,292 ok and 6 accepted (rows 5 and 14).

**The accuracy report** covers 45 functions: 103,941 float outputs, 80,088 of them correctly rounded. Every
`game_theory` output is correctly rounded. The payoffs are copied, the documents read correctly rounded, and the IPD
scores are sums of small integers, which exact.py replays a third time against the documented payoff table.

**Tests:** `tests/game_theory.tcyr` (70 assertions) carries game_theory.rs's 16 tests and `test_prisoners_dilemma_nash`
from `tests/integration.rs`. The port's own tests cover:
- stateful strategies behind their contexts, and the history each is given (None first);
- 10⁶ rounds;
- the refusals;
- the equilibria's buffer: four ties for three slots write nothing;
- the JSON forms, NaN as `null`, and the refusals.

All 109 unit tests of M2's six modules are ported, with their 5 integration tests: 132 of 425 Rust tests.

**The Rust twin** at load 18 (pinned, the lowest of three runs): `find_nash_equilibria` 72 ns, against Rust's 21.2 ns
(3.4×). Its first form read four payoffs a cell through a word-reader helper and took 254 ns. Reading the eight once
and testing the cells inline, in 1.1.0's order, takes 70 ns (interleaved A/B, three runs). The Cyrius-only IPD
benchmark plays 1,000 rounds of tit-for-tat against always-defect in 47 µs.

**Gates:** all steps exit 0 in 387 s, at a load falling from 17 to 9, with no probe retry needed:
- the fourteen test files pass on four targets with identical output;
- coverage is 45 of 45 public functions;
- surface parity covers eight modules ported (`game_theory` 19 of 19 items);
- the ledgers (132 of 425 Rust tests; 12 upstream rows, 12 notes), the fuzz harness and the probes pass.

## 18. M2's milestone-end review (2026-12-02)

Two items were left for the review:
- the inline in-range test M2a measured but deferred, since it would duplicate every function's checks;
- the M2b twins, measured at load 18–20.

The review also re-read M2's six modules for memory, null pointers and correctness against 1.1.0's surface.

**The validation fast path.** At the day's quietest load (1.4), an interleaved A/B on `logistic_growth` compared
three versions:
- today's chain: 29 ns;
- the chain with each validator's nested bit test inlined: 26 ns;
- one inline test of every argument ahead of the chain, which then runs only to name a failure: 18 ns.

On the echo chamber's per-element check the third took 1.00 µs to 0.74 µs. It was adopted in every fallible function
ported so far, in this form:

```
if (!(n >= 0.0 && n < _SNG_F64_INF && r - r == 0.0 && …)) {
    var c = _sng_validate_non_negative(n, "n", err);
    if (c == SNG_ERR_NONE) { c = _sng_validate_finite(r, "r", err); }
    …
    if (c != SNG_ERR_NONE) { return Err(c); }
}
```

The validators remain the one source of 1.1.0's order and messages. If the inline test were stricter than they are,
they would pass and the function would carry on, so it would cost only speed. If it were looser, a golden error row
would fail, and every validator has rows at its boundaries. A computed result's finite check is inline too
(`v - v != 0.0`), calling `_sng_finite_result` only to fill the record. All 50,298 rows replay unchanged on four
targets. CLAUDE.md gains the rule.

**The ten twins**, pinned, three runs each within 1 %, at load 1.4–2.7:

| Twin | Before the fast path | After | Rust | Ratio |
|---|---|---|---|---|
| `sir_step` | 76 ns | 51 ns | 7.84 ns | 6.5× |
| `logistic_growth` | 29 ns | 22 ns | 3.46 ns | 6.4× |
| `conformity_threshold` | 76 ns | 65 ns | 9.98 ns | 6.5× |
| `bass_diffusion` | 38 ns | 27 ns | 4.95 ns | 5.5× |
| `social_loafing` | 98 ns | 73 ns | 8.06 ns | 9.1× |
| `deffuant_interaction` | 43 ns | 20 ns | 7.28 ns | 2.7× |
| `echo_chamber_index_100` | 1.00 µs | 739 ns | 156 ns | 4.7× |
| `gini_coefficient_100` | 2.03 µs | 1.77 µs | 321 ns | 5.5× |
| `lorenz_curve_1000` | 51.4 µs | 48.6 µs | 14.9 µs | 3.3× |
| `find_nash_equilibria` | 28 ns | 28 ns | 21.2 ns | 1.3× |

The M2b readings taken at load 18–20 (`deffuant_interaction` 88 ns, Gini 4.73 µs, `find_nash_equilibria` 72 ns) ran
about 2× slow, as their notes said. `social_loafing` stays the furthest from Rust: its correctly rounded ln (ADR-006)
against glibc's. A last confirming run, after `sir_step` gained its null check (one comparison), was spoiled by the
load rising to 14, so the table keeps the runs before it.

**Null pointers.** Every public function's pointers were checked. Three were unguarded:
- `sng_sir_step` and `sng_sir_state_new` wrote through a null state;
- `sng_error_message` read a null record, and wrote to a null buffer that claimed room.

Each now refuses with `SNG_ERR_COMPUTATION_ERROR` (ADR-005 amended), and `sng_sir_state_new` gains the trailing `err`.

**Memory.** A soak test in `tests/inequality.tcyr`, after one warm-up call of each size, runs:
- 10⁴ Gini coefficients of 100 incomes, through a pool slot;
- 20 of 2·10⁵, through a block of their own past the slot cap.

Together they move neither the bump heap, the freelist's arena, the live blocks nor the pool. The JSON readers'
equivalent is the fuzz harness's second pass. Lorenz, the equilibria and the IPD allocate nothing.

**Surface.** `scripts/surface_parity.py` maps all 52 public items of M2's six modules (61 with error.rs's), and the Rust-test ledger counts
all 109 of their unit tests and 5 integration tests ported.

**Tests:** `tests/error.tcyr` 53 assertions, `tests/population.tcyr` 60, `tests/inequality.tcyr` 43.

**Gates:** all steps exit 0 in 386 s, at load 7–17, with no probe retry needed:
- the fourteen test files pass on four targets with identical output;
- coverage is 45 of 45 public functions;
- surface parity, the ledgers (132 of 425 Rust tests; 12 upstream rows), the fuzz harness and the probes pass.

## 19. M3a: network's type, methods, density, distribution and JSON (2026-12-03)

The plan splits M3 three ways: M3a the type, M3b the seeded generators, M3c clustering, BFS, paths and betweenness.
M3a ports everything of network.rs that the generators and the paths build on.

**The type.** `SngSocialNetwork { node_count; edges: SngAdjacency }` is 24 bytes in the caller's storage. The
adjacency sits in place, and `_sng_net_adj(net)` (`net + 8`) is its address, the one warning-free typed form of a
field's address. 1.1.0's two fields are public:
- `node_count` stays a field;
- `edges` is `sng_network_edges(&net)`, read and extended through the adjacency's new public functions.

So the hand edits 1.1.0's tests make (a dangling neighbour pushed, a list too few) can be made here, and every
function re-checks the shape and the neighbours in 1.1.0's order.

**A usize's bits.** 1.1.0's indices are usizes, and its messages print them as such (`node index
18446744073709551615 out of bounds for 3 nodes` for `usize::MAX`). The port compares and prints a node index or count
unsigned:
- `_sng_uge` and `_sng_umax` compare;
- error forms 4, 5 and 10 print through `_sng_err_udec`;
- the JSON usize writer prints its word unsigned.

So −1 is usize::MAX, with 1.1.0's own message, and `a.max(b)` names the larger as usizes. Converting a usize to f64 for
`average_degree` and `density`, `_sng_usize_f64` rounds correctly past 2⁶³: it halves the word with a sticky bit,
converts, and doubles. Tests pin usize::MAX to 2⁶⁴, 2⁶³ to 2⁶³, and 2⁶³ + 1025 rounding up. The corpus carries such
indices and counts as their bits: the `error` module gains 8 rows past 2⁶³, and network rows use `node_count`
usize::MAX and 2⁶³ and neighbours of usize::MAX.

**The reader's order.** serde's derive reads `Raw`, `validate()` runs inside `Deserialize`, and only then does
`from_str` check what follows. So `{"node_count":3,"edges":[]} trailing` is the validation's `edges length 0 !=
node_count 3`, not a syntax error. `_sng_json_value_end` finds the leading object's or array's end by its brackets,
skipping strings with their escapes. The reader parses that prefix, validates, then checks the rest. gen.py ends the
value with Python's `raw_decode`, validate.py with its own parser stopping where its value ends; the two agree on all
77 documents and every round trip.

**Golden `network`: 2,952 rows**, both models in agreement:

| Function | Rows | Class | Inputs |
|---|---|---|---|
| `SocialNetwork::new` | 8 | A | n from 0 to 100 |
| `SocialNetwork::validate`, `edge_count`, `average_degree` (B), `density` (B), `degree_distribution` | 176 each | A, B | every network |
| `SocialNetwork::degree` | 176 | A | a `v:` list of nodes per network: 0, n − 1, n, a random one, and usize::MAX, 2⁶³ or n + 1 |
| `SocialNetwork::add_edge` | 863 | A | per network: an in-bounds edge, a self-loop, a random edge, two refusals in rotation (out of bounds, usize::MAX on either side, a NaN or infinite weight, −0); the result, then the network after |
| `SocialNetwork::to_json` | 176 | A | every network, the malformed ones included (serde validates nothing on write) |
| `SocialNetwork::from_json` | 416 | A | each well-formed network's text and one variant (spaced, the sequence form, whitespace around), and 77 documents |
| `SocialNetwork::eq` | 352 | A | each network with a copy, and with one change in rotation (a zero's sign, a weight's next double, a neighbour, the node count) |
| `SocialNetwork::add_edge*` | 81 | A | `new(n)` then a sequence of `add_edge`, every result kept: 41 of bhava's shape (each entry with i ≤ j, errors ignored), 40 sequences mixing valid and refused edges |

The networks are:
- 1.1.0's tests' networks;
- complete graphs of 2 to 7 nodes, a star, a path, a ring, and a triangle with a self-loop and parallel edges;
- a path whose weights are the 14 finite special values;
- a 100-spoke hub;
- 14 malformed by hand: shape, bounds and weight refusals and their order, usizes past 2⁶³, one-way entries,
  self-loops only;
- 120 seeded networks of up to 24 nodes, a fifth of them then edited by hand.

The parity harness builds each network raw through `sng_adjacency_push`, and writes each one back through
`sng_adjacency_entry`. **2,946 ok, 6 accepted:**
- 4 by ADR-005 row 5: documents holding a usize of 2⁶³ or more, which 1.1.0 reads and then refuses in `validate()`,
  and the port refuses as a JSON error;
- 2 by row 14: a lone surrogate and 200 levels of nesting in an unknown member.

Round trips of networks holding such usizes are not generated; the four documents carry the case.

**Accuracy.** Every one of the module's 24,399 float outputs is correctly rounded:
- `average_degree` and `density` against their exact rationals, at most 0.476 and 0.495 ulp;
- the weights `add_edge` and the sequences carry, against the values given;
- `from_json`'s weights against the decimals the documents spell.

**Tests:** `tests/network.tcyr`, 188 assertions, carry 15 of network.rs's 62 tests. 19 wait for M3b, and 28, with both
integration tests, for M3c; the Rust-test ledger names each one. The port's own tests cover:
- a usize's bits and the u64-to-f64 conversion;
- the malformed networks;
- the public adjacency's refusals and null pointers;
- equality with signed zeros and NaN, and clone;
- the distribution's length query;
- the JSON forms and orders;
- every allocation of `new`, `add_edge`, `clone` and `from_json` refused in turn: nothing leaked, the network as it
  was;
- a 10³-round build/JSON/drop soak with the bump heap, the freelist arena, the live blocks and the pool unmoved.

The fuzz harness now reads every mutated document as a network too. 20,000 per pass, 3,124 accepted by some reader;
an accepted network validates and round-trips byte for byte, and a refusal is serde_json's, out of memory, or the
validation's InvalidNetwork with a message that renders.

**The review.** Three findings, each measured by interleaved A/Bs pinned to one core, with every golden row
unchanged:
- **`add_edge` reserved each list twice.** `_sng_adj_push_pair` reserved room in both lists, then called
  `_sng_adj_push`, which reserved again. The pushes now reserve only a full list, then write in place. A 5,000-edge
  build fell from 493 to 313 µs: 181 µs of allocation, 132 of the rest. M1's adjacency builds fell with it (10⁴ nodes
  4.06 → 2.88 ms; 50 nodes built and dropped 14.8 → 9.52 µs).
- **`edge_count` indexed each entry.** Stepping a pointer took it from 823 to 704 ns on 400 entries; unrolled by two
  it measured 742, so the plain step stays. `validate` steps the same way.
- **The reader parsed every network twice.** The arena starts at 24 bytes per byte of text. A network's tree needs 27
  to 66: 29 for the benchmark's lattice, 66 for a document of empty lists, measured by the bump allocator's high
  water. So bayan filled the arena, was refused, and parsed again in one twice the size. `_sng_json_open_sized` lets
  a reader start higher, and the network's starts at 48. The 100-node read fell from 608 to 381 µs:
  - 61 µs is the pre-pass;
  - about 275 µs is bayan's parse, as fast as it runs on the stdlib's own arena;
  - about 45 µs is the network built and validated.

  bayan costs 175–285 ns a value in such documents (an empty array almost as much as a number), against its open
  issue's 15–25 ns a byte for strings. An addendum is drafted.

`density_100` is 770 ns against Rust's 225 (3.4×), timed on the β = 0 lattice until Watts-Strogatz ports. The rest
are Cyrius-only: a 1,000-node, k = 10 lattice built through `add_edge` in 411 µs (82 ns an edge), the 100-node
lattice written in 205 µs and read in 381 µs, its distribution in 418 ns.

**Surface.** `scripts/surface_parity.py` maps 12 of network.rs's 21 public items; the other 9, the generators and the
paths, wait for M3b and M3c.

**Gates:** all steps exit 0 in 297 s, at load 3.5–4.5:
- the fifteen test files pass on four targets, with one parity summary line on all four (53,246 ok, 12 accepted);
- coverage is 65 of 65 public functions;
- surface parity, the ledgers (147 of 425 Rust tests; 12 upstream rows), the audit, the fuzz harness under
  `--poison --bounds` and the probes pass.

The first run failed only the audit's documentation check: inserting the network benchmarks had parted
`tests/sangha.bcyr`'s `main` from its comment. The rerun after the fix is the one recorded.

## 20. M3b: network's seeded generators (2026-12-03)

**The generators.** `sng_watts_strogatz_with_seed` and `sng_barabasi_albert_with_seed` transcribe 1.1.0's draw
order (P10, P11):
- Watts-Strogatz builds the lattice node by node, then rewires lap by lap, j outer and i inner. Each node takes one
  `next_f64` per lap whether or not it rewires, skips a saturated node after the draw, and redraws a candidate until
  it is neither the node nor a neighbour.
- Barabási-Albert seeds an m-clique and fills the stub list, then gives each newcomer m distinct targets by rejection
  from the stubs, in the order drawn. While the list is empty, node 0 is the target, so m = 1 grows a tree.

The unseeded forms use the generated `_SNG_DEFAULT_SEED`. Sizes compare as usizes: `n < 4` is `n >= 0 && n < 4`, and
`k ≥ n` and `m ≥ n` go through `_sng_uge`. `try_new`'s refusal is 1.1.0's `cannot allocate {n} elements`, printed
unsigned. The stub count is Rust's `checked_mul`: `mulh64` gives the unsigned high word, tested equal on x86_64 and
aarch64 (−1·2 → 1, (2⁶⁴ − 1)² → 2⁶⁴ − 2).

**The fingerprints.** 1.1.0 records three Barabási-Albert networks from sangha 1.0.0 in a test: (100, 3, 42) with 294
edges, (50, 2, 7) with 97 and (30, 5, 123) with 135, each with its fingerprint. gen.py reads that table from the test
text and stops unless its model reproduces it. The port reproduced all three on its first run, before any golden row
existed. The fingerprint is 1.1.0's test helper, transcribed as written: h ← (h ^ ((i << 32) | j)) · 1099511628211
from 1469598103934665603, which is not textbook FNV-1a (plan §5).

**Golden rows: 397 more in `network`** (3,349 in all), both models in agreement:

| Function | Rows | Inputs |
|---|---|---|
| `watts_strogatz_with_seed` | 283 | 13 lattice shapes to 30 nodes (saturated ones: (5, 4), (7, 6), (8, 6)) at 10 rewiring probabilities (0, −0, 5e-324, 1e-300, 0.05, 0.1, 0.3, 0.5, 1 − 2⁻⁵³, 1), two seeds each from ten (0 … usize::MAX, 2⁶³); 1.1.0's tests' calls; the refusals in their order (n < 4, k zero, odd, ≥ n or ≥ n as usizes, beta's eight bad values, five sizes that can't be allocated) |
| `watts_strogatz` | 7 | the default seed: the tests' and the density benchmark's calls, and refusals |
| `barabasi_albert_with_seed` | 65 | 16 shapes from (2, 1) to (60, 1), trees and cliques to (12, 11), three seeds each; the tests' calls; 12 refusals |
| `barabasi_albert` | 2 | the default seed |
| `fingerprint(watts_strogatz_with_seed)` | 29 | the edge count and fingerprint: (60, 10) at every probability, the benchmarks' (1000, 10, 0.1, 42) and (100, 4, 0.3, 42), 1.1.0's tests' (1000, 10, 0.3, 42) and (200, 6, 1, 7), three networks of 10⁴ nodes, the near-complete (100, 98, 1, 3) |
| `fingerprint(barabasi_albert_with_seed)` | 11 | 1.1.0's three recorded networks, (500, 3, 42) for M3c's clustering benchmark, (10⁴, 3, 42), (2000, 10, 7), a 1,000-node tree, seed usize::MAX |

validate.py has its own `Lcg` stream (`VnLcg`), its own generators (a set of each node's neighbours for the candidate
test, a list of chosen targets) and its own fingerprint. All 397 rows replay ok on four targets. The accuracy report
checks every generated weight is 1, on the documented number of entries: n·k for Watts-Strogatz, 2·(m(m−1)/2 + (n−m)m)
for Barabási-Albert. So every generated network has the documented edge count.

**Tests:** network.rs's 19 generator tests are ported, and `tests/network.tcyr` now has 315 assertions. The port's own
tests cover:
- the refusals with 1.1.0's messages, and sizes as usizes;
- the default seed, β = 0's lattice for any seed, and m = 1's tree rooted at node 0;
- every allocation of a 50-node Watts-Strogatz and Barabási-Albert build refused in turn: out empty, no block kept,
  the pool free, then the same network granted;
- a 10³-round soak of both with the bump heap, the arena, the live blocks and the pool unmoved.

**The review.** The generators are mostly allocation and pushes. Measured by interleaved A/Bs pinned to one core,
under load 5–7, every golden row unchanged:

| Change | Measure |
|---|---|
| the counted allocator adds plainly while `_threads_active` is 0 | an allocate-and-free pair 68 → 45 ns; builds −10 % (WS 510 → 465 µs, BA 26.6 → 23.9) |
| Watts-Strogatz reserves each lattice list's k entries first | 497 → 355 µs |
| the pair push writes its entries in place | 5,000 pushes into reserved lists 203 → 169 µs |
| the `Lcg`'s step written out in `next_f64` and `next_index` | 9 → 6–7 ns a draw |

Together they take `watts_strogatz_with_seed(1000, 10, 0.1, 42)` from 493 to 291 µs, against Rust's 112 (2.6×).
`barabasi_albert_100_3` is 21.4 µs against 6.66 (3.2×), and `density_100`, now on `watts_strogatz(100, 4, 0.3)`,
826 ns against 225. All were taken at load 7, where M3a's rows ran 10–12 % above their load-3.5 figures.

What remains is mostly allocation:
- 1,000 allocate-and-free pairs in the Watts-Strogatz benchmark, about 70 µs;
- about a third of Barabási-Albert's time.

One slab for every list's first block would cut both. It changes the adjacency's ownership rules, so it is left for
M3's milestone-end review, measured with the M3c functions that walk the lists.

**Surface.** 16 of network.rs's 21 public items are mapped; clustering, the paths and betweenness wait for M3c.

**Gates:** all steps exit 0 in 258 s, at load 5–7:
- the fifteen test files pass on four targets, with one parity summary line on all four (53,643 ok, 12 accepted);
- coverage is 69 of 69 public functions;
- surface parity, the ledgers (166 of 425 Rust tests; 12 upstream rows), the audit, the fuzz harness under
  `--poison --bounds` and the probes pass.

## 21. M3c part 1: clustering and paths (2026-12-03)

M3c is split in two by size: this part ports clustering, the BFS paths and the average path length; part 2,
betweenness, completes M3.

**Clustering, both paths.** `_sng_net_local_clustering` transcribes 1.1.0's `local_clustering`:
- up to 16 entries, the distinct neighbours are collected in list order, deduplicated as they come, and each pair is
  tested against the shorter list (the first collected on a tie);
- past 16, they are sorted (the sort's `_sng_sort_i64`) and deduplicated, and each neighbour's list is matched
  against the later neighbours by binary search: into a 64-bit mask for k ≤ 64 (the mask's `count_ones` is
  `_sng_popcount`), else into a list sorted and deduplicated in turn.

`possible` is `k as f64 * (k as f64 - 1.0) / 2.0`, in 1.1.0's operations. For a one-way adjacency the two paths can
count a pair differently: the small one asks the endpoint with the shorter list, the large one the smaller index.
The rows hold one-way hubs of 15, 16, 17, 63, 64, 65 and 66 neighbours to pin both rules.

**The paths.** `shortest_path` and `average_path_length` search breadth first, each list in insertion order, so the
path is the first of the shortest ones (P8). Each node is queued once, so the queue is a word per node. A neighbour
out of bounds is refused when the search reaches it, as 1.1.0's `get_mut(…).ok_or_else` refuses it: a malformed list
the search never reaches is no error. A found path holds at least the source, so `Ok(0)` is 1.1.0's `None` (ADR-005
amended). The path-length sums are 1.1.0's `u128`s: two words, the carry tested unsigned, converted by probe 5's
`_sng_u128_f64`. That conversion is now in `src/math.cyr` with ledger L6's note, which also covers M3a's
`_sng_usize_f64`. Tests pin its ties: 2⁶⁴ + 2¹¹ to even, 2⁶⁴ + 2¹¹ + 1 up, 2¹²⁸ − 1 to 2¹²⁸, 2¹⁰⁰ + 2⁴⁷.

**Golden rows: 434 more in `network`** (3,783 in all), both models in agreement:
- **103 networks, each four ways:**
  - `clustering_coefficient` (B): every node of a small network, or the first, the last, five at random, and past
    the end;
  - `average_clustering_coefficient` (B);
  - `shortest_path` (A): eight pairs, among them a node with itself, both directions, and bounds past the end and at
    usize::MAX;
  - `average_path_length` (B).

  The networks are M3a's (1.1.0's tests', complete graphs, stars, paths, rings, the special weights, the 100-spoke
  hub and the 14 malformed ones) with a third of its seeded ones, and:
  - 1.1.0's clustering tests' networks: the 100-spoke hub over a doubled ring, the 20- and 12-spoke hubs;
  - hubs of 15, 16, 17, 63, 64, 65 and 66 neighbours with parallel edges and self-loops, and their one-way variants;
  - the paths tests' networks, two triangles and an isolate, and a 4×4 grid.
- **22 rows on generated networks** (`kind(generator)`, the generator's arguments first):
  - the benchmarks' inputs: WS(50, 4, 0) node 0, BA(500, 3, 42), WS(100, 4, 0.3) from 0 to 50, WS(50, 4, 0.3);
  - 1.1.0's tests' calls: WS(20, 4, 0), BA(120, 3, 9), BA(100, 3, 42), and BA(20, 1, 42) from 0 to every node;
  - larger ones: WS(1000, 10, 0.1), WS(300, 70, 0.2) (every list past the mask's 64), WS(100, 98, 1),
    BA(1000, 1, 42), BA(2000, 10, 7), and three paths across BA(10⁴, 3, 42).

The two models differ:
- gen.py transcribes the loops;
- validate.py states clustering as a definition (the distinct in-bound neighbours; who asks whom whether a pair is
  linked) and searches level by level, which visits in the same order. Its neighbour sets are built once per network,
  so the whole check stays at 17 s.

All 434 rows replay on four targets at 0 ulp.

**Accuracy.** Each coefficient is the exact rational links / (k(k − 1)/2) correctly rounded (at most 0.498 ulp), and
each average path length the exact rational hops / pairs (at most 0.491). The average clustering coefficient sums
rounded coefficients, as 1.1.0 does: 16 of 88 written networks and 7 of 9 generated ones are not correctly rounded,
up to 91.5 ulp on BA(2000, 10, 7). That goes on the roadmap with 1.1.0's other sums. exact.py builds generated
networks with its own compact generators.

**Tests:** 20 of network.rs's tests and both remaining integration tests are ported (`tests/network.tcyr`, 419
assertions). The port's own tests cover:
- the malformed networks' order of refusals: a neighbour out of bounds where 1.1.0 reads it and nowhere else;
- the path buffer: the length query, a short buffer, `None`, the source alone;
- the u128 conversion's ties, and the carry;
- every scratch claim of the four functions refused in turn.

**The review.** Interleaved A/Bs pinned to one core, three runs each, every golden row unchanged:

| Change | Measure |
|---|---|
| the small clustering path takes a 128-byte stack buffer, not a pool claim, and tests each pair in place | 213 → 163 ns |
| the large path's binary search inline, an entry no larger than the neighbour skipped (no later neighbour can be it) | 379 → 349 µs, then 327 |
| the u128 sums' words in locals, not through `_sng_u128_add` and memory | 75 → 62 µs |

**The twins** at load 3.4–4.0, the lowest of three pinned runs, within 1 %:

| Twin | Cyrius | Rust | Ratio |
|---|---|---|---|
| `clustering_coefficient` | 156 ns | 36.8 ns | 4.2× |
| `average_clustering_ba_500` | 310 µs | 84.4 µs | 3.7× |
| `shortest_path_100` | 1.46 µs | 532 ns | 2.7× |
| `average_path_length_50` | 59.1 µs | 14.5 µs | 4.1× |
| `watts_strogatz_1000_10` | 275 µs | 112 µs | 2.5× |
| `barabasi_albert_100_3` | 19.8 µs | 6.66 µs | 3.0× |
| `density_100` | 748 ns | 225 ns | 3.3× |

M3b's three were re-measured in the same runs, about 8 % below their load-7 readings.

**Surface.** 20 of network.rs's 21 public items are mapped; `betweenness_centrality` waits for part 2.

**Gates:** all steps exit 0 in 344 s, at load 5–8:
- the fifteen test files pass on four targets, with one parity summary line on all four (54,077 ok, 12 accepted);
- coverage is 73 of 73 public functions;
- surface parity, the ledgers (188 of 425 Rust tests; 12 upstream rows, 13 notes), the audit, the fuzz harness under
  `--poison --bounds` and the probes pass.

The run before it failed one step: under wine, the scaffold's smoke test (`tests/sangha.tcyr`, two asserts) exited 0
with no summary on stdout. Rerun alone it passed five times in five, so it reads as the emulator dropping output
once. The full rerun is the one recorded.

## 22. M3c part 2: betweenness, completing M3 (2026-12-03)

**Brandes, transcribed.** `sng_betweenness_centrality` follows 1.1.0's order (P11):
- from each source but the node, a breadth-first search sets each node's distance;
- σ, an f64, is summed as each predecessor is found;
- a predecessor is recorded unless it is already the last one: all of current's entries come together, so a parallel
  entry finds current last, and a self-loop is one level short;
- farthest first, each node passes (1 + δ(w)) / σ(w), times each predecessor's σ, back to its predecessors in their
  order;
- `centrality += delta[node]`;
- the result is divided by (n − 1)(n − 2) and checked finite.

The queue is the visiting order itself: appending is pushing, the head is popping, and reading it backwards is the
accumulation. Rust's `order` holds the same nodes in the same order once each search ends. The predecessors are one
scratch block. Each node's slice holds as many words as there are in-bound entries naming it, counted in one pass
that skips entries out of bounds, so every refusal is still the search's, where 1.1.0 makes it.

**Golden rows: 109 more in `network`** (3,892 in all), both models in agreement:
- the 103 clustering networks, each with clustering's node queries;
- six generated networks: the benchmark's WS(50, 4, 0.3) at nodes 0, 1, 17, 25 and 49, WS(20, 4, 0), WS(200, 6, 0.1),
  BA(100, 3, 42), the tree BA(60, 1, 5), and BA(120, 3, 9).

Its float operations must come in 1.1.0's order to give its bits, so validate.py differs in structure instead. It
builds the levels with dictionaries, keeps each node's predecessors as it finds them, and pushes the dependencies
back from a stack of the visit order. All 109 rows replay on four targets at 0 ulp.

**Accuracy.** exact.py computes Σ σ_st(v)/σ_st over ordered pairs, over (n − 1)(n − 2), with integer path counts
and rational dependencies on each node's distinct out-neighbours. It finds refusals as 1.1.0 does: every other node's
list is read, and the node's own only when another node lists it. 22 of the 494 outputs are not correctly rounded, up
to 4.5 ulp, from the f64 accumulation (roadmap).

**Tests:** network.rs's last 8 tests are ported: the seven on betweenness, and 1.1.0's malformed-network test, which
calls every function. All 62 of network.rs's tests and both integration tests are now ported (`tests/network.tcyr`,
470 assertions). The port's own tests cover:
- where a malformed list is read: never the node's own when nobody reaches it, nothing below 3 nodes;
- a chain of 1,030 diamonds, 2¹⁰³⁰ shortest paths end to end, where σ overflows and ∞ · 0 makes the dependencies NaN:
  refused with 1.1.0's `betweenness centrality is not finite (overflow), got NaN`, while 40 diamonds stay finite;
- the scratch refused, then granted.

**The twin and the review.** `betweenness_centrality_50` is 143 µs against Rust's 40.5 (3.5×), the lowest of three
pinned runs at load 4, within 2.5 % of each other. An interleaved A/B tried absolute slice addresses and each node's
slot computed once per entry: 2.4 % faster in the cleanest of three rounds, within the load's noise. The simpler form
stays.

**M3 is complete.** All 21 of network.rs's public items are mapped and all 62 of its tests ported. The `network`
corpus holds 3,892 rows, and the eight twins are 2.5–4.2× Rust. M3's milestone-end review is next: the first-block
slab ADR-008 left open, the twins re-measured together, and a soak of the paths and betweenness.

**Gates:** all steps exit 0 in 258 s, at load 3–4:
- the fifteen test files pass on four targets, with one parity summary line on all four (54,186 ok, 12 accepted);
- coverage is 74 of 74 public functions;
- surface parity (network 21 of 21), the ledgers (196 of 425 Rust tests; 12 upstream rows), the audit, the fuzz
  harness under `--poison --bounds` and the probes pass.

The run before it failed the PE step alone, and the same way as part 1's first run, more often:
- three test files (`inequality`, `json`, `sort`, none changed in this part) exited 0 with nothing on stdout;
- the parity harness's lines were lost too.

The PE step rerun alone passed twice, 15 of 15 with the same parity summary, and the full rerun is the one recorded.
wine drops a successful program's output intermittently. It has now happened in two of four gate runs, so a retry for
PE's empty-output failures, or a look at the wineserver, is worth deciding on.

## 23. M3's milestone-end review (2026-12-03)

**The first-block slab, declined.** M3b left one candidate. Most of what a generator still costs is an allocation
and a free per list, so one block could hold the table and every list's first block. The review built it as a
variant: the table and the slab in one block, lists leaving it as they grow, `drop` freeing the slab's lists not
at all and the block once. Interleaved against the current code, pinned to one core, three rounds within 2 %, load
2–3, both building the same networks bit for bit:

| Build and drop | Per-list blocks | One block |
|---|---|---|
| Watts-Strogatz(1000, 10, 0.1) | 272 µs | 305 µs (+12 %) |
| Barabási-Albert(100, 3) | 20.1 µs | 23.8 µs (+18 %) |

The slab lost because of the freelist (`lib/freelist.cyr`), which has size classes only up to 4 KB and maps and
unmaps every larger block. A block of 8 KB or 160 KB is a fresh mapping whose pages fault on first touch, while the
small blocks it replaced come back warm from their classes. The same boundary costs every network of more than 170
nodes about 9.5 µs to map and unmap its table. cyrius already tracks this as an open issue, with notes from pravash,
selah and pramana, so sangha's measurements are drafted as a fourth consumer note. ADR-008 records the decision: the
lists keep their own blocks until the freelist caches large ones.

**A soak of the queries.** M3c's functions draw their scratch from the pool, each call of its own size. After a
warm-up, a new test runs every query 10² times on BA(120, 20, 5), with hubs past 16 and past 64 neighbours:
- one clustering coefficient and the mean clustering;
- one shortest path;
- the mean path length;
- one betweenness.

The bump heap, the freelist's arena, the live blocks and the pool all end where they started, and the means agree
each round. 10³ rounds took 10 s natively, too long for qemu and wine, so the test runs 10²; the claims repeat the
same sizes each round, so more rounds would show nothing new. `tests/network.tcyr` now has 475 assertions.

**The review's read.** A re-read of `src/network.cyr`'s scratch sizing and bounds found nothing:
- the small clustering path's 16-word stack buffer;
- the mean's scratch at twice the longest list;
- betweenness's predecessor slices bounded by in-bound entries;
- the path buffer written only once the length is known;
- the JSON writer's 24 bytes reserved per neighbour (`[`, 20 digits, `,` and its f64's room, `]`, `,`).

**The twins, together**, the lowest of three pinned runs at load 3.0–3.6, each within 3 % of its M3c reading:

| Twin | Cyrius | Rust | Ratio |
|---|---|---|---|
| `watts_strogatz_1000_10` | 283 µs | 112 µs | 2.5× |
| `shortest_path_100` | 1.49 µs | 532 ns | 2.8× |
| `barabasi_albert_100_3` | 20.3 µs | 6.66 µs | 3.0× |
| `density_100` | 767 ns | 225 ns | 3.4× |
| `betweenness_centrality_50` | 142 µs | 40.5 µs | 3.5× |
| `average_clustering_ba_500` | 320 µs | 84.4 µs | 3.8× |
| `average_path_length_50` | 60.3 µs | 14.5 µs | 4.2× |
| `clustering_coefficient` | 160 ns | 36.8 ns | 4.3× |

**Gates:** all steps exit 0 in 321 s, at load 3–7, on the first run:
- the fifteen test files pass on four targets, with one parity summary line on all four (54,186 ok, 12 accepted);
- coverage is 74 of 74 public functions;
- surface parity, the ledgers (196 of 425 Rust tests; 12 upstream rows), the audit, the fuzz harness under
  `--poison --bounds` and the probes pass.

## 24. M4a part 1: collective's voting (2026-12-03)

M4a is split in two by subject. This part ports the voting: the two types and plurality, Borda, Condorcet and
majority rule. Part 2 ports the wisdom of crowds, whose medians and trimmed means select, and the jury theorem, class
C.

**The types.** `RankedBallot` and `VoteResult` own vectors, so each is a record whose vector the counted allocator
owns:
- `SngRankedBallot { ranking; len }`;
- `SngVoteResult { winner; scores; count }`.

`_new` copies the caller's words in, and `_drop`, `_clone` and `_eq` are the derives (a NaN score equals nothing, +0
equals −0). A list of ballots is a pointer to records and a count. `plurality_vote` and `borda_count` fill a result,
allocating its scores as 1.1.0's `try_filled_vec` does, so a candidate count past what any machine can allocate is
1.1.0's own `cannot allocate {n} elements`. That check comes before the votes', in 1.1.0's order. A winner is an index
or `SNG_NO_WINNER` (−1) for `None` (ADR-005 amended). `majority_rule`'s `&[bool]` is words, yes when not 0.

**The checks' order.** Borda and Condorcet check every ballot before counting, as 1.1.0 does:
- the slice;
- no ballots;
- no candidates;
- then each ballot in turn: its length, then each index in range and unseen.

The first ballot's length is checked before the check's scratch is claimed, so a candidate count of usize::MAX
refuses with `ballot length 1 != candidate_count 18446744073709551615` and never sizes anything. Condorcet's
one-candidate shortcut comes after the checks (1.1.0's regression test), then the pairwise matrix: n·n words of pool
scratch, overflow checked through `mulh64`.

**The messages.** Four of collective.rs's messages carry usizes, and later modules have more. Error form 11 is a
template whose `{}`s take the record's two usizes, printed unsigned, so they need no form each.

**Golden `collective`: 365 rows** (class A), both models in agreement:
- `plurality_vote`: 78 vote lists;
- `borda_count` and `condorcet_winner`: 100 ballot profiles each, among them the benchmarks' 50 rotating ballots of 5
  and of 10;
- `majority_rule`: 38;
- `RankedBallot` and `VoteResult`: `new` (10 rows), their JSON written (9) and read (30).

The two models differ:
- gen.py transcribes the loops;
- validate.py counts each head-to-head from the two candidates' positions in each ballot, with no matrix, and tallies
  plurality with a dictionary.

validate.py also caught a token bug in gen.py: a winner past 2⁶³ was written as its unsigned decimal, not the i64 bit
pattern the format requires. 365 rows replay on four targets, 2 of them accepted by ADR-005 row 5. Its acceptance
now covers every reader: a document holding a usize of 2⁶³ or more, which 1.1.0 reads and the port refuses. Every
score, a count, is exact against its definition.

**Tests:** 25 of collective.rs's tests and `test_borda_elects_broadly_preferred` (`tests/collective.tcyr`, 130
assertions). The port's own tests cover:
- each message, in order, with usizes;
- owned copies and null pointers;
- the JSON forms;
- every allocation of the three counts refused in turn;
- a 10³-round soak with the heap and the pool unmoved.

The fuzz harness runs the two new readers.

**The review.** Interleaved A/Bs pinned to one core, three runs each:
- the ballot check's index test as the usize test it is once the length has matched (`x < 0 || x >= n`), with a
  stepped pointer: Condorcet 11.3 → 10.0 µs;
- hoisting a ballot's fields into locals for Condorcet's pair loop: 12.2 µs, slower, so not kept.

**The twins** at load 4, the lowest of three pinned runs: `borda_count_50v_5c` 3.36 µs (Rust 818 ns, 4.1×) and
`condorcet_50v_10c` 10.8 µs (2.17 µs, 5.0×). Borda drops its result each call, as criterion drops 1.1.0's.

**Surface.** 12 of collective.rs's 20 public items are mapped; the wisdom of crowds, the jury and `AggregationMethod`
wait for part 2.

**Gates:** all steps exit 0 in 314 s, at load 4–5, on the first run:
- the sixteen test files pass on four targets, with one parity summary line on all four (54,549 ok, 14 accepted);
- coverage is 90 of 90 public functions;
- surface parity, the ledgers (222 of 425 Rust tests; 12 upstream rows, 13 notes), the audit, the fuzz harness under
  `--poison --bounds` and the probes pass.

## 25. M4a part 2: the wisdom of crowds and the jury theorem, completing collective (2026-12-03)

This part ports the rest of collective.rs: `AggregationMethod`, `wisdom_of_crowds` and `jury_theorem`.

**`AggregationMethod`** is an append-only enum, `SNG_AGGREGATION_METHOD_MEAN`, `_MEDIAN` and `_TRIMMED_MEAN`, with its
name and serde's unit-variant JSON, as `Strategy`'s. A word that is none of them is refused before anything else,
as a null pointer is (ADR-005 amended).

**`wisdom_of_crowds`** checks in 1.1.0's order (no estimates, then the first that isn't finite, after the slice) and
then aggregates:
- Mean is `mean` over the estimates as given, and so is TrimmedMean below 10 estimates, where ⌊n/10⌋ = 0.
- The median and the trimmed mean work on a pool copy of the estimates' total-order keys, made in one pass. The
  median selects the middle key. For an even count, the other middle value is the lower half's greatest key. That
  is 1.1.0's fold of `f64::max` from −inf over finite estimates, since the fold's +0 above −0 (P12b) is total
  order's too.
- The trimmed mean sorts only the ranks it keeps (`_sng_sort_i64_window`): the introsort stops at any range wholly
  outside them, which the partitions have filled with its own ranks. It maps those keys back and takes `mean` of
  them, summed in ascending total order (P12a, ADR-005 row 9).

**`jury_theorem`** is 1.1.0's log-space sum, transcribed: the running log-factorials Σ ln i, `ln p`, `ln(1 − p)`,
one `exp` per term from ⌊n/2⌋ + 1 to n in that order, then `min(1)`, with the correctly rounded primitives. Its size
is a usize. The n + 1 log-factorials are pool scratch, refused with 1.1.0's `jury_size {n} is too large`: at once when
(n + 1) · 8 passes isize::MAX, else when the pool can't have them.

**Golden `collective`: +1,333 rows (1,698 in all)**, both models in agreement:
- `wisdom_of_crowds` (B): 714 rows, the three methods over 238 crowds, 42 of them refusals. The crowds:
  - 1.1.0's tests', with its sorted-reference test's ten xorshift crowds;
  - bhava's calls (`[42, 45, 38, 50, 40]` three ways, and the empty one);
  - the benchmark's 1,001 estimates;
  - the non-finite values at each place;
  - signed zeros in every arrangement;
  - sums past `f64::MAX` and near half of it;
  - subnormals and cancelling sums;
  - every size from 1 to 41, across the trim's steps;
  - and seeded crowds of every scale.
- `jury_theorem` (C): 593 rows, 71 of them refusals. They cover:
  - 1.1.0's tests' and the benchmark's calls;
  - p at 0.5 and 1 and their neighbours, and every special value, each at sizes 0, 1 and 4;
  - usizes no machine can allocate (usize::MAX, 2⁶³, 2⁶⁰ − 1);
  - twelve values of p from just above 0.5 to just below 1, by sizes 1–25, 50, 51, 99–101, 500, 1,000 and 1,001;
  - four calls at 2,001 and 5,000 jurors;
  - and 80 seeded calls.
- `AggregationMethod`'s JSON (A): 3 written, 23 read.

The two models differ:
- gen.py transcribes 1.1.0: the fold of `f64::max` for the even median, the log-factorials in a loop;
- validate.py takes the even median's lower value from its total-order sort, builds the log-factorials with
  `itertools.accumulate`, and reads its own MPFR binding.

All 1,333 rows replay on four targets. The wisdom rows are at 0 ulp, and the jury's, gated at 0 ulp with
`social_loafing`, are too.

**The accuracy report** finds two limits of 1.1.0's algorithms (roadmap):
- `mean`'s overflow fallback, Σ (x / n), overflows itself when x / n rounds up: +∞ for three `f64::MAX` (exactly
  `f64::MAX`), where 1.1.0's doc says a mean of finite estimates can't overflow.
- The jury's log-space sum loses accuracy with the jury's size: about 3 ulp up to 5 jurors, 59 at 25, 924 at 101 and
  5.9·10⁵ at 5,000. 155 of the 522 outputs are correctly rounded.

**Tests:** collective.rs's last 20 tests and `test_jury_theorem_increases_with_size` (`tests/collective.tcyr`, 265
assertions; 243 of 425 Rust tests in all). The port's own tests cover:
- the messages and their order (a usize jury, the method first);
- `AggregationMethod`'s JSON forms;
- a refused scratch for the wisdom of crowds and the jury, each sized past the pool's slots;
- the 10³-round soak, now with both functions, with the heap and the pool unmoved.

`tests/sort.tcyr` checks the windowed sort against the reference, for every window of random inputs with the
special values, and at 10⁵ elements. The fuzz harness runs `AggregationMethod`'s reader.

**The review.** Interleaved A/Bs against the plain forms (a full sort; a select, then the fold), pinned to one core,
three runs each:
- the median: 16.2 → 12.2 µs;
- the trimmed mean: 41.1 → 35.5 µs;
- the full sorts, through the windowed introsort, 1–1.5 % slower: 73.8 against 72.9 µs for 1,000 doubles, and
  Lorenz 49.6 against 48.9 µs.

**The twins** at load 4.0–4.2, the lowest of three pinned runs:
- `jury_theorem_101`: 8.33 µs (Rust 889 ns, 9.4×), 8.2 µs of it the 103 correctly rounded `ln` and 51 `exp`. A
  generated table of 1.1.0's running log-factorials would give the same bits in about a third of the time: a
  candidate for M4's milestone-end review.
- `wisdom_median_1001`: 12.0 µs (2.47 µs, 4.9×).
- `wisdom_trimmed_mean_1001`: 35.1 µs (4.51 µs, 7.8×). 1.1.0 selects twice, O(n), where P12a's ascending sum needs
  the kept values sorted.

**Surface.** collective.rs's 20 public items are all mapped, and nothing waits for a later part.

**Gates:** every step exits 0 in 307 s at load about 4, except `cyrius distlib --check`. A comment edited in
`src/collective.cyr` during the run left `dist/sangha.cyr` one comment behind. Regenerated, `distlib --check`, the
file's fmt and lint, the build and its tests pass.
- The sixteen test files pass on four targets, with one parity summary line on all four (55,882 ok, 14 accepted).
- Coverage is 95 of 95 public functions.
- Surface parity, the ledgers (243 of 425 Rust tests; 12 upstream rows, 13 notes), the audit, the fuzz harness under
  `--poison --bounds` and the probes pass.

## 26. M4b part 1: coordination's public goods game and auctions (2026-12-03)

M4b is split in two by subject, as M4a was. This part ports the public goods game, its equilibria, the sealed-bid
auctions and mechanism efficiency, with their four types. Part 2 ports the tragedy of the commons, the discount
(class C, three branches) and the folk theorem. Two of 1.1.0's tests, `test_huge_player_count_is_error_not_panic`
and `test_edited_game_is_rejected`, call both halves, so they wait for part 2.

**The types.**
- `PublicGoodsGame` and `AuctionResult` hold no vector, so each is a struct in the caller's storage, filled by `_new`.
  A function takes a game by pointer and runs its checks first, as 1.1.0's `validate()` does, so a game whose fields
  were edited is refused (1.1.0's own test edits one).
- `PublicGoodsOutcome` owns its payoffs, a record like `VoteResult` (`_new`, `_drop`, `_clone`, `_eq`).
- `AuctionType` is an append-only enum, `SNG_AUCTION_TYPE_FIRST_PRICE` and `_SECOND_PRICE`.

**The equilibria** return 1.1.0's `Vec<f64>` into a caller buffer, a null `out` asking for the length. 1.1.0 builds
the vector with `try_filled_vec`, so a count whose words pass isize::MAX gets its `cannot allocate {n} elements` first.
Counts between 1,000 and that bound, which only a machine's allocator refuses, are kept out of the corpus.

**The excess message**, `contributions[{i}] = {c} exceeds endowment {e}`, carries two f64s. Error form 12 is a typed
template: `{u}` takes the record's usize, `{f}` and `{g}` its two f64s, each in Rust's Display (ADR-005 amended).

**The validating reader.** `PublicGoodsGame`'s JSON runs `new`'s checks on what serde's derive reads, before the
trailing text, as the network's does (ADR-007 amended): `{"player_count":0,…} x` refuses for its count.

**Golden `coordination`: 780 rows**, both models in agreement:
- `PublicGoodsGame::new` and `validate`: 60 games each. They cover every check's edges, alone and with a later
  check failing too, and player counts of usize::MAX and 2⁶³.
- `public_goods_round` (B): 135 rounds, among them:
  - 1.1.0's tests' and the benchmark's;
  - each refusal at each place;
  - the excess tolerance's last accepted double (10.000000010000002 for an endowment of 10) and the next, refused;
  - signed zeros, and a share that overflows;
  - edited games;
  - and 80 seeded rounds.
- `free_rider_equilibrium` and `social_optimum`: 39 games each. They include multipliers one ulp either side of the
  count (MPCR = 1), counts to 1,000, and counts past isize::MAX's words.
- `sealed_bid_auction`: 125 bid lists, each under both types, with ties at every rank, signed zeros and refusals.
- `mechanism_efficiency` (B): 105 calls, covering the clamp's ends, −0, and a ratio that overflows to +∞ (clamped
  to 1).
- The JSON of the five types: 25 game documents, 12 outcome, 12 result and 18 type documents read, and their writers.

The two models differ:
- gen.py transcribes 1.1.0's loops;
- validate.py reads the tolerance's two literals from the source and sums with `itertools.accumulate`. It also takes
  the second price as the greatest of the other bids. 1.1.0's scan keeps a leading −0 it passes over, which
  validate.py states as a rule of its own.

780 rows replay on four targets. 3 of them are accepted by ADR-005 row 5: documents with a usize of 2⁶³ or more,
which 1.1.0 reads. The accuracy report finds the payoffs within 2.9 ulp of (e − cᵢ) + m·Σc/n, with 825 of 1,352
correctly rounded (roadmap). Every other output is exact against its definition.

**Tests:** 31 of coordination.rs's tests and `test_public_goods_social_dilemma` (`tests/coordination.tcyr`, 164
assertions; 275 of 425 Rust tests in all). The port's own tests cover:
- each message, in order, with form 12 and usize counts;
- the buffers (the length query, a short cap);
- signed zeros in the auction and the clamp;
- the JSON forms;
- every allocation of the round, the outcome's copy and its reader refused in turn;
- a 10³-round soak with the heap and the pool unmoved.

The fuzz harness runs the four new readers.

**The review.** Interleaved A/Bs, pinned, three runs each:
- the contribution and bid loops step a pointer, and a contribution's two checks are one test, 0 ≤ c ≤ hi, with hi the
  limit or `f64::MAX` when the limit overflows. The round went from 1.00 to 0.77 µs, the auction from 590 to 563 ns.

**The twins** at load 3.6, the lowest of three pinned runs: `public_goods_100` 792 ns (Rust 172 ns, 4.6×) and
`auction_100` 557 ns (179 ns, 3.1×).

**Surface.** 23 of coordination.rs's 33 public items are mapped; `TragedyOfCommons`, its functions, the discount and
the folk theorem wait for part 2.

**Gates:** every step exits 0 in 372 s at load about 4, except `cyrius distlib --check`: `dist/sangha.cyr` had not
been regenerated for the new module. Regenerated, `distlib --check` passes.
- The seventeen test files pass on four targets, with one parity summary line on all four (56,659 ok, 17 accepted).
- Coverage is 116 of 116 public functions.
- Surface parity, the ledgers (275 of 425 Rust tests; 12 upstream rows, 13 notes), the audit, the fuzz harness under
  `--poison --bounds` and the probes pass.

## 27. M4b part 2: the commons, the discount and the folk theorem, completing M4 (2026-12-03)

This part ports the rest of coordination.rs: `TragedyOfCommons` with its round and its two equilibria,
`repeated_game_discount` and `folk_theorem_threshold`. With it, M4 is whole: collective.rs and coordination.rs, their
105 tests and 4 integration tests.

**`TragedyOfCommons`** is a plain struct like `PublicGoodsGame`: `_new` with 1.1.0's checks in order (no players, a
capacity not positive, a cost negative, a cost not below the capacity), `_validate`, and a validating reader that
refuses for the check before it looks at the trailing text (ADR-007 amended).

**The round** returns its payoffs into a caller buffer. 1.1.0 computes `eᵢ · margin` for each player and refuses the
first that overflows (`payoff is not finite (overflow)`); the port writes out only on success. Rounding is monotone,
so the greatest extraction's product overflows exactly when any does, and with the same ±inf, so one product decides
1.1.0's check, with its message, before anything is written (ADR-005 amended). The unit margin is `(K − E) − c` in
1.1.0's order, E summed from +0. The two equilibria fill a buffer after 1.1.0's `try_filled_vec` check, as the public
goods game's do.

**The discount** is transcribed with its three branches:
- δ = 1 gives payoff · rounds;
- otherwise `powi(δ, rounds)` is computed when rounds fits an i32, and if it is at most 0.5, `1 − δ^rounds` is
  `1 − powi`;
- otherwise it is `−exp_m1(rounds · ln_1p(δ − 1))`.

Every primitive is correctly rounded (ADR-006, row 8). Rounds are a usize, so 2⁶³ and above take the third branch,
as Rust's larger values do.

**The folk theorem** checks all four values finite, then T > R, then R > P, then δ in [0, 1], and returns
δ ≥ (T − R)/(T − P) as Ok(1) or Ok(0). The two range messages with an f64 use error form 12.

**Golden `coordination`: +756 rows (1,536 in all)**, both models in agreement:
- `TragedyOfCommons::new` and `validate`: 52 commons each, every check's edges and their order;
- `tragedy_of_commons_round` (B): 128 rounds, among them:
  - 1.1.0's tests' calls and seventeen points of its best-response grid;
  - the benchmark's;
  - each refusal at each place;
  - the margin's overflow, and a payoff's overflow of either sign;
  - −0 extractions, edited commons, and 60 seeded rounds.
- `commons_nash_equilibrium` and `commons_social_optimum` (B): 38 commons each, counts past isize::MAX's words among
  them;
- `repeated_game_discount` (C, gated at 0 ulp like `social_loafing` and `jury_theorem`): 275 calls, among them:
  - δ^r exactly 0.5 and one ulp past;
  - √½ at two rounds, either side;
  - rounds at i32::MAX, i32::MAX + 1, 2⁶³ and usize::MAX;
  - δ at ±0 and one ulp below 1;
  - sums that overflow;
  - a grid of twelve δ by ten round counts up to 10¹².
- `folk_theorem_threshold` (A): 153 calls. They include the threshold met exactly and missed by an ulp, each check's
  order, and differences that overflow: T − P = +inf gives a threshold of 0, which δ = 0 meets.
- `TragedyOfCommons`' JSON: 4 written, 16 read.

The two models differ:
- gen.py transcribes 1.1.0;
- validate.py sums with `itertools.accumulate`, checks every payoff after computing all of them, and states the
  discount's branch through its own MPFR `pow`.

All 1,536 rows replay on four targets; 4 are accepted by ADR-005 row 5 (documents with a usize of 2⁶³ or more).

**The accuracy report:**
- the discount is within 1.1 ulp of Σ payoff · δᵗ (215 of 246 correctly rounded): its `exp_m1` branch keeps δ near 1
  accurate, as 1.1.0's comment says;
- the commons' equilibria are within 0.9 ulp;
- the commons' payoffs are up to 110 ulp off (393 of 1,285 correctly rounded), where the margin (K − E) − c cancels
  with the extractions near the surplus (roadmap).

**Tests:** coordination.rs's last 29 tests and `test_tragedy_of_commons_demonstrates_tragedy`
(`tests/coordination.tcyr`, 695 assertions, 401 of them the best-response grid's rounds; 305 of 425 Rust tests in
all). The port's own tests cover:
- each message, in order (forms 3, 11 and 12);
- the buffer written only on success, and a null out as a length query;
- usize rounds and −0 δ;
- an overflowing T − P;
- the commons' JSON forms;
- the soak, now with the commons, the discount and the folk theorem.

The fuzz harness runs the commons' reader.

**The twins** at load 4.9, the lowest of four pinned runs within 1 %:
- `tragedy_100`: 774 ns (Rust 385 ns, 2.0×);
- `folk_theorem`: 18 ns (8.26 ns, 2.2×);
- `repeated_discount`: 174 ns (11.4 ns, 15×), one correctly rounded `powi` (133 ns);
- `repeated_discount_near_one`: 272 ns (27.2 ns, 10×), `powi`, `ln_1p` and `exp_m1`.

1.1.0's `powi` is compiler-rt's repeated squaring.

**Surface.** coordination.rs's 33 public items are all mapped.

**Gates:** all steps exit 0 in 289 s, at load 4–5, on the first run:
- the seventeen test files pass on four targets, with one parity summary line on all four (57,414 ok, 18 accepted);
- coverage is 125 of 125 public functions;
- surface parity, the ledgers (305 of 425 Rust tests; 12 upstream rows, 13 notes), the audit, the fuzz harness under
  `--poison --bounds` and the probes pass.

## 28. M4's milestone-end review (2026-12-03)

**The jury's log-factorials, taken.** M4a part 2 left one candidate. `jury_theorem` builds 1.1.0's running
log-factorials, n correctly rounded `ln` calls whose sums are the same on every call. The review measured a table
variant against the current code: interleaved, pinned to one core, three rounds within 1 % at load 2.7.

| `jury_theorem(0.7, 101)` | The loop | A table |
|---|---|---|
| Time | 8.66 µs | 2.97 µs |

Both gave the same bits for every jury from 1 to 1,024 at p = 0.7 and at the double just above 0.5. Only the 51
`exp` calls remain, at 46 ns each, so the table is now `src/collective_data.cyr`:
- word k is `ln_fact[k]`, Σ ln i over i ≤ k from +0 in 1.1.0's order, for k up to 1,024 (8 KB);
- gen.py writes it from MPFR, and `--check` keeps it byte-identical;
- validate.py recomputes every word through its own binding, and a seeded one-bit error fails both;
- a larger jury builds the sums in pool scratch, as before, so the corpus's rows at 2,001 and 5,000 still run the
  loop.

All 593 jury rows are unchanged at 0 ulp (ADR-006 amended). A new test in `tests/collective.tcyr` (269 assertions)
recomputes the table and calls the jury at 1,024 (the table, with no scratch claimed) and at 1,025 (the loop). The
slab at M3's review was the other outcome: a precomputed form is taken only when it measures a clear win.

**The review's read.** A re-read of M4's two modules found nothing:
- every JSON writer's reserve against its longest text: a ballot's 14 bytes of keys and brackets plus 21 per index,
  a result's 43 plus 33 per score, the games' 64 and 77 plus two f64s, an auction result's 40 plus one;
- the scratch sizes: the wisdom copy's n words, the jury's n + 1, Condorcet's m², checked through `mulh64`;
- the integer divisions, all by constants, and the index recoveries as shifts;
- the soaks of both test files, which leave the heap and the pool unmoved.

**The twins, together**, the lowest of three pinned runs at load 3.6–4.1. The ten without the table are each
within 7 % of their parts' readings:

| Twin | Cyrius | Rust | Ratio |
|---|---|---|---|
| `tragedy_100` | 769 ns | 385 ns | 2.0× |
| `folk_theorem` | 18 ns | 8.26 ns | 2.2× |
| `auction_100` | 526 ns | 179 ns | 2.9× |
| `jury_theorem_101` | 2.96 µs | 889 ns | 3.3× |
| `borda_count_50v_5c` | 3.22 µs | 818 ns | 3.9× |
| `public_goods_100` | 775 ns | 172 ns | 4.5× |
| `condorcet_50v_10c` | 10.0 µs | 2.17 µs | 4.6× |
| `wisdom_median_1001` | 12.2 µs | 2.47 µs | 4.9× |
| `wisdom_trimmed_mean_1001` | 35.7 µs | 4.51 µs | 7.9× |
| `repeated_discount_near_one` | 264 ns | 27.2 ns | 9.7× |
| `repeated_discount` | 169 ns | 11.4 ns | 15× |

The two discounts are their correctly rounded `powi` (133 ns), and `ln_1p` and `exp_m1` for the second. The trimmed
mean sorts what it keeps, where 1.1.0 selects twice (P12a).

**Gates:** all steps exit 0 in 419 s, at load 4–5, on the first run:
- the seventeen test files pass on four targets, with one parity summary line on all four (57,414 ok, 18 accepted);
- validate.py's check of the table passes, and its line now shows in the gates' log;
- coverage is 125 of 125 public functions;
- surface parity, the ledgers (305 of 425 Rust tests; 12 upstream rows, 13 notes), the audit, the fuzz harness under
  `--poison --bounds` and the probes pass.

## 29. M5a part 1: coalition's game, the Shapley value and the core (2026-12-03)

M5a is split in two by subject. This part ports the coalition game and its analyses; part 2 ports the coalition
structure with `merge_coalitions` and `split_coalition`, whose nested `Vec<Vec<usize>>` is a shape of its own.

**The types.** `CoalitionGame { player_count, values }` and `ShapleyValues { values }` own vectors, so each is a
record whose vector the counted allocator owns (`_new`, `_drop`, `_clone`, `_eq`, serde JSON). The game's `_new` runs
1.1.0's checks: at most 20 players, then 2^player_count values, then each value finite. `StabilityStatus` is an
append-only enum, and `is_core_stable` returns it in the value-form Result.

**Edited games.** 1.1.0's three analyses run only its O(1) `check_shape`, so the port's do too. A record with an edited
count or player count is refused before anything reads past its values. A NaN value flows through, as in 1.1.0, and
the corpus holds such games.

**The Shapley value** is 1.1.0's recurrence, transcribed:
- the weights s!(n − s − 1)!/n! are built from 1/n by the ratio s/(n − s), in its order;
- for each player, the subsets of the others are walked in increasing order by its `(s − mask) & mask` step, each
  adding `weight[|S|] · (v(S ∪ {i}) − v(S))` from +0.

**The core** sums each coalition's allocation from the coalition without its lowest member, 2ⁿ words of pool scratch,
with the tolerance 10⁻⁹ · max(1, |v(N)|, Σ |aᵢ|) and its overflow refusal, in 1.1.0's order.

**Shared helpers.** `_sng_popcount` moves to `src/math.cyr`, now the constant-time SWAR count; network's clustering
rows are unchanged. serde_json's trailing-text check moves to `src/json.cyr` (`_sng_json_tail_ok`) with its third
reader. Error form 12 gains `{v}` and `{w}` for a message with three usizes (`values length 5 != 2^3 = 8`).

**Golden `coalition`: 398 rows**, both models in agreement:
- `CoalitionGame::new` and `validate`: 61 games each, every check's edges and their order. They include 21 and 70
  players and usize::MAX, wrong lengths, and values at the special values;
- `shapley_value` (B): the same 61 games. They are 1.1.0's tests' (the majority, glove, dictator and permutation
  games), the benchmark's |S|² game of 10 players, an 11-player game, seeded games of every scale and sign, and the
  edited ones;
- `coalition_value`: 70 calls (member lists with repeats, out of range, usize::MAX, empty) over seven games;
- `is_core_stable`: 88 calls. They cover 1.1.0's tests', each game's Shapley value and equal split, the tolerance's
  edge either way, and overflowing magnitudes. The refusals and games with a NaN grand value are among them;
- the three types' JSON: 16 game documents, 10 Shapley and 17 status documents read, and their writers.

The two models differ:
- gen.py transcribes 1.1.0's loops;
- validate.py walks every s without i in increasing order. For each coalition it folds the allocation from +0 over
  the members from the highest down, the order 1.1.0's lowest-member recurrence adds them in.

All 398 rows replay on four targets; 1 is accepted by ADR-005 row 5: a player count of 2⁶³ in a document, which 1.1.0
reads and then refuses for its size, where the port refuses it as JSON.

**The accuracy report** finds the Shapley value within 247 ulp of its exact sum, with 95 of 156 outputs correctly
rounded. A small φᵢ carries the rounding of the larger marginals it sums: φ = 0.073 from terms near ±10 at n = 7. The
weights' recurrence adds a few ulp, so the |S|² game's 10 comes out 10.00000000000002 (roadmap). Every other output is
exact.

**Tests:** 26 of coalition.rs's tests and `test_shapley_symmetric_players_equal` (`tests/coalition.tcyr`, 137
assertions; 332 of 425 Rust tests in all). 1.1.0's permutation brute force runs as written, over 120 orderings. The
port's own tests cover:
- each message, in order, with forms 11 and 12 and usize counts;
- the JSON forms, copies and equality;
- a 14-player game: Σ φ = v(N), and the convex game's Shapley value in its core;
- every allocation of the constructor, the clone, the reader, the Shapley value and an 18-player core refused in turn;
- a 10³-round soak with the heap and the pool unmoved.

The fuzz harness runs the three new readers.

**The review.** Interleaved A/Bs, pinned, three runs each, every row unchanged:
- the core finds each coalition's lowest member by an inline scan (half the masks are odd, so one step on average) and
  steps its pointers: 15.8 → 9.1 µs;
- the Shapley value counts each subset's members inline: 57.2 → 49.2 µs.

**The twins** at load 4, the lowest of three pinned runs:
- `shapley_value_10p`: 48.1 µs (Rust 15.8 µs, 3.0×);
- `is_core_stable_10p`: 8.77 µs (988 ns, 8.9×). Its loop is a dependent load, an add and a compare per coalition,
  about 8.5 ns against Rust's 1;
- the Cyrius-only 20-player Shapley value (2²⁰ values): 102 ms.

**Surface.** 17 of coalition.rs's 23 public items are mapped; the coalition structure, merge and split wait for part
2.

**Gates:** all steps exit 0 in 386 s, at load about 4, on the first run:
- the eighteen test files pass on four targets, with one parity summary line on all four (57,811 ok, 19 accepted);
- coverage is 144 of 144 public functions;
- surface parity, the ledgers (332 of 425 Rust tests; 12 upstream rows, 13 notes), the audit, the fuzz harness under
  `--poison --bounds` and the probes pass.

## 30. M5a part 2: the coalition structure, completing coalition (2026-12-03)

This part ports the rest of coalition.rs: `CoalitionStructure`, `merge_coalitions` and `split_coalition`. M5a is now
whole: coalition.rs, its 32 tests and its integration test.

**The structure** is 1.1.0's `Vec<Vec<usize>>`. 1.1.0 gives it no method that changes it, since merge and split return
new structures, so the port holds it in one block from the counted allocator:
- a table of (start, length) word pairs, one per coalition, then every member, the starts counting from the first
  member;
- a clone is one copy and a drop one free;
- `_new` takes flat members and a lengths array, `_coalition(s, k, &len)` gives coalition k's members, and `_len` the
  count (ADR-005 amended).

`merge_coalitions` builds the coalitions in order without the higher one, the lower extended by its members.
`split_coalition` keeps the head in place and appends the tail as the last coalition. Both check in 1.1.0's order,
bounds first: `merge(7, 7)` on four coalitions is out of bounds, not "with itself". Their indices are usizes,
so −1 is out of bounds as usize::MAX is. `_sng_json_w_usizes` moves to `src/json.cyr`, now that two modules write usize
arrays.

**Golden `coalition`: +1,234 rows (1,632 in all)**, both models in agreement:
- `merge_coalitions`: 681 rows, `split_coalition`: 492. They cover every index pair and split point (0, 1, the length
  and around it, usize::MAX) of 23 structures: 1.1.0's tests', ones with empty coalitions, the empty structure,
  members past 2⁶³, and 12 seeded. Larger structures thin the pairs to those touching the first two coalitions.
- `CoalitionStructure::new`: 23 rows, `to_json`: 22, `from_json`: 16 documents. The documents include the sequence
  form, non-list members, negative, fractional and 2⁶³ members, duplicate fields, unknown members and trailing text.

The two models differ: gen.py copies and mutates lists as 1.1.0 does; validate.py builds each result with a list
comprehension. All rows replay on four targets; 2 more are accepted by ADR-005 row 5: members of 2⁶³ and usize::MAX
in a document. The structure has no float outputs, so the accuracy report is unchanged.

**Tests:** coalition.rs's last 6 tests (`tests/coalition.tcyr`, 198 assertions; 338 of 425 Rust tests in all). The
port's own tests cover:
- each message, in order, with usize indices;
- the accessor's bounds;
- empty coalitions and structures;
- the JSON forms;
- copies and equality;
- every allocation of the constructor, the clone, the reader, merge and split refused in turn;
- a 10³-round merge, split and JSON soak with the heap and the pool unmoved.

The fuzz harness runs the structure's reader. A negative length is refused as `a coalition's length must be
non-negative, got -1`. Form 9 can't carry the index, and an earlier draft read `coalitions[k]` literally.

**Twins:** 1.1.0 has no benchmark of the structure.

**Surface.** coalition.rs's 23 public items are all mapped.

**Gates:** all steps exit 0 in 403 s, at load 4–5, on the first run:
- the eighteen test files pass on four targets, with one parity summary line on all four (59,043 ok, 21 accepted);
- coverage is 154 of 154 public functions;
- surface parity, the ledgers (338 of 425 Rust tests; 12 upstream rows, 13 notes), the audit, the fuzz harness under
  `--poison --bounds` and the probes pass.

## 31. M5b part 1: trust's types and scalar models (2026-12-03)

M5b is split in two by size. This part ports trust.rs's three types and its three scalar models. Part 2 ports
`trust_propagation`, the signed best-path search with its layer deduplication, and its 12 tests and the integration
test.

**The types.**
- `TrustNetwork { agent_count, relations }` takes the network's layout: an `SngAdjacency` in place, one list of
  (target, level) per agent, in insertion order. The relations are directed, so `add_trust` pushes one entry where
  `add_edge` pushes two. It sets an existing relation in place (1.1.0's fix of 1.0's duplicate). `get_trust` returns
  a found flag with the level at an out-pointer (ADR-005 row 2).
- `TrustRelation` and `ReputationScore` own nothing, so each is a plain struct its constructor fills.
- Agents, the count and targets are usizes' bits, compared and printed unsigned; `agent index {} out of bounds for {}
  agents` names the larger of the two (ADR-005 amended).

**The checks** are 1.1.0's, in its order: `check_pair` (both agents, then the shape), then the level, finite before
in [-1, 1]. `validate` checks the shape, then each list's targets and levels in order. `reputation_aggregate` checks
only its target, as 1.1.0 does, and reads every list the network holds. Each model's ranges are tested inline first,
and 1.1.0's validators run only to name a failure.

**The scalar models.**
- `trust_decay` is t · e^(−r·s), class C. Its `exp` is the correctly rounded one (ADR-006), so all 207 rows are gated
  at 0 ulp.
- `betrayal_impact` is max(−1, t − s·|t|), through the port's `_sng_max`. Trust shrinks toward 0 and distrust deepens
  (1.1.0's fix of 1.0). `betrayal_impact(-0.0, 0.5)` is −0, as in Rust.
- `reputation_aggregate` is Σ t·|t| / Σ |t| over the relations to the target, each from +0, and 0 when there are
  none. It steps a pointer through the lists' records (750 → 540 ns).

**The JSON.** `TrustRelation` and `TrustNetwork` are the fifth and sixth validating structs (ADR-007 amended). Each
reads 1.1.0's private `Raw` and validates it before the trailing text is checked. The network's lists come through
the adjacency's reader, which moves with its writer from `src/network.cyr` to `src/adjacency.cyr` now that two types
share them; every network row is unchanged. `ReputationScore` is a plain derive. A NaN level or score is written as
`null`, as serde_json does.

**Golden `trust`: 1,131 rows**, both models in agreement:

| Function | Rows | Class |
|---|---:|---|
| `TrustRelation::new` / `to_json` / `from_json` | 29 / 4 / 13 | A |
| `TrustNetwork::add_trust*` | 39 | A |
| `TrustNetwork::validate` / `get_trust` | 37 / 252 | A |
| `TrustNetwork::to_json` / `from_json` | 11 / 17 | A |
| `ReputationScore::new` / `to_json` / `from_json` | 5 / 5 / 11 | A |
| `trust_decay` | 207 | C, 0 ulp |
| `betrayal_impact` | 283 | B |
| `reputation_aggregate` | 218 | B |

The networks are 1.1.0's tests' and benchmark's, 30 seeded add sequences, 15 seeded dense networks and 9 edited ones:
short, an out-of-range target, levels past [-1, 1] or NaN, a count of 2⁶³.

The two models differ:
- gen.py transcribes 1.1.0;
- validate.py sets relations through a target-index lookup, sums the reputation in a generator, and reads the
  documents through its own reader.

All rows replay on four targets; 4 are accepted by ADR-005 row 5. Those are documents holding an agent or a target of
2⁶³: 1.1.0 reads a relation's and a score's (it checks no agent) and refuses a network's for its shape or target. A
`TrustRelation::to_json` row with a NaN level is built through the public fields, as 1.1.0 allows; the harness first
built it through the validating constructor, which refuses NaN.

**The accuracy report** finds three things in 1.1.0's arithmetic (roadmap):
- `trust_decay` is up to 49.8 ulp off, from its rounded exponent: r·s ≈ 74.5 carries the product's half-ulp error
  into e^x, 74.5 times over;
- `betrayal_impact` is up to 6.1 ulp off, from t − s·|t| cancelling as s nears 1;
- `reputation_aggregate` gives 0 for an edited network holding a NaN level, whatever its other relations hold.

**Tests:** 27 of trust.rs's 39 tests (`tests/trust.tcyr`, 139 assertions; 365 of 425 Rust tests in all). The other
12 call `trust_propagation` and wait for part 2, with the integration test `test_trust_chain_decay`. The port's own
tests cover:
- each message, in order, with usize agents;
- the JSON forms and copies;
- every allocation of `new`, `add_trust`, the clone and the reader refused in turn;
- a soak with the heap and the pool unmoved.

The fuzz harness runs the three readers, with three new seeds.

**Twins** (†, load 5, three pinned runs within 1.5 %):
- `reputation_aggregate_100` takes 559 ns (Rust 108 ns, 5.2×);
- `trust_decay` takes 67 ns (7.77 ns, 8.6×), most of it the correctly rounded `exp`.

**Surface.** trust.rs's public items are all mapped but `trust_propagation`, which waits for part 2.

**Gates:** all steps exit 0 in 404 s, at load 5–6, on the first run:
- the nineteen test files pass on four targets, with one parity summary line on all four (60,170 ok, 25 accepted);
- coverage is 173 of 173 public functions;
- surface parity, the ledgers (365 of 425 Rust tests; 12 upstream rows, 13 notes), the audit, the fuzz harness under
  `--poison --bounds` and the probes pass.

## 32. M5b part 2: trust propagation, completing trust and M5 (2026-12-03)

This part ports `trust_propagation`. M5b is now whole (trust.rs, its 39 tests and its integration test), and with
M5a so is M5.

**The search** is 1.1.0's, transcribed:
- the checks in its order: the agents (the larger named, as a usize), the shape, `max_hops` of 0, then the decay
  (finite, then in (0, 1], so −0 is refused);
- 1.0 when source and target are the same, after the checks;
- a scan of every relation for a negative level (`signed`; −0 < 0 is false, so a −0 level leaves the network
  unsigned);
- then up to `max_hops` layers. Each scans the frontier's relations in insertion order: a target out of range is
  refused when reached, and each candidate is `value · t · decay`, folded into its target's slot by max (and, when
  signed, min), NaN ignored, with max(−0, +0) = +0. Each layer then commits in first-visit order: a node whose max
  rises joins the next frontier, and so does one whose min falls, unless it is the same value as the max just pushed.
  The search stops when a frontier is empty.
- The result is the target's committed max, or 0.0 when it was never reached.

**Scratch.** One pool block of 10n words holds the committed and layer pairs, a mark per node, `touched` and the
frontier, refused as `SNG_ERR_OUT_OF_MEMORY` (ADR-005, ADR-008 amended). `touched` lists a node once per layer.
1.1.0's lists it again after NaN-only visits, but every repeat finds an emptied slot and changes nothing, so the float
operations and the frontier's order are 1.1.0's. gen.py keeps the repeats, validate.py doesn't, and both agree on the
rows built to reach a node by NaN first.

**Golden `trust`: +336 rows (1,467 in all)**, class B, both models in agreement:
- 1.1.0's tests' networks: direct, two hops, no path, the hop limit, self, the four refusals, the best path, both
  orders of the signed test, only distrust, the 161-agent layered network, and the integration test's chain;
- the first 40 of `test_propagation_matches_brute_force_on_signed_graphs`'s xorshift networks, hops 1 to 4 (160 rows);
- the benchmarks' 100-agent chain and dense signed 50;
- each check's edges and order, the decay at the special values and either side of 1, and `max_hops` of 1 to 3, 2⁶³
  and 2⁶⁴ − 1;
- edited networks: a target out of range that the search reaches and one it doesn't, NaN levels (one reaching a node
  before a value does in the same layer), ±∞ and `f64::MAX` levels, ±2 levels that grow to ±∞ over 3,000 hops;
- signed zeros: +0 and −0 meeting at a node, a −0 level, subnormal decays;
- 30 seeded signed networks of 2 to 12 agents, three queries each.

The two models differ:
- gen.py transcribes 1.1.0, `touched`'s repeats included;
- validate.py holds each layer in a dict, so it lists a node once. It also compares every row it can enumerate
  (finite levels in [−1, 1], at most 10⁵ walks) with the brute-force maximum over every walk of up to `max_hops`
  relations: 256 rows, all exactly equal. The rounded product is monotone in its prefix, so pruning by max and min
  loses nothing.

All rows replay on four targets, bit for bit.

**The accuracy report** measures each output against the exact best walk: the maximum of Π t · d^k over the walks of
up to `max_hops` relations, in rationals, per walk length. Past 5,000 hops the walk lengths stop at 2n + 1, which is
exact when every |t · d| ≤ 1 and the optimum is positive: a longer walk always has two cycles to cut. Networks with
NaN or infinite levels are enumerated walk by walk. Every output is within 1.6 ulp, 254 of 305 correctly rounded:
each relation rounds twice (roadmap).

**Tests:** trust.rs's last 12 tests and `test_trust_chain_decay` (`tests/trust.tcyr`, 4,510 assertions; 378 of 425
Rust tests in all). The brute-force test runs all 200 of its networks and also checks that the layers equal the walks
exactly, not just within 10⁻¹². Its xorshift draws are reduced mod 3 and mod 21 as u64s; Cyrius's `%` is signed. The
port's own tests cover:
- each message in order, with a usize agent;
- `max_hops` of 2⁶⁴ − 1;
- an edited target reached and not reached;
- +0 and −0 meeting at a node, a −0 level;
- a node first reached by NaN;
- a 20,000-agent network's 1.6 MB scratch refused, with nothing kept, then granted;
- propagation in the soak, with the heap and the pool unmoved.

**Twins** (‡, load 4, three pinned runs within 1 %):
- `propagation_100_chain` takes 3.15 µs (Rust 890 ns, 3.5×);
- `propagation_signed_50` takes 5.79 µs (1.17 µs, 4.9×).

A lazy setup was measured and declined: −6 % on the chain, +2 % on the signed network.

**Surface.** trust.rs's 19 public items are all mapped.

**Gates:** all steps exit 0 in 377 s, at load 4, on the first run:
- the nineteen test files pass on four targets, with one parity summary line on all four (60,506 ok, 25 accepted);
- coverage is 174 of 174 public functions;
- surface parity, the ledgers (378 of 425 Rust tests; 12 upstream rows, 13 notes), the audit, the fuzz harness under
  `--poison --bounds` and the probes pass.

## 33. M5's milestone-end review (2026-12-03)

**An independent read.** A fresh agent read `src/coalition.cyr` and `src/trust.cyr` against 1.1.0's text, with the
project's rules, and was not shown the earlier reviews' conclusions. It found no parity bug. The check order, the
messages, the float order, NaN and ±0, the unsigned usizes, the scratch released on every path, the checked sizes,
the divisions and the aborts all hold. It also confirmed the argument behind propagation's once-per-layer `touched`.
It reported three things, each confirmed before acting:
- **A clone, merge or split into its own input.** The coalition game's and the structure's clones,
  `merge_coalitions` and `split_coalition` emptied `out` before reading their input. When the two are the same
  record, the input was destroyed and its block leaked; a merge or split also failed with "out of bounds". The clones
  that delegate to their constructor (the ballot's, vote result's, outcome's and Shapley values') leaked the input's
  old block instead. 1.1.0 returns new values, so it can't express this. Every clone, merge and split now refuses
  `out == input`, as the network's and the trust network's clones did from the start (ADR-008 amended). Each refusal
  is tested with its message, the input intact and no block leaked (`tests/coalition.tcyr`, `tests/collective.tcyr`,
  `tests/coordination.tcyr`).
- **Two doc comments listed the checks out of order.** `sng_is_core_stable` and `sng_coalition_value` check a null
  game, the slice, then the shape; the docs said shape first. The docs are corrected.
- **Pointer fields edited to null.** A record whose values pointer is edited to null makes its readers dereference
  address 0. That holds for every record in the port, and 1.1.0's safe Rust can't express it, so it stays the
  caller's responsibility. `sng_coalition_game_validate`'s doc now says it doesn't check the pointer.

A grep of both files found no aborting construct (`+?`, `vec_*`, `assert_fatal`, `alloc_reset`), and only f64
divisions.

**Performance.**
- `is_core_stable` takes its masks in pairs. An odd mask's lowest member is player 0 and its base is the even mask
  just summed, still in hand. So half the masks need neither the lowest-member scan nor a load, and the additions are
  1.1.0's, in its order. Interleaved against the old loop at load 12: 18.3 → 14.1 µs (−23 %). A probe returned the
  same status as the old loop on games of 1 to 12 players, with every coalition's floor raised in turn, and all 88
  golden rows are unchanged.
- The same pairing in `shapley_value`'s subset walk, where each subset without the lowest free bit is followed by the
  one with it, gave the same bits on 1 to 14 players but only −5 % (100.0 → 95.2 µs at a steady load of 14.5).
  It was declined for the duplicated term.
- Trust propagation's lazy setup had been declined in M5b part 2 (−6 % chain, +2 % signed).

**The six twins together** (※; load 4.2–4.5, three pinned runs within 1 %):

| Twin | Cyrius | Rust 1.1.0 | Cyrius / Rust |
|---|---:|---:|---:|
| `coalition/shapley_value_10p` | 47.3 µs | 15.8 µs | 3.0× |
| `coalition/is_core_stable_10p` | 6.59 µs | 988 ns | 6.7× |
| `trust/reputation_aggregate_100` | 530 ns | 108 ns | 4.9× |
| `trust/trust_decay` | 64 ns | 7.77 ns | 8.2× |
| `trust/propagation_100_chain` | 3.13 µs | 890 ns | 3.5× |
| `trust/propagation_signed_50` | 5.67 µs | 1.17 µs | 4.8× |

The Cyrius-only 20-player Shapley value takes 99.9 ms. The four twins whose code didn't change are within 2 % of their
parts' readings, but for M5b part 1's two, taken at load 5, which read 5 % lower here.

**Soaks.** The coalition game, the structure and trust each already soak every function for 10³ rounds with the heap
and the pool unmoved, propagation among them since M5b part 2.

**Gates:** all steps exit 0 in 414 s, at load 4–5, on the first run:
- the nineteen test files pass on four targets, with one parity summary line on all four (60,506 ok, 25 accepted);
- coverage is 174 of 174 public functions;
- surface parity, the ledgers (378 of 425 Rust tests; 12 upstream rows, 13 notes), the audit, the fuzz harness under
  `--poison --bounds` and the probes pass.

## 34. M6 part 1: contagion's types and steps (2026-12-03)

M6 is split in two by subject. This part ports contagion.rs's three types and five functions; part 2 ports
`contagion_threshold`, the power iteration with its shifted retry, and its 9 tests.

**The types.** `EmotionalState`, `SisState` and `HatfieldConfig` hold two f64s each, so they are plain structs filled
by validated constructors (ADR-005 row 4). The checks run in 1.1.0's order:
- `EmotionalState`: both fields finite, then the valence, then the susceptibility, in [0, 1];
- `SisState`: s, then i, non-negative and finite, then `s + i must equal 1.0, got {total}` past 10⁻⁶ (error form 12's
  `{f}`);
- `HatfieldConfig`: each field non-negative and finite.

Their validating readers share one pair reader and writer (ADR-007 amended); with them all ten of 1.1.0's validating
types are ported.

**The steps.**
- The adjacency is an `SngAdjacency`. A step's results go into the caller's buffer (ADR-005 row 3):
  - a null out or a short cap is refused after 1.1.0's up-front checks and before anything is written;
  - an out that overlaps the input is refused;
  - a later agent's refusal (a neighbour out of range as `InvalidNetwork`, a weight that is not finite, an overflow)
    leaves the earlier agents written, as `sir_trajectory` does.
- `hatfield_contagion_step` makes one pass per agent for Σw and Σw·v_j, then the mimicry, the expressed mean (v_i when
  Σw ≤ 0) and the feedback, in 1.1.0's operation order, then the clamp.
- `mood_propagation` sums w·(m_j − m_i) from +0, then `m + dt·Σ − dt·(decay·(m − ½))`, then the clamp.
- `sis_step` computes `−β·s·i + γ·i` and `β·s·i − γ·i`, checks each compartment finite, clamps at 0 with `max`, then
  renormalises, with (1, 0) for an empty state.
- `emotional_convergence` folds the valences from −0, divides by n, and tests each strictly. Its states are unchecked,
  as in 1.1.0.

**Golden `contagion`: 743 rows**, both models in agreement:

| Function | Rows | Class |
|---|---:|---|
| `EmotionalState::new` / `validate` / `to_json` / `from_json` | 51 / 51 / 4 / 14 | A |
| `SisState::new` / `to_json` / `from_json` | 53 / 4 / 13 | A |
| `HatfieldConfig::new` / `validate` / `to_json` / `from_json` | 45 / 45 / 3 / 11 | A |
| `hatfield_contagion_step` | 83 | B |
| `sis_step` | 166 | B |
| `sis_endemic_equilibrium` | 74 | B |
| `mood_propagation` | 65 | B |
| `emotional_convergence` | 61 | A |

gen.py transcribes 1.1.0, with every function's body pinned to its text. validate.py reads the tokens with a cursor,
validates with its own helpers and reads documents with its own reader. Every row replays on four targets, bit for
bit, on the first run.

**The accuracy report** (exact rationals for every formula) finds four things in 1.1.0's arithmetic (roadmap):
- Subnormal weights collapse the Hatfield step's expressed mean: w·v_j underflows, so the mean of 0.8 comes out 1.0.
  Other weights stay within 3.5 ulp.
- The endemic equilibrium's 1 − γ/β cancels near β = γ (6.7 ulp).
- The mood step's sum cancels (17 ulp).
- The SIS step's flow cancels (5.6 ulp).

**Tests:** 37 of contagion.rs's tests and `test_hatfield_emotions_converge` (`tests/contagion.tcyr`, 572 assertions;
416 of 425 Rust tests in all). The port's own tests cover:
- each message, in order;
- the buffer: too small, null, overlapping, and partly written on a later refusal;
- a usize neighbour;
- null pointers and malformed slices;
- the empty network;
- the strict convergence test and unchecked NaN valences;
- the JSON forms;
- a 10³-round soak of every function with the heap and the pool unmoved.

The fuzz harness runs the three readers, with three new seeds.

**Twins** (♠, load 3.5, three pinned runs within 2 %):
- `hatfield_100` takes 6.91 µs (Rust 788 ns, 8.8×);
- `sis_step` takes 46 ns (9.23 ns, 5.0×);
- `mood_propagation_100` takes 3.67 µs (439 ns, 8.4×).

Stepped pointers and an inline clamp measured −5 % on the Hatfield step and nothing on mood, inside the noise, and
were not kept.

**Surface.** contagion.rs's public items are all mapped but `contagion_threshold`, which waits for part 2.

**Gates:** all steps exit 0 in 411 s, at load 5, on the first run:
- the twenty test files pass on four targets, with one parity summary line on all four (61,249 ok, 25 accepted);
- coverage is 190 of 190 public functions;
- surface parity, the ledgers (416 of 425 Rust tests; 12 upstream rows, 13 notes), the audit, the fuzz harness under
  `--poison --bounds` and the probes pass.

## 35. M6 part 2: the epidemic threshold, completing contagion and M6 (2026-12-03)

This part ports `contagion_threshold`. M6 is now whole (contagion.rs, its 46 tests and its integration test), and
with it every module, public function and Rust test of 1.1.0. The doc test and the example port at M7.

**The iteration** is 1.1.0's, transcribed:
- **The checks.** The rows in order: each neighbour (InvalidNetwork, unsigned), then its weight (non-negative and
  finite); `max_row_sum.max(row_sum)` after each row; then the largest row sum zero (SimulationFailed, `adjacency
  matrix has zero spectral radius`) or not finite (`adjacency row sums overflow`).
- **Each step.** Up to 1,000 steps from v = 1/√n. Each step:
  - w_i = shift·v_i + Σ weight·v_j, the sum from −0 over the row in insertion order;
  - norm = √Σ w_i², from −0;
  - a zero norm (a nilpotent matrix) or one that is not finite is refused;
  - w is divided by norm;
  - the iteration stops when |norm − λ| ≤ 10⁻¹⁰·norm; otherwise λ = norm and v ↔ w.
- **The retry.** A periodic matrix never settles: v is refilled and the iteration runs again on A + sI, s the largest
  row sum, and λ = shifted − s. A retry that doesn't settle in 1,000 steps is refused, as is λ ≤ 0. The result is
  1/λ.

The two vectors are one pool claim of 2n words (ADR-005 amended), and `mem::swap` swaps their pointers. Σ w_i² is
folded as each w_i is made, in the same index order as 1.1.0's second pass. That and stepped pointers took the twin
from 674 to 652 µs, bit for bit the same.

**Golden `contagion`: +97 rows (840 in all)**, class B, both models in agreement:
- 1.1.0's tests' networks: K4 at three scales, the star and the ring, the periodic pair and 3-cycle, a negative weight,
  the zero and nilpotent matrices, the disconnected network, a neighbour out of range;
- the benchmark's `watts_strogatz(200, 6, 0.1)`;
- each check's order, the special values as weights, usize neighbours;
- overflowing row sums and iterations, weights whose squares underflow;
- shapes: self-loops, parallel edges, equal and unequal components, directed cycles of 2 to 6, K2,2, a cycle with a
  tail, a directed path;
- two periodic matrices whose retry doesn't converge in 1,000 steps;
- 36 seeded networks, symmetric and directed.

The two models differ:
- gen.py transcribes 1.1.0;
- validate.py iterates over a pair of buffers swapped by index, with the retry's refill and reorder written apart.

Every row replays on four targets, bit for bit, on the first run.

**The accuracy report** measures each threshold against 1/ρ, ρ the Perron root:
- **The exact model.** The characteristic polynomial is computed in rationals (Faddeev-LeVerrier), scaled by the
  largest row sum, and its largest real root is isolated by a Sturm sequence to 2⁻²²⁰. The 200-agent benchmark
  network is symmetric, so there the model uses the Rayleigh quotient at 80 digits.
- **What it finds.** 1.1.0 stops on a 10⁻¹⁰ change between steps, not a 10⁻¹⁰ error. A symmetric network's threshold
  is within 7·10⁶ ulp (under 10⁻⁹ relative). A directed network's, through the shifted retry, is within 2.9·10⁹ ulp
  (3·10⁻⁷ relative): the 4-cycle with weights 1 to 4 gives 0.4518009849 for 24^(−1/4) = 0.4518010018 (roadmap).
- **The model's own slip.** A first draft bisected ρ on an absolute scale and misjudged K3 at 10⁻¹⁵⁰ by 10⁹⁹ ulp.
  Scaling by the largest row sum fixed it.

**Tests:** contagion.rs's last 9 tests (`tests/contagion.tcyr`, 715 assertions). All 425 of 1.1.0's unit and
integration tests are now ported. The port's own tests cover:
- the refusals' order and kinds;
- a single isolated node;
- an overflowing iteration;
- a retry that doesn't converge;
- a null adjacency;
- a self-loop;
- a 70,000-agent ring's 1.1 MB of vectors refused, with nothing kept, then granted;
- the threshold in the soak.

**Twin** (♥, load 4, three pinned runs within 6 %): `contagion_threshold_ws_200` takes 659 µs (Rust 96.4 µs,
6.8×). That is 101 steps over 1,200 entries, about 6.5 µs a step against Rust's vectorised 0.95. All 39 Rust twins
now have their Cyrius readings.

**Surface.** contagion.rs's 20 public items are all mapped: every module of 1.1.0 is ported.

**Gates:** all steps exit 0 in 425 s, at load 5, on the first run:
- the twenty test files pass on four targets, with one parity summary line on all four (61,346 ok, 25 accepted);
- coverage is 191 of 191 public functions;
- surface parity (14 of 14 modules), the ledgers (425 of 425 Rust tests; 12 upstream rows, 13 notes), the audit, the
  fuzz harness under `--poison --bounds` and the probes pass.

## 36. M6's milestone-end review (2026-12-03)

**An independent read.** A fresh agent read `src/contagion.cyr` against 1.1.0's text and the project's rules, without
being shown the earlier conclusions. It traced every function and found no behaviour difference:
- the validation order, messages and error kinds;
- the expression trees, and which sums start at +0 and which at −0;
- NaN and ±0, and unsigned neighbours;
- the power iteration's tests, its swap and write-back, and the retry's refill;
- the JSON reserves and reads;
- every scratch path.

It reported three things, each confirmed before acting:
- **A buffer over the adjacency's table.** The steps checked their buffer against the states (or moods) only. A buffer
  laid over the adjacency's table overwrote a list record, and the next row read a wild pointer. The steps now refuse
  it, "… out overlaps its adjacency", with tests showing the table intact.
  - Refusing a buffer inside a list's entries too was measured: walking the n records cost +8–12 % on a 100-agent
    step, interleaved and pinned. It was declined (ADR-008 amended).
  - That case stays memory-safe: an overwritten neighbour is a double's bits, far past n, and is refused as
    InvalidNetwork. Its result is unspecified, and the docs say so.
- **Null buffers.** The steps' docs called a null out `SNG_ERR_BUFFER_TOO_SMALL`; for n = 0 they return Ok(0) and
  never read out. The docs now say "for n > 0".
- **The threshold's error order.** Its doc listed out-of-memory after the iteration's failures; the claim comes first,
  as 1.1.0's `vec!` does. The doc is corrected.

A grep found no aborting construct and only f64 divisions. The threshold's one scratch claim is released before every
error return after it.

**Twins** together, three pinned runs at load 3.8 within 1 %:

| Twin | Cyrius | Rust 1.1.0 | Cyrius / Rust |
|---|---:|---:|---:|
| `contagion/hatfield_100` | 6.93 µs | 788 ns | 8.8× |
| `contagion/sis_step` | 46 ns | 9.23 ns | 5.0× |
| `contagion/mood_propagation_100` | 3.69 µs | 439 ns | 8.4× |
| `contagion/contagion_threshold_ws_200` | 651 µs | 96.4 µs | 6.8× |

Each is within 2 % of its part's reading. The table check added afterwards is one range test.

**Soak.** `tests/contagion.tcyr`'s 10³-round soak runs every contagion function, the threshold among them, with the
heap and the pool unmoved.

**Gates:** one run, at load 14–16, in 752 s. Every step passed but `cyrius test --win`. Under wine, six test files
exited 0 without their output (no assert summary): the scaffold's smoke test, `pool`, `influence`, `coalition`, `trust`
and `contagion`, three of which no part of M6 touched. The parity summary itself was the same line on all four
targets (61,346 ok, 25 accepted).

That step was then run alone as the gates run it (`WINEDEBUG=-all cyrius test --win`), still at load 15. It passed:
20 of 20 files, and its output was identical to ELF's. The rest of that run:
- coverage is 191 of 191 public functions;
- surface parity, the ledgers (425 of 425 Rust tests), the audit, the fuzz harness and the probes pass.

This is the wine flake already open with the maintainer. The gates are unchanged.

## 37. M7 part 1: the doc test and the example (2026-12-03)

M7 is split in three:
- part 1, the doc test and the example;
- part 2, the user documentation (the migration guide for bhava, README, getting-started);
- part 3, the release (`VERSION` 2.0.0, the CHANGELOG's 2.0.0 section, the release gates).

**The doc test.** `src/lib.rs`'s example asserts the herd immunity threshold at R₀ = 3 is 2/3 and the Gini
coefficient of three equal incomes is 0. It is now `tests/sangha.tcyr`, which replaces the scaffold's smoke test. It
includes `dist/sangha.cyr`, the [lib] bundle, as a consumer would. So the suite also checks, on all four targets, that
the bundle builds and answers.

The rust-test ledger now counts doc tests: a Rust code fence in a `//!` or `///` comment, `text` and `ignore` fences
aside (contagion.rs's two formula blocks are `text`). 1.1.0 has one, so the ledger stands at 426 of 426: 411 unit, 14
integration, 1 doc.

**The example.** `docs/examples/basic.cyr` is `examples/basic.rs` in Cyrius, section by section, through the bundle:
- a Barabási-Albert network's density and mean path length, a Watts-Strogatz network's clustering;
- the prisoner's dilemma's equilibria, tit-for-tat against always-defect;
- the public goods game, the commons, the folk theorem;
- the majority game's Shapley values;
- a Borda count and the jury theorem;
- trust along a chain, its decay, a betrayal;
- a Hatfield step;
- R₀ and herd immunity;
- a Gini coefficient.

Rust's formatting is reproduced exactly, after rasayan's example:
- `{:.p}` rounds the double's exact value half to even at p decimals, comparing on fmtf's bignum;
- `{:?}` of an f64 is its shortest round-trip digits with ".0" on an integer;
- an `Option<usize>` prints as `Some(i)`, a bool as `true` or `false`.

gen.py's `example_basic` pins each line it models to `basic.rs`'s text and makes the same calls on its own models.
It writes `docs/examples/basic.expected`, which `gen.py --check` keeps current. The gates build and run the example and
compare its output byte for byte. The first run differed in one place: `{:?}` of 5.0 printed `5`, because the
example's test for a point misread the stdlib's `memchr`. A plain scan fixed it.

**Gates:** all steps exit 0 in 428 s, at load 4–6, on the first run, with no SKIP left:
- the example builds, runs and matches `basic.expected` byte for byte;
- the twenty test files pass on four targets, with one parity summary line on all four (61,346 ok, 25 accepted);
- coverage is 191 of 191 public functions;
- surface parity, the ledgers (426 of 426 Rust tests), the audit, the fuzz harness under `--poison --bounds` and the
  probes pass.

## 38. M7 part 2: the user documentation (2026-12-03)

**The migration guide** (`docs/guides/migration-2.0.md`) follows rasayan's. It covers:
- **Getting the library:** the `[deps.sangha]` stanza pinned by tag, and one bundle with no feature split.
- **The names** (P6).
- **Results and errors:** the value-form `Result`, the trailing `err` record and `sng_error_message`, the three new
  codes, each family's `Option` form.
- **Vectors, owned records and slices:** caller buffers, the records with `_new`, `_drop`, `_clone` and `_eq`, the
  `SngAdjacency`, no aliasing.
- **Counts and indices** as usizes' bits.
- **What changed on purpose:** out of memory as a code, correctly rounded primitives, the definite orders, strategies,
  JSON, no `Debug`.

It ends with bhava's sociology calls (twenty call sites in `src/sociology.rs`), item by item, and its Hatfield wrapper
in Cyrius. ADR-005 stays the authority row by row; the guide points to it.

**The API map** (`docs/guides/api-map.md`) lists all 197 public items of 1.1.0 beside the Cyrius names that carry
them, module by module. math.rs has none: its helpers are crate-private. `scripts/surface_parity.py` renders it from
the same rules and MAPPED table its check uses. `--write` writes it, and the gates' check reports a stale map, so the
map can't drift from the code.

**README and getting-started** are rewritten for 2.0.0:
- **Modules:** what each one models.
- **Consumers:** bhava today, on the Rust crate; the planned ones.
- **A quick start:** the Shapley values of the majority game.
- **The API's shapes:** a number, a yes or no, a record, a list, a failure's reason, with a network built, measured,
  searched and written as JSON.
- **Accuracy and speed,** with links to the accuracy report, the roadmap and the benchmark record.

Three claims in the first README draft were cut or corrected before it went in:
- "every function is reentrant", which no threaded test supports (ADR-008);
- agnosai and bodh as current users (state.md records they don't use sangha);
- "pow and exp make the widest gaps", now the two `pow` rows by name.

**The documentation's code is a gate.** `scripts/doc_snippets.py` writes every Cyrius block in `README.md` and
`docs/guides/*.md` to `build/snippets/` and builds it from the root against `dist/sangha.cyr`, as a consumer would. It
runs each one, which must be warning-free and exit 0. Six blocks, all whole programs: the quick start, the first
program and the network walk, and the guide's three.

**Gates:** all steps exit 0 in 412 s, at load 4–5, on the first run:
- the example matches `basic.expected`;
- the six doc snippets build and run;
- the twenty test files pass on four targets, with one parity summary line on all four (61,346 ok, 25 accepted);
- coverage is 191 of 191 public functions;
- surface parity (the API map current), the ledgers (426 of 426), the audit, the fuzz harness and the probes pass.

## 39. M7 part 3: the release, completing the port (2026-12-03)

- **`VERSION` is 2.0.0.** `cyrius.cyml` reads it (`${file:VERSION}`) and the bundle's header carries it.
- **The CHANGELOG's [Unreleased] section is [2.0.0] - 2026-12-03.** It opens with a summary (every module, item, test,
  benchmark and the example; the corpus bit for bit on three targets) and a Breaking section. Breaking states what a
  Rust consumer must change, links the migration guide and ADR-005, and lists the behaviour that differs on purpose.
  An empty [Unreleased] heads the file.
- **`SECURITY.md`:**
  - 2.0.x is supported, and 1.x gets no further releases;
  - "What the Cyrius records can't check": a pointer field edited to an invalid address is the caller's
    responsibility (M5's review), a step's buffer inside a list's entries can only give a wrong result (M6's review);
  - threads: no threaded test yet.
- **`CONTRIBUTING.md`** describes the finished port: changes follow the port's rules (golden rows from both models,
  ADR-005 rows, the migration guide and the API map kept current), the gates run everything, and wine and qemu are
  prerequisites.
- **`src/main.cyr`'s** stale scaffold comment is corrected.

**The port, complete.** Against the plan's exit criteria (§6, M7):

| Criterion | Result |
|---|---|
| The rust-test ledger | 426 of 426 (411 unit, 14 integration, 1 doc) |
| Surface parity | 14 of 14 modules; every one of 1.1.0's 197 public items has its Cyrius names (`docs/guides/api-map.md`) |
| Benchmarks | 39 of 39 Rust twins measured (`docs/benchmarks-rust-v-cyrius.md`), 1.3–15× Rust's time |
| The example | `docs/examples/basic.cyr`, byte-identical to gen.py's `basic.expected` |
| The migration guide | `docs/guides/migration-2.0.md`, bhava's calls item by item |
| README and getting-started | rewritten for 2.0.0, their code built and run in the gates |
| `VERSION` and the CHANGELOG | 2.0.0, with the [2.0.0] section |
| The full corpus | 61,371 rows; 61,346 ok and 25 accepted (ADR-005 rows 5 and 14), bit for bit on x86_64 ELF, `--bounds`, PE and aarch64 |

Tagging 2.0.0, and deleting `rust-old/` once satisfied, are the maintainer's. The roadmap holds the post-port releases:
2.1.x for the accuracy findings recorded along the way.

**The release gates:** all steps exit 0 in 383 s, at load 3–4, on the first run, with no SKIP:
- the reference side current (gen, validate, the vendored printers and primitives, the accuracy report);
- the bundle current at v2.0.0, the example identical, the six doc snippets run;
- the twenty test files pass on x86_64 ELF, `--bounds`, PE and aarch64, with one parity summary line (61,346 ok, 25
  accepted);
- coverage is 191 of 191 public functions;
- surface parity, the ledgers (426 of 426), the audit, the fuzz harness under `--poison --bounds` and the probes pass.

## 40. 2.0.1: the P(-1) pass (2026-12-03)

The first pass after the port (CLAUDE.md's P(-1)), in three parts; the CHANGELOG's [2.0.1] section has each change
with its numbers.
- **The baseline.** The gates on 2.0.0 were green in 451 s, and 67 benchmarks were measured in three runs.
- **Part 1, the repairs.** Every repair has a test group that fails on 2.0.0's `src/`, five of them by crashing.
  With part 2's table tests, 94 new checks (7,601 → 7,695).
- **The corpus, 61,371 → 61,377 rows.** VoteResult's `winner` is an `Option`, which serde's derive reads as None
  when the field is missing. 2.0.0 refused it, and both models shared the mistake (`read_struct` in gen.py and
  `v_struct` in validate.py now take the optional fields). The row for `{"scores":[]}` changes from `E:Deserialize`,
  and six rows join it. Every other row keeps its value.
- **The harness counts depth itself.** The readers refuse the 129th nested container in their own pre-pass, whatever
  bayan's `_JP_MAX_DEPTH` says. The parity harness's strict read (`_par_bayan_strict`) recognises ADR-005 row 14's
  deep ignored members by its own count too (`_par_json_depth`), so the two rows stay accepted for the same reason.
- **Part 2, the performance changes, give the same bits.** The corpus is unchanged on x86_64 ELF, `--bounds`, PE and
  aarch64, and the changed paths were compared directly:
  - 2,000,322 f64 writes against fmtf's printer (733,923 of them on the new integral path): no difference;
  - 40,000 random core checks against the old loop, built to fail at every depth: the same status every time;
  - a million discounts around the skipped `powi`: 961,295 skipped, each δⁿ above 0.5 (the least 0.750087);
  - all 2,049 words of the two new tables against the correctly rounded shims (`tests/group.tcyr`,
    `tests/influence.tcyr`).
- **Part 3, the roadmap and the release.** The roadmap is replanned into 2.0.x upkeep, 2.1 accuracy and model
  decisions, and 2.2 onward features, with the external research's candidates checked against the code (the crmath
  helpers they build on exist as described; one caveat, an absolute core tolerance, was wrong, since 1.1.0's is
  relative, and is left out). `VERSION` is 2.0.1, the bundle's header with it, and the CHANGELOG's section is
  [2.0.1] - 2026-12-03 under an empty [Unreleased].

| Measure | 2.0.0 | 2.0.1 |
|---|---|---|
| Golden rows | 61,371 | 61,377 |
| Parity | 61,346 ok, 25 accepted | 61,352 ok, 25 accepted |
| Test checks | 7,601 | 7,695 |
| Public functions covered | 191 of 191 | 191 of 191 |
| Rust twins | 1.3–15× Rust's time | 1.3–16× (one interleaved run beside 2.0.0 at load 4.3–5.5; the eleven changed 9–80 % faster) |

**The release gates:** all steps exit 0 in 465 s on the first run, with no SKIP:
- the reference side current (gen, validate, the vendored printers and primitives, the accuracy report);
- the bundle current at v2.0.1, the example identical, the six doc snippets run;
- the twenty test files pass on x86_64 ELF, `--bounds`, PE and aarch64, with one parity summary line (61,352 ok, 25
  accepted), warning-free;
- coverage is 191 of 191 public functions;
- surface parity, the ledgers (426 of 426; 12 upstream rows open), the audit, the fuzz harness under
  `--poison --bounds` and the probes pass.

## 41. 2.0.2: bhava's re-pin (2026-12-09)

A patch for bhava's Cyrius port, which pins sangha under its `sociology` feature. Every measurement below compares the
2.0.1 tree (`git archive HEAD` of the commit after the 2.0.1 tag, whose library is the tag's) with the 2.0.2 tree,
each built on cyrius 6.7.18. The scratch harnesses are not committed.
- **Re-vendored through pramana 2.0.2** (`1b34d37`). `scripts/vendor_crmath.py` gathers the data file's consts with
  its vars and copies each table's line byte for byte, renamed only. The copy is 44 functions and 1 constant, with 4
  tables and 28 scalars. The functions' diff from 2.0.1's copy is the 49 table reads without `&`, the NaN branches
  (`x + x`, pow's signaling-NaN test before its two rules) and comments. `crmath_tables.py` reads the literals and
  recomputes all 32 items from MPFR. A tampered byte, a dropped byte and a broken escape each fail it.
- **The three lookup tables** are `const` string literals, written by gen.py and read back by validate.py, every
  word recomputed from MPFR. No golden file changed (`gen.py --write` rewrote only the three data files).
- **The library, bit for bit.** The parity replay with a digest of every result word of every handled row (its kind,
  f64 bits, integers, text bytes), one per module: all 18 modules' digests are 2.0.1's on x86_64 ELF, PE and aarch64.
  At both versions the `math` digest differs between x86 and aarch64 (a NaN result's default sign), and agrees
  between x86_64 ELF and PE. The replay is unchanged, 61,352 ok and 25 accepted.
- **The table functions at every size.** `sng_conformity_threshold`, `sng_social_loafing` and `sng_jury_theorem` for
  n = −2 … 1,100 with four argument sets each (13,236 calls), the result tag and value hashed: 2.0.1's hash on all
  three targets. The tests compare every table word with the shims (`tests/group.tcyr`, `tests/influence.tcyr`) or
  the running sum (`tests/collective.tcyr`).
- **The primitives.** A seeded probe calls the 15 vendored entry points (exp, expm1, ln and log1p, each with `_fast`
  and `_acc`, and pow's three) and the four shims on 2·10⁵ raw patterns, 2·10⁵ moderate values and a 24-value
  special list (all pairs for pow): 7,202,088 calls a target. Over every call whose inputs hold no signaling NaN, the
  hash is 2.0.1's on x86_64 ELF, PE and aarch64. 2.0.1 returned 1,245 signaling NaNs and 2.0.2 none. Over every call,
  the hash is the same on ELF and PE and differs on aarch64, where pow keeps the signaling operand of a quiet and a
  signaling NaN (kimiya 2.0.2's `x + y`, as glibc). 2.0.1 agreed on all three.
- **Unreachable through the API.** Every caller of a primitive validates its arguments first (`trust_decay`,
  `repeated_game_discount`, `jury_theorem`, `social_loafing`, `conformity_threshold`), and its arguments are then
  finite or integers, so no public function hands a primitive a NaN. The corpus's 2,039 signaling-NaN tokens are all
  in the `sort` rows.
- **Static data** (`size -A`). A program that includes only `dist/sangha.cyr`, with its stdlib leaves:

  | Build | 2.0.1 `.bss` | 2.0.2 `.bss` | `.rodata` | `.text` |
  |---|---|---|---|---|
  | x86_64 ELF | 67,800 B | 9,656 B | +58,119 B | +672 B |
  | aarch64 | 67,640 B | 9,528 B | +58,119 B | +704 B |

  The seven tables' 58,112 B move from `.bss` to `.rodata` (each literal adds its terminating byte). A program that
  also includes kimiya 2.0.2's `src/mathx_data.cyr` and pramana 2.0.2's `src/crmath_data.cyr` resolves sangha's four
  kimiya tables to kimiya's and pramana's addresses.
- **Speed.** A focused A/B, the two bundles alternated ten times on one pinned core (load 7–11), medians in ns a call:
  `conformity_threshold(5)` 14.2 → 14.4, `social_loafing(10)` 16.7 → 17.0, `jury_theorem(101)` 3,235 → 3,187, `exp`
  47.1 → 47.1, `ln` 57.8 → 57.4. No change. Three interleaved rounds of the full suite were dominated by the host:
  untouched network benchmarks moved by up to 52% between the trees.
- **The upstream ledger.** ganita 1.3.0 and bayan 1.11.2 resolved L1's and L7's requests and archived them, and
  `upstream_ledger.py --check` failed on the old paths. It now reports an archived original as resolved upstream.
  Both rows stay open until the toolchain pin carries ganita 1.3.0 and bayan 1.11.2 (6.7.18 carries 1.2.15 and
  1.11.1).
- **Docs.** The migration guide's bhava section maps 2.1.0's calls, with the staging an in-place contagion step needs
  and the borrowed-game Shapley path (a new code block, built and run by `doc_snippets.py`). bhava is recorded as a
  Cyrius consumer. The adjacency clear and reserve, the pool's read-out and release, and a Shapley `_into` are on the
  roadmap's 2.2, since 2.0.x makes no API change.

**The gates:** all steps exit 0 in 451 s, with no SKIP: the reference side current (gen, validate, both vendored
copies, the 32 crmath items, `cr_verify.py --quick` on three targets, the accuracy report); the bundle current at
v2.0.2; seven doc snippets run; the twenty test files on x86_64 ELF, `--bounds`, PE and aarch64 with one parity summary
line, warning-free; coverage 191 of 191; the fuzz harness, the audit, the probes, surface parity and the ledgers.

## 42. 2.0.3: cyrius 6.7.24, and the stand-ins retired (2026-12-24)

A patch that moves the pin from cyrius 6.7.18 to 6.7.24 and retires each stand-in whose gap the new pin closes. "Old" is
2.0.2's code built with 6.7.18, "new" this tree built with 6.7.24. The scratch harnesses are not committed.
- **The baseline first.** Every CI step ran on the old tree and exited 0, so nothing below is a repair of a red one.
- **The upstream ledger.** Ten rows closed, each against the release that the pin carries: ganita 1.3.0 (L1), bayan
  1.11.2 (L7, and the speed request beside L11), cyrius 6.7.19 (L8, L12), 6.7.20 (L9, L11), 6.7.21 (L2, L3, L4, L10) and
  6.7.22 (the freelist, L4). Each claim was measured on x86_64 ELF, PE and aarch64 before its stand-in went: `f64_max`
  and `f64_min` drop a NaN on either side and return the second operand of ±0; `vec_push_a` answers −1 on a refused grow
  and past `VEC_CAP_MAX`; `vec_try_select_nth` answers instead of ending the process. L5 (checked arithmetic) and L6
  (u128 → f64) stay open. `upstream_ledger.py` holds a closed row to its release and the pin; twelve of the ways it can
  fail were provoked on a copy.
- **The replay.** 61,354 ok, 0 failed, 23 accepted, on x86_64 ELF, `--bounds`, PE and aarch64. The two rows that moved
  from accepted to ok are the documents of ADR-005 row 14 with a repeated key inside an ignored member. No golden file
  changed.
- **ganita's correctly rounded tier.** `cr_verify.py` and `crmath_tables.py` now read `lib/ganita.cyr`. `--quick` finds
  0 mismatches in 690,449 arguments on each of the three targets, and the 32 data items equal MPFR's. The `math`
  module's 24,640 rows, among them the shims' 16,835, hold.
- **The JSON layer.** bayan does what the pre-pass did, with two parse options and the nesting limit passed as an
  argument. What bayan 1.11.7 refuses and serde_json skips, a string that is not UTF-8 in an ignored member, is read
  through a marked copy (ADR-007 amended). New tests: every ill-formed UTF-8 shape in a skipped string, in a skipped key
  and in a string that is read; a repeated unknown key; with `VEC_CAP_MAX` lowered to 16, an array of 16 elements
  and an object of 16 members, which read, and of 17, which don't; the arena's limit; a builder on a freelist and one on
  an arena, each written, refused a grow and written again. With the writers' Allocator set back to the default one,
  both builders' tests fail. With the reader taking only an array's refusal for want of memory, the object's do.
- **The generators' first blocks** lie beside the network's table in one allocation of up to 256 KB (ADR-008 amended has
  the measurements), and M3's review, which declined it on the old freelist, is superseded.
- **The Shapley value.** Built with 6.7.24, 2.0.2's loop ran 1.3 times as long as with 6.7.18 (110 against 80 µs for 10
  players, the pair alternating). The loop is the same source and its machine code is shorter, but the subset mask no
  longer has a register: the function has more variables than registers, and the new compiler gives them to others. As a
  function of its own (`_sng_shapley_sum`) the walk keeps the mask in one, and takes 52–55 µs. The order of the
  additions is unchanged, and so are the bits (`coalition`'s 1,632 rows, 227 checks).
- **Mutants.** Each new condition was flipped in turn and its test file run: 45 mutants, of which 41 fail. The other
  four change nothing a result shows: the arena's first size (it only parses again), a flag that the next open sets
  anyway, a bound that a valid text never reaches, and one that keeps a read inside the text.
- **Speed.** The benchmark suite's 67 rows, ten rounds of each binary alternating, the minimum of each, in CPU time
  because the machine was loaded (58–72 on 16 threads): every row is faster, the new one taking 0.29 to 0.93 of the
  old one's time, the median row 0.70. The table is in [`benchmarks-rust-v-cyrius.md`](../benchmarks-rust-v-cyrius.md).
  Most of it is the compiler's: rows whose source did not change (`is_core_stable_10p`, the step functions) take 0.6 to
  0.8 of their time. The JSON rows gain most from bayan (an error read in 0.29, an f64 written in 0.39).
- **Size and static data** (`size -A`). One program on both versions, the first of
  [`getting-started.md`](../guides/getting-started.md), built with each version's own manifest and pin:

  | Build | `.data` | `.bss` | `.rodata` | `.text` | File |
  |---|---|---|---|---|---|
  | x86_64 ELF, old | — | 9,672 B | 433,637 B | 1,038,744 B | 1,484,048 B |
  | x86_64 ELF, new | 57,080 B | 5,800 B | 85,187 B | 862,672 B | 1,006,952 B |
  | with `CYRIUS_DCE=1`, old | — | 9,672 B | 433,637 B | 51,000 B | 496,912 B |
  | with `CYRIUS_DCE=1`, new | 112 B | 3,872 B | 533 B | 45,184 B | 50,224 B |

  On aarch64 the static data goes from 9,544 to 62,704 B and the file from 1,688,720 to 1,191,224 B. ganita's eight
  tables are 53,152 B of the new `.data`, each found there by its bytes: they are `var` arrays, where sangha's copy of
  the four it reads had been `const` literals since 2.0.2. With `CYRIUS_DCE=1` the new program holds none of them. One
  that calls ganita's five functions holds the four they read, 33,512 B: `exp`'s (16,384 and 384 B) and `ln`'s (16,384
  and 360 B).
- **Probe 10** follows the compiler: 9 diagnostics where 6.7.18 gave 8 (a float tested for truth now warns), and an
  exponent literal's error says so since 6.7.20.
- **The tests for the machine.** Probe 3 and the pool's tests asked for 2⁴⁰ bytes as an allocation no machine grants,
  and the adjacency's for a table of 2⁴⁰ nodes. This one's kernel now grants 2⁴⁰ bytes (`vm.overcommit_memory` is 1), so
  they ask for 2⁴⁸ bytes and 2⁴⁴ nodes.

**The gates:** all steps exit 0 in one run of 950 s (2026-12-25, load 19 to 32), with no SKIP. An earlier run had failed
at probe 10, which still expected 6.7.18's message for an exponent literal. Another, under an 8 GB cap on address space,
counted a warning of wine's own loader, which reserves a range of 8 GB, as sangha's; no test failed in it. The reference
side is current (gen, validate, the 32 table items, `cr_verify.py --quick` on three targets, the accuracy report); the
bundle is current at v2.0.3; the example and seven doc snippets run, and the two guides pin this version's tag; the
twenty test files pass on x86_64 ELF, `--bounds`, PE and aarch64 with one parity summary line, warning-free; coverage is
191 of 191; and the fuzz harness, the audit, surface parity and the ledgers (426 of 426 tests; 2 upstream rows open)
pass.
