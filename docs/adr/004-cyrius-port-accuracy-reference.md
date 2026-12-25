# ADR-004: Port to Cyrius, with Rust 1.1.0 as the Functional Spec and Accuracy as the Reference

**Status**: Accepted
**Date**: 2026-12-02 (the maintainer accepted the port plan's decisions P1–P13: "Accept all")

## Context

AGNOS libraries are moving from Rust to Cyrius; kimiya, ushma, pramana and rasayan have already shipped their ports
as 2.0.0. sangha 1.1.0 (2026-12-01) was a full P(-1) audit: the Watts-Strogatz rewiring rate, Barabási-Albert with
`m = 1`, the tragedy-of-commons payoff, exact signed trust propagation, panic-free validated deserialisation and
overflow reporting were all fixed. That makes it a corrected model rather than a list of exceptions.

A port needs something to check each value against. The earlier ports ran their frozen Rust crate through a Rust
generator. pramana (its ADR 010) and rasayan (its ADR 0005) both had to remove that generator mid-port: it kept the
project dependent on the language it was leaving, and it defined "correct" as "what Rust printed on one glibc". The
maintainer's direction for sangha: *"rust is the functionality parity while we want accuracy as any created
oracles... but not in rust as we are moving away from that language, we do not want to make it an additional
dependency."*

## Decision

sangha 2.0.0 is a Cyrius library. The plan of record is `docs/development/sangha-port-plan.md`, and the decisions
P1–P13 in its §0.2 are accepted as written. In short:

- **Everything ports** (P1): 98 public functions and methods, JSON codecs for all 26 types, all 426 tests, the 39
  benchmarks and the example. `std`/`no_std`/`full` collapse into one `[lib]`. The deprecated no-op features have
  nothing to port.
- **Rust 1.1.0 is the functional spec** (P2). The crate moves to `rust-old/` as tagged (`24976de`). It is read as
  text, never compiled or run, never edited, never re-released. Where it is wrong, the port does it right and ADR-005
  records the difference. The roadmap's known model limitations port as 1.1.0 has them.
- **The reference is accuracy, and no Rust runs in the tooling** (P3). Every golden value is its function evaluated
  in binary64, in the source's operation order, with every primitive correctly rounded: Python's binary64 arithmetic,
  MPFR through ctypes, Python integers. Two independent Python models and the port must agree on every row, and a
  third check reports each row's distance from the exact answer. The corpus is committed, with a 20 MB budget.
- **Correctly rounded primitives** (P4, ADR-006), **range-edge sweeps inside each milestone** (P5), **the `sng_`
  prefix** (P6), **serde-compatible JSON** (P7, ADR-007), **one adjacency type, a scratch pool and fallible
  allocation** (P8–P9, ADR-008).
- **Seeded generators are bit-identical** (P10). **Iterative code is transcribed exactly** (P11). **Where the spec
  is unspecified, the port fixes a rule** (P12, ADR-005 rows 9–10). **Errors carry 1.1.0's messages** (P13, ADR-005
  row 1).
- **Initialization**: `cyrius port` on Cyrius 6.7.18, then the repairs in the plan's §4 step 2.
- **ADR-001 carries over.** Domain modules still never use each other. In place of "only `error.rs`", they share a
  foundation layer: `error`, `math`, `crmath`, `json`, `adjacency`, `pool`, `sort` and `constants`. (`crmath` left it
  in 2.0.3: its functions are ganita's, which `math` calls. ADR-006.)

## Consequences

**Positive**:
- Correctness is measured, not asserted. Every public function is checked row by row against an accurate model,
  and two independent readings of the Rust text must agree.
- The project verifies itself with Cyrius, Python and MPFR alone; no Rust toolchain is needed for anything.
- Results are the same bits on every target (x86_64 ELF, PE and aarch64).
- Consumers' world seeds keep producing the same networks.

**Negative**:
- No run of the original code checks the models. A misreading of the Rust text that both the Python model and the
  port share would pass. The guards against that are the 426 ported tests, a second Python model written separately,
  and the exact-distance report.
- `powi` becoming a correctly rounded `pow`, and the fixed rules for unspecified orders, change last bits relative to
  1.1.0 in a few places (ADR-005 rows 8–10).

**Neutral**:
- The Rust CI, scripts, benchmark history and Rust-era docs move under `rust-old/`.
- bhava, the only crates.io dependent (2.0.0, `sangha = "^1"`), keeps building against sangha 1.1.0 until it ports.

## Alternatives considered

- **A Rust oracle crate in `scripts/`** (kimiya's method). Rejected by the maintainer: it makes Rust a dependency of
  the port, and it defines correct as one implementation's bits.
- **Port without a reference.** Hand-checked values drift; the sibling corpora caught defects their tests did not.
- **Fix the known limitations first in a Rust 1.2.0.** Rejected: 1.1.0 already batched the fixes, and model changes
  belong in a release of their own (2.1.x).
