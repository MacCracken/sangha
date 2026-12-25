# sangha Rust → Cyrius port plan

> **Plan of record** for porting sangha to Cyrius. Rust **1.1.0** is the final Rust release (tag `1.1.0`, `24976de`).
> It is the **functional spec**: it says *what* to port. Every module, function, check order, error, default, test,
> benchmark and the example has a Cyrius counterpart. The **reference is accuracy**: every golden value is the accurate
> value of the spec's algorithm, computed by Python models with MPFR and exact arithmetic. **No Rust runs anywhere in
> the tooling.** The Cyrius port ships as **2.0.0**.
>
> The method is the one tanmatra introduced and kimiya, ushma, pramana and rasayan refined: a frozen spec, golden
> rows, parity classes and per-milestone range-edge sweeps.
> - [rasayan's plan](../../../rasayan/docs/development/rasayan-port-plan.md) is the structural template.
> - Both rasayan (ADR 0005) and pramana (ADR 010) switched mid-port from a Rust generator to Python models with no Rust
>   in the tooling. sangha starts there (§0.1).
> - The Rust → Cyrius mapping (§1.2, §7) comes from the Cyrius 6.7.18 guide, the stdlib source and vidya's examples.
>   Probes against the installed toolchain checked it on 2026-12-02. It does not come from sibling ports.
>
> ▶ **The port was planned and done on Cyrius 6.7.18**, and §0–§7 describe it as it was. sangha is on 6.7.24 since
> 2.0.3, which replaced the vendored primitives (P4), the vendored fmtf and the JSON pre-pass (P7) with ganita's and
> bayan's own (§8).
>
> 🟡 **Status:** planned 2026-12-02. The maintainer **accepted P1–P13** (§0.2) the same day ("Accept all"), and
> ADR 004 records them. **M0 is done** (2026-12-02), in parts:
> - part 1: steps 0–2 and the base of step 3;
> - part 2a: step 4, the core of step 5;
> - part 2b: steps 6–7, the generated constants and the parity harness;
> - part 3a: step 8 and probes 2–5, which settled ADR-008;
> - part 3b: probes 6 and 8–11, which vendored fmtf and amended ADR-005;
> - part 3c: probe 7, JSON byte for byte, and step 10, the upstream drafts.
>
> **M1 part 1** (the error layer), **part 2a** (math's helpers, `Lcg`, `mean`), **part 2b** (the correctly rounded
> primitives), **part 2c** (`exact.py`, the accuracy report), **part 3a** (the JSON writers), **part 3b** (the pool
> and the JSON readers) and **part 4** (the adjacency and the sort) are done too: **M1 is done** (2026-12-02).
> **M2** is done the same day: M2a (population; influence and group) and M2b (opinion and inequality; game_theory),
> with its milestone-end review. **M3** is done 2026-12-03: M3a (network's type, methods, density, distribution and
> JSON), M3b (the seeded generators) and M3c (clustering and paths; betweenness), with its milestone-end review.
> **M4a** is done the same day: collective whole, its voting (part 1), and the wisdom of crowds and the jury (part 2).
> **M4b** is done too: coordination whole, the public goods game and auctions (part 1), and the commons, the discount
> and the folk theorem (part 2). **M4 is done**, with its milestone-end review (the jury's log-factorial table).
> **M5a** is done the same day: coalition whole, its game, Shapley value and core (part 1), and its coalition
> structure (part 2). **M5b** is done the same day: trust whole, its types and scalar models (part 1) and trust
> propagation (part 2). **M5 is done**, with its milestone-end review (an output refused as its own input; the core
> check's paired masks). **M6** is done the same day: contagion whole, its types and steps (part 1) and the
> epidemic threshold (part 2), so every module, public function and Rust test is ported, and its milestone-end review
> (a step's buffer refused over the adjacency's table) is done. **M7 part 1** (the doc test and the gated example) is
> done the same day, and **part 2** (the migration guide, the API map, README and getting-started, their code a gate).
> **M7 is done** the same day (`VERSION` 2.0.0, the CHANGELOG's 2.0.0 section, the release gates): **the port is
> complete**. The releases since are the last rows of §10's table, and the roadmap has what comes next.

| Thing | Value | Source |
|---|---|---|
| Rust source (spec) | sangha **1.1.0**, tag `1.1.0` = `24976de` (2026-12-01): **2,595** code lines in 15 files of `src/` (no tests, comments or blanks), **98** public functions and methods, **26** public types (20 structs, 6 enums; every one serde, 10 with a validating `Deserialize`), 1 public constant (`DUNBAR_LAYERS`); features `std` (default), `full`; `logging`, `hisab`, `pramana` deprecated no-ops | `Cargo.toml`, `src/`, `grep` |
| Rust health, 2026-12-01 on rustc 1.100.0 | ✅ 411 unit + 14 integration + 1 doc test in all-features, no-default-features and MSRV 1.100; `cargo fmt --check`, clippy `-D warnings` in both feature modes, rustdoc `-D warnings`, `cargo audit` (77 crates), `cargo deny` (all ok), thumbv7em + wasm32 builds | `CHANGELOG.md` 1.1.0, local run |
| Correctness baseline | the 1.1.0 P(-1) audit: Watts-Strogatz rewiring rate, Barabási-Albert `m = 1`, tragedy-of-commons payoff, exact signed trust propagation, betrayal direction, `add_trust` upsert, `repeated_game_discount` near δ = 1, scaled core tolerance, `contagion_threshold` on periodic matrices, panic-free validated deserialisation, overflow and allocation errors | `CHANGELOG.md` 1.1.0 |
| Cyrius toolchain | **6.7.18** (installed, latest; every sibling pins it) | `~/.cyrius/current` (a file holding the version), `cyrius --version` |
| Cyrius libraries | stdlib: f64 builtins, `alloc`/`freelist`/arena, `overflow`, `str`/`fmt`, **bayan** (JSON reader), `assert`, `bench`. Vendored: the correctly rounded primitives from **pramana** `src/crmath.cyr` + `crmath_ext.cyr` (P4: the only sibling set with `log1p`), **fmtf** (impetus's shortest-digit printer, via rasayan's `scripts/vendor_fmtf.py`); sangha's own total-order sort/select stand-in (§1.2 row 8, probe 4) | `~/.cyrius/lib` (a link to `versions/6.7.18/lib`; `~/.cyrius/current` is a file holding the version), sibling repos |
| Spec's math | `exp` (3 call sites), `ln` (4), `exp_m1` (1), `ln_1p` (1), `powi` (1, Rust std → compiler-rt `__powidf2`), `sqrt` (3), `f64::midpoint` (1), `total_cmp` sort/select (1 sort + 3 selects); `min`/`max`/`clamp` and `clamp01`, whose NaN semantics are load-bearing (§2 item 8). No trig, no `mul_add` | `grep` of non-test `src/` |
| Dependents | **bhava** 1.x (Rust): optional `sociology` feature → `sangha = { version = "1", default-features = false }`, 20 call shapes in `src/sociology.rs`. crates.io lists **bhava 2.0.0** (`^1`) as the only reverse dependency (checked 2026-12-02, M0 step 0): kiran and joshua don't depend on it there. agnosai (Cyrius) and bodh don't depend on sangha. **No Cyrius consumer yet.** | `~/Repos/*/Cargo.toml`, crates.io API |
| Target | sangha **2.0.0**, Cyrius | this document |

---

## 0. Decisions

### 0.1 Already decided (maintainer, 2026-12-02)

- **sangha ports to Cyrius** like the other AGNOS libraries. 1.1.0 is the last Rust release, tagged at `24976de`.
- **Rust is the functional parity spec, and every oracle targets accuracy.** In the maintainer's words: *"rust is
  the functionality parity while we want accuracy as any created oracles... but not in rust as we are moving away
  from that language, we do not want to make it an additional dependency."*
  - The port matches what 1.1.0 *does*: functions, check order, errors, results.
  - Each golden value is the accurate value of that algorithm in binary64, with every primitive correctly rounded.
    It is never another implementation's printed bits (rasayan ADR 0005 §1).
  - **No Rust in the tooling.** No cargo step, Rust crate or Rust binary exists anywhere in `scripts/`, the gates or
    CI. `rust-old/` is read as text, never compiled or run, never edited, never re-released. rasayan and pramana
    learned this mid-port; sangha starts there.
- **The fix work is already batched into 1.1.0** (the 2026-12-01 P(-1) audit), so the spec is the corrected model.
- **The maintainer does all git, including staging and stash.** Each verified milestone part ends with a summary and
  a request to commit before the next part starts.

### 0.2 Accepted 2026-12-02 (maintainer: "Accept all")

ADR 004 records P1–P13. ADRs 005–008 follow at M0 step 2. sangha's existing ADRs 001–003 stay and are
re-read at M0 step 2: 001 (flat modules) and 003 (bitmask coalitions) carry over unchanged, and 002 (adjacency slices)
becomes P8.

| # | Decision | Why | Alternative |
|---|---|---|---|
| P1 | **Everything ports.** All 13 public modules (`error` among them) plus the crate-private `math`: 98 public functions and methods, JSON codecs for all 26 types, the 426 tests (411 unit, 14 integration, 1 doc), the 39 benchmarks and the example. `std`/`no_std`/`full` collapse into one `[lib]` bundle. The deprecated `logging`/`hisab`/`pramana` features did nothing in 1.1.0 and have nothing to port. | bhava's sociology bridge uses six modules and should lose nothing. The language review (§1.2) found no Rust feature without a Cyrius counterpart, so pramana's rule applies: **no deferral without a written language reason**. | Port the models only and drop the codecs. |
| P2 | **The spec is frozen at 1.1.0.** Where it is wrong, the port does it right and an ADR 005 row records the difference. The roadmap's "Known model limitations" (distrust propagation, jury `p ≤ 0.5`, negative herd immunity, β = 0 / γ = 0, `CoalitionStructure` partitions, parallel edges, Watts-Strogatz O(n²) when k ≈ n, the modelling weights) **port as 1.1.0 has them**. They are design questions for 2.1.x (§9). | 1.1.0's audit already batched the fixes. Changing a model during the port mixes two kinds of change, and the golden rows could no longer say which one moved a value. | Settle the limitations first in a Rust 1.2.0 (kimiya/bijli), or decide each one during the port. |
| P3 | **The accurate value is the reference, and the tooling is Python** (§5.1). Python's binary64 arithmetic (each `+ − × ÷` correctly rounded), MPFR at 53 bits round-to-nearest for every transcendental (ctypes, `libmpfr.so.6`), and Python integers for the LCG and all counting. Two independent Python models plus the port must agree on every row. A third check reports each row's distance from the *mathematically exact* answer (`fractions`, or MPFR at 256 bits). It is reported, never gated. **The corpus is committed**: an MPFR reference is the same on every machine, so `gen.py --check` regenerates it byte for byte (rasayan). It has a 20 MB budget; past that, pramana's generated corpus with committed digests takes over by an ADR amendment. | It meets the maintainer's direction exactly. A second, independent model guards against a misreading of the Rust text that the port would share (rasayan ADR 0005, Negative). The exact-distance report shows where an algorithm itself loses accuracy, as `repeated_game_discount` did before 1.1.0. | A single model. Or pramana's generated corpus from the start. |
| P4 | **Correctly rounded primitives**, vendored and renamed `_sng_cr_*`: `exp`, `ln`, `expm1`, `log1p` and `pow`. They come from pramana's `src/crmath.cyr` + `crmath_ext.cyr` (kimiya's two-phase Ziv lineage; the only sibling copy with `log1p`). If a shared upstream module exists at M0, sangha depends on it instead. The same file carries Rust-semantics helpers: `min`/`max`/`clamp` with Rust's NaN rules, `is_finite`, `is_nan`, `total_cmp`. **`powi(δ, n)` becomes the correctly rounded `pow(δ, n)`** (ADR 005 row 8). `sqrt` stays the builtin, which is IEEE and correctly rounded. | The stdlib `exp`/`ln` builtins are within 1 ulp but not correctly rounded. They also give different bits on different targets: on x86 the builtin differed from its polyfill on 9.8 % (`exp`) and 3.2 % (`ln`) of 20 k seeded arguments. There is no public `expm1`, `log1p`, `powi`, `is_finite` or NaN constant (§1.2). `__powidf2`'s repeated squaring is not correctly rounded, and 1.1.0 itself already gave two answers here: its `no_std` build used libm `pow`. | Stdlib polyfills (same bits on every target, ≤ 1 ulp) accepted under an ADR. |
| P5 | **Range-edge sweep inside each milestone**, not a library-wide audit afterwards. | kimiya audited after M4 and had to reopen every module: 1.7 days and about 30 ADR rows. | Port first, audit later. |
| P6 | **Written prefix:** `sng_*` functions, `SNG_*` constants, enum members and error codes, `Sng<Type>` structs, `_sng_*` private helpers, plus the file-level `private` marker. Methods `Type::m` become `sng_<type>_<m>` (`sng_network_add_edge`). Free functions keep their Rust names (`sng_gini_coefficient`). | Cyrius has one global namespace, and the last duplicate definition wins, even for a file's own internal calls (issue `duplicate-fn-across-bundles-last-wins`). `mod` mangling is broken for bundles. sangha's names (`mean`, `density`, `sir_step`, `shapley_value`) are exactly the kind siblings define. The prefixes `sng_`/`SNG_`/`Sng` have **no hits in any `.cyr` file under `~/Repos` or the 6.7.18 stdlib** (checked 2026-12-02). `sg_` is shorter but appears as stdlib function locals (sigil, tls_native) and in hisab's comments, and `sgh_` is used by shravan. | `sg_`. |
| P7 | **JSON byte-identical to serde_json**, following rasayan ADR 0004. Writers on `str_builder`, reserving the worst case before writing (a failed grow aborts), with the vendored **fmtf** printer. Readers on bayan's value tree with serde's derive rules, followed by **1.1.0's validation**: 10 types re-check on read. Non-finite values are written as `null` and refused on read. pramana's text pre-pass covers bayan's gaps: integer `-0`, integers ≥ 2⁶³, duplicate keys, nesting > 128. | Consumers save and exchange states and networks. `#derive(Serialize)` can't express sangha's shapes: no u64, no fixed arrays (`[[(f64, f64); 2]; 2]`), no tuples, `Option` or newtypes, and enum fields are skipped. It also has five open bugs. bayan's Grisu2 is not shortest. fmtf matched serde_json on 330,628 doubles in rasayan. | `#derive` with parsed-value comparison. |
| P8 | **One adjacency type** (`SngAdjacency`) serves as `SocialNetwork.edges`, `TrustNetwork.relations` and the `adjacency` parameter of `hatfield_contagion_step`, `mood_propagation` and `contagion_threshold`. This is ADR-002's slice pattern, carried over. Each node's `(neighbour, weight)` list keeps **insertion order**. Its representation is chosen at M0 probe 2. Two candidates: per-node arrays with explicit capacity on the freelist, or one packed edge array with per-node chains. The requirements: O(1) amortised `add_edge`, no abort on allocation failure, zero heap growth when reused. | Neighbour order is observable. It decides which path `shortest_path` returns among equal lengths, the summation order in Brandes, clustering and contagion, and the seeded generators' output. `vec_push` and `vec_get` abort, and `vec` has no `free`. | A CSR snapshot (faster reads, but `add_edge` after a read means a rebuild). |
| P9 | **Memory.** Every allocation sized by a caller is checked. Failure returns `SNG_ERR_*` (1.1.0's "cannot allocate N elements"), never an abort. That rules out `vec_push`, `str_builder` growth and `*?` on caller sizes. Size arithmetic uses a checked stand-in on `mulh64`. Results that own memory are freelist-owned with a `_drop`; constructors fill caller storage and return a code (pramana ADR 007 rows 2–3). Per-call scratch comes from a pool the caller can reuse (pramana `src/pool.cyr`, kimiya ADR 0007), never from the bump heap: BFS queues, Brandes arrays, 2ⁿ subset sums, power-iteration vectors, trust layers. A 10⁶-call soak per family must show zero heap growth. | `alloc` is a bump allocator with no `free`. `vec` growth abandons the old buffer, and nothing lets a caller contain what a library allocates (issue `no-scoped-allocator-for-alloc`). A long simulation calling `sng_betweenness_centrality` in a loop must not grow. | Plain `alloc` per call (unbounded growth). |
| P10 | **Seeded generators are bit-identical.** The `Lcg` uses wrapping `*`/`+` and logical `>>`. Watts-Strogatz rewires lap by lap with redraws; Barabási-Albert uses the stub list. The default seed is 42. The whole adjacency is class A. | Consumers' world seeds must give the same networks in 2.0. The arithmetic is pure integer, and `(s >> 11) · 2⁻⁵³` is exact. vidya's maze example already runs the same MMIX constants in Cyrius. | A new generator (breaks every seed). |
| P11 | **Iterative and stateful code is transcribed exactly** (rasayan P9): the same operation order, iteration caps and termination tests. This covers power iteration with its shifted fallback (iteration counts go in the rows), Brandes accumulation, trust propagation's per-layer commits, every step function, `sir_trajectory` and the iterated prisoner's dilemma. Single-step rows and class T trajectories check them. | Algebraically equal rewrites change bits: rasayan found that the textbook secant step changed 28 % of its solves. Power iteration's stopping test turns a 1-ulp difference into a different iteration count. | Trajectories compared within a tolerance. |
| P12 | **Where the spec is unspecified, the port fixes and documents a rule** (ADR 005 rows 9–11). (a) **TrimmedMean** sums the kept values in ascending total order: `select_nth_unstable_by` leaves them in an order the Rust implementation chooses, so 1.1.0's last bits are not specified. (b) **The sign of a zero from `f64::max`/`min`** follows IEEE 754-2019 `maximum`/`minimum` (`max(−0, +0) = +0`). Rust doesn't guarantee it, and it reaches results through the Median's `fold(…, f64::max)` and the step functions' `.max(0.0)` floors. (c) **Float `sum()` starts at −0.0**, as rustc 1.100's `Sum` does: specified, but easy to get wrong (ushma's bug). | One defined algorithm per function gives the same bits on every target and a reference the Python model can compute. pramana met the zero-sign leak in 9,393 of 180,000 medians and fixed a rule the same way (its ADR 007 row 14). | Correctly rounded (compensated) means: more accurate, but a new algorithm, so it is a 2.1 candidate (§9). |
| P13 | **Errors.** `SanghaError`'s four kinds become append-only `SNG_ERR_*` codes in the value-form `Result`. Cyrius-only codes (`OUT_OF_MEMORY`, `BUFFER_TOO_SMALL`, `DESERIALIZE`) are appended after them. The failure's detail (parameter name, index, requirement, value) goes to an error record. From it, `sng_error_message` renders **1.1.0's Display text byte for byte**, with f64s in Rust's Display form via fmtf, so the 1.1.0 message tests and `SanghaError`'s JSON port as class A rows. Probe 8 decides where the record lives: thread-local last error, or an optional out-pointer. | 1.1.0's messages name the failing element (`bids[3] must be finite, got inf`), consumers log them, and its tests assert them. Rendering only on request keeps the hot path free of allocation, as 1.1.0's cold `range_error` already does. | Codes only, as rasayan and pramana did: messages not compared, and error JSON written with an empty message. |

---

## 1. References

### 1.1 Sources

- **Cyrius 6.7.18** (`/home/macro/Repos/cyrius`):
  - `docs/guides/cyrius-guide.md` (types 12–180, operators and overflow 1056–1135, structs 1511–2864, multi-return
    4089–4210, f64 builtins 4743–4766, enums 6965–7064, `Result`/`?` 7244–7290, packaging 5178–5752, closures 9291);
  - `docs/stdlib-reference.md`, `docs/stdlib-modules.md`, `docs/platform-status.md`;
  - the ADRs (002 everything-is-i64, 003 heap layout);
  - `docs/development/issues/`. The README's open list is stale; trust each file's `Status:` line. More than 70 are open
    at 6.7.18.
  - stdlib source: `vec.cyr` (sort 356, select 375), `alloc.cyr`, `freelist.cyr`, `overflow.cyr`, `math.cyr`,
    `ganita.cyr`, `bayan.cyr`, `assert.cyr`, `bench.cyr`.
- **vidya** (`/home/macro/Repos/vidya/content/<group>/<topic>/cyrius.cyr`, 85 examples; the reference is in
  `content/cyrius/*.cyml`):
  - `games/maze_generation` (the same MMIX LCG), `games/grid_pathfinding` (BFS), `fundamentals/error_handling`,
    `languages/module_systems`, `data/serialization`, `features.cyml` 1276–1510 (`#derive`);
  - field notes `the_logical_shift_trap`, `fn_main_is_not_the_entry_point`,
    `unwrap_is_option_only_result_silently_corrupts`.
- **Process models** (method only):
  - **rasayan 2.0.1:**
    - the plan structure, ADRs 0002 (API divergences), 0004 (serde-compatible JSON) and 0005 (accuracy is the
      reference);
    - `scripts/oracle/` (`golden.py` format 1, `gen.py`, `validate.py`, `mpfr_ref.py`, `mathx_tables.py`, `cr_verify.py`,
      `probe_tables.py`);
    - `scripts/gates.sh`, `surface_parity.py`, `rust_test_ledger.py`, `vendor_fmtf.py`;
    - the harness (`tests/parity.tcyr`, `parity_core.cyr`, `ulp.cyr`), its CI (a `reference` job with `libmpfr6`, no
      Rust).
  - **pramana 2.0.1:**
    - §1.2's language review and the no-deferral rule;
    - ADR 007 (divergences: constructors into caller storage, `PmnU128`, counts ≥ 2⁶³ refused, the stable selection
      rule), ADR 008 (stand-ins with `UPSTREAM(Ln)` notes, `scripts/upstream_ledger.py`), ADR 010 (Python is the proof);
    - `src/crmath*.cyr`, `src/sort.cyr`, `src/pool.cyr`;
    - the RNG stream method: 40 seeds × 256 draws plus 10⁶-draw digests, class A.
  - **kimiya 2.0.1:**
    - `src/mathx.cyr`, where the correctly rounded primitives originated, and ADR 0007 (shared work-table pool);
    - `handoff/HANDOFF.md`'s working loop: the main session writes an independent Python model while an agent
      implements.

### 1.2 Language review

Every Rust construct sangha uses, checked against 6.7.18. **[P]** means verified by a probe on 2026-12-02; the rest
comes from the docs and is re-checked at M0. **Verdict:** nothing leaves the port. Each gap has a stand-in. Stand-ins
carry an `UPSTREAM(Ln)` note and a row in the §8 ledger (pramana ADR 008).

| # | Rust in sangha | Cyrius 6.7.18 | Verdict |
|---|---|---|---|
| 1 | `usize`/`u64` integers; the LCG's `wrapping_mul`/`wrapping_add`, `>> 11`, `>> 33` | Scalars are i64 (ADR 002). `*`/`+` wrap silently **[P]**. `>>` is **logical** and `>>>` arithmetic, the reverse of C/Java (guide 1080) **[P]**. `/` and `%` are signed **[P]**. A `u64` annotation has no unsigned semantics (guide 4328) | ok. `(s >> 33) < 2³¹` and `(s >> 11) < 2⁵³` keep the LCG out of signed territory. `usize` parameters become i64, and values ≥ 2⁶³ are refused (ADR 005 row 5) |
| 2 | `checked_mul`-style size arithmetic, `try_reserve_exact`, the `u128` path-length accumulator | `+? −? *?` exit the process (code 57) **[P]**, and no checked op returns a flag. `mulh64` gives the unsigned high word **[P]**. `u128` locals carry `+`/`−` and unsigned compares (guide 1094–1128) **[P]**. `bayan_u128_*` covers the rest | stand-in: the checked size helpers (probe 3); `average_path_length` sums into two words with an unsigned carry and its own round-to-nearest-even conversion to f64 (probe 5) |
| 3 | integer `/` and `%`: `n / 10`, `n / 2`, `n % 2`, `(i + j) % n`, `(s >> 33) % n` | `x / 0` and `INT64_MIN / −1` raise SIGFPE (exit 136) with no diagnostic **[P]** | ok: every divisor is validated non-zero first. Rule: every integer `/` and `%` is guarded |
| 4 | `as f64` from counts (36 sites); `as usize` | `f64_from` is signed i64 → f64, round to nearest even **[P]**. `f64_to` truncates, sends NaN to 0 and saturates **[P]** | ok |
| 5 | `1e-9`, `1e-10`, `1e-6`, `f64::EPSILON`, `NEG_INFINITY`, `NAN` | Decimal literals are correctly rounded, but there is **no exponent form** **[P]**. A NaN const is refused. `1.0 / 0.0` gives INF. No public NaN, INF, EPSILON, `is_nan` or `is_finite` | constants are generated as positional decimals (M0 step 6); bit helpers come with P4 |
| 6 | f64 compares; truthiness | Typed f64 `== < >` are IEEE **[P]** (the guide's note at 111–117 is stale). `if (x)` on an f64 tests the **bits**, and nothing diagnoses it **[P]** | ok. Rule: never truth-test an f64 |
| 7 | `min`/`max`/`clamp`, `clamp01`, `fold(NEG_INFINITY, f64::max)` | `f64_min`/`f64_max` drop a NaN only as the first operand, and `min(+0, −0)` returns the second **[P]** | `_sng_min`/`_sng_max`/`_sng_clamp` with Rust's NaN rules, plus P12(b) for ±0 |
| 8 | `sort_unstable_by(f64::total_cmp)`, `select_nth_unstable_by`, `sort_unstable` on `usize` | `vec_sort_by` is an unstable introsort, and `vec_select_nth` a quickselect that aborts on a bad `k`. There is no f64, slice or stable form. The total-order key `b ^ ((b >>> 63) >> 1)` sorts −5, −0, +0, 3, NaN correctly **[P]** | stand-in: sangha's own total-order merge sort and quickselect on (ptr, n) (probe 4: pramana's `src/sort.cyr` orders by `<` with a stability rule sangha doesn't need), `UPSTREAM` row |
| 9 | `exp`, `ln`, `exp_m1`, `ln_1p`, `powi`, `sqrt` | The `exp`/`ln` builtins are within 1 ulp and differ by target (x87 vs polyfill); the polyfills give the same bits everywhere but are not correctly rounded. ganita's `f64_pow` is within 1 ulp. No public `expm1`, `log1p` or `powi`. `sqrt` is IEEE | P4 |
| 10 | `Vec<T>`, `Vec<Vec<(usize, f64)>>`, `Vec<f64>` | `vec_get`/`vec_set`/`vec_push` abort, capacity is capped at 2²⁸ (abort), and there is no `vec_free`. `vec_push_a` returns −1. `alloc`/`fl_alloc` return 0. `Vec<f64>` elements are untyped words: `for x in v { x * 2.0 }` gives 0 **[P]** | P8/P9: sangha's arrays own an explicit capacity on the freelist; f64 elements are bound to a `: f64` local before any operator |
| 11 | plain-data structs with public fields; nested; returned by value | Works: copies by value, more than 16 bytes through a hidden pointer **[P]**. Open issues: `field-store-of-struct-call-copies-a-field-argument` (silent wrong code, 7 forms) and `small-struct-result-payload-read-as-address` (exit 139) | `Sng<Type>` structs; a call result goes through a local before a field store; constructors fill caller storage and return a code |
| 12 | `#[non_exhaustive]` unit enums (`Strategy`, `AggregationMethod`, `AuctionType`, `StabilityStatus`, `TuckmanStage`) | `enum E { A = 0; … }`; `switch` without fallthrough; `match` warns when non-exhaustive | explicit, append-only `SNG_` values; property functions keep an `_ =>` arm |
| 13 | `Result`, `?`, `thiserror` | `Result: stack` is a tag/payload pair that must be bound whole (`var t, v = f();`). `?` propagates. `#must_use` warns falsely on `f()?;` | P13 codes; write `?` out where the false positive fires (rasayan M1) |
| 14 | `Option<usize>`, `Option<f64>`, `Option<Vec<usize>>`, `Option<Strategy>` | `Option: stack` (`tagged.cyr`), one word. `unwrap` on a Result silently corrupts (vidya field note) | sentinel or found-flag per family (ADR 005 row 2) |
| 15 | tuple returns `(f64, f64)`; `Vec<(f64, f64)>` | Declared multi-return `: (f64, f64)` up to 3 values **[D]**; each element is one word | ok; Lorenz points become a flat `x0, y0, x1, y1, …` buffer |
| 16 | `iterated_prisoners_dilemma<F1: FnMut, F2: FnMut>` | `&f` with `fncallN`/`callptr`; `*fn` parameter types are not checked. Closures capture by value, but a captured f64 on the left of `*` gives 0 **[P]** | function pointer + context (pramana ADR 007 row 5); no closures in `src/` |
| 17 | serde derive + serde_json, 11 validating `Deserialize`s | `#derive(Serialize)` has no u64, arrays or tagged variants, plus five open bugs. bayan's Grisu2 round-trips but is not shortest. `f64_parse_n` drops exponent digits past six | P7 |
| 18 | error `String`s, Display of f64 | `Str`, `str_builder` (aborts on grow, no `add_f64`), `fmt_float(v, d)` fixed decimals | P13 renderer into a caller buffer, reserving first; fmtf for f64 Display |
| 19 | features `std`/`no_std`/`full`; crate modules | No std split. `[features]` gates only optional deps; `[lib.<profile>]` bundles. One global namespace with a file `private` marker; `mod` broken. An unlisted stdlib include silently resolves from the toolchain | one `[lib]`; P6; every stdlib module listed in `[deps] stdlib` |
| 20 | criterion; `#[test]`; doc test; example | `.bcyr` (`bench_new`/`bench_run`; `cyrius bench` stops a file after 300 s); `.tcyr` (`assert*`, exit with `assert_summary()`); `fail_after_n_allocs`. There is no float-tolerance assert | 39 twins split across files per module; a bit-exact assert helper beside `tests/ulp.cyr`; allocation-failure tests via `fail_after_n_allocs`; the doc test as a `.tcyr` |
| 21 | determinism across targets | `+ − × ÷ √`, the polyfills and ganita `pow` are bit-identical on x86_64 and aarch64; the `exp`/`ln` builtins are not **[P]** | P4; gates on x86_64 ELF, PE (wine) and aarch64 (qemu) |
| 22 | a seeded RNG | `random.cyr` is getrandom only, with no seedable PRNG | the hand-rolled `Lcg` (P10) |
| 23 | `#[inline]`, hot loops | `#inline` refuses helpers with more than 2 parameters, a pointer parameter or a body over 32 tokens. Struct values cost about 2.5× f64 locals in pair loops. `memcpy` is a byte loop | measured, not gated; hot loops work on locals |

`HashMap` is not used anywhere in sangha, so the per-process hash seed (nondeterministic iteration) never arises.

---

## 2. What this port has to handle

1. **Graph order is observable** (P8).
   - BFS visits neighbours in insertion order. `shortest_path` returns the first of the equal-length paths, and Brandes
     accumulates δ in BFS order.
   - Clustering has two paths: up to 16 neighbours, dedup on insert and pair tests; above that, sort plus a u64 mask
     (k ≤ 64) or a sorted `linked` list.
   - Parallel edges and self-loops are ignored by clustering and betweenness, but counted by `degree`, `edge_count`
     and `density`.
   - Golden rows give whole adjacency lists and paths, class A.
2. **Seeded generators** (P10).
   - The `Lcg`: `s ← s · 6364136223846793005 + 1442695040888963407 (mod 2⁶⁴)`, `next_f64 = (s >> 11) · 2⁻⁵³`,
     `next_index = (s >> 33) % n`. The last keeps 1.0's 31-bit modulo.
   - Watts-Strogatz rewires lap by lap (j outer), redraws on a collision and skips a saturated node.
   - Barabási-Albert's `m = 1` targets node 0 while the stub list is empty.
   - Unseeded entry points use seed 42.
   - Rows: raw streams (40 seeds × 256 words plus 10⁶-draw digests, as pramana), whole adjacencies for small `n`,
     and fingerprints for large `n`. 1.1.0's three Barabási-Albert fingerprints must hold:
     `(100, 3, 42)`, `(50, 2, 7)`, `(30, 5, 123)`. Its test helper (`network.rs` tests, `fingerprint`) is not textbook
     FNV-1a, though its comment says so. It XORs whole `(i << 32) | j` words, not bytes, into
     `h ← (h ^ w) · 1099511628211` from `1469598103934665603`, a digit short of FNV's offset basis. M3 transcribes
     it as written (found at M0 part 2b).
3. **Exponential and quadratic structures under caps.**
   - `CoalitionGame` holds 2ⁿ values (`MAX_PLAYERS` = 20, so 8 MiB of f64).
   - Shapley uses the weight recurrence `w[s] = w[s−1] · s / (n − s)`. Core stability uses subset sums
     `sums[m] = sums[m & (m − 1)] + a[low]` with a tolerance `1e-9 · max(1, |v(N)|, Σ|a|)`.
   - Condorcet uses an n×n flat matrix; Barabási-Albert's stub list holds `2·m·n` entries; the trust frontier keeps at
     most two entries per node per layer.
   - Every size is checked (§1.2 row 2) and every allocation fallible (P9).
4. **Iterative numerics** (P11).
   - `contagion_threshold` runs power iteration with relative tolerance 1e-10. If that fails to converge, it retries on
     `A + sI` with `s` = the maximum row sum and subtracts `s`. A zero spectral radius has its own path.
   - `sir_trajectory` chains `sir_step`. The Hatfield, mood, SIS and Deffuant steps are single passes.
   - Iteration counts go in the rows.
5. **Transcendental sites and branch points** (class C, P4).
   - `jury_theorem`: log-factorials `Σ ln i`, `ln p`, `ln(1 − p)`, then `exp` per term and `min(1)`.
   - `social_loafing`: `ln n`, with a 10 % floor.
   - `conformity_threshold`: `exp(−0.5 n)`. It returns a boolean, so its rows straddle the threshold.
   - `trust_decay`: `exp`.
   - `repeated_game_discount` has three branches:
     - `δ == 1`;
     - `powi(δ, n) ≤ 0.5`, the switch;
     - `n > i32::MAX` or `δⁿ > 0.5`, which takes `−expm1(n · log1p(δ − 1))`.
     Rows sit on both sides of the 0.5 switch. P4 may move a δ whose `δⁿ` lies within an ulp of 0.5 to the other branch
     (ADR 005 row 8).
6. **Order statistics and summation** (P12).
   - Gini and Lorenz sort ascending by total order and scale by the maximum. A maximum of 0 means zero inequality, and
     the result is clamped at ≥ 0.
   - The Median uses selection plus Rust 1.100's `f64::midpoint`, transcribed with its overflow branches.
   - TrimmedMean uses `trim = n / 10`; with `trim = 0` it is the plain mean.
   - `math::mean` falls back to `Σ(x / n)` when the plain sum overflows.
   - Float sums start at −0.0.
7. **Integer semantics.**
   - `usize` becomes i64 (ADR 005 row 5). 1.1.0's tests at `usize::MAX` run at `i64::MAX` or expect the refusal.
   - `average_path_length` accumulates in `u128` before `as f64`.
   - `i32::try_from(rounds)` decides the discount branch.
   - Every integer division is guarded (§1.2 row 3).
8. **Rust's NaN semantics are load-bearing in places.**
   - The guard layer rejects NaN and ±∞ up front, with 1.1.0's messages.
   - `clamp01`, and so `Opinion::new`, maps NaN to 0.0 through `f64::max(NaN, 0.0) = 0.0`. 1.1.0 tests this.
   - The port's `_sng_min`/`_sng_max`/`_sng_clamp` reproduce Rust; the stdlib `f64_min`/`f64_max` do not (§1.2 row 7).
9. **Validating readers and fallible constructors.**
   - 10 types re-validate on read: `SocialNetwork`, `TrustNetwork`, `TrustRelation`, `CoalitionGame`, `Opinion`,
     `EmotionalState`, `SisState`, `HatfieldConfig`, `PublicGoodsGame` and `TragedyOfCommons`. Each checks its shape
     in O(1) first, then runs `validate()`, with 1.1.0's check order and messages. The other 16 types read with
     serde's plain derive rules.
   - `SocialNetwork::new`/`TrustNetwork::new` panic in Rust when allocation fails (documented). In Cyrius they return
     an error (ADR 005 row 6).
10. **Higher-order API.**
    - `iterated_prisoners_dilemma(strategy1, strategy2, rounds)` takes `FnMut(Option<Strategy>) -> Strategy`.
    - `tit_for_tat`, `always_cooperate` and `always_defect` become plain functions behind pointers. A context pointer
      carries any state; `SNG_STRATEGY_NONE` stands for `None`.
11. **Results shaped as `Option` and `Vec`.**
    - `Option`: `condorcet_winner`, `VoteResult.winner`, `shortest_path`, `get_trust`.
    - `Vec`: the Nash list (at most 4), `free_rider_equilibrium`, `social_optimum`, the commons rounds and equilibria,
      `lorenz_curve`, `degree_distribution`, the Hatfield and mood steps, `sir_trajectory`, `ShapleyValues`, and
      `merge_coalitions`/`split_coalition`.
    - These become caller buffers with a count, or freelist-owned handles (ADR 005 rows 2–4).
12. **Consumers.**
    - bhava 1.x's sociology bridge makes 20 calls across six modules: `DUNBAR_LAYERS`, `SocialNetwork::new`,
      `clustering_coefficient`, `EmotionalState`, `HatfieldConfig`, `hatfield_contagion_step`, `mood_propagation`,
      `emotional_convergence`, `contagion_threshold`, `social_proof_weight`, `conformity_threshold`, `social_loafing`,
      `groupthink_risk`, `wisdom_of_crowds` (Mean, Median, TrimmedMean), `CoalitionGame::new`, `shapley_value`.
    - Their call shapes get dedicated golden rows in the milestone that ports each function. bhava ports after
      sangha; until then crates.io keeps 1.1.0.
13. **Open toolchain issues to work around** (§1.2; re-checked at M0):
    - aborting `vec_*` verbs;
    - the struct field-store miscompile;
    - the small-struct `Result` payload;
    - min/max NaN;
    - no stable or f64 sort;
    - the `#must_use` false positive on `?`;
    - `#derive` gaps;
    - bayan's exponent digits;
    - `cyrius port` overwriting project docs (M0 step 1);
    - an attribute before a `var` attaching to the next fn.

---

## 3. Scope

### 3.1 Everything, by milestone

| Milestone | Rust module | Code lines | Public fns | Unit tests | Cyrius module(s) |
|---|---|---|---|---|---|
| M1 | `error.rs` | 128 | — (crate-private validators) | 11 | `src/error.cyr` |
| M1 | `math.rs` | 93 | — (crate-private: `Lcg`, `mean`, `clamp01`, shims) | 7 | `src/math.cyr` |
| M1 | *(correctly rounded primitives, P4)* | — | — | — | `src/crmath.cyr`, `src/crmath_data.cyr` (vendored, `_sng_cr_*`) |
| M1 | *(JSON, P7)* | — | — | — | `src/fmtf.cyr` (vendored), `src/json.cyr` |
| M1 | *(adjacency, pool, sort; P8, P9)* | — | — | — | `src/adjacency.cyr`, `src/pool.cyr`, `src/sort.cyr` |
| M1 | *(constants)* | — | `DUNBAR_LAYERS` | — | `src/constants.cyr` (generated) |
| M2a | `population.rs` | 97 | 7 | 21 | `src/population.cyr` |
| M2a | `influence.rs` | 45 | 3 | 15 | `src/influence.cyr` |
| M2a | `group.rs` | 47 | 3 | 16 | `src/group.cyr` |
| M2b | `opinion.rs` | 86 | 4 | 23 | `src/opinion.cyr` |
| M2b | `inequality.rs` | 56 | 2 | 18 | `src/inequality.cyr` |
| M2b | `game_theory.rs` | 119 | 8 | 16 | `src/game_theory.cyr` |
| M3 | `network.rs` | 487 | 17 | 62 | `src/network.cyr` |
| M4a | `collective.rs` | 249 | 8 | 45 | `src/collective.cyr` |
| M4b | `coordination.rs` | 334 | 16 | 60 | `src/coordination.cyr` |
| M5a | `coalition.rs` | 216 | 9 | 32 | `src/coalition.cyr` |
| M5b | `trust.rs` | 272 | 10 | 39 | `src/trust.cyr` |
| M6 | `contagion.rs` | 348 | 11 | 46 | `src/contagion.cyr` |

**Totals:**
- 98 of 98 public functions and methods; JSON codecs for all 26 types, in each type's milestone.
- 411 unit, 14 integration and 1 doc test; 39 benchmarks; 1 example (`basic.rs`, M7).
- `lib.rs` (18 lines of module wiring plus the doc test) becomes the `[lib]` module list and a `.tcyr`.

### 3.2 Rust features → Cyrius

| Rust feature | Cyrius |
|---|---|
| `default` / `std` | `[lib]` |
| `default-features = false` (`no_std + alloc`, bhava's choice) | `[lib]`. Cyrius has no std split, and the bundle lists only the stdlib modules it uses |
| `full` | `[lib]` |
| `logging`, `hisab`, `pramana` (deprecated no-ops since 1.1.0) | not carried: they did nothing. pramana (now Cyrius) is a 2.x candidate for statistics (§9) |

### 3.3 API changes in the Cyrius version (ADR 005, starting list)

| # | Rust 1.1.0 | Cyrius 2.0.0 | Golden comparison |
|---|---|---|---|
| 1 | `SanghaError` variants with `String` payloads | `SNG_ERR_*` codes (append-only) and an error record; `sng_error_name`, `sng_error_message` (P13) | code and message, class A |
| 2 | `Option<T>` returns and fields | per family: an index or −1 (`condorcet_winner`, `VoteResult.winner`); a found-flag plus out-pointer (`get_trust`, `shortest_path`); `SNG_STRATEGY_NONE` | presence class A, value per its class |
| 3 | `Vec<…>` results | caller buffer `(out, cap)` plus count when the length is known (`SNG_ERR_BUFFER_TOO_SMALL`); otherwise a freelist-owned handle with `_drop` | element-wise |
| 4 | types that own `Vec`s (`SocialNetwork`, `TrustNetwork`, `CoalitionGame`, `CoalitionStructure`, `RankedBallot`, `VoteResult`, `PublicGoodsOutcome`, `ShapleyValues`) | freelist-owned handles: `sng_<type>_new(&out, …)` → code, accessors, `sng_<type>_drop` | fields per class |
| 5 | `usize` parameters (counts, indices, rounds, sizes) | i64; negative values and values ≥ 2⁶³ are refused with `SNG_ERR_*` (pramana ADR 007 row 18) | code, class A |
| 6 | `SocialNetwork::new`, `TrustNetwork::new` panic on allocation failure; the other constructors are infallible | every allocating constructor returns a code | class A |
| 7 | generic `FnMut` strategies | function pointer + context | IPD histories, class T |
| 8 | `powi(δ, n)` (`__powidf2`; libm `pow` under `no_std`) | the correctly rounded `pow` (P4) | class C against the accurate value |
| 9 | TrimmedMean's summation order (unspecified) | ascending total order (P12a) | class B |
| 10 | the sign of `f64::max`/`min` on ±0 (unspecified) | IEEE 754-2019 `maximum`/`minimum` (P12b) | zero sign enforced |
| 11 | tuple and fixed-array fields (`[[(f64, f64); 2]; 2]`, `(usize, f64)`) | consecutive fields in row-major order (rasayan ADR 0002 row 14) | per field |
| 12 | `#[derive(PartialEq)]` | `sng_<type>_eq` for the handle types (row 4); plain structs compare field by field | class A |
| 13 | `#[derive(Debug)]` (`{:?}` text) | **proposed not carried**: JSON is the stable form. pramana carried Debug (its D12) after finding it late, so decide at acceptance | — |

### 3.4 Not carried

Rust mechanics only:
- `#[inline]`;
- `#[must_use]` (becomes `#must_use`, plus `#pure` where it applies);
- `#[non_exhaustive]` (becomes append-only enum values);
- `Clone`/`Copy` derives (become struct copies);
- `no_std` with `extern crate alloc` and the libm shim (become P4);
- `#![forbid(unsafe_code)]`;
- lifetimes and generics over slices.

Nothing observable is dropped beyond §3.3 row 13.

---

## 4. M0: prep, then initialize with `cyrius port`

0. **Freeze the spec.** *Maintainer: git only.*
   - `1.1.0` is already tagged (`24976de`). Publishing to crates.io keeps bhava building until it ports.
   - Re-run `./scripts/bench-history.sh` at the tag **on a quiet machine**. The record's last point (`cd60991-dirty`)
     caught a load spike on five rows (influence, group, collective). That run becomes the Rust column of
     `docs/benchmarks-rust-v-cyrius.md`, a frozen record, since no Rust runs afterwards.
     *As run (2026-12-02):* the shared machine had no quiet window. The rerun at `3cfbb35` (code identical to the tag)
     came out clean where the old run was loaded, but load rose to 8.4 over its last groups (contagion, trust). The
     Rust column is therefore the per-row minimum of the two full runs, with the provenance in that file.
   - Check crates.io reverse dependencies (kiran, joshua) and record them in the header table.
   - Record the spec's environment (rustc 1.100.0, x86_64) for history only: no golden value depends on it (P3).
1. **Back up, then scaffold.**
   - Copy `CLAUDE.md`, `docs/development/roadmap.md` and this plan aside first. `cyrius port` overwrites `CLAUDE.md` and
     the roadmap, pins `version = "0.1.0"` and leaves `bench` out of `[test] stdlib`. The dry run on a scratch copy of
     sangha mentioned none of this **[P]** (issue `cyrius-port-clobbers-project-docs-and-omits-bench`).
   - Remove `target/` (cargo's build output, untracked): the scaffold moves it silently.
   - Run `cyrius port --dry-run .`, then `cyrius port .`. It moves the Rust tree into `rust-old/`. A rehearsal on a
     scratch copy (2026-12-02) showed it also moves `Makefile`, `deny.toml`, `codecov.yml`, `rust-toolchain.toml`,
     `benchmarks.md` and `bench-history.csv`. It writes `docs/adr/README.md` and `template.md` over existing ones, and
     its stubs need doc comments and `bench` in `[test] stdlib` before `cyrius audit` passes.
   - Move by hand into `rust-old/`: `scripts/bench-history.sh`, `benchmarks.md`, `bench-history.csv`,
     `docs/architecture/overview.md`, `Makefile`, `deny.toml`, `codecov.yml`, `rust-toolchain.toml` and the Rust
     workflows (`rust-old/.github/workflows/`). Add `rust-old/LINES_OF_SOURCE.txt`.
   - `rust-old/` is text from here on.
2. **Repair and write the process documents.**
   - Restore the backed-up files.
   - Rewrite `CLAUDE.md` for Cyrius from rasayan's: the cleanliness check, warning-free `cyrius test`, f64 hygiene, no
     aborts in `src/`, P6 names, the oracle commands, `python3 -I -B`, lines ≤ 120 characters, and no git operations of
     any kind, including stash.
   - Add `docs/development/state.md`. Set `VERSION` back to 1.1.0 until M7.
   - Write ADRs 004 (the accepted P-set and the method), 005 (divergences, §3.3), 006 (correct rounding, P4), 007
     (JSON, P7) and 008 (adjacency, pool and ownership; P8, P9).
   - CI gets two jobs: `build-and-test` and `reference` (`apt install libmpfr6`; `gen.py --check`, `validate.py`,
     `mpfr_ref.py --check`). **No Rust job, not even before the tag.** `release.yml` needs `ci`.
3. **`cyrius.cyml`.**
   - `version = "${file:VERSION}"`, `cyrius = "6.7.18"`.
   - `[deps] stdlib = [...]` lists every module the code calls. An unlisted one resolves silently from the toolchain.
   - `[lib]` lists the modules in dependency order; no `src/` file includes another.
   - `[test] stdlib = ["assert", "bench"]`. No external dependencies.
4. **Math check** (probe 1). Compare Python's model with Cyrius on three targets:
   - the `Lcg` (10⁶ words × 5 seeds as FNV digests);
   - `(s >> 33) % n` and the logical shifts;
   - `f64_from` above 2⁵³;
   - `f64_to` on NaN and ±∞;
   - `_sng_min`/`_sng_max`/`_sng_clamp` on NaN and ±0;
   - total-order keys;
   - the −0.0-seeded sum;
   - `midpoint`'s branches.
5. **Oracle tooling** (`scripts/oracle/`, §5.1). `golden.py` is rasayan's format-1 codec, renamed. Add `mpfr.py`, then
   `gen.py` with one emitter per module, the independent `validate.py`, `exact.py` and `cr_verify.py`. Python 3 stdlib
   plus `libmpfr.so.6` only, always run with `-I -B`.
   *As built (part 2a):* `golden.py`, `mpfr.py`, `rustsrc.py`, `gen.py` (modules `constants`, `lcg`, `math`) and
   `validate.py`. `exact.py` and `cr_verify.py` move to M1, where the first module rows and the vendored
   primitives give them something to measure. *As built (M1):* `cr_verify.py` and `crmath_tables.py` in part 2b,
   `exact.py` in part 2c.
6. **Generated constants** (`src/constants.cyr`). Generate them from the Rust text, with a proof that every
   `const`/`static` is covered:
   - `DUNBAR_LAYERS` and `MAX_PLAYERS`;
   - the tolerances (`1e-9`, `1e-10`, `1e-6`) as positional decimals;
   - the LCG constants and seed 42;
   - the prisoner's dilemma payoffs and the private thresholds (`SMALL_NEIGHBORHOOD` = 16, the 64-neighbour mask
     limit).

   *As built (part 2b):* `gen.py` writes `src/constants.cyr`. It holds the 8 `const` items and 10 inline literals,
   each read from a pinned snippet that must occur exactly once. Every exponent-notation float literal in the
   library code is pinned; the scan found 4 (`1e-9` twice, `1e-15`, `1e-6`), two more than this list named. Two
   completeness proofs back it, one per Python model. `validate.py` reads the file back under its own name table, and
   the harness replays every value.
7. **Parity harness.** Copy `tests/parity.tcyr`, `tests/parity_core.cyr` and `tests/ulp.cyr` from rasayan.
   - Each row ends ok, FAILED, measured, accepted or pending; the exit code is the number of failing modules.
   - Class T is compared bit-exact, and every float class enforces the zero's sign.

   *As built (part 2b):* `ulp.cyr` is unchanged and `parity_core.cyr` changes only in its header and summary line;
   rasayan's corrected-oracle path stays inert (validate.py refuses a `.cr.tsv` file). `parity.tcyr` answers the
   `constants` rows and the IEEE-builtin `math` rows; everything else is pending until M1.
8. **Baselines** on x86_64 ELF, x86_64 PE (wine) and aarch64 (qemu).
   - Run one target at a time and check for the summary line: wine truncates output under load and still exits 0.
   - `scripts/gates.sh` (rasayan's six stages: reference, build, tests on every target, hygiene, probes, bookkeeping)
     runs every gate this way, with logs under `build/gates/`.
9. **Probes** (`scripts/probes/`, written up in `docs/development/port-parity.md`):
   1. the math check (step 4);
   2. the adjacency representation (P8): build BA(10⁴, 3) and WS(10⁴, 10) both ways, time `add_edge` and BFS, and
      soak 10⁶ build/drop cycles for zero heap growth;
   3. fallible allocation and checked sizes: 2²⁰-entry games, n² Condorcet matrices, `2·m·n` stubs at the overflow
      edge, all returning codes, with `fail_after_n_allocs`;
   4. sort and select: pramana's `src/sort.cyr` against Python's `sorted` on 10⁶ values with ±0, plus its cost;
   5. the `u128` accumulator and its exact conversion to f64 (or pramana's `PmnU128`);
   6. strategies as function pointer + context for the IPD;
   7. JSON byte identity with serde_json on sangha's shapes: tuples, nested fixed arrays, `Option`, unit enums, the
      `Opinion` newtype, the externally tagged `SanghaError`, `Vec<Vec<(usize, f64)>>`; and bayan reading exponents;
   8. the error record and message rendering (P13), including Rust's f64 Display;
   9. out-pointer and multi-return results, against the small-struct `Result` issue;
   10. f64 hygiene on this toolchain (rasayan probe 12);
   11. the manifest and `dist/sangha.cyr`, linked beside pramana's and rasayan's bundles: no duplicate names;
   12. the scratch pool soak: 10⁶ calls of betweenness, `average_path_length`, Shapley and power iteration with zero
       heap growth. It moves to the milestone that ports each.

   *As built (part 3a):* probes 2–5 run in `scripts/probes/run.sh` on all three targets (`port-parity.md` §3).
   - Probe 2 chose per-node arrays (ADR-008 amended).
   - Probe 3 proved the checked sizes and the counted, fault-injectable allocator.
   - Probe 4 replaced pramana's stable sort with a total-order sort of sangha's own.
   - Probe 5 is the two-word u128 sum and conversion.
   - Probe 2's soak (10⁵ cycles) stands in for item 12's pattern until the algorithms exist.

   *As built (part 3b):* probes 6, 8, 9, 10 and 11 (`port-parity.md` §5).
   - Probe 6: strategies as function pointer + context, 216 games identical.
   - Probe 8: the error record and its messages; ADR-005 amended, so the detail goes through an optional trailing
     `err` out-pointer.
   - Probe 9: the result shapes; ADR-005 amended.
   - Probe 10: f64 hygiene at the pin.
   - Probe 11: the names scan and the bundle.

   `src/fmtf.cyr` was vendored for probe 8 by `scripts/vendor_fmtf.py`: impetus's at its pinned hash, proved
   identical to rasayan's copy.

   *As built (part 3c):* probe 7 covers sangha's 26 serde types, read from the Rust text. Its documents are
   written byte-identical to serde_json and read back exactly with bayan, after a pre-pass for bayan's integer gaps
   (§8 L7). Step 10's drafts are in `docs/development/issues/` (§8).
10. **File gaps upstream** found by the probes (§8). Draft them in `docs/development/issues/` for the maintainer to file.

**M0 gate:**
- `cyrius build` and `cyrius bench` run;
- the harness runs on 0 modules with no warnings;
- `lint`, `fmt --check` and `audit` are clean;
- every reference-side check passes in CI's `reference` job.

---

## 5. Oracles and parity policy

### 5.1 How a golden value is made

- **Inputs:**
  - edges: ±0, subnormals, the caps, NaN/±∞ for the guards, both sides of every branch;
  - every 1.1.0 test case;
  - seeded grids from a documented Python generator (rasayan's xorshift64*);
  - bhava's call shapes.
- **Outputs (`gen.py`):** a Python transcription of `rust-old/src`, in the source's operation order.
  - Binary64 `+ − × ÷` (each correctly rounded).
  - MPFR at 53 bits, round-to-nearest, for `exp`, `ln`, `expm1`, `log1p` and `pow`, through `mpfr.py`'s ctypes
    binding.
  - Python integers mod 2⁶⁴ for the `Lcg` and all counting.
  - Known model traps (kimiya's handoff): `Fraction` loses a zero's sign, Python's division by zero raises, and
    subnormal results can double-round.
- **Second model (`validate.py`):** written separately. It has its own reader of the Rust text (comments and
  everything after `#[cfg(test)]` stripped; pinned source snippets checked before use) and its own MPFR binding. It
  recomputes every row. In kimiya's loop, the main session writes this model while an agent implements the module;
  all but one of the disagreements that loop found were mistakes in the model, not the port. Two independent readings
  that agree at 0 ulp are the proof.
- **Accuracy report (`exact.py`):** the mathematically exact answer for every float row: `fractions` where the path is
  rational, MPFR at 256 bits otherwise. It records each row's distance in ulps.
  - The per-function maximum goes in `port-parity.md`, never as a gate.
  - A large distance is a finding for 2.1.x, not a reason to change the port.
  - *As built (M1 part 2c):* each function's model is its mathematical definition (1.1.0's docs, IEEE 754), never its
    operation order. The report is generated into `docs/development/accuracy-report.md`, and the per-function
    maxima are there; `port-parity.md` §10 quotes the first reading. `--check` gates only that the report is
    current and every float function has a model. `const` and `literal` rows are values, not computations, so they
    are not measured: validate.py checks each against the Rust text.
- **Format 1** (rasayan `golden.py`):
  - Rows are `fn ⇥ class ⇥ inputs ⇥ outputs ⇥ note` under a five-line header.
  - The header carries the reference statement (MPFR version; "functional spec: … read as text").
  - Tokens: `f:<16 hex>` (IEEE bits), `i:<dec>`, `e:Enum.Variant`, `s:<percent-encoded>`, `n:`, `E:Variant`,
    `v:<len>` followed by its elements.
- **The corpus is committed** (P3) with a 20 MB budget. `gen.py --check` regenerates it in memory, byte for byte.

### 5.2 Classes

| Class | Tolerance | sangha examples |
|---|---|---|
| **A, exact** | bit-identical; equal integers, codes and bytes | `Lcg` streams and seeded networks; degrees, edge counts, distributions, BFS distances and paths; Nash lists; plurality, Borda and Condorcet results; `majority_rule`, `folk_theorem_threshold`, `has_consensus`, `emotional_convergence`; stability status; merge/split; auction winners; error codes and messages; JSON documents; constants; power-iteration counts |
| **B, arithmetic** | ≤ 2 ulp, expected 0 | `+ − × ÷ √` only: density, average degree, clustering, `average_path_length`, betweenness; Gini, Lorenz; wisdom (Mean, Median, TrimmedMean); echo chamber, Deffuant; logistic, SIR, SIS, R₀, herd immunity, endemic equilibrium; social proof, Bass; groupthink, collective intelligence; public goods, free rider, social optimum, efficiency; auction prices; the commons; Shapley, coalition value, core tolerance; reputation, betrayal, trust propagation; Hatfield, mood; the power-iteration estimate |
| **C, transcendental** | **0 ulp** against the accurate value: correctly rounded primitives on both sides | `jury_theorem`, `social_loafing`, `conformity_threshold` (its boolean is A, its pressure term C), `trust_decay`, `repeated_game_discount` (all three branches) |
| **D, iterative** | relative ≤ 1e-12 | only where an ADR names a path that cannot be transcribed bit for bit; none planned (P11) |
| **T, trajectory** | the full state at every frame, bit for bit | `sir_trajectory`; multi-step Deffuant, Hatfield, mood and SIS scripts; IPD histories |

- **A zero carries the reference's sign** in every class (P12).
- **Never widen a class to make a row pass.** A failure is a port defect, an upstream defect (file it) or a spec defect
  (do it right, with an ADR 005 row; P2).
- **Reference-value tests travel with the code:**
  - networks: lattice clustering 0.5, the square's betweenness 1/6, unchanged by a parallel edge; Barabási-Albert with
    `m = 1` is a tree; the Watts-Strogatz rewiring rate at β = 0.3;
  - games: the glove game's Shapley values and core; the tragedy's Nash point as a best response, and the social
    optimum's welfare of 8,100; prisoner's dilemma Nash = (Defect, Defect);
  - epidemics and voting: herd immunity 2/3 at R₀ = 3; a Condorcet cycle gives no winner; the jury probability rises
    with size;
  - signed trust: brute-force walk enumeration over 200 random graphs.
- **Test branch points on both sides:**
  - `SMALL_NEIGHBORHOOD` (16) and the 64-neighbour mask;
  - `MAX_PLAYERS` (20);
  - trim `n / 10` (n = 9, 10, 19, 20);
  - the discount's 0.5 switch, `δ = 1`, and rounds at `i32::MAX ± 1`;
  - the power iteration's convergence test and its shifted retry;
  - `clamp01`'s NaN;
  - the 10 % loafing floor;
  - the core tolerance's three maxima;
  - every guard on NaN, ±∞, ±0 and negatives.

---

## 6. Milestones

**Every part ends with these gates:**
- `cyrius build`;
- `cyrius test` and `test --bounds` with no warnings;
- the full corpus on ELF, PE and aarch64 via `scripts/gates.sh`;
- `cyrius bench`, recorded against the Rust record;
- `vet`, `lint`, `fmt --check`, `doc --check` and `audit`;
- `coverage --exec` ≥ 80 %;
- `fuzz --poison --bounds` on every reader of untrusted input (the JSON decoders, adjacency built from caller data);
- `distlib --all` and `--check`; `deps --locked`;
- **surface parity**: every Rust `pub fn` has a counterpart (`surface_parity.py`);
- the Rust-test ledger: tests carry `# rust <file>: <test>` markers (`rust_test_ledger.py --check`);
- the part's range-edge sweep (P5) and JSON codecs;
- CHANGELOG, `state.md` and §10 below.

| Milestone | Modules | Key work | Golden grid (minimum) |
|---|---|---|---|
| **M1 Foundation** (parts: errors; math + primitives (2a–2c); JSON writers (3a); the pool and the JSON readers (3b); adjacency + sort (4)) | error, math, crmath, fmtf/json, adjacency, pool, sort, constants | `SNG_ERR_*` and the error record; the validators with 1.1.0's checks and messages; `sng_error_message`; the Rust-semantics helpers; the `Lcg`; `mean`; the vendored primitives with `cr_verify.py` at sangha's argument ranges; JSON writers and readers with the pre-pass; P8's adjacency and P9's pool and ownership | every validator over NaN, ±∞, ±0, negatives and edges; `Lcg` streams; primitives on dense sweeps; every JSON shape (probe 7) |
| **M2 Scalar models** (M2a population, influence, group; M2b opinion, inequality, game_theory) | 6 small modules | SIR steps, logistic growth, R₀, herd immunity and `sir_trajectory` (class T); Bass; conformity (C); loafing (C); groupthink; the `Opinion` newtype and its reader; Deffuant; echo chamber; Gini and Lorenz on the sort stand-in; `PayoffMatrix`, Nash, the IPD with pointer strategies | grids and edges per function; bhava's influence and group shapes; trajectories at several `dt` |
| **M3 Social networks** (M3a the type, reader, degree, density and distribution; M3b the generators; M3c clustering, BFS, paths and betweenness) | network | the adjacency in insertion order; the validated reader; Watts-Strogatz and Barabási-Albert class A; clustering's two paths; BFS with the unreached sentinel; the `u128` sum; Brandes skipping parallel edges | 1.1.0's three fingerprints; WS at β ∈ {0, 0.1, 0.3, 1}; BA `m = 1` trees; n up to 10⁴; malformed networks; parallel edges and self-loops; bhava's shapes; probe 12's soak |
| **M4 Collective choice & coordination** (M4a collective, M4b coordination) | collective, coordination | ballots and `VoteResult` handles; plurality, Borda, Condorcet (flat n² matrix); wisdom (selection, P12a); jury (C); public goods; auctions; the commons (1.1.0 payoff); the discount (C, three branches); the folk theorem | ties; Condorcet cycles; n = 1; δ near 1 and both sides of the 0.5 switch; bhava's three wisdom shapes |
| **M5 Coalitions & trust** (M5a coalition, M5b trust) | coalition, trust | `CoalitionGame` (2ⁿ, cap 20), the Shapley recurrence, core stability with the scaled tolerance, merge and split; `TrustNetwork` upsert and reader, decay (C), betrayal, reputation, signed propagation with layer dedup | a permutation brute force (n ≤ 8) in the model; the glove game; n = 20 timing; 200 random signed graphs; the layer-width bound; bhava's Shapley shape |
| **M6 Contagion** (parts: steps and convergence; the threshold) | contagion | Hatfield (single pass), SIS, mood, convergence; power iteration with the shifted fallback and iteration counts | directed periodic matrices, the 3-cycle, star and ring spectra, a zero radius, negative weights refused; class T runs; bhava's five contagion shapes |
| **M7 Release 2.0.0** | all | the ledger at 426 of 426; surface parity at 98 of 98; `docs/benchmarks-rust-v-cyrius.md` (39 twins, `\| Benchmark \| Rust 1.1.0 \| Cyrius 2.0.0 \| Cyrius / Rust \|`); the example as `docs/examples/basic.cyr` plus a gated `basic.expected` written by `gen.py`; `docs/guides/migration-2.0.md` for bhava (§3.3, P6 names); README and getting-started; `VERSION` 2.0.0; the CHANGELOG's 2.0.0 section | the full corpus green on ELF, PE and aarch64 |

**Order:** M1 → M7.
- M2's small modules exercise the harness on classes A, B, C and T before the large ones.
- M3 brings the adjacency, the RNG and the pool's first heavy user.
- M6 comes last because its tests and benches build their inputs with M3's generators.
- M4 and M5 don't depend on M3 and could swap.
- Each part is about one module or one family of functions, per CLAUDE.md's task sizing.

---

## 7. Rust → Cyrius mapping

### 7.1 Math

| Rust | Call sites | Cyrius | Class |
|---|---|---|---|
| `ln` (std `f64::ln`; libm `log` under `no_std`) | 4: `jury_theorem` (`Σ ln i`, `ln p`, `ln(1 − p)`), `social_loafing` | `_sng_cr_ln` | C |
| `exp` | 3: `jury_theorem` (per term), `conformity_threshold`, `trust_decay` | `_sng_cr_exp` | C |
| `exp_m1` | 1: `repeated_game_discount` | `_sng_cr_expm1` | C |
| `ln_1p` | 1: `repeated_game_discount` | `_sng_cr_log1p` | C |
| `powi` | 1: `repeated_game_discount` (`δⁿ`, n ≤ i32::MAX) | `_sng_cr_pow(δ, n)` (P4, ADR 005 row 8) | C |
| `sqrt` (libm `sqrt` under `no_std`) | 3: `contagion_threshold` (`1/√n` twice, the norm) | builtin `f64_sqrt` (IEEE) | B |
| `f64::midpoint` | 1: the Median | `_sng_midpoint`, Rust 1.100's branches transcribed | B |
| `min` / `max` / `clamp`, `clamp01`, `fold(…, f64::max)` | 4 / 15 (3 on `usize`) / 11, 2, 3 | `_sng_min` / `_sng_max` / `_sng_clamp` (Rust NaN rules, P12b zeros) | A |
| `is_finite` | 8, plus the validators | `_sng_is_finite` (bit test) | A |
| `abs` | 12 | builtin `f64_abs` | A |
| `total_cmp` sort and select; `sort_unstable` on `usize` | 1 + 3; 2 | the sort stand-in (§1.2 row 8) | A |
| `as f64` from counts | 36 | `f64_from` (round to nearest even) | A |
| `wrapping_mul` / `wrapping_add`, `>> 11`, `>> 33` | the `Lcg` | native `*`, `+`, `>>` | A |
| `try_reserve_exact`, sizes | 4, plus the checked products | `fl_alloc` returning 0 → `SNG_ERR_OUT_OF_MEMORY`; `_sng_mul_ok` | A |

### 7.2 Libraries

| Rust | Cyrius |
|---|---|
| `serde` + `serde_json` | hand-written codecs: bayan value tree plus the pre-pass (read); `str_builder` plus vendored fmtf (write) (P7) |
| `thiserror` | `SNG_ERR_*`, `sng_error_name`/`_message` (P13) |
| `libm` (the `no_std` shim) | vendored correctly rounded primitives (P4) |
| `criterion` | `cyrius bench` `.bcyr`, every Rust benchmark twinned |
| `serde_json` in tests | JSON rows in the corpus |

### 7.3 Types and idioms

| Rust | Cyrius |
|---|---|
| plain-data structs (`SirState`, `SisState`, `EmotionalState`, `HatfieldConfig`, `PublicGoodsGame`, `TragedyOfCommons`, `AuctionResult`, `ReputationScore`, `TrustRelation`, `NashEquilibrium`, `PayoffMatrix`) | `Sng<Type>` structs with typed f64 fields; `sng_<type>_new(&out, …)` → code |
| types that own `Vec`s | freelist-owned handles with `_drop` (ADR 005 row 4) |
| `Opinion(f64)` newtype | an f64 plus a validating reader (a bare JSON number) |
| `[[(f64, f64); 2]; 2]` | eight consecutive f64 fields, row-major |
| `(f64, f64)` returns | declared multi-return `: (f64, f64)` |
| `&[T]` slices | `(ptr, len)` pairs |
| `Vec<Vec<(usize, f64)>>` | `SngAdjacency` (P8) |
| `usize` | i64 (ADR 005 row 5) |
| `u64` seed | an i64 bit pattern |
| `u128` accumulator | a `u128` local (probe 5) |
| `Option`, `Result` | ADR 005 rows 1–2 |
| generic `FnMut` | function pointer + context |
| `#[must_use]`, `#[inline]` | `#must_use`, `#pure`; inlining is the compiler's (never put an attribute before a `var`) |

---

## 8. Upstream (file at M0, then as found)

A ledger, as pramana keeps one (§10 there, ADR 008). Each stand-in carries an `UPSTREAM(Ln)` note in the source once it
lands in `src/` (from M1), and converts when the library ships, with its parity rows re-run.
`scripts/upstream_ledger.py --check` joins the gates at M1, with the first note. The drafts are in
[`issues/`](issues/README.md) (M0 step 10, 2026-12-02), a closed row's in its `archived/`. sangha's were not filed: the
maintainer files them. Every one that is closed was fixed upstream from a sibling's report of the same gap.

A row closes when the toolchain pin carries the fix its request cell names. Ten closed in 2.0.3 (2026-12-24, cyrius
6.7.24, with ganita 1.5.1 and bayan 1.11.7); L5 and L6 are open.

| # | Status | Stand-in | Gap | Upstream request | Converts to | Parity rows to re-run |
|---|---|---|---|---|---|---|
| L1 | closed | `src/crmath.cyr` and `src/crmath_data.cyr`, vendored from pramana; removed in 2.0.3 | no shared correctly rounded `exp`, `ln`, `expm1`, `log1p`, `pow` | ganita: addendum to `2026-11-09-correctly-rounded-exp-sin-cos-hypot`, fixed in ganita 1.3.0 | converted: `ganita_f64_{exp,ln,expm1,log1p,pow}_cr`, behind `_sng_exp` … `_sng_powi` | `math` class C, every class-C module row |
| L2 | closed | `src/math.cyr`'s `_sng_min` / `_sng_max` / `_sng_clamp`, kept as sangha's own rule (ADR-005 row 10) | `f64_min`/`f64_max` dropped NaN only as the first operand; of ±0 they return the second, which Rust allows | cyrius: addendum to `2026-11-11-f64-min-max-drop-nan-only-as-first-operand`, fixed in cyrius 6.7.21 | nothing to convert: the stdlib's now agree with Rust, and sangha's fix the zero's sign as well | `math` max/min/clamp |
| L3 | closed | `src/sort.cyr`, kept on its merits (ADR-008's 2.0.3 amendment) | no slice sort or select by total order | cyrius: addendum to `2026-11-11-no-stable-sort`, fixed in cyrius 6.7.21 | nothing to convert: `f64_sort_stable` needs n words of scratch, and is slower from 80 elements up | inequality, collective (median, trimmed mean), network (clustering) |
| L4 | closed | `src/json.cyr`'s document-size guard, removed in 2.0.3; `src/adjacency.cyr`'s lists and `src/pool.cyr`'s counted freelist and pool, kept as sangha's design (ADR-008) | `vec` verbs aborted (`vec_push_a` past `VEC_CAP_MAX` too, which a long JSON array or object reaches through bayan); no `vec_free`; growth kept the old buffer | cyrius: addendum to `2026-11-11-vec-keeps-outgrown-buffer-and-aborts`, fixed in cyrius 6.7.21 | converted: bayan refuses such an array or object itself, as out of memory | network, trust, contagion soaks |
| L5 | open | `src/pool.cyr`'s `_sng_sz_add` / `_sng_sz_mul` (M1 part 3b; probe 3) | `+?` `-?` `*?` exit the process; nothing reports overflow | cyrius: new, `2026-12-02-no-checked-arithmetic-that-reports-overflow` | the stdlib's checked forms | the allocation-failure tests |
| L6 | open | `src/math.cyr`'s `_sng_u128_add` and `_sng_u128_f64` (M3c part 1; probe 5); its `_sng_usize_f64` (M3a) went in 2.0.3 | no u128 → f64 (a u64 ≥ 2⁶³ converts by `f64_from_u64` since cyrius 6.7.21) | cyrius: new, `2026-12-02-no-u128-to-f64-conversion` | `f64_from_u128` | network `average_path_length` |
| L7 | closed | `src/json.cyr`'s pre-pass, `_sng_json_lift`; removed in 2.0.3 | bayan read integer `-0` as +0, refused integers of magnitude ≥ 2⁶³, and accepted a raw control byte in a string | bayan: addendum to `2026-11-09-json-integer-above-i64-max-refuses-the-document`, fixed in bayan 1.11.2 | converted: bayan's tree, with its `JTAG_UINT` | every JSON read row |
| L8 | closed | CLAUDE.md's rule (bind a struct call to a local before a field store), no longer needed | the field-store miscompile (probe 9) | cyrius: addendum to `2026-11-09-field-store-of-struct-call-copies-a-field-argument`, fixed in cyrius 6.7.19 | the fix; probe 9 gates it | the step functions' rows |
| L9 | closed | M0 step 1's backup-and-restore (done) | `cyrius port` overwrote docs, including `docs/adr/README.md` | cyrius: addendum to `2026-11-08-cyrius-port-clobbers-project-docs-and-omits-bench`, fixed in cyrius 6.7.20 | nothing to convert (one-time) | — |
| L10 | closed | `src/json.cyr`'s `_sng_json_w_reserve`, which wrote the builder's fields itself; now the stdlib's own grow, through the builder's own Allocator | `str_builder_putc` and `str_builder_add_json_str` ended the process on a failed grow and had no non-aborting form; a grow never freed the outgrown buffer | cyrius: addendum to `2026-11-13-str-builder-grow-never-frees-the-outgrown-buffer`, fixed in cyrius 6.7.21 | converted: the `_a` forms | every `json` write row |
| L11 | closed | `src/json.cyr`'s `_sng_json_big_exp`; removed in 2.0.3 | the stdlib's number parser under bayan dropped exponent digits past six significant ones: `0.` + 999,700 zeros + `1e1000000` (exactly 1e299) read as 0.0 | cyrius: addendum to `2026-11-17-f64-parse-drops-exponent-digits-past-six`, fixed in cyrius 6.7.20 | converted: the stdlib's parser | `json::read_f64`, every JSON read row |
| L12 | closed | `src/pool.cyr`'s `_sng_copy_words` and `_sng_move_words`; removed in 2.0.3 | `memcpy` moved one byte per iteration: 8,000 B took 27.8 µs, against 3.5 µs a word at a time | cyrius: addendum to `2026-11-02-memcpy-memset-byte-loops-dominate-frame-copies`, fixed in cyrius 6.7.19 | converted: `memcpy` and `memmove` | `gini_coefficient`, `lorenz_curve` |

Not in the ledger, since sangha has no stand-in for them:
- exponent literals: the constants are generated positionally (§4 step 6);
- `#derive` shapes: the codecs are hand-written by decision (ADR-007);
- a scoped allocator: the pool and freelist cover it (ADR-008).

2026-12-09 (2.0.2): two requests were resolved upstream after 2.0.1 and moved to their repos' `archived/` folders:
L1's in ganita 1.3.0 and L7's in bayan 1.11.2. `scripts/upstream_ledger.py` now reports an archived original as
resolved upstream, where it failed before. Both rows stay open: the cyrius 6.7.18 stdlib that sangha is pinned to
carries ganita 1.2.15 and bayan 1.11.1, so each stand-in converts at the toolchain update that moves the pin, with
its parity rows re-run then.

2026-12-24 (2.0.3): that update came with cyrius 6.7.24. Every request sangha shared with a sibling is fixed in it, so
ten rows closed, each with its parity rows re-run on three targets ([`port-parity.md`](port-parity.md) §42).
`scripts/upstream_ledger.py` now holds each closed row's release against the pin, refuses an open row whose fix the
pin carries, and checks that the `issues/` index links every draft where it is. L5 and L6 are sangha's own two
requests, new when they were drafted, and still open: the checked operators of `lib/overflow.cyr` wrap, saturate or
exit, and no function converts a u128 to f64.

---

## 9. After 2.0.0

The [roadmap](roadmap.md) holds the post-port work, replanned at 2.0.1 (2026-12-03) into three lines.
- **2.0.x** changes no API and no value: 2.0.1, the P(-1) pass (done); retiring `rust-old/`, after carrying over the
  architecture overview and the bench baseline; bhava's move to 2.0 (done, at 2.0.2); the upstream conversions (§8:
  ten of twelve done, in 2.0.3); performance and docs.
- **2.1** takes the accuracy report's findings and 1.1.0's "Known model limitations", each as its own decision. It
  needs an ADR first: for the functions it changes, the exact answer replaces 1.1.0's operation order as the reference
  (ADR-004, P11), and the seeded generators stay bit-identical (P10). The model decisions: distrust propagation
  (Guha, Kumar, Raghavan & Tomkins 2004), `jury_theorem` for `p ≤ 0.5`, herd immunity clamped at 0 for R₀ < 1,
  β = 0 / γ = 0 as valid degenerate models, partition checks for `CoalitionStructure`, a parallel-edge policy.
- **2.2 onward** adds features: 1.x's open items (`betweenness_centrality_all`, Erdős–Rényi, community detection,
  now Leiden rather than Louvain; SEIR, the voter model, evolutionary games, approval and instant-runoff voting;
  directed and temporal networks, Schelling, Axelrod, power-law fitting, motifs) and the external research's (more
  centralities, mixed equilibria, Banzhaf, EigenTrust, Hegselmann–Krause, Theil and Atkinson, Latané's social impact,
  among others); pramana (now Cyrius) for statistics, in place of the retired Rust `pramana`/`hisab` features.

---

## 10. Tracking

| Milestone | Status | Golden rows | Reference tests | Benches | Notes |
|---|---|---|---|---|---|
| M0 Prep + scaffold | ✅ **done 2026-12-02** (`bash scripts/gates.sh` green end to end). **Part 3c**: probe 7 (1,040 documents of all 26 serde types written byte-identical to serde_json and read back exactly, 44 number texts read correctly rounded after a pre-pass for bayan's two integer gaps; `bayan` in `[deps] stdlib`); step 10 (2 new upstream drafts, 7 addenda, none filed; the §8 ledger). Next: M1. **Part 3b done 2026-12-02**: probes 6 (216 IPD games), 8 (1,646 lines: Display and error.rs's messages; the error detail goes through an optional `err` out-pointer, ADR-005 amended), 9 (Result payloads, the `(i64, f64, f64)` pair, constructors; the field-store miscompile reproduces), 10 (8 diagnostics at the pin) and 11 (39 names, no collision across 310 files; the bundle warning-free), all on three targets; `src/fmtf.cyr` vendored; `result` in `[deps] stdlib`; the gates 82 s, all green. Next: part 3c (probe 7, step 10). **Part 3a done 2026-12-02**: step 8, `scripts/gates.sh` (all steps exit 0, 80 s; six SKIPs, each naming its milestone) and the three-target baseline (one identical parity summary on ELF, `--bounds`, PE, aarch64); probes 2–5 green on three targets (per-node arrays chosen, ADR-008 amended; `freelist` in `[deps] stdlib`, 31 deps locked). Next: part 3b, probes 6–11 and step 10. **part 1 done 2026-12-02**: steps 0–2 and the base of step 3. Step 0: the Rust bench record (two full runs of the 1.1.0 code, per-row minimum), crates.io reverse dependencies (bhava 2.0.0 only). Step 1: `cyrius port` (rehearsed first on a scratch copy; `target/` removed), then the Rust scripts, overview, guides, workflows, README and CONTRIBUTING moved into `rust-old/` by hand. Step 2: CLAUDE.md for Cyrius, the roadmap and ADR index restored, ADRs 004–008, `state.md`, Cyrius CI. Step 3 (base): manifest, `lib/` vendored, `cyrius.lock`; build, test, bounds, bench, audit, `deps --locked` and vet clean. **Part 2a done 2026-12-02**: step 4, probe 1 (1,173 lines identical on ELF, aarch64, PE; the stdlib's `f64_max`/`f64_min` differ from Rust on NaN and ±0, so the port's helpers are needed); step 5's core, `scripts/oracle/` with two independent models in agreement and a CI reference job (`exact.py`, `cr_verify.py` move to M1). Next: part 2b, steps 6–7 | `constants` 18, `lcg` 262, `math` 24,518 (24,798; 3.0 MB) | — | Rust column final (39); Cyrius: the scaffold's no-op. **Part 2b done 2026-12-02**: step 6, `src/constants.cyr` generated (8 consts, 10 pinned literals, two completeness proofs); step 7, the harness (1,087 ok, 0 failed, 23,711 pending, the same on ELF, `--bounds`, aarch64 and PE; it fails as it should on a wrong constant and a flipped golden bit); gen.py now reads the spec under its argument. Next: part 3, steps 8–10 | §1.2's **[P]** rows were probed 2026-12-02 in a scratch directory; M0 step 9 re-runs them as `scripts/probes/` |
| M1 Foundation | ✅ **done 2026-12-02**. **Part 4**: `src/adjacency.cyr` (probe 2's per-node arrays: insertion order, `add_edge`'s pair all-or-nothing, find, update, `retain`, equality, clone; 101 refused allocations and a 10⁵ build/drop soak clean; ADR-008 amended) and `src/sort.cyr` (an in-place introsort and introselect on total-order keys; golden `sort` 764 rows, both models, ok on four targets; L3's note); 10⁶ doubles sorted in 129 ms (probe 4's stand-in 614 ms). Not in M1, by the third-instance rule: the struct and unit-variant JSON readers and the vector codecs, which come with M2's and M3's first types (probe 7 proved the shapes). **Part 3b done 2026-12-02**: `src/pool.cyr` (checked sizes, the counted allocator with fault injection, the eight-slot scratch pool, `try_filled_vec`; ADR-008 amended); `src/json.cyr`'s readers (the pre-pass, the arena-backed tree, the f64, usize, String and newtype-variant readers, `sng_error_from_json`; ADR-007 amended); 5,652 golden read rows in two models, ok on four targets with 2 accepted (ADR-005 row 5); error.rs's last 2 tests; the fuzz harness; ledger L11 new, L4, L5 and L7 pointed at `src/`; part 3a's write benchmarks re-measured (3.0 µs, not 7.1). Next: part 4. **Part 3a done 2026-12-02**: `src/json.cyr`'s writers on the caller's `str_builder` with reservations (L10, a cyrius addendum drafted), `sng_error_to_json` (Cyrius-only codes refused; ADR-005 and ADR-007 amended), error form 7 (a counted text); golden `json` 5,649 rows, both models in agreement, byte-identical on four targets; `tests/json.tcyr`; 2 benchmarks. Part 3 split by dependency: the readers need the pool, which moves from part 4 to part 3b. Next: part 3b. **Part 2c done 2026-12-02**: `scripts/oracle/exact.py` and `docs/development/accuracy-report.md`: 24,503 float outputs of 16 functions against their exact answers, 24,438 correctly rounded, the 65 others 1.1.0's `sum` and `mean` (roadmap, 2.1.x); in the gates and CI (distances not gated). Next: part 3, JSON. **Part 2b done 2026-12-02**: `src/crmath.cyr` and `src/crmath_data.cyr`, pramana 2.0.1's correctly rounded `exp`, `expm1`, `ln`, `log1p`, `pow` at its tag (`scripts/vendor_crmath.py`: 44 functions, 32 tables, renamed `_sng_cr_*`; L1's note); math.rs's shims over them in `src/math.cyr`; the 16,835 class-C `math` rows at 0 ulp, so 26,523 ok and 0 pending on four targets; `scripts/oracle/crmath_tables.py` (32 of 32 items equal MPFR) and `scripts/oracle/cr_verify.py` (6,746,689 arguments per target, 0 mismatches, three targets) in the gates; math.rs's 3 remaining tests; 7 benchmarks. `exact.py` split off as part 2c. **Part 2a done 2026-12-02**: `src/math.cyr` (Rust's `max`/`min`/`clamp`/`total_cmp`/`midpoint` and the −0.0-seeded sum, `clamp01`, `mean`, `SngLcg`); `lcg` 262 and the `math` A/B rows ok on four targets (9,688 ok in all, 16,835 class-C rows pending for 2b); 122 `math::clamp01`/`math::mean` rows, both models in agreement; 4 of math.rs's 7 tests; `scripts/upstream_ledger.py` in the gates and CI (L2's note); 5 Cyrius-only benchmarks. Part 2 split in two by size (CLAUDE.md). Next: part 2b, the vendored primitives. **Part 1 done 2026-12-02**: `src/error.cyr` (codes, the `SngError` record, the validators, `sng_error_message` into a caller buffer with no allocation); golden `error` 1,603 rows, both Python models in agreement, 1,603 ok on ELF, `--bounds`, aarch64, PE; `[lib]` and `dist/sangha.cyr`; the test ledger, surface parity and coverage in the gates (147 s, green). Next: part 2, math and the primitives | `error` 1,603 (A); `lcg` 262 (A); `math` 24,640 (A, B; class C 16,835 at 0 ulp); `json` 11,301 (A; 2 accepted, ADR-005 row 5); `sort` 764 (A); all ok | 18 of 18 (error 11, math 7) | Cyrius-only: `Lcg` 5–9 ns per draw, `mean_1000` 2.6 µs, `clamp01` 13 ns; `exp` 46 ns (stdlib 16), `exp_m1` 52, `ln` 57 (stdlib 38), `ln_1p` 94, `powi` 133; JSON: an f64 written 3.0 µs and read 1.0 µs, an error document written 2.1 µs and read 1.9 µs; a pool claim 20 ns; 10⁶ doubles sorted 129 ms, their median selected 21 ms; a 10⁴-node BA-like adjacency built 4.1 ms | ADR-005 amended (which code a failed allocation gets) |
| M2 Scalar models | ✅ **done 2026-12-02. The milestone-end review**: the validation fast path (CLAUDE.md; the twins 5–53 % faster), null-pointer refusals in `sir_step`, `SirState::new` and `sng_error_message`, a no-heap-growth soak, the ten twins re-measured at load 1.4–2.7 (1.3–9.1× Rust). Next: M3. **M2b part 2**: `src/game_theory.cyr` (`SngStrategy` with `SNG_STRATEGY_NONE`, `SngPayoffMatrix`, `SngNashEquilibrium`, `find_nash_equilibria` into a caller array, the IPD with `fn(opponent_last, ctx)` strategies; ADR-005 rows 2, 3, 7, 11 amended), serde's tuples and fixed arrays (ADR-007 amended), golden `game_theory` 2,477 rows (A, T). **M2b part 1 done 2026-12-02**: `src/opinion.cyr` (`Opinion` as an f64, the first validating reader in serde_json's order: ADR-005 row 15, ADR-007 amended; Deffuant's `(code, f64, f64)`; the echo chamber; consensus) and `src/inequality.cyr` (Gini on a scratch copy; Lorenz sorted in the caller's buffer, ADR-008 amended); slices checked first (row 5 amended); the sort's run check; ledger L12 (`memcpy`); golden `opinion` 2,269 and `inequality` 844 rows. M2b split in two by size: game_theory (three serde types, the strategy callbacks) is part 2. Next: M2b part 2. **M2a done 2026-12-02. Part 2**: `src/influence.cyr` and `src/group.cyr` (6 functions, `TuckmanStage` with its JSON); error forms 8 and 9 (the negative-count refusal); the JSON unit-variant reader; golden `influence` 2,323 and `group` 1,200 rows. Next: M2b. **Part 1**: `src/population.cyr` (7 functions, `SirState` with its JSON), the JSON struct reader, ADR-005 row 14 (an ignored member's depth, repeated key or lone surrogate: bayan refuses what serde_json skips). M2a split in two by size. Next: part 2, influence and group | `population` 2,597 (B, T, A; 4 accepted, row 14); `influence` 2,323 (A, B); `group` 1,200 (A, B, C); `opinion` 2,269 (A, B); `inequality` 844 (B); `game_theory` 2,477 (A, T) | 109 of 109 unit + 5 integration | 10 twins at M2's review, load 1.4–2.7, 1.3–9.1× Rust: `sir_step` 51 ns, `logistic_growth` 22, `conformity_threshold` 65, `bass_diffusion` 27, `social_loafing` 73, `deffuant_interaction` 20, `echo_chamber_index_100` 739 ns, `gini_coefficient_100` 1.77 µs, `lorenz_curve_1000` 48.6 µs, `find_nash_equilibria` 28 ns | |
| M3 Social networks | ✅ **done 2026-12-03. The milestone-end review**: the first-block slab built and declined (12–18 % slower; the freelist maps every block over 4 KB: ADR-008 amended, a consumer note on cyrius's issue drafted), a soak of every path query, the eight twins re-measured together (2.5–4.3× Rust at load 3.0–3.6). Next: M4a. **M3c part 2**: betweenness (Brandes as 1.1.0 transcribes it, the predecessors one block sliced by in-bound entries, its overflow refused; ADR-005 amended), 109 rows at 0 ulp, network.rs's last 8 tests; the twin at 3.5× Rust; its accumulation within 4.5 ulp of exact (roadmap). Next: M3's milestone-end review (the first-block slab, every twin re-measured). **M3c part 1 done 2026-12-03**: clustering (1.1.0's two paths), `shortest_path` (a caller buffer, Ok(0) for `None`), `average_path_length` (u128 in two words, ledger L6's stand-ins in `src/math.cyr`); ADR-005 amended; 434 rows at 0 ulp, 20 tests and 2 integration; the review's inline pair tests, searches and u128 locals (−8 to −24 %); the average clustering's rounded sum on the roadmap. M3c split in two by size; part 2 is betweenness. **M3b done 2026-12-03**: the seeded generators (`sng_watts_strogatz_with_seed`, `sng_barabasi_albert_with_seed`, the unseeded forms), 1.1.0's networks for every seed and its three recorded fingerprints; sizes as usizes, the stub count through `mulh64` (ADR-005 amended); 397 rows, 19 tests; the review: plain allocation counters while single-threaded, lattice lists reserved once, the pushes and the `Lcg` step written out (WS(1000, 10) 493 → 291 µs; ADR-008 amended, a first-block slab left for M3's review). Next: M3c. **M3a done 2026-12-03**: `src/network.cyr`'s `SngSocialNetwork`, the first handle type (`node_count` and an `SngAdjacency` in place; `new`, `drop`, `edges`, `validate`, `add_edge`, `degree`, `average_degree`, `edge_count`, `eq`, `clone`), `density`, `degree_distribution` (a caller buffer, a null `out` asking the length), its JSON (the first validating struct reader: the value's end by its brackets, validation, then the trailing text; ADR-007 amended); the public adjacency (ADR-008 amended); a usize's bits for node indices and counts (unsigned compares and messages; error form 10; ADR-005 rows 3, 4, 5, 15 and null pointers amended). The review: in-place pushes (a 5,000-edge build 493 → 313 µs), a stepping `edge_count` (−14 %), the reader's arena sized to parse once (608 → 381 µs); a bayan addendum drafted. Next: M3b | `network` 3,892 (A, B; 6 accepted, rows 5 and 14); `error` +8 rows past 2⁶³ | 62 of 62 unit and 2 integration | eight twins at load 3.4–4.0, 2.5–4.2× Rust: `betweenness_centrality_50` 143 µs (40.5) at load 4; `watts_strogatz_1000_10` 275 µs (112), `barabasi_albert_100_3` 19.8 µs (6.66), `density_100` 748 ns (225), `clustering_coefficient` 156 ns (36.8), `average_clustering_ba_500` 310 µs (84.4), `shortest_path_100` 1.46 µs (532 ns), `average_path_length_50` 59.1 µs (14.5); Cyrius-only: a lattice built, JSON both ways, the distribution | ADR-005, 007, 008 amended |
| M4 Collective & coordination | ✅ **done 2026-12-03. The milestone-end review**: `jury_theorem`'s log-factorials up to 1,024 a generated table with 1.1.0's bits (`src/collective_data.cyr`; ADR-006 amended; 8.66 → 2.97 µs); the eleven twins together, 2.0–15× Rust. Next: M5a. **M4b part 2**: `SngTragedyOfCommons` (validated, its validating JSON), the round into a caller buffer written only on success, the two commons equilibria, `sng_repeated_game_discount` (C, 1.1.0's three branches), `sng_folk_theorem_threshold` (ADR-005, ADR-007 amended). **M4b part 1 done 2026-12-03**: `src/coordination.cyr`'s public goods game and auctions: `SngPublicGoodsGame` (validated, its validating JSON), `SngPublicGoodsOutcome` (owned payoffs, JSON), `SngAuctionType`, `SngAuctionResult` (JSON), the round, the two equilibria into a caller buffer, the auction, mechanism efficiency (ADR-005, ADR-007 amended); error form 12. M4b split in two: part 2 the commons, the discount (C, three branches) and the folk theorem. **M4a done 2026-12-03. Part 2**: `SngAggregationMethod` (JSON), `sng_wisdom_of_crowds` (the total-order keys of a pool copy selected, or sorted over the kept ranks only; P12a's ascending sum) and `sng_jury_theorem` (1.1.0's log-space sum, class C; a usize size, its log-factorials pool scratch) (ADR-005 amended); the windowed sort in `src/sort.cyr`. Next: M4b. **Part 1**: `src/collective.cyr`'s voting: `SngRankedBallot`, `SngVoteResult` (owned vectors, JSON), plurality, Borda, Condorcet, majority; a winner an index or `SNG_NO_WINNER` (ADR-005 amended); error form 11. M4a split in two: part 2 the wisdom of crowds and the jury theorem | `collective` 1,698 (A, B, C; 2 accepted, row 5); `coordination` 1,536 (A, B, C; 4 accepted, row 5) | 105 of 105 unit and 4 integration | `borda_count_50v_5c` 3.36 µs (Rust 818 ns), `condorcet_50v_10c` 10.8 µs (2.17 µs), `jury_theorem_101` 8.33 µs (889 ns), `wisdom_median_1001` 12.0 µs (2.47 µs), `wisdom_trimmed_mean_1001` 35.1 µs (4.51 µs) at load 4; `public_goods_100` 792 ns (172 ns), `auction_100` 557 ns (179 ns) at load 3.6; `tragedy_100` 774 ns (385 ns), `folk_theorem` 18 ns (8.26 ns), `repeated_discount` 174 ns (11.4 ns), `repeated_discount_near_one` 272 ns (27.2 ns) at load 4.9 | ADR-005, ADR-007 amended |
| M5 Coalitions & trust | ✅ **done 2026-12-03. The milestone-end review**: an independent read against 1.1.0 (no parity bug); every clone, merge and split refuses an output that is its own input (ADR-008 amended); the core check's masks in pairs (−23 %); the six twins together, 3.0–8.2× Rust. Next: M6. **M5b part 2**: `sng_trust_propagation`, 1.1.0's layered signed search transcribed, one pool block of 10n words, `touched` once per layer (ADR-005, ADR-008 amended); 336 rows, 256 of them also against a brute-force walk maximum. Next: M5's milestone-end review. **M5b part 1 done 2026-12-03**: `src/trust.cyr`'s `SngTrustRelation` (validated, its validating JSON), `SngTrustNetwork` (the network's layout, directed; `add_trust` in place, `get_trust` a found flag, its validating JSON), `SngReputationScore` (JSON), `trust_decay` (C), `betrayal_impact`, `reputation_aggregate` (ADR-005, ADR-007 amended); the adjacency's JSON shared from `src/adjacency.cyr`. M5b split in two: part 2 `trust_propagation`. **M5a done 2026-12-03. Part 2**: `SngCoalitionStructure` (one block: a (start, length) table, then the members; JSON), `sng_merge_coalitions`, `sng_split_coalition` (ADR-005 amended). Next: M5b. **Part 1**: `src/coalition.cyr`'s `SngCoalitionGame` (owned values, validated, its validating JSON), `SngShapleyValues` (JSON), `SngStabilityStatus`, the Shapley recurrence transcribed, `coalition_value`, the core with pool scratch sums; the analyses check only the shape, as 1.1.0's (ADR-005, ADR-007 amended); error form 12's `{v}`/`{w}`. M5a split in two: part 2 the coalition structure, merge and split | `coalition` 1,632 (A, B; 3 accepted, row 5); `trust` 1,467 (A, B, C; 4 accepted, row 5) | 71 of 71 unit and 2 integration | `shapley_value_10p` 48.1 µs (Rust 15.8 µs), `is_core_stable_10p` 8.77 µs (988 ns) at load 4; 20 players 102 ms; `reputation_aggregate_100` 559 ns (108 ns), `trust_decay` 67 ns (7.77 ns) at load 5; `propagation_100_chain` 3.15 µs (890 ns), `propagation_signed_50` 5.79 µs (1.17 µs) at load 4; at the review, load 4.2–4.5: `shapley_value_10p` 47.3 µs, `is_core_stable_10p` 6.59 µs, `reputation_aggregate_100` 530 ns, `trust_decay` 64 ns, `propagation_100_chain` 3.13 µs, `propagation_signed_50` 5.67 µs | ADR-005, ADR-007, ADR-008 amended |
| M6 Contagion | ✅ **done 2026-12-03. The milestone-end review**: an independent read against 1.1.0 (no behaviour difference); a step's buffer refused over the adjacency's table (ADR-008 amended); the four twins together, within 2 % of their parts. Next: M7. **Part 2**: `sng_contagion_threshold`, 1.1.0's power iteration with its shifted retry, transcribed; two vectors one pool claim (ADR-005 amended); 97 rows, measured against the Perron root from the characteristic polynomial. Next: M6's milestone-end review. **M6 part 1 done 2026-12-03**: `src/contagion.cyr`'s `SngEmotionalState`, `SngSisState`, `SngHatfieldConfig` (validated, their validating JSON), the Hatfield and mood steps on an `SngAdjacency` into a caller buffer, the SIS step and its endemic equilibrium, emotional convergence (ADR-005, ADR-007 amended). M6 split in two: part 2 the threshold's power iteration | `contagion` 840 (A, B) | 46 of 46 unit and 1 integration | `hatfield_100` 6.9 µs (Rust 788 ns), `sis_step` 46 ns (9.23 ns), `mood_propagation_100` 3.67 µs (439 ns) at load 3.5; `contagion_threshold_ws_200` 659 µs (96.4 µs) at load 4 | ADR-005, ADR-007 amended |
| M7 Release 2.0.0 | ✅ **done 2026-12-03. Part 3**: `VERSION` 2.0.0, the CHANGELOG's [2.0.0] section (Breaking, with the migration guide), SECURITY.md and CONTRIBUTING.md for the release, the release gates. The port is complete. **Part 2 done 2026-12-03**: `docs/guides/migration-2.0.md` (bhava's calls item by item), `docs/guides/api-map.md` (197 items, generated and gated), README and getting-started for 2.0.0, every code block built and run by `scripts/doc_snippets.py` in the gates. **Part 1 done 2026-12-03**: the doc test in `tests/sangha.tcyr` through `dist/sangha.cyr`; `docs/examples/basic.cyr` with `basic.expected` written by gen.py and compared byte for byte by the gates. Next: part 3 | every module's rows, 61,371 | 426 of 426 (411 unit, 14 integration, 1 doc) | 39 of 39 twins | |
| 2.0.1 P(-1) pass | ✅ **done 2026-12-03**, after the port: the repairs (part 1), nine performance changes with the same bits (part 2), the roadmap replanned and the release (part 3); [`port-parity.md`](port-parity.md) §40 | 61,377 (six VoteResult rows added, one changed) | 426 of 426 | 39 of 39 twins, 1.3–16× Rust | gates green in 465 s on four targets |
| 2.0.2 bhava's re-pin | ✅ **prepared 2026-12-09** for the maintainer to tag: pramana 2.0.2 re-vendored (kimiya 2.0.2's tables as `const` literals, a signaling NaN quieted), sangha's three lookup tables as `const` literals (`.bss` 67,800 → 9,656 B on x86_64 ELF), the migration guide's bhava section at 2.1.0's calls; [`port-parity.md`](port-parity.md) §41 | 61,377, unchanged; every module's digest of every result word 2.0.1's on three targets | 426 of 426 | 39 of 39 twins, no change | gates green in 451 s on four targets |
| 2.0.3 cyrius 6.7.24 | ✅ **prepared 2026-12-24** for the maintainer to tag: the pin from 6.7.18 to 6.7.24 (ganita 1.5.1, bayan 1.11.7); ten of §8's twelve rows closed, their stand-ins removed (the vendored primitives, the JSON pre-pass, the word copies) or kept on their merits, and the vendored printer replaced by bayan's; a repeated unknown key reads (ADR-005 row 14); a writer grows a builder through its own Allocator; a generated network's first list blocks beside its table; [`port-parity.md`](port-parity.md) §42 | 61,377, unchanged; two rows from accepted to ok (61,354 and 23) | 426 of 426 | 39 of 39 twins; all 67 rows faster than 2.0.2's, the median at 0.70 of its time | gates green in 950 s on four targets |
