# sangha — Current State

> Refreshed every milestone part. `CLAUDE.md` is preferences/process/procedures (durable); this file is **state**
> (volatile).

## Version

**1.1.0** in `VERSION` until the port's release milestone (M7) sets 2.0.0. The Rust crate stays at **1.1.0**, frozen in
`rust-old/` as the functional spec (tag `1.1.0`, `24976de`, published to crates.io).

## Toolchain

- Cyrius **6.7.18** (`cyrius.cyml` `[package].cyrius`)
- Reference tooling: Python 3 (standard library) with `libmpfr.so.6` (MPFR 4.2.2 here) through ctypes. No Rust.

## Port progress

Plan of record: [`sangha-port-plan.md`](sangha-port-plan.md). The maintainer accepted P1–P13 on 2026-12-02 ("Accept
all"); ADR-004 records them.

| Milestone | Status |
|---|---|
| M0 step 0 — freeze | ✅ tag `1.1.0` at `24976de`, published to crates.io. The Rust benchmark record: two full runs of the 1.1.0 code (A 2026-12-02T00:36Z, B 21:42Z at `3cfbb35`), the per-row minimum in `docs/benchmarks-rust-v-cyrius.md` (load on the shared machine inflated different groups in each). crates.io reverse dependencies: bhava 2.0.0 only. The spec's environment (rustc 1.100.0, x86_64) recorded for history only |
| M0 step 1 — scaffold | ✅ `cyrius port` (6.7.18) after removing `target/`: the crate in `rust-old/` (8,043 lines of Rust, `LINES_OF_SOURCE.txt`), with the scaffold also moving `Makefile`, `deny.toml`, `codecov.yml`, `rust-toolchain.toml` and the bench record. By hand: the three Rust scripts, the architecture overview, the usage and integration guides, the Rust workflows, the Rust README and CONTRIBUTING |
| M0 step 2 — repairs | ✅ `CLAUDE.md` rewritten for Cyrius; the roadmap and ADR index restored (the scaffold overwrote them); ADRs 004–008; this file; CI (build, test, bounds, bench, audit; the reference job joins at step 5); README, CONTRIBUTING, SECURITY, CHANGELOG; `.gitignore` rewritten; the getting-started guide |
| M0 step 3 — `cyrius.cyml` | 🟡 base done: `version = "${file:VERSION}"`, `cyrius = "6.7.18"`, the scaffold's `[deps] stdlib` until M1 sets the library's own, `[test] stdlib = ["assert", "bench"]`; `lib/` vendored with `cyrius.lock` (27 deps); the stubs documented. `cyrius build`, `test` (no warnings), `test --bounds`, `bench`, `audit`, `deps --locked` and `vet` all clean. `[lib]` lands at M1 |
| M0 step 4 — math check | ✅ part 2a: probe 1 (`scripts/probes/p1_math.cyr` against `p1_math.py`; `run.sh`, `compare.py`): 1,173 of 1,173 lines identical on x86_64 ELF, aarch64 and PE: the Lcg, i64 → f64, and the Rust-semantics helpers M1 carries (max/min with P12b zeros, clamp, total order, the −0.0 sum, midpoint). The stdlib `f64_max`/`f64_min` differ from Rust on NaN and ±0. stdlib `math` added to `[deps] stdlib` (28 deps locked) |
| M0 step 5 — reference tooling | ✅ (completed at M1: `cr_verify.py` in part 2b, `exact.py` in part 2c) part 2a: `scripts/oracle/` (`golden.py`, `mpfr.py`, `rustsrc.py`, `gen.py`, `validate.py`, README); golden `constants` 8, `lcg` 262, `math` 24,518 rows (3.0 MB, committed); validate.py agrees on all 24,788 and catches seeded mutations; CI `reference` job. `exact.py` and `cr_verify.py` come at M1 |
| M0 step 6 — generated constants | ✅ part 2b: `src/constants.cyr` from `gen.py` (8 `const` items, 10 inline literals from pinned snippets, every exponent-notation literal proved pinned); `validate.py` reads it back under its own name table; golden `constants` 18 rows |
| M0 step 7 — parity harness | ✅ part 2b: `tests/parity.tcyr`, `tests/parity_core.cyr` and `tests/ulp.cyr` (rasayan's); 1,087 rows ok, 0 failed, 23,711 pending (LCG and math until M1), identical on x86_64 ELF, `--bounds`, aarch64 and PE; `overflow` in `[test] stdlib` (29 deps locked) |
| M0 step 8 — gates and baselines | ✅ part 3a: `scripts/gates.sh` (rasayan's six stages): every step exits 0 in 80 s; six SKIPs name their milestone; the parity summary is one line on ELF, `--bounds`, PE and aarch64 |
| M0 step 9 — probes | ✅ part 3a: probes 2 (per-node arrays chosen, ADR-008 amended), 3 (checked sizes, the counted fault-injectable allocator), 4 (total-order sort and select), 5 (two-word u128 and its conversion); `freelist` in `[deps] stdlib`. Part 3b: probes 6 (strategies as fn pointer + context), 8 (the error record and messages; `src/fmtf.cyr` vendored; ADR-005 amended), 9 (result shapes; ADR-005 amended), 10 (f64 hygiene), 11 (names and the bundle); `result` in `[deps] stdlib`. All green on three targets. Part 3c: probe 7 (1,040 documents of the 26 serde types byte-identical to serde_json and read back exactly; 44 number texts correctly rounded after the bayan pre-pass); `bayan` in `[deps] stdlib` (42 deps locked) |
| M0 step 10 — upstream drafts | ✅ part 3c: `docs/development/issues/` (2 new, 7 addenda; none filed: the maintainer files them); the port plan's §8 ledger, L1–L9 |
| **M0** | ✅ **done 2026-12-02**: `bash scripts/gates.sh` green end to end |
| M1 part 1 — the error layer | ✅ `src/error.cyr`; golden `error` 1,603 rows (both Python models agree; 1,603 ok on four targets); `tests/error.tcyr` (9 of error.rs's 11 tests); `[lib]`, `dist/sangha.cyr`; `scripts/rust_test_ledger.py`, `scripts/surface_parity.py` and coverage in the gates |
| M1 part 2a — math: helpers, `Lcg`, `mean` | ✅ `src/math.cyr` (Rust's `max`, `min`, `clamp`, `total_cmp`, `midpoint`, the −0.0-seeded sum; `clamp01`, `mean`, `SngLcg`); the `lcg` module and the `math` A/B rows replay with 0 failures (9,688 ok); `math::clamp01` and `math::mean` rows added (both models agree); `tests/math.tcyr` (4 of math.rs's 7 tests); `scripts/upstream_ledger.py` in the gates; the first Cyrius benchmarks |
| M1 part 2b — the correctly rounded primitives | ✅ `src/crmath.cyr` and `src/crmath_data.cyr` vendored from pramana 2.0.1's tag (`scripts/vendor_crmath.py`: 44 functions, 1 constant, 32 tables, the closure of 15 entry points, renamed `_sng_cr_*`; L1's note); `src/math.cyr`'s shims `_sng_exp`, `_sng_exp_m1`, `_sng_ln`, `_sng_ln_1p`, `_sng_powi`, `_sng_sqrt`; the 16,835 class-C `math` rows gated at 0 ulp (26,523 ok, 0 pending, on four targets); `scripts/oracle/crmath_tables.py` (all 32 items equal their MPFR recomputation); `scripts/oracle/cr_verify.py` (6,746,689 arguments per target, 0 mismatches, identical on three targets; `--quick` in the gates); math.rs's 7 tests all ported; 7 more benchmarks |
| M1 part 2c — the accuracy report | ✅ `scripts/oracle/exact.py`: every float output of the corpus against its function's exact answer (exact rationals or MPFR at 256 bits), in ulps, written to `docs/development/accuracy-report.md` (generated; `--check` in the gates and CI's reference job; distances not gated). 16 functions, 24,503 outputs: 24,438 correctly rounded; the other 65 are 1.1.0's `sum` and `mean` (a roadmap item for 2.1.x). `const`/`literal` rows are values, not measured |
| M1 part 3a — the JSON writers | ✅ `src/json.cyr`'s writer half (ADR-007, amended): serde_json's text on the caller's `str_builder`, every piece reserved first (L10's note; a cyrius addendum drafted); `sng_error_to_json` (Cyrius-only codes refused); error form 7, a counted text; golden `json` 5,649 rows, both models in agreement, byte-identical on four targets; `tests/json.tcyr` (50 assertions); 2 benchmarks (an f64 write is 3.0 µs, re-measured at part 3b: fmtf's exact bignum printer). Part 3 split in two by dependency: the readers need the pool |
| M1 part 3b — the pool and the JSON readers | ✅ `src/pool.cyr` (ADR-008, amended): checked sizes (L5), the counted freelist allocator with fault injection, pramana's eight-slot scratch pool and bump allocator, 1.1.0's `try_filled_vec` (L4); `src/json.cyr`'s readers (ADR-007, amended): the pre-pass (L7: −0, integers ≥ 2⁶³, raw control bytes; L11: exponents of 7+ digits), bayan's tree in a pool-claimed arena (L4's size guard), the f64, usize, String and newtype-variant readers, `sng_error_from_json`; golden `json` read rows 5,652 (both models: Python's json module with hooks, and a hand-written strict parser), ok on four targets with 2 accepted (ADR-005 row 5); error.rs's 11 tests all ported; `tests/pool.tcyr` (50 assertions), `tests/json.tcyr` (84, with fault injection at every allocation of a decode and a 10⁵-decode soak), the fuzz harness (20,000 mutated documents, twice, under `--poison --bounds`); 3 benchmarks |
| M1 part 4 — the adjacency and the sort | ✅ `src/adjacency.cyr` (ADR-008, amended): probe 2's per-node arrays on the counted allocator, insertion order kept, `add_edge`'s pair reserved all-or-nothing, find, update, `retain`, the derived equality and clone; `tests/adjacency.tcyr` (160 assertions: each of a 50-node build's 101 allocations refused in turn with nothing leaked, a 10⁵ build/drop soak with the heap unmoved). `src/sort.cyr` (L3): an in-place introsort and introselect on total-order keys, no allocation; golden `sort` 764 rows (both models), ok on four targets; `tests/sort.tcyr` (20: the NaN order bit for bit, a reference sort, every selection, the heapsort fallback, 10⁵-element adversarial orders). 10⁶ doubles sort in 129 ms (probe 4's stand-in: 614 ms on its array, where the new sort takes 152) |
| **M1 — Foundation** | ✅ **done 2026-12-02**: error, math, the correctly rounded primitives, the accuracy report, JSON, the pool, the adjacency and the sort; error.rs and math.rs fully ported (18 tests); 38,588 golden rows ok on four targets |
| M2a part 1 — population | ✅ `src/population.cyr`: `logistic_growth`, `logistic_growth_step`, `sir_step`, `r_naught`, `herd_immunity_threshold`, `sir_trajectory` (a caller buffer), `SirState` with `new` and its serde JSON; the JSON struct reader (`_sng_json_struct`); ADR-005 row 14 (ignored members). Golden `population` 2,597 rows (B, T, A; both models), ok on four targets, 4 accepted (row 14); 21 unit + 3 integration tests (`tests/population.tcyr`, 57 assertions); the 2 Rust twins at 10–11× Rust. M2a split in two by size |
| M2a part 2 — influence and group | ✅ `src/influence.cyr` (`conformity_threshold`, `social_proof_weight`, `bass_diffusion`) and `src/group.cyr` (`TuckmanStage` with its name and serde JSON, `social_loafing`, `groupthink_risk`, `collective_intelligence`); error forms 8 (influence.rs's adopters message) and 9 (the port's negative-count refusal, ADR-005 row 5, now also in `sir_trajectory`); the JSON unit-variant reader. Golden `influence` 2,323 and `group` 1,200 rows (A, B, C; both models), ok on four targets; 31 tests (`tests/influence.tcyr` 23, `tests/group.tcyr` 32 assertions); 3 more Rust twins, 8–14× Rust |
| **M2a** | ✅ **done 2026-12-02**: population, influence, group |
| M2b part 1 — opinion and inequality | ✅ `src/opinion.cyr` (`Opinion` as an f64 with `new` and its serde JSON, the first validating reader, in serde_json's order: ADR-005 row 15, ADR-007 amended; `deffuant_interaction`'s `(code, f64, f64)`; `echo_chamber_index`, `has_consensus`) and `src/inequality.cyr` (`gini_coefficient` on a scratch copy, `lorenz_curve` sorted inside the caller's buffer: ADR-008 amended); slices as (pointer, length), checked first (ADR-005 row 5 amended); the sort's run check (Rust's: sorted or strictly descending input in one pass); ledger L12 (`memcpy`). Golden `opinion` 2,269 and `inequality` 844 rows (A, B; both models), ok on four targets; 41 tests and 1 integration (`tests/opinion.tcyr` 55, `tests/inequality.tcyr` 39 assertions); 4 more Rust twins, 8–15× Rust at load 20. M2b split in two: game_theory is part 2 |
| M2b part 2 — game_theory | ✅ `src/game_theory.cyr`: `SngStrategy` (with `SNG_STRATEGY_NONE`), `SngPayoffMatrix` with `new` and `prisoners_dilemma`, `SngNashEquilibrium` with `new`, `find_nash_equilibria` (a caller array of up to `SNG_NASH_MAX`), the iterated prisoner's dilemma with strategies as function pointers and contexts (`fn(opponent_last, ctx)`, the context defaulting to 0 so 1.1.0's three are also plain functions), the three types' serde JSON; serde's tuples and fixed arrays in the JSON layer (ADR-005 rows 2, 3, 7, 11 and ADR-007 amended). Golden `game_theory` 2,477 rows (A; T for the IPD, every round's moves; both models), ok on four targets; 16 tests and 1 integration (`tests/game_theory.tcyr`, 70 assertions); the `find_nash_equilibria` twin at 3.4× Rust after reading the payoffs once (254 → 70 ns) |
| **M2 — Scalar models** | ✅ **done 2026-12-02**: population, influence, group, opinion, inequality, game_theory; all 109 unit and 5 integration tests of its modules |
| M2's milestone-end review | ✅ the validation fast path in every fallible function (the twins 5–53 % faster; CLAUDE.md gains the rule); null-pointer refusals in `sng_sir_step`, `sng_sir_state_new` (which gains `err`) and `sng_error_message`; a no-heap-growth soak for Gini; the ten twins re-measured at load 1.4–2.7: 1.3–9.1× Rust |
| M3a — network: the type, its methods, density, the distribution, its JSON | ✅ `src/network.cyr`: `SngSocialNetwork` (`node_count` and an `SngAdjacency` in place), the first handle type: `new`, `drop`, `edges`, `validate`, `add_edge`, `degree`, `average_degree`, `edge_count`, `eq`, `clone`, its serde JSON (the first validating struct reader: the leading value's end found by its brackets, validated, then the trailing text); `sng_density`; `sng_degree_distribution` (a caller buffer, a null `out` asking the length). The public adjacency (`sng_adjacency_*`). A usize's bits: node indices and counts compared and printed unsigned, so −1 is usize::MAX with 1.1.0's message (error forms 4 and 5; form 10, the shape mismatch). ADR-005 rows 3, 4, 5, 15 and null pointers, ADR-007 and ADR-008 amended. Golden `network` 2,952 rows (A; B for `average_degree` and `density`; both models), ok on four targets, 6 accepted (row 5: 4; row 14: 2); `error` gains 8 rows past 2⁶³. 15 of network.rs's 62 tests (`tests/network.tcyr`, 188 assertions: refused allocations at every step, a 10³-round build/JSON/drop soak). The review: `add_edge`'s pushes write in place (a 5,000-edge build 493 → 313 µs), `edge_count` steps a pointer (−14 %), the network reader's arena starts at 48 bytes a byte so it parses once (608 → 381 µs); a bayan addendum drafted (175–285 ns a value) |
| M3b — network: the seeded generators | ✅ `sng_watts_strogatz_with_seed`, `sng_barabasi_albert_with_seed` and the unseeded forms (seed 42), drawn from the `Lcg` in 1.1.0's order: every seed gives 1.1.0's network, its three recorded Barabási-Albert fingerprints among them (`gen.py` checks its model against them). Sizes as usizes; the stub count's `checked_mul` through `mulh64`; the stubs and targets pool scratch (ADR-005 amended). Golden `network` +397 rows (whole networks to 30 nodes, 40 fingerprints to 10⁴ nodes; both models), ok on four targets. network.rs's 19 generator tests (`tests/network.tcyr`, 315 assertions: refusals, seeds, every allocation refused, a soak). The review: plain allocation counters while single-threaded (−10 %), each lattice list reserved once, the pair push and the `Lcg` step written out: WS(1000, 10) 493 → 291 µs (ADR-008 amended; a first-block slab left for M3's review) |
| M3c part 1 — network: clustering and paths | ✅ `sng_clustering_coefficient`, `sng_average_clustering_coefficient` (1.1.0's two paths: dedup and pair tests to 16 entries; sorted, a 64-bit mask to k = 64, a sorted list past it), `sng_shortest_path` (the first shortest path in insertion order into a caller buffer, Ok(0) for `None`, a null `out` asking the length), `sng_average_path_length` (u128 sums in two words, `_sng_u128_f64`; ledger L6's note). Neighbours out of bounds refused where 1.1.0 reads them (ADR-005 amended). Golden `network` +434 rows (103 networks four ways, hubs either side of 16 and 64, the benchmarks' and tests' generated networks to 10⁴ nodes; both models, validate.py's clustering as a definition), 0 ulp on four targets. 20 tests and the last 2 integration tests (`tests/network.tcyr`, 419 assertions). The review: a stack buffer and inline pair tests for the small path (213 → 163 ns), inline searches skipping impossible entries (379 → 327 µs), u128 words in locals (75 → 62 µs). A finding: the average clustering's sum of rounded coefficients, up to 91.5 ulp (roadmap). M3c split in two by size |
| M3c part 2 — network: betweenness | ✅ `sng_betweenness_centrality`: 1.1.0's Brandes accumulation, the predecessors one scratch block sliced by in-bound entries, 1.1.0's refusals in order and its overflow (`got NaN` past 2¹⁰²⁴ paths; ADR-005 amended). Golden `network` +109 rows (both models; validate.py from a stack over levels), 0 ulp on four targets. network.rs's last 8 tests (`tests/network.tcyr`, 470 assertions). The twin at 3.5× Rust; betweenness within 4.5 ulp of exact (roadmap) |
| **M3 — Social networks** | ✅ **done 2026-12-03**: network.rs whole, its 62 tests and both integration tests; 3,892 golden rows; eight twins 2.5–4.3× Rust |
| M3's milestone-end review | ✅ the first-block slab built and declined (12–18 % slower: the freelist maps every block over 4 KB; ADR-008 amended, a consumer note on cyrius's open issue drafted); a soak of every path query (heap and pool unmoved); the eight twins re-measured together at load 3.0–3.6, 2.5–4.3× Rust |
| M4a part 1 — collective: the voting | ✅ `src/collective.cyr`: `SngRankedBallot` and `SngVoteResult` (owned vectors; `_new`, `_drop`, `_clone`, `_eq`, serde JSON), `sng_plurality_vote`, `sng_borda_count`, `sng_condorcet_winner` (the pairwise matrix pool scratch), `sng_majority_rule`; a winner an index or `SNG_NO_WINNER` (ADR-005 amended); error form 11 (a template with usizes); `_sng_copy_words` moved to `src/pool.cyr`. Golden `collective` 365 rows (A; both models), ok on four targets, 2 accepted (row 5, now for every reader). 25 tests and 1 integration (`tests/collective.tcyr`, 130 assertions). The review: the ballot check's index test written out (Condorcet −12 % interleaved). M4a split in two: the wisdom of crowds and the jury are part 2 |
| M4a part 2 — collective: the wisdom of crowds and the jury | ✅ `SngAggregationMethod` (name, serde JSON), `sng_wisdom_of_crowds` (the total-order keys of a pool copy: the median selected, an even median's lower value the lower half's greatest key; the trimmed mean sorted over its kept ranks only and summed ascending, P12a) and `sng_jury_theorem` (1.1.0's log-space sum with the correctly rounded `ln` and `exp`; a usize size, its log-factorials pool scratch) (ADR-005 amended); `src/sort.cyr`'s windowed sort and key copy. Golden `collective` +1,333 rows (B, C gated at 0 ulp, A; both models), ok on four targets. collective.rs's last 20 tests and its integration test (`tests/collective.tcyr`, 265 assertions). The review: the median 16.2 → 12.2 µs, the trimmed mean 41.1 → 35.5 µs. Findings: `mean`'s fallback overflows for three MAXes; the jury's log-space sum drifts with size (924 ulp at 101) (roadmap) |
| **M4a — Collective choice** | ✅ **done 2026-12-03**: collective.rs whole, its 45 tests and both integration tests; 1,698 golden rows; five twins 4.1–9.4× Rust |
| M4b part 1 — coordination: the public goods game and the auctions | ✅ `src/coordination.cyr`: `SngPublicGoodsGame` (`_new`, `_validate`, its validating JSON), `SngPublicGoodsOutcome` (owned payoffs; `_new`, `_drop`, `_clone`, `_eq`, JSON), `SngAuctionType`, `SngAuctionResult` (JSON), `sng_public_goods_round`, `sng_free_rider_equilibrium` and `sng_social_optimum` (a caller buffer, a null `out` asking the length, 1.1.0's `cannot allocate` first), `sng_sealed_bid_auction`, `sng_mechanism_efficiency` (ADR-005, ADR-007 amended); error form 12, a typed template with f64s. Golden `coordination` 780 rows (A, B; both models), ok on four targets, 3 accepted (row 5). 31 tests and 1 integration (`tests/coordination.tcyr`, 164 assertions). The review: stepped pointers and one test for a contribution's two checks (the round 1.00 → 0.77 µs). A finding: the payoffs within 2.9 ulp (roadmap). M4b split in two: the commons, the discount and the folk theorem are part 2 |
| M4b part 2 — coordination: the commons, the discount, the folk theorem | ✅ `SngTragedyOfCommons` (`_new`, `_validate`, its validating JSON), `sng_tragedy_of_commons_round` (a caller buffer written only on success; 1.1.0's payoff overflow decided by the greatest extraction's product, rounding being monotone), `sng_commons_nash_equilibrium`, `sng_commons_social_optimum`, `sng_repeated_game_discount` (class C: 1.1.0's three branches, correctly rounded `powi`, `exp_m1`, `ln_1p`), `sng_folk_theorem_threshold` (ADR-005, ADR-007 amended). Golden `coordination` +756 rows (A, B, C gated at 0 ulp; both models), ok on four targets. coordination.rs's last 29 tests and its integration test (`tests/coordination.tcyr`, 695 assertions). A finding: the commons' unit margin cancels, payoffs up to 110 ulp (roadmap); the discount is within 1.1 ulp |
| M4's milestone-end review | ✅ the candidate taken: `jury_theorem`'s log-factorials up to 1,024 are a generated table, `src/collective_data.cyr` (gen.py from MPFR, every word recomputed by validate.py, a seeded one-bit error caught by both), the same bits as 1.1.0's loop: `jury_theorem_101` 8.66 → 2.97 µs (ADR-006 amended). A re-read of the JSON reserves, scratch sizes and divisions found nothing. The eleven twins together at load 3.6–4.1: 2.0–15× Rust |
| **M4 — Collective choice & coordination** | ✅ **done 2026-12-03**: collective.rs and coordination.rs whole, their 105 tests and 4 integration tests; 3,234 golden rows; eleven twins, 2.0–15× Rust (the discount's correctly rounded `powi` the most) |
| M5a–M7 | ⏳ next: M5a (coalition) |

## Source

`src/error.cyr` (M1 part 1) and `src/math.cyr` (M1 parts 2a, 2b) are ported; `src/pool.cyr` and `src/json.cyr` (M1
parts 3a, 3b) are the memory and JSON layers, `src/adjacency.cyr` and `src/sort.cyr` (M1 part 4) the shared adjacency
and the total-order sort; `src/constants.cyr` (M0 part 2b) and `src/collective_data.cyr` (M4's review) are generated; `src/fmtf.cyr` (M0 part 3b) and `src/crmath.cyr` with `src/crmath_data.cyr` (M1 part 2b) are vendored. `src/population.cyr`, `src/influence.cyr` and `src/group.cyr` (M2a), and `src/opinion.cyr` and `src/inequality.cyr` (M2b part 1), and `src/game_theory.cyr` (M2b part 2), port their Rust modules; `src/network.cyr` ports network.rs whole: its type, methods, density, distribution and JSON (M3a), its generators (M3b), its clustering and paths (M3c part 1) and betweenness (part 2). `src/collective.cyr` ports collective.rs whole: its voting (M4a part 1), the wisdom of crowds and the jury (part 2).
`src/coordination.cyr` ports coordination.rs whole: the public goods game and auctions (M4b part 1), the commons,
the discount and the folk theorem (part 2). `[lib]` bundles them as `dist/sangha.cyr`. `src/main.cyr` and the
`tests/sangha.tcyr` stub is the scaffold's.

| Rust module (spec) | Code lines | Public fns | Unit tests | Cyrius module | Status |
|---|---|---|---|---|---|
| `error.rs` | 128 | — | 11 | `src/error.cyr` | ✅ M1 parts 1, 3a, 3b (11 tests; `try_filled_vec` in `src/pool.cyr`, the serde codec in `src/json.cyr`) |
| `math.rs` | 93 | — | 7 | `src/math.cyr` | ✅ M1 parts 2a, 2b (7 tests) |
| `population.rs` | 97 | 7 | 21 | `src/population.cyr` | ✅ M2a part 1 (21 tests, and 3 integration) |
| `influence.rs` | 45 | 3 | 15 | `src/influence.cyr` | ✅ M2a part 2 (15 tests) |
| `group.rs` | 47 | 3 | 16 | `src/group.cyr` | ✅ M2a part 2 (16 tests) |
| `opinion.rs` | 86 | 4 | 23 | `src/opinion.cyr` | ✅ M2b part 1 (23 tests) |
| `inequality.rs` | 56 | 2 | 18 | `src/inequality.cyr` | ✅ M2b part 1 (18 tests, and 1 integration) |
| `game_theory.rs` | 119 | 8 | 16 | `src/game_theory.cyr` | ✅ M2b part 2 (16 tests, and 1 integration) |
| `network.rs` | 487 | 17 | 62 | `src/network.cyr` | ✅ M3a (15 tests), M3b (19), M3c part 1 (20, and 2 integration), part 2 (8) |
| `collective.rs` | 249 | 8 | 45 | `src/collective.cyr` | ✅ M4a: the voting (part 1), the wisdom of crowds and the jury (part 2); all 45 tests and both integration tests |
| `coordination.rs` | 334 | 16 | 60 | `src/coordination.cyr` | ✅ M4b: the public goods game and the auctions (part 1), the commons, the discount and the folk theorem (part 2); all 60 tests and both integration tests |
| `coalition.rs` | 216 | 9 | 32 | `src/coalition.cyr` | M5a |
| `trust.rs` | 272 | 10 | 39 | `src/trust.cyr` | M5b |
| `contagion.rs` | 348 | 11 | 46 | `src/contagion.cyr` | M6 |
| **Total** | **2,595** (with `lib.rs`) | **98** | **411** (+ 14 integration, 1 doc) | | |

## Tests and benchmarks

- Rust 1.1.0 (the record, never run again): 411 unit + 14 integration + 1 doc test; 39 criterion benchmarks, the record
  in `rust-old/bench-history.csv` and its column in `docs/benchmarks-rust-v-cyrius.md`.
- Cyrius: `tests/error.tcyr` (53 asserts), `tests/math.tcyr` (61), `tests/json.tcyr` (84), `tests/pool.tcyr` (50),
  `tests/adjacency.tcyr` (160), `tests/sort.tcyr` (25), `tests/population.tcyr` (60), `tests/influence.tcyr` (23),
  `tests/group.tcyr` (32), `tests/opinion.tcyr` (55), `tests/inequality.tcyr` (43), `tests/game_theory.tcyr` (70) and
  `tests/network.tcyr` (475), `tests/collective.tcyr` (269), `tests/coordination.tcyr` (695), carrying 305 of the 425
  Rust tests
  (`docs/development/rust-test-ledger.md`); the
  scaffold's smoke test; the JSON readers' fuzz harness (`tests/sangha.fcyr`: the Opinion reader from M2b part 1,
  game_theory's three from part 2, the network's from M3a, collective's three from M4a, coordination's four from
  M4b);
  29 Rust twins of the 39 (1.3–15× Rust; M2's review at load 1.4–2.7: `find_nash_equilibria` 1.3×,
  `deffuant_interaction` 2.7×, Lorenz 3.3×, `social_loafing` 9.1× with its correctly rounded ln; the network's eight 2.5–4.3× at load 3.0–3.6,
  M3's review: `watts_strogatz_1000_10` 2.5×, `shortest_path_100` 2.8×, `betweenness_centrality_50` 3.5×,
  `clustering_coefficient` 4.3×; M4's eleven at its review, load 3.6–4.1: `borda_count_50v_5c` 3.9×, `condorcet_50v_10c`
  4.6×, `wisdom_median_1001` 4.9×, `wisdom_trimmed_mean_1001` 7.9×, `jury_theorem_101` 3.3× with its log-factorial
  table; `public_goods_100` 4.5×, `auction_100` 2.9×, `tragedy_100` 2.0×,
  `folk_theorem` 2.2×, `repeated_discount` 15× and `repeated_discount_near_one` 9.7× with their correctly rounded
  `powi`, `ln_1p` and `exp_m1`) and
  27 Cyrius-only benchmarks (the IPD from M2b part 2; a network built, written and read as JSON, and
  its distribution from M3a) (`tests/sangha.bcyr`: the `Lcg` draws, `mean`, `clamp01`, the five
  correctly rounded shims and the stdlib's `f64_exp` and `f64_ln`, an f64 and an error document written and read as
  JSON, a pool claim, the sort and select, the adjacency's builds);
  probes 1–11 on three targets (`scripts/probes/run.sh`); `bash scripts/gates.sh` runs everything.
- Golden corpus: 57,432 rows in 15 modules (`constants` 18, `error` 1,611, `lcg` 262, `math` 24,640, `json` 11,301,
  `sort` 764, `population` 2,597, `influence` 2,323, `group` 1,200, `opinion` 2,269, `inequality` 844, `game_theory`
  2,477, `network` 3,892, `collective` 1,698, `coordination` 1,536). The parity harness (`tests/parity.tcyr`) replays
  them: 57,414 ok, 0 failed, 0 pending, 18 accepted (ADR-005 row 5: a usize of 2⁶³ or more in a document; row 14: an
  ignored member's depth, repeated key or lone surrogate), class C at 0 ulp, the same on x86_64 ELF, `--bounds`,
  aarch64 and PE.
- The accuracy report (`docs/development/accuracy-report.md`, `scripts/oracle/exact.py`): 165,051 float outputs of
  89 functions against their exact answers; 139,002 correctly rounded (every `game_theory` and `network` output among
  them). The rest are 1.1.0's algorithms: `sum` and `mean`; the
  population models' cancellation (up to 168 ulp in `sir_step`, 97 in `logistic_growth`, about 33 over a 500-frame
  trajectory); `bass_diffusion` at counts past 2⁵³, where `as f64` makes adopters and population the same double and
  the rate collapses to 0; the decimal weights 0.4 and 0.3 (1.2 ulp); Deffuant's threshold test on a rounded
  difference (15 rows decide against the exact answer); the echo chamber's rounded mean (an index doubled for two
  opinions an ulp apart); Gini's and Lorenz's sums (up to 18 ulp); `mean`'s overflow fallback (+∞ for three
  `f64::MAX`); the jury theorem's log-space sum (924 ulp at 101 jurors, 5.9·10⁵ at 5,000); the public goods payoffs
  (2.9 ulp); the commons' cancelling margin (110 ulp) (not a gate).
- The correctly rounded primitives: `scripts/oracle/cr_verify.py` checks `exp`, `expm1`, `ln`, `log1p` and `pow`
  against MPFR on 6,746,689 arguments per target (full run; `--quick`, about 690,000, in the gates), and
  `scripts/oracle/crmath_tables.py` their 32 tables.

## Consumers

| Consumer | Language | Uses | Notes |
|---|---|---|---|
| bhava | Rust (2.0.0 on crates.io) | `sangha = "^1"`, optional `sociology` feature, `default-features = false`; 20 calls in `src/sociology.rs` | the only crates.io reverse dependency (2026-12-02); keeps 1.1.0 until it ports |
| kiran / joshua | — | NPC social behaviour | no local repo; not a crates.io dependent |
| agnosai | Cyrius | — | does not use sangha |
| bodh | Rust | — | does not use sangha |

## Upstream

Drafts go in `docs/development/issues/` (from M0 step 10); the ledger is the port plan's §8, checked against the
`UPSTREAM(Ln)` notes in `src/` by `scripts/upstream_ledger.py --check` (from M1 part 2a). 12 rows open; 13 notes: L12's
in `src/pool.cyr` (M2b part 1, moved from `src/inequality.cyr` at M4a); L6's in `src/math.cyr` (M3); L3's in `src/sort.cyr` and L4's in `src/adjacency.cyr` (M1 part 4); L2's in
`src/math.cyr`; L1's in `src/crmath.cyr` and `src/crmath_data.cyr` (M1 part 2b); L10's, L7's, L11's and L4's in
`src/json.cyr` (M1 parts 3a, 3b); L5's and L4's in `src/pool.cyr` (M1 part 3b). M3a drafted an addendum to bayan's
open parse-speed issue (number-dense documents at 175–285 ns a value), with no stand-in in `src/`: the network reader
only sizes its arena to parse once.
