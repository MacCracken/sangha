# sangha — Current State

> Refreshed every milestone part. `CLAUDE.md` is preferences/process/procedures (durable); this file is **state**
> (volatile).

## Version

**1.1.0** in `VERSION` until the port's release milestone (M7) sets 2.0.0. The Rust crate stays at **1.1.0**, frozen in
`rust-old/` as the functional spec (tag `1.1.0`, `24976de`, published to crates.io).

## Toolchain

- Cyrius **6.7.18** (`cyrius.cyml` `[package].cyrius`)
- Reference tooling: Python 3 (standard library) with `libmpfr.so.6` through ctypes, from M0 step 5. No Rust.

## Port progress

Plan of record: [`sangha-port-plan.md`](sangha-port-plan.md). The maintainer accepted P1–P13 on 2026-12-02 ("Accept
all"); ADR-004 records them.

| Milestone | Status |
|---|---|
| M0 step 0 — freeze | ✅ tag `1.1.0` at `24976de`, published to crates.io. The Rust benchmark record: two full runs of the 1.1.0 code (A 2026-12-02T00:36Z, B 21:42Z at `3cfbb35`), the per-row minimum in `docs/benchmarks-rust-v-cyrius.md` (load on the shared machine inflated different groups in each). crates.io reverse dependencies: bhava 2.0.0 only. The spec's environment (rustc 1.100.0, x86_64) recorded for history only |
| M0 step 1 — scaffold | ✅ `cyrius port` (6.7.18) after removing `target/`: the crate in `rust-old/` (8,043 lines of Rust, `LINES_OF_SOURCE.txt`), with the scaffold also moving `Makefile`, `deny.toml`, `codecov.yml`, `rust-toolchain.toml` and the bench record. By hand: the three Rust scripts, the architecture overview, the usage and integration guides, the Rust workflows, the Rust README and CONTRIBUTING |
| M0 step 2 — repairs | ✅ `CLAUDE.md` rewritten for Cyrius; the roadmap and ADR index restored (the scaffold overwrote them); ADRs 004–008; this file; CI (build, test, bounds, bench, audit; the reference job joins at step 5); README, CONTRIBUTING, SECURITY, CHANGELOG; `.gitignore` rewritten; the getting-started guide |
| M0 step 3 — `cyrius.cyml` | 🟡 base done: `version = "${file:VERSION}"`, `cyrius = "6.7.18"`, the scaffold's `[deps] stdlib` until M1 sets the library's own, `[test] stdlib = ["assert", "bench"]`; `lib/` vendored with `cyrius.lock` (27 deps); the stubs documented. `cyrius build`, `test` (no warnings), `test --bounds`, `bench`, `audit`, `deps --locked` and `vet` all clean. `[lib]` lands at M1 |
| M0 steps 4–10 | ⏳ next: the math check, the oracle tooling, the constants, the harness, the baselines, the probes |
| M1–M7 | ⏳ |

## Source

Nothing ported yet. `src/main.cyr` and the `tests/sangha.{tcyr,bcyr,fcyr}` stubs are the scaffold's.

| Rust module (spec) | Code lines | Public fns | Unit tests | Cyrius module | Status |
|---|---|---|---|---|---|
| `error.rs` | 128 | — | 11 | `src/error.cyr` | M1 |
| `math.rs` | 93 | — | 7 | `src/math.cyr` | M1 |
| `population.rs` | 97 | 7 | 21 | `src/population.cyr` | M2a |
| `influence.rs` | 45 | 3 | 15 | `src/influence.cyr` | M2a |
| `group.rs` | 47 | 3 | 16 | `src/group.cyr` | M2a |
| `opinion.rs` | 86 | 4 | 23 | `src/opinion.cyr` | M2b |
| `inequality.rs` | 56 | 2 | 18 | `src/inequality.cyr` | M2b |
| `game_theory.rs` | 119 | 8 | 16 | `src/game_theory.cyr` | M2b |
| `network.rs` | 487 | 17 | 62 | `src/network.cyr` | M3 |
| `collective.rs` | 249 | 8 | 45 | `src/collective.cyr` | M4a |
| `coordination.rs` | 334 | 16 | 60 | `src/coordination.cyr` | M4b |
| `coalition.rs` | 216 | 9 | 32 | `src/coalition.cyr` | M5a |
| `trust.rs` | 272 | 10 | 39 | `src/trust.cyr` | M5b |
| `contagion.rs` | 348 | 11 | 46 | `src/contagion.cyr` | M6 |
| **Total** | **2,595** (with `lib.rs`) | **98** | **411** (+ 14 integration, 1 doc) | | |

## Tests and benchmarks

- Rust 1.1.0 (the record, never run again): 411 unit + 14 integration + 1 doc test; 39 criterion benchmarks, the record
  in `rust-old/bench-history.csv` and its column in `docs/benchmarks-rust-v-cyrius.md`.
- Cyrius: the scaffold's smoke test (2 asserts) and no-op bench.

## Consumers

| Consumer | Language | Uses | Notes |
|---|---|---|---|
| bhava | Rust (2.0.0 on crates.io) | `sangha = "^1"`, optional `sociology` feature, `default-features = false`; 20 calls in `src/sociology.rs` | the only crates.io reverse dependency (2026-12-02); keeps 1.1.0 until it ports |
| kiran / joshua | — | NPC social behaviour | no local repo; not a crates.io dependent |
| agnosai | Cyrius | — | does not use sangha |
| bodh | Rust | — | does not use sangha |

## Upstream

Drafts go in `docs/development/issues/` (from M0 step 10); the ledger is the port plan's §8.
