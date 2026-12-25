# Security Policy

## Supported Versions

| Version | Supported |
|---------|-----------|
| 2.0.x (Cyrius) | Yes |
| 1.x (Rust, frozen in `rust-old/`, on crates.io) | No: 1.1.0 is the last Rust release |
| < 1.0   | No        |

## Reporting a Vulnerability

If you discover a security vulnerability in this project, please report it
responsibly through **GitHub Security Advisories**:

1. Go to the [Security tab](../../security/advisories) of this repository.
2. Click **"Report a vulnerability"**.
3. Fill in the details and submit.

**Do not open a public issue for security vulnerabilities.**

## Response Timeline

| Action | Target |
|---|---|
| Acknowledgement | Within **48 hours** |
| Initial assessment | Within **5 business days** |
| Fix for critical severity | Within **14 days** |
| Fix for high severity | Within **30 days** |
| Fix for moderate/low severity | Next scheduled release |

## Scope

This policy covers the published API. Vulnerabilities in dependencies should
be reported to the respective upstream projects (and flagged here if they
affect users).

## Design Principles

Sangha follows these security-relevant design principles:

- **Zero panics**: No `unwrap()`, `expect()`, or unchecked indexing in library code. All operations return `Result`.
  The Cyrius port keeps this: no aborting operator or stdlib verb in `src/`, every integer division guarded, every
  caller-sized allocation checked (ADR-008).
- **Input validation at boundaries**: Every public function validates parameters before computation. NaN, infinity, negative values, and out-of-bounds indices are rejected.
- **No I/O**: Pure computation library with no file, network, or system access.
- **Minimal dependencies**: Rust 1.1.0 depends on `serde`, `thiserror` and `libm` only. The Cyrius port depends on the
  Cyrius stdlib alone, at the version its `cyrius.cyml` pins and with the hashes in `cyrius.lock`. It carries no
  vendored copy of a sibling's code since 2.0.3 (ADR-006, ADR-007).
- **Supply chain**: Rust 1.x used `cargo-audit` and `cargo-deny`. The Cyrius port uses `cyrius audit`,
  `cyrius deps --locked` against the committed `cyrius.lock`, and `cyrius fuzz` on every reader of untrusted input.
- **Checked arithmetic**: Floating-point validation via `validate_finite`, `validate_positive`, `validate_non_negative` helpers. No silent NaN propagation.
- **Serde safety**: Every type with invariants validates them during deserialization, so malformed or hostile JSON is rejected at the boundary. Public fields can still be edited after construction; such types also expose `validate()`, and every algorithm re-checks the structure it indexes, so an inconsistent value yields an error rather than a panic.
- **What the Cyrius records can't check.** A record's counts and values are checked like Rust's fields. A pointer
  field edited to null with a count behind it, or a negative count, is refused as a malformed slice where the record
  is read, written or cloned (2.0.1). A pointer field (a game's `values`, an adjacency's `table`) edited to some other
  invalid address is not detected. Neither Rust's safe code nor sangha's constructors can make one, so it is the
  caller's responsibility (M5's review).
- **Buffers and their inputs.** A buffer overlapping a contagion step's input, or laid over a network's table of
  lists, is refused. `lorenz_curve` and `tragedy_of_commons_round` give the same result for any overlap (2.0.1). One
  laid inside an adjacency list's entries can only give a wrong result, never a crash (ADR-008).
- **Untrusted JSON.** Every `sng_*_from_json` refuses a document nested past 128 containers, a limit it gives bayan with
  each parse, whatever bayan's writable `_JP_MAX_DEPTH` is set to (2.0.1). A reader builds the document's whole tree
  before it reads it, in up to about 40 bytes of memory a byte of text, even when it then refuses the document
  (ADR-007's 2.0.3 amendment). Bound the length of a document you did not write before you read it.
- **Untrusted networks.** `sng_trust_propagation` runs one layer a hop until a layer changes nothing. On some valid
  networks that never happens, so it runs all `max_hops` layers, as 1.1.0 does (38 ns a layer on 3 agents). Bound
  `max_hops` for a network you did not build.
- **Process-wide state.** sangha's mutable globals are tables and counters any code in the process can write: the
  prisoner's dilemma payoffs, which `sng_prisoners_dilemma` and the iterated game read, `SNG_DUNBAR_LAYERS`, which
  consumers read, and the pool's counters. In-process code is trusted. `_sng_*` names are internal: `_sng_alloc_fail_after`, the suite's allocation-failure hook, is in
  the bundle and fails a later allocation in any thread. The stdlib's `VEC_CAP_MAX` is a writable global too: a
  document's array of more elements, or its object of more members, is refused as out of memory.
- **Threads.** Functions keep no results between calls, and the per-call scratch pool claims its slots atomically
  (ADR-008). sangha's suite has no threaded test yet, so calls from several threads are untested.

## Disclosure

We follow coordinated disclosure. Once a fix is released, we will publish a
security advisory crediting the reporter (unless anonymity is requested).
