# Contributing to Sangha

Thank you for considering a contribution! sangha is mid-port from Rust to Cyrius. The Cyrius library (2.0.0) is built
in `src/` against the frozen Rust 1.1.0 crate in `rust-old/`, its functional spec. Never edit `rust-old/`: the Rust
1.x contribution guide is `rust-old/CONTRIBUTING.md`, kept for the record.

## Development Workflow

1. Fork and clone the repository
2. Create a feature branch from `main`
3. Make your changes (Cyrius sources in `src/`)
4. Run the cleanliness check below
5. Open a pull request

## Prerequisites

- The Cyrius toolchain at the version pinned in `cyrius.cyml` (`[package].cyrius`)
- Python 3 with MPFR (`libmpfr.so.6`), for the reference tooling in `scripts/oracle/` (from M0 step 5). No Rust
  toolchain is needed (ADR-004)

## Cleanliness check

```sh
cyrius deps --locked
cyrius build src/main.cyr build/sangha
cyrius test                 # warning-free, not just passing
cyrius test --bounds
cyrius bench
cyrius audit                # fmt, lint, docs, tests, bench — check its exit status, never pipe it through tail
python3 -I -B scripts/oracle/gen.py --check .   # golden rows and generated data current (from M0 step 5)
python3 -I -B scripts/oracle/validate.py .       # every golden row against a second, independent model
```

Every change to the port is checked against the golden rows, whose values are accurate (ADR-004: the algorithm in
binary64 with correctly rounded primitives; see the [port plan](docs/development/sangha-port-plan.md), §5).

## Porting a Module

Modules port in the order of the [port plan](docs/development/sangha-port-plan.md) (§6), one milestone part at a time:

1. Create `src/<module>.cyr` and add it to the `[lib]` module list in `cyrius.cyml` in dependency order (no `src/`
   file includes another). Domain modules use only the foundation layer, never each other (ADR-001, ADR-008).
2. Generated constants come from `rust-old/`'s source text (`scripts/oracle/gen.py`, checked by `validate.py`).
   Never type them by hand.
3. Public names carry the `sng_` / `SNG_` / `Sng` prefix, private helpers `_sng_` (ADR-004, P6).
4. Add golden parity rows (`tests/golden/<module>.tsv`), single-step and trajectory rows for stateful code, the
   module's Rust tests as `.tcyr` tests (with `# rust <file>: <test>` markers), and a `.bcyr` twin for every Rust
   benchmark.
5. Any deliberate difference from sangha 1.1.0's behaviour gets an ADR-005 row.

## Code Style

- `cyrius fmt` and `cyrius lint` clean; `cyrius doc --check`: every public fn documented
- Append-only enums (`SNG_` members); `#must_use` on pure functions
- No aborts in library code: no `+?`, `-?`, `*?`, `assert_fatal`, `result_unwrap`, `vec_push`/`vec_get`/`vec_set`
- Every caller-sized allocation checked, and per-call scratch from the pool (ADR-008)
- See `CLAUDE.md` for the f64 hygiene rules and the toolchain workarounds

## Testing

- `.tcyr` tests in `tests/`, run by `cyrius test`, warning-free; `cyrius test --bounds`
- The golden corpus, replayed by the parity harness on x86_64 ELF, PE and aarch64
- Target: 80%+ coverage (`cyrius coverage --exec`)

## Commits

- Use conventional-style messages: `feat:`, `fix:`, `refactor:`, `test:`, `docs:`, `ci:`
- One logical change per commit

## License

By contributing, you agree that your contributions will be licensed under GPL-3.0-only (see [LICENSE](LICENSE)).
