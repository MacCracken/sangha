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
- **Cyrius:** `cyrius bench` on cyrius 6.7.18, x86_64 ELF, from M1.
- **Machine:** AMD Ryzen 7 5800H, Linux 7.3, both columns.

| Benchmark | Rust 1.1.0 | Run | Cyrius 2.0.0 | Cyrius / Rust |
|---|---|---|---|---|
| `inequality/gini_coefficient_100` | 321 ns | B | — | — |
| `inequality/lorenz_curve_1000` | 14.9 µs | B | — | — |
| `population/sir_step` | 7.84 ns | B | — | — |
| `population/logistic_growth` | 3.46 ns | A | — | — |
| `game_theory/find_nash_equilibria` | 21.2 ns | A | — | — |
| `network/clustering_coefficient` | 36.8 ns | B | — | — |
| `network/average_clustering_ba_500` | 84.4 µs | A | — | — |
| `network/density_100` | 225 ns | A | — | — |
| `network/shortest_path_100` | 532 ns | B | — | — |
| `network/average_path_length_50` | 14.5 µs | A | — | — |
| `network/betweenness_centrality_50` | 40.5 µs | B | — | — |
| `network/barabasi_albert_100_3` | 6.66 µs | A | — | — |
| `network/watts_strogatz_1000_10` | 112 µs | A | — | — |
| `opinion/deffuant_interaction` | 7.28 ns | A | — | — |
| `opinion/echo_chamber_index_100` | 156 ns | A | — | — |
| `influence/conformity_threshold` | 9.98 ns | A | — | — |
| `influence/bass_diffusion` | 4.95 ns | B | — | — |
| `group/social_loafing` | 8.06 ns | B | — | — |
| `collective/borda_count_50v_5c` | 818 ns | B | — | — |
| `collective/jury_theorem_101` | 889 ns | B | — | — |
| `collective/condorcet_50v_10c` | 2.17 µs | B | — | — |
| `collective/wisdom_median_1001` | 2.47 µs | B | — | — |
| `collective/wisdom_trimmed_mean_1001` | 4.51 µs | B | — | — |
| `coalition/shapley_value_10p` | 15.8 µs | B | — | — |
| `coalition/is_core_stable_10p` | 988 ns | B | — | — |
| `coordination/public_goods_100` | 172 ns | B | — | — |
| `coordination/auction_100` | 179 ns | B | — | — |
| `coordination/tragedy_100` | 385 ns | B | — | — |
| `coordination/folk_theorem` | 8.26 ns | B | — | — |
| `coordination/repeated_discount` | 11.4 ns | B | — | — |
| `coordination/repeated_discount_near_one` | 27.2 ns | A | — | — |
| `contagion/hatfield_100` | 788 ns | A | — | — |
| `contagion/sis_step` | 9.23 ns | A | — | — |
| `contagion/mood_propagation_100` | 439 ns | A | — | — |
| `contagion/contagion_threshold_ws_200` | 96.4 µs | A | — | — |
| `trust/propagation_100_chain` | 890 ns | A | — | — |
| `trust/propagation_signed_50` | 1.17 µs | A | — | — |
| `trust/reputation_aggregate_100` | 108 ns | A | — | — |
| `trust/trust_decay` | 7.77 ns | A | — | — |

### Cyrius only

The foundation the twins build on; 1.1.0 benchmarks none of it. `taskset -c 3 cyrius bench`, three runs, the lower
of each (M1 part 2a, 2026-12-02, load 4.7):

| Benchmark | Cyrius 2.0.0 | Notes |
|---|---|---|
| `math/lcg_next_u64` | 5 ns | one MMIX step |
| `math/lcg_next_f64` | 8 ns | the step, `>> 11`, `f64_from`, one multiply |
| `math/lcg_next_index_1000` | 8 ns | Barabási-Albert's stub draw |
| `math/mean_1000` | 2.64 µs | the plain-sum branch, 2.6 ns an element |
| `math/clamp01` | 13 ns | was 24 ns with `_sng_is_nan` calls in `max` / `min` (CHANGELOG, Performance) |
