# Benchmarks: Rust 1.1.0 against the Cyrius port

Speed is measured, not gated (CLAUDE.md). Every Rust benchmark (39, `rust-old/benches/benchmarks.rs`) gets a Cyrius
twin with the same inputs in the milestone that ports its function; the Cyrius column fills in then.

- **Rust:** criterion on the frozen 1.1.0 code (`rust-old/bench-history.csv`), rustc 1.100.0. The column is the
  **lower of two full runs of the same code**, marked in *Run*:
  - **A** — 2026-12-02T00:36:45Z (`cd60991-dirty`): the 1.1.0 audit's final tracked run, on the working tree that
    became the `1.1.0` commit (`24976de`). A load spike on the shared machine roughly doubled the influence, group and
    collective rows.
  - **B** — 2026-12-02T21:42:52Z (`3cfbb35`): M0 step 0, code identical to tag `1.1.0`. Load rose from 2 to 8.4 near
    the end, inflating the last groups to run (contagion, trust).

  Taking the lower of the two takes each loaded group from the other run. Rows that neither run inflated agree within
  about ±10 % (the wisdom rows within 20 %). A pinned rerun
  of the contagion and trust groups was attempted during the same busy window (load 9.3) and is not used. No Rust
  runs after M0 step 0: `rust-old/` is never built again (ADR-004), so this column is final.
- **Cyrius:** `cyrius bench` on cyrius 6.7.18, x86_64 ELF, from M1; each twin takes the same inputs, read from a global
  array each call as criterion's `black_box` keeps them opaque, and the column is the lowest of three pinned runs
  (`taskset -c 2`). **The M2 column is M2's milestone-end review (2026-12-02, load 1.4–2.7, the quietest window
  of the day; three runs within 1 %).** Each twin reads its arguments' ranges inline first and runs 1.1.0's
  validators only to name a failure (CLAUDE.md, "Validation fast path"). Before that, at the same load, they took:
  `sir_step` 76 ns, `logistic_growth` 29, `conformity_threshold` 76, `bass_diffusion` 38, `social_loafing` 98,
  `deffuant_interaction` 43, `echo_chamber_index_100` 1.00 µs, `gini_coefficient_100` 2.03 µs, `lorenz_curve_1000`
  51.4 µs. So the fast path took them 5–53 % faster: the per-call twins the most, Lorenz, dominated by its sort, the
  least. `sir_step` gained a null check on its out-pointer after these runs, one comparison; a re-run then was spoiled
  by load rising to 14, so the figure is the one before it.
  Earlier readings, now superseded: M2a at load 5–6 (`sir_step` 85 ns, …, 8–14× Rust); M2b part 1 at load 20 and part
  2 at load 18, which ran about 2× slow.
  - `social_loafing` stays the slowest relative to Rust (9.1×): its correctly rounded ln (57 ns, ADR-006) against
    glibc's.
  - `find_nash_equilibria` reads the eight payoffs once and tests the cells inline (254 → 70 ns at load 18, before
    the review). It is 1.3× Rust.
  - Gini sorts its already-ascending 100 incomes in one pass, since the sort checks for an existing run, as Rust's
    does.
  - Lorenz and the equilibria write into one caller buffer, where 1.1.0 allocates a `Vec` on each call.
  - The Cyrius-only `game_theory/ipd_tft_vs_defect_1000` plays 1,000 rounds in 18.7 µs, 19 ns a round for two
    indirect calls and their checks. 1.1.0 has no IPD benchmark.
  - § The network twins, all eight together at M3's milestone-end review (2026-12-03): the lowest of three pinned
    runs at load 3.0–3.6. Each is within 3 % of its M3c reading at load 3.4–4.0, and no code they run changed
    between. M3b had taken its generators at load 7 (`barabasi_albert_100_3` 21.4 µs, `watts_strogatz_1000_10`
    291 µs, `density_100` 826 ns), about 8 % high. The review measured a slab for every list's first block and
    declined it: 12–18 % slower, because the freelist maps every block over 4 KB (ADR-008 amended; a consumer note on
    cyrius's open issue drafted).
    - M3c part 1's review: the small clustering path takes a stack buffer and tests its pairs inline, with no pool
      claim (213 → 163 ns, interleaved). The large path searches inline, skipping the entries no larger than the
      neighbour, which no later one can be (379 → 327 µs on the 500-node network). The path-length sums keep their
      u128 words in locals (75 → 62 µs). `shortest_path` writes into one caller buffer where 1.1.0 allocates a
      `Vec` per call.
    - `betweenness_centrality_50` (M3c part 2, load 4, three pinned runs within 2.5 %) keeps each node's predecessors
      in a slice of one scratch block. Absolute slice addresses measured 2.4 % faster in the cleanest of three
      interleaved rounds, within the load's noise, so the simpler indexed form stays.
    - `network/density_100` now runs on its real input, `watts_strogatz(100, 4, 0.3)`. M3a timed it at 770 ns, load
      3.5, on the β = 0 lattice, which has the same 100 lists and 400 entries. `edge_count` steps a pointer through
      each list (M3a's review: 823 → 704 ns on its own).
    - The generators build and drop each network inside the loop, as criterion drops each result.
      `watts_strogatz_1000_10` was 493 µs before M3b's review and 291 µs after: plain allocation counters while
      single-threaded, each lattice list reserved once, the pushes and the `Lcg`'s step written out (ADR-008
      amended). What remains is mostly one allocation and one free per list (about 70 µs of it, and a third of
      `barabasi_albert_100_3`): a first-block slab is the candidate for M3's review.
  - ¶ The voting twins (M4a part 1, 2026-12-03): the lowest of three pinned runs at load 4. Borda drops each
    `VoteResult` inside the loop, as criterion drops 1.1.0's. Each check of a ballot writes its index test out as the
    usize test it is once the length has matched: Condorcet 11.3 → 10.0 µs interleaved. Hoisting a ballot's fields
    for the pair loop measured slower (12.2 µs) and was not kept.
  - ‖ The wisdom and jury twins (M4a part 2, 2026-12-03): the lowest of three pinned runs at load 4.0–4.2.
    - `jury_theorem_101` is its correctly rounded primitives (ADR-006): 103 `ln` at 57 ns and 51 `exp` at 46 ns make
      8.2 of its 8.3 µs. A table of 1.1.0's running log-factorials, generated as the constants are, would give the
      same bits for about a third of the time. It is a candidate for M4's milestone-end review.
    - The wisdom twins select and sort a copy's total-order keys. The trimmed mean sorts only the ranks it keeps,
      where 1.1.0 selects twice and sums in the order the selection leaves (ADR-005 row 9).
    - Against the plain forms, interleaved: the median 16.2 → 12.2 µs and the trimmed mean 41.1 → 35.5 µs. The
      full sorts measured 1–1.5 % slower through the windowed introsort.
  - ♦ The public goods and auction twins (M4b part 1, 2026-12-03): the lowest of three pinned runs at load 3.6. The
    round allocates and drops each outcome's payoffs, as criterion drops 1.1.0's. Both loops step a pointer, and a
    contribution's two checks are one test. Interleaved, the round went from 1.00 to 0.77 µs and the auction from 590
    to 563 ns.
  - ♣ The commons, discount and folk-theorem twins (M4b part 2, 2026-12-03): the lowest of four pinned runs at load
    4.9, all four within 1 %. The discounts are their correctly rounded primitives (ADR-006, row 8):
    - `repeated_discount` (δ^100 ≤ 0.5) is one `powi`, 133 ns;
    - `repeated_discount_near_one` (δ^1000 > 0.5) is `powi`, `ln_1p` and `exp_m1`, 133 + 94 + 52 ns;
    - 1.1.0's `powi` is compiler-rt's repeated squaring, a few multiplications.

    The commons' round steps a pointer and decides 1.1.0's per-payoff overflow check with one product, before it
    writes.
  - ◊ The M4 twins, all eleven together at M4's milestone-end review (2026-12-03): the lowest of three pinned runs at
    load 3.6–4.1. The jury now reads its log-factorials from a generated table (ADR-006 amended): 8.66 → 2.97 µs
    interleaved. The other ten are within 7 % of their parts' readings.
  - ⁂ The coalition twins (M5a part 1, 2026-12-03): the lowest of three pinned runs at load 4.
    - The Shapley value counts each subset's members inline: 57.2 → 49.2 µs interleaved.
    - The core check finds each coalition's lowest member by an inline scan and steps its pointers: 15.8 → 9.1 µs.
      It is still about 8.5 ns a coalition, against Rust's 1 ns: one dependent load, an add and a compare per mask.
    - The Cyrius-only `coalition/shapley_value_20p_cyrius` (the port plan's 20-player timing: 2²⁰ values, 10⁷ subset
      steps) takes 102 ms.
  - † The trust twins (M5b part 1, 2026-12-03): the lowest of three pinned runs at load 5, all three within 1.5 %.
    - `reputation_aggregate_100` reads all 100 lists, 99 of them one relation to agent 99. It steps a pointer through
      the lists' records, as `edge_count` does: 750 → 540 ns interleaved. That is still about 5.5 ns a list against
      Rust's 1.1.
    - `trust_decay` is mostly its correctly rounded `exp` (46 ns, ADR-006), against glibc's few nanoseconds.
    - The first scratch run timed the aggregate at 1.41 µs and the decay at 99 ns, both cold: each was the first
      thing its binary timed. Warmed by 3·10⁶ decays first, they settle as recorded.
  - ‡ The propagation twins (M5b part 2, 2026-12-03): the lowest of three pinned runs at load 4, all three within 1 %.
    - `propagation_100_chain` runs 50 layers of one node and one relation. Each call first fills 5n words (the
      committed and layer pairs, the marks), which is much of its time at n = 100.
    - `propagation_signed_50` visits about 280 relations over its 4 layers, about 20 ns each against Rust's 4.
    - A lazy setup (a state word per node, so the slots are written at first visit and only n words are filled up
      front) measured −6 % on the chain and +2 % on the signed network, interleaved at load 4.5. It was declined.
  - ※ The M5 twins, all six together at M5's milestone-end review (2026-12-03): the lowest of three pinned runs at load
    4.2–4.5, all three within 1 %.
    - The core check now takes its masks in pairs. An odd mask's lowest member is player 0 and its base the even
      mask just summed, so half the masks need neither the scan nor a load; the additions are 1.1.0's, in its order.
      Interleaved against the old loop at load 12, it went from 18.3 to 14.1 µs (−23 %); together here, 8.77 →
      6.59 µs.
    - The same pairing in the Shapley value's subset walk (each subset without the lowest free bit is followed by
      the one with it, its count one more) measured −5 % with the same bits, and was declined for the duplicated
      term.
    - The other four are within 2 % of their parts' readings, but for M5b part 1's two (taken at load 5), 5 % lower
      here; no code they run changed in between.
  - ♠ The contagion step twins (M6 part 1, 2026-12-03): the lowest of three pinned runs at load 3.5, all three within
    2 %.
    - The Hatfield and mood steps are per-agent float arithmetic, about 69 and 37 ns an agent against Rust's 8 and
      4. Stepped pointers and an inline clamp measured −5 % on the Hatfield step and nothing on mood, inside the noise,
      and were not kept.
    - `sis_step` is 5.0× Rust, as `sir_step` is 6.5×.
  - M6's milestone-end review (2026-12-03) ran the four contagion twins together, three pinned runs at load 3.8
    within 1 %: `hatfield_100` 6.93 µs, `sis_step` 46 ns, `mood_propagation_100` 3.69 µs and
    `contagion_threshold_ws_200` 651 µs, each within 2 % of the reading in the table. The review's buffer check
    against the adjacency's table is one range test. The lists' entries are not checked, because walking them
    measured +8–12 % on a step.
  - ♥ The threshold twin (M6 part 2, 2026-12-03): the lowest of three pinned runs at load 4. On
    `watts_strogatz(200, 6, 0.1)` the iteration takes 101 steps over 1,200 entries, about 6.5 µs a step against Rust's
    0.95. Folding Σ w_i² into the row pass, in the same order, and stepping pointers took it from 674 to 652 µs
    interleaved, bit for bit the same.
- **The 2.0.1 column** (the P(-1) pass, 2026-12-03) is one interleaved run of the whole suite beside the 2.0.0 tag's
  code: the two binaries alternate, pinned (`taskset -c 2`), the lowest of three rounds a side at load 4.3–5.5. The
  machine was shared, and plain full runs at load 6–8 read every row 5–17 % high, so the same-load comparison is the
  record. Rows whose code did not change read within ±5 % of the 2.0.0 code in that run (the allocation-heavy builds
  within ±16 %), so the column compares with 2.0.0's. What changed is in the CHANGELOG's [2.0.1] Performance section:
  the twins run **1.3–16× Rust's time**, from 1.3–15×, and the eleven whose code changed are 9–80 % faster, among them
  `social_loafing` 9.1 → 2.0×, `conformity_threshold` 6.5 → 1.3× (tables of correctly rounded values, ADR-006),
  `repeated_discount_near_one` 9.7 → 4.7× (a discarded `powi` skipped), `average_path_length_50` 4.2 → 2.9×, Gini 5.5
  → 4.0× and `is_core_stable_10p` 6.7 → 5.7×. The Cyrius-only `network/to_json_100` went from 205 to 18.5 µs.
  `repeated_discount` reads 16× here against 15× in 2.0.0's column, its own 2.0.0 code 173 ns in the same run: load.
- **2.0.3** (2026-12-24, cyrius 6.7.24) has no column beside Rust's: the machine was too loaded for wall-clock times
  that compare with the ones above. [2.0.3 against 2.0.2](#203-against-202) compares the two versions in CPU time.
- **Machine:** AMD Ryzen 7 5800H, Linux 7.3, both columns.

| Benchmark | Rust 1.1.0 | Run | Cyrius 2.0.0 | Cyrius 2.0.1 | 2.0.1 / Rust |
|---|---|---|---|---|---|
| `inequality/gini_coefficient_100` | 321 ns | B | 1.77 µs | 1.30 µs | 4.0× |
| `inequality/lorenz_curve_1000` | 14.9 µs | B | 48.6 µs | 42.1 µs | 2.8× |
| `population/sir_step` | 7.84 ns | B | 51 ns | 45 ns | 5.7× |
| `population/logistic_growth` | 3.46 ns | A | 22 ns | 23 ns | 6.6× |
| `game_theory/find_nash_equilibria` | 21.2 ns | A | 28 ns | 29 ns | 1.4× |
| `network/clustering_coefficient` | 36.8 ns | B | 160 ns § | 163 ns | 4.4× |
| `network/average_clustering_ba_500` | 84.4 µs | A | 320 µs § | 327 µs | 3.9× |
| `network/density_100` | 225 ns | A | 767 ns § | 724 ns | 3.2× |
| `network/shortest_path_100` | 532 ns | B | 1.49 µs § | 1.51 µs | 2.8× |
| `network/average_path_length_50` | 14.5 µs | A | 60.3 µs § | 42.7 µs | 2.9× |
| `network/betweenness_centrality_50` | 40.5 µs | B | 142 µs § | 143 µs | 3.5× |
| `network/barabasi_albert_100_3` | 6.66 µs | A | 20.3 µs § | 21.4 µs | 3.2× |
| `network/watts_strogatz_1000_10` | 112 µs | A | 283 µs § | 276 µs | 2.5× |
| `opinion/deffuant_interaction` | 7.28 ns | A | 20 ns | 21 ns | 2.9× |
| `opinion/echo_chamber_index_100` | 156 ns | A | 739 ns | 774 ns | 5.0× |
| `influence/conformity_threshold` | 9.98 ns | A | 65 ns | 13 ns | 1.3× |
| `influence/bass_diffusion` | 4.95 ns | B | 27 ns | 28 ns | 5.7× |
| `group/social_loafing` | 8.06 ns | B | 73 ns | 16 ns | 2.0× |
| `collective/borda_count_50v_5c` | 818 ns | B | 3.22 µs ◊ | 3.31 µs | 4.0× |
| `collective/jury_theorem_101` | 889 ns | B | 2.96 µs ◊ | 3.08 µs | 3.5× |
| `collective/condorcet_50v_10c` | 2.17 µs | B | 10.0 µs ◊ | 10.4 µs | 4.8× |
| `collective/wisdom_median_1001` | 2.47 µs | B | 12.2 µs ◊ | 11.0 µs | 4.5× |
| `collective/wisdom_trimmed_mean_1001` | 4.51 µs | B | 35.7 µs ◊ | 33.4 µs | 7.4× |
| `coalition/shapley_value_10p` | 15.8 µs | B | 47.3 µs ※ | 48.8 µs | 3.1× |
| `coalition/is_core_stable_10p` | 988 ns | B | 6.59 µs ※ | 5.61 µs | 5.7× |
| `coordination/public_goods_100` | 172 ns | B | 775 ns ◊ | 818 ns | 4.8× |
| `coordination/auction_100` | 179 ns | B | 526 ns ◊ | 548 ns | 3.1× |
| `coordination/tragedy_100` | 385 ns | B | 769 ns ◊ | 778 ns | 2.0× |
| `coordination/folk_theorem` | 8.26 ns | B | 18 ns ◊ | 18 ns | 2.2× |
| `coordination/repeated_discount` | 11.4 ns | B | 169 ns ◊ | 177 ns | 16× |
| `coordination/repeated_discount_near_one` | 27.2 ns | A | 264 ns ◊ | 129 ns | 4.7× |
| `contagion/hatfield_100` | 788 ns | A | 6.91 µs ♠ | 7.04 µs | 8.9× |
| `contagion/sis_step` | 9.23 ns | A | 46 ns ♠ | 40 ns | 4.3× |
| `contagion/mood_propagation_100` | 439 ns | A | 3.67 µs ♠ | 3.72 µs | 8.5× |
| `contagion/contagion_threshold_ws_200` | 96.4 µs | A | 659 µs ♥ | 652 µs | 6.8× |
| `trust/propagation_100_chain` | 890 ns | A | 3.13 µs ※ | 3.23 µs | 3.6× |
| `trust/propagation_signed_50` | 1.17 µs | A | 5.67 µs ※ | 5.88 µs | 5.0× |
| `trust/reputation_aggregate_100` | 108 ns | A | 530 ns ※ | 574 ns | 5.3× |
| `trust/trust_decay` | 7.77 ns | A | 64 ns ※ | 68 ns | 8.7× |

### Cyrius only

The foundation the twins build on; 1.1.0 benchmarks none of it. `taskset -c 3 cyrius bench`, three runs, the lower
of each (M1 part 2a, 2026-12-02, load 4.7):

| Benchmark | Cyrius 2.0.0 | Cyrius 2.0.1 | Notes |
|---|---|---|---|
| `math/lcg_next_u64` | 5 ns | 5 ns | one MMIX step |
| `math/lcg_next_f64` | 8 ns | 6 ns | the step, `>> 11`, `f64_from`, one multiply |
| `math/lcg_next_index_1000` | 8 ns | 6 ns | Barabási-Albert's stub draw |
| `math/mean_1000` | 2.64 µs | 2.62 µs | the plain-sum branch, 2.6 ns an element |
| `math/clamp01` | 13 ns | 14 ns | was 24 ns with `_sng_is_nan` calls in `max` / `min` (CHANGELOG, Performance) |

The correctly rounded shims (M1 part 2b, 2026-12-02; `taskset -c 2 cyrius bench`, two runs, identical but for one
row's last nanosecond), each over its call sites' range, with the stdlib's builtins beside them for scale. The stdlib's
builtins are within 1 ulp but not correctly rounded, and give different bits on different targets (ADR-006), so the
port does not use them. Each loop also pays a five-way dispatch on which function to call.

| Benchmark | Cyrius 2.0.0 | Cyrius 2.0.1 | Notes |
|---|---|---|---|
| `math/exp` | 46 ns | 46 ns | x in [−20, 20]; two-phase (the sweep falls back to the accurate path on 2.4·10⁻⁴ of arguments) |
| `math/exp_stdlib_f64_exp` | 16 ns | 16 ns | the stdlib builtin, same arguments (not used: ADR-006) |
| `math/exp_m1` | 52 ns | 53 ns | x in [−1, 1] |
| `math/ln` | 57 ns | 58 ns | x in [0.001, 1000] |
| `math/ln_stdlib_f64_ln` | 38 ns | 38 ns | the stdlib builtin, same arguments (not used: ADR-006) |
| `math/ln_1p` | 94 ns | 95 ns | x in [−0.5, 1]; ln's core on the exact split 1 + x = s + t |
| `math/powi` | 133 ns | 135 ns | δ in [0, 1), n in [1, 1000]: `repeated_game_discount`'s `powi(δ, n)` as the correctly rounded `pow` |

The JSON layer (M1 parts 3a and 3b, 2026-12-02; `taskset -c 2 cyrius bench`, the lowest of five interleaved runs at
part 3b, load 4–5). Part 3a first recorded the writes at 7.05 and 4.67 µs. Those two runs were consistent with each
other but taken under heavier contention, so they are superseded here. 1.1.0 benchmarks no serde; for scale, pramana
measured serde_json's table-driven f64 text (zmij) at about 20 ns.

| Benchmark | Cyrius 2.0.0 | Cyrius 2.0.1 | Notes |
|---|---|---|---|
| `json/write_f64` | 3.04 µs | 3.02 µs | an f64 in [0, 1) with its 16–17 shortest digits, in serde_json's form: fmtf's exact bignum printer (Burger and Dybvig, no tables), vendored from impetus and recorded here, not changed; pramana measured it at 2.8 µs below 10⁶ and 13.9 µs over all bit patterns |
| `json/error_to_json` | 2.08 µs | 2.02 µs | `{"ComputationError":"bids[3] must be in [0, 1], got -0.5"}` from a validator's record: the message's f64 in Rust's Display (the same printer), then the escaped document |
| `json/error_from_json` | 1.91 µs | 1.92 µs | the same document read back into a record: the pre-pass, a pool claim, bayan's parse into the claim, the newtype variant and the String (UTF-8 checked), the copy into the caller's buffer, the release |
| `json/read_f64` | 1.02 µs | 955 ns | `0.30000000000000004` read: the same path with the f64 reader |
| `pool/claim_release_4k` | 20 ns | 21 ns | one scratch claim and its release (a slot already big enough: two compare-and-swaps) |

The sort and the adjacency (M1 part 4, 2026-12-02; `taskset -c 2`, the lowest of six runs at load 5–6 on the shared
machine; the highest were up to twice these). 1.1.0's benchmarks of the functions that sort (Gini, Lorenz) and of the
networks come with their modules (M2b, M3).

| Benchmark | Cyrius 2.0.0 | Cyrius 2.0.1 | Notes |
|---|---|---|---|
| `sort/f64_1e6` | 129 ms | 116 ms | 10⁶ distinct uniforms by total order: keys in place, an introsort, keys back. On probe 4's array (many duplicates), 152 ms against the probe's stand-in's 614 ms, measured together |
| `sort/select_median_1e6` | 20.8 ms | 18.7 ms | the median of 10⁶ distinct uniforms; on probe 4's array 23 ms, the same as the probe's quickselect, measured together |
| `sort/f64_1000` | 129 µs | 70.2 µs | 1,000 uniforms (Gini's benchmark size), the Lcg fill included |
| `adjacency/build_ba_1e4_m3` | 2.77 ms | 1.89 ms | 10⁴ nodes, each linked to 3 earlier ones drawn by the Lcg (probe 2's BA-like build: 4.4 ms; M1 part 4: 4.06 ms; M3a's review, the pushes in place: 2.88 ms; M3b's, plain counters and the pushes written out: 2.77 ms at load 7) |
| `adjacency/build_drop_50` | 8.94 µs | 8.49 µs | a 50-node graph, 3 edges per node, built and dropped (probe 2: 20 µs; M1 part 4: 14.8 µs; M3a's review: 9.52 µs; M3b's: 8.94 µs at load 7). M1 measured the counter's atomic adds at 3 % of it; M3b's review measured them at a third of a bare allocate-and-free pair, and counts plainly while single-threaded |

The network (M3a, 2026-12-03; `taskset -c 2`, the lowest of three runs at load 3.5, within 1.6 % of each other).
1.1.0 has no benchmark of a build through `add_edge`, of the JSON, or of the distribution; its generators' twins come
in M3b.

| Benchmark | Cyrius 2.0.0 | Cyrius 2.0.1 | Notes |
|---|---|---|---|
| `network/build_lattice_1000_10` | 356 µs | 395 µs | `new(1000)` and 5,000 `add_edge` (each node to its 5 clockwise neighbours, every list grown from empty to 10), then `drop`: 71 ns an edge. Before M3a's review's in-place pushes, 576 µs; at M3a, 411 µs; M3b's plain allocation counters and written-out pushes took it to 356 µs (M3c part 1, load 3.4–4.0) |
| `network/to_json_100` | 205 µs | 18.5 µs | the 100-node, k = 4 lattice (400 entries) as serde_json writes it: 3,788 bytes, every weight through fmtf's exact printer in 2.0.0; from 2.0.1 an integral weight is written directly, and the writer stores its bytes straight into the reserved room |
| `network/from_json_100` | 381 µs | 373 µs | the same document read back and validated: the pre-pass (61 µs), bayan's parse (about 275 µs; a bayan addendum drafted), the network built and validated (about 45 µs). Before the review sized the arena to parse once, 608 µs |
| `network/degree_distribution_100` | 418 ns | 446 ns | the lattice's distribution into a caller buffer: two passes over the 100 lists |

### 2.0.3 against 2.0.2

2.0.2's code built with cyrius 6.7.18 against 2.0.3's built with 6.7.24 (2026-12-24). The same benchmark file, with a
tenth of the iterations and the thread's CPU time for its clock, runs from both binaries in turn, ten rounds; each
figure is the minimum of its ten. The machine was loaded (58–72 on 16 threads), so the figures are about twice the
columns above and only the ratios are the result. They hold for the pair of versions, not for sangha's own changes
alone: most rows have the same source, and there the compiler is the difference.

- `json/*` and `network/*_json_100`: bayan 1.11.7 parses and prints, with no pre-pass and no vendored printer.
- `network/barabasi_albert_100_3` and `network/watts_strogatz_1000_10`: the lists' first blocks lie beside the table
  (ADR-008's 2.0.3 amendment).
- `coalition/shapley_value_10p` and `_20p_cyrius`: with 2.0.2's source they took 1.28 and 1.32 of the old time, since
  6.7.24 keeps other variables than the subset mask in its registers. The walk is a function of its own now.

| Benchmark | 2.0.2 on cyrius 6.7.18 | 2.0.3 on cyrius 6.7.24 | Ratio |
|---|---|---|---|
| `math/lcg_next_u64` | 7 ns | 6 ns | 0.86 |
| `math/lcg_next_f64` | 9 ns | 8 ns | 0.89 |
| `math/lcg_next_index_1000` | 9 ns | 7 ns | 0.78 |
| `math/mean_1000` | 3.51 µs | 3.23 µs | 0.92 |
| `math/clamp01` | 27 ns | 20 ns | 0.74 |
| `math/exp` | 82 ns | 67 ns | 0.82 |
| `math/exp_stdlib_f64_exp` | 31 ns | 28 ns | 0.90 |
| `math/exp_m1` | 98 ns | 73 ns | 0.74 |
| `math/ln` | 116 ns | 79 ns | 0.68 |
| `math/ln_stdlib_f64_ln` | 43 ns | 40 ns | 0.93 |
| `math/ln_1p` | 168 ns | 117 ns | 0.70 |
| `math/powi` | 228 ns | 150 ns | 0.66 |
| `json/write_f64` | 6.38 µs | 2.46 µs | 0.39 |
| `json/error_to_json` | 4.22 µs | 1.78 µs | 0.42 |
| `json/error_from_json` | 4.13 µs | 1.20 µs | 0.29 |
| `json/read_f64` | 2.03 µs | 807 ns | 0.40 |
| `pool/claim_release_4k` | 41 ns | 25 ns | 0.61 |
| `sort/f64_1e6` | 172 ms | 144 ms | 0.84 |
| `sort/select_median_1e6` | 28.4 ms | 23.4 ms | 0.82 |
| `sort/f64_1000` | 112 µs | 85.5 µs | 0.76 |
| `adjacency/build_ba_1e4_m3` | 6.05 ms | 5.01 ms | 0.83 |
| `adjacency/build_drop_50` | 18.7 µs | 12.4 µs | 0.66 |
| `population/sir_step` | 83 ns | 59 ns | 0.71 |
| `population/logistic_growth` | 37 ns | 28 ns | 0.76 |
| `influence/conformity_threshold` | 26 ns | 18 ns | 0.69 |
| `influence/bass_diffusion` | 47 ns | 34 ns | 0.72 |
| `group/social_loafing` | 34 ns | 21 ns | 0.62 |
| `opinion/deffuant_interaction` | 45 ns | 28 ns | 0.62 |
| `opinion/echo_chamber_index_100` | 1.54 µs | 987 ns | 0.64 |
| `inequality/gini_coefficient_100` | 2.74 µs | 1.75 µs | 0.64 |
| `inequality/lorenz_curve_1000` | 86.2 µs | 54.4 µs | 0.63 |
| `game_theory/find_nash_equilibria` | 58 ns | 36 ns | 0.62 |
| `game_theory/ipd_tft_vs_defect_1000` | 39.4 µs | 27.6 µs | 0.70 |
| `network/density_100` | 1.82 µs | 1.28 µs | 0.70 |
| `network/barabasi_albert_100_3` | 44.4 µs | 19.6 µs | 0.44 |
| `network/watts_strogatz_1000_10` | 604 µs | 345 µs | 0.57 |
| `network/clustering_coefficient` | 315 ns | 219 ns | 0.70 |
| `network/average_clustering_ba_500` | 627 µs | 482 µs | 0.77 |
| `network/shortest_path_100` | 3.20 µs | 2.07 µs | 0.65 |
| `network/average_path_length_50` | 87.5 µs | 66.9 µs | 0.76 |
| `network/betweenness_centrality_50` | 315 µs | 247 µs | 0.78 |
| `network/build_lattice_1000_10` | 942 µs | 545 µs | 0.58 |
| `network/to_json_100` | 37.8 µs | 25.0 µs | 0.66 |
| `network/from_json_100` | 781 µs | 414 µs | 0.53 |
| `network/degree_distribution_100` | 931 ns | 596 ns | 0.64 |
| `collective/borda_count_50v_5c` | 7.00 µs | 4.64 µs | 0.66 |
| `collective/condorcet_50v_10c` | 20.7 µs | 15.8 µs | 0.76 |
| `collective/jury_theorem_101` | 5.44 µs | 4.17 µs | 0.77 |
| `collective/wisdom_median_1001` | 22.5 µs | 16.2 µs | 0.72 |
| `collective/wisdom_trimmed_mean_1001` | 65.7 µs | 48.5 µs | 0.74 |
| `coordination/public_goods_100` | 1.65 µs | 1.21 µs | 0.74 |
| `coordination/auction_100` | 1.14 µs | 805 ns | 0.71 |
| `coordination/tragedy_100` | 1.48 µs | 902 ns | 0.61 |
| `coordination/folk_theorem` | 38 ns | 22 ns | 0.58 |
| `coordination/repeated_discount` | 289 ns | 183 ns | 0.63 |
| `coordination/repeated_discount_near_one` | 244 ns | 156 ns | 0.64 |
| `coalition/shapley_value_10p` | 86.5 µs | 61.9 µs | 0.72 |
| `coalition/is_core_stable_10p` | 10.8 µs | 6.66 µs | 0.62 |
| `coalition/shapley_value_20p_cyrius` | 179 ms | 127 ms | 0.71 |
| `trust/reputation_aggregate_100` | 1.22 µs | 808 ns | 0.66 |
| `trust/trust_decay` | 113 ns | 81 ns | 0.72 |
| `trust/propagation_100_chain` | 5.86 µs | 4.40 µs | 0.75 |
| `trust/propagation_signed_50` | 11.2 µs | 7.58 µs | 0.68 |
| `contagion/hatfield_100` | 11.4 µs | 8.72 µs | 0.77 |
| `contagion/sis_step` | 76 ns | 53 ns | 0.70 |
| `contagion/mood_propagation_100` | 7.85 µs | 5.36 µs | 0.68 |
| `contagion/contagion_threshold_ws_200` | 1.70 ms | 1.19 ms | 0.70 |
