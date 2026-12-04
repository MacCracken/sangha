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
  Cyrius stdlib alone, plus vendored, sha256-pinned copies of sibling routines (ADR-006, ADR-007).
- **Supply chain**: Rust 1.x used `cargo-audit` and `cargo-deny`. The Cyrius port uses `cyrius audit`,
  `cyrius deps --locked` against the committed `cyrius.lock`, and `cyrius fuzz` on every reader of untrusted input.
- **Checked arithmetic**: Floating-point validation via `validate_finite`, `validate_positive`, `validate_non_negative` helpers. No silent NaN propagation.
- **Serde safety**: Every type with invariants validates them during deserialization, so malformed or hostile JSON is rejected at the boundary. Public fields can still be edited after construction; such types also expose `validate()`, and every algorithm re-checks the structure it indexes, so an inconsistent value yields an error rather than a panic.
- **What the Cyrius records can't check.** A record's counts and values are checked like Rust's fields, but a pointer
  field (a game's `values`, an adjacency's `table`) edited to an invalid address is not detected. Neither Rust's safe
  code nor sangha's constructors can make one, so it is the caller's responsibility (M5's review). An output buffer
  overlapping a step's input is refused. One laid inside an adjacency list's entries can only give a wrong result,
  never a crash (ADR-008).
- **Threads.** Functions keep no results between calls, and the per-call scratch pool claims its slots atomically
  (ADR-008). sangha's suite has no threaded test yet, so calls from several threads are untested.

## Disclosure

We follow coordinated disclosure. Once a fix is released, we will publish a
security advisory crediting the reporter (unless anonymity is requested).
