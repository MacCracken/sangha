# Sangha — Claude Code Instructions

> **Core rule**: this file is **preferences, process, and procedures** — durable rules that change rarely. Volatile
> state (current version, port progress, module and test counts, consumers) lives in
> [`docs/development/state.md`](docs/development/state.md). Do not inline state here.

## Project Identity

**Sangha** (Sanskrit: community, assembly) — Sociology engine for social networks, game theory, and group dynamics

- **Type**: Flat library (Cyrius), ported from the Rust crate 1.1.0; the port ships as 2.0.0
- **License**: GPL-3.0-only
- **Language**: Cyrius. The toolchain is pinned in `cyrius.cyml` `[package].cyrius`
- **Version**: `VERSION` at the project root is the source of truth. Don't inline the number here
- **Functional spec**: sangha 1.1.0 (tag `1.1.0`), frozen at `rust-old/`. It says *what* to port and is read as text:
  never compiled or run, never edited, never re-released. The maintainer deletes it after the port
- **Reference**: accuracy (ADR-004). Every golden value is its function evaluated in binary64, in the source's
  operation order, with correctly rounded primitives (MPFR). No Rust runs anywhere
- **Plan of record**: [`docs/development/sangha-port-plan.md`](docs/development/sangha-port-plan.md), with the ADRs in
  [`docs/adr/`](docs/adr/) (004–008 for the port)

## Goal

sangha owns sociology for AGNOS: social networks (generators, clustering, paths, centrality), game theory (2×2
games, coalitions, coordination and the commons), collective choice (voting, the wisdom of crowds, juries), opinion
dynamics, influence, group processes, inequality, trust, emotional contagion and population epidemics.

## Consumers

kiran/joshua (NPC social behavior, faction dynamics), agnosai (multi-agent coordination), bhava (social context for
emotion), bodh (group decision-making). The current list, and which consumers use the Rust crate, is in `state.md`.

## Quick Start

```sh
cyrius deps                                   # resolve dependencies (vendors lib/)
cyrius build src/main.cyr build/sangha        # compile
cyrius test                                   # run tests/*.tcyr (tests/parity.tcyr replays the golden corpus, from M0 step 7)
cyrius bench                                  # run the benchmarks
cyrius distlib                                # dist/sangha.cyr ([lib], from M1)
```

The reference side (Python 3 standard library plus `libmpfr.so.6`, nothing else):

```sh
python3 -I -B scripts/oracle/gen.py --check .        # golden rows and generated data files current
python3 -I -B scripts/oracle/validate.py .           # every golden row against a second, independent model
python3 -I -B scripts/oracle/exact.py . --check      # the accuracy report (every float row vs its exact answer)
python3 -I -B scripts/oracle/mpfr.py                 # the MPFR binding's self-checks
python3 -I -B scripts/oracle/crmath_tables.py        # the vendored primitives' tables against MPFR
python3 -I -B scripts/oracle/cr_verify.py --quick    # the vendored primitives against MPFR, on three targets
bash scripts/probes/run.sh                           # the M0 probes on x86_64, aarch64 (qemu) and PE (wine)
```

## Development Process

### P(-1): Scaffold Hardening (before any new features)

0. Read the roadmap, the port plan, the CHANGELOG and the open issues — know what was intended before auditing what was built
1. Test + benchmark sweep of the existing code
2. Cleanliness check (below)
3. Get baseline benchmarks
4. Internal deep review — gaps, optimizations, security, errors, docs
5. External research — domain completeness, missing capabilities, best practices, world-class accuracy
6. Cleanliness check — must be clean after the review
7. Additional tests/benchmarks from the findings
8. Post-review benchmarks — prove the wins
9. Repeat if heavy

### Cleanliness check

```sh
cyrius fmt --check <files>
cyrius lint <files>
cyrius vet src/main.cyr
cyrius doc --check <files>      # every public fn documented
cyrius build src/main.cyr build/sangha
cyrius test                     # must be warning-free, not just passing
cyrius test --bounds
cyrius bench
cyrius coverage --exec          # target ≥ 80 %
cyrius distlib && cyrius distlib --check   # dist/ is committed: it must be current (from M1)
cyrius deps --locked
cyrius audit                    # never pipe it through tail: you would read tail's exit status
```

`bash scripts/gates.sh` (from M0 step 8) runs all of the above, plus the reference-side checks and the parity corpus
on three targets (x86_64 ELF, PE, aarch64), with logs in `build/gates/`.

`cyrius test` must be **warning-free**. The f64 type diagnostics are warnings, not errors, and each one is a bug:
- *integer arithmetic with an f64 right operand*
- *f64 arithmetic with a non-f64 right operand*
- *an integer stored into an f64 slot*
- *comparison mixes f64 and integer*

### Work Loop / Working Loop (continuous)

1. Work phase — one module at a time, in the order the port plan gives
2. Cleanliness check
3. Test + benchmark additions: golden parity rows, single-step rows, trajectories, reference tests, JSON rows, benches
4. Run benchmarks, recorded against the Rust numbers (`docs/benchmarks-rust-v-cyrius.md`)
5. Internal review — performance, memory (no heap growth), security, correctness, and a surface-parity diff against `rust-old/src/`
6. Cleanliness check — must be clean after the review
7. Deeper tests/benchmarks from the review
8. Run benchmarks again — prove the wins
9. If the review was heavy, return to step 5
10. Documentation — CHANGELOG, `state.md`, roadmap, the port plan's tracking table
11. Version check — `VERSION` and `cyrius.cyml` (`${file:VERSION}`) in sync
12. Return to step 1

### Task Sizing

- **Low/Medium effort**: Batch freely — multiple items per work loop cycle
- **Large effort**: Small bites only — break into sub-tasks, verify each before moving to the next. Never batch large items together
- **If unsure**: Treat it as large. Smaller bites are always safer than overcommitting
- Each verified milestone part ends with a summary and a request to commit before the next part starts

### Refactoring

- Refactor when the code tells you to — duplication, unclear boundaries, performance bottlenecks
- Never refactor speculatively. Wait for the third instance before extracting an abstraction
- Refactoring is part of the work loop, not a separate phase
- Every refactor must pass the same cleanliness + benchmark gates as new code

## Key Principles

- **Everything ports** (P1). Every Rust module, public function, type, test, benchmark and the example has a Cyrius
  counterpart. If something seems to have none, grep `lib/` and the Cyrius docs first, then show the evidence and ask.
  No deferral without a written language reason (port plan §1.2).
- **Cyrius-native, not Rust-shaped.** Rust is the functional spec, not the design. Port each capability the way a
  Cyrius library builds it; record the form in an ADR when it differs from Rust (ADR-005).
- **The Rust code is frozen.** `rust-old/` is never edited and never re-released. Where its behaviour is wrong, the
  port does it right and an ADR-005 row records the difference.
- **Accuracy is the reference** (ADR-004). The correctness bar is the accurate value of the source's algorithm, within
  the class the port plan (§5) assigns. Two independent Python models (`gen.py`, `validate.py`) and the Cyrius port
  must agree on every row. **No Rust in the tooling**: no cargo step, no Rust crate, no Rust binary.
- **Transcribe iterative and stateful code exactly** (P11): the same operation order, iteration caps and termination
  tests (power iteration and its shifted retry, Brandes, trust propagation's layers, every step function). An
  algebraically equal rewrite is not a transcription.
- **Seeded generators are bit-identical** (P10). The `Lcg`, Watts-Strogatz and Barabási-Albert reproduce 1.1.0's
  networks for every seed.
- **Neighbour order is observable** (P8). An adjacency list keeps insertion order; never sort or dedup it in place.
- **Rust NaN semantics are load-bearing.** `clamp01` depends on `f64::max(NaN, 0.0) = 0.0`. Use the port's
  `_sng_min` / `_sng_max` / `_sng_clamp`, never the stdlib `f64_min` / `f64_max`, which differ on NaN and ±0.
- **Accuracy over glibc parity.** Transcendentals are correctly rounded (`_sng_cr_*`, ADR-006) and give the same bits
  on every target. Never pick a primitive because it matches glibc's bits.
- **Stdlib-first.** Use the Cyrius stdlib wherever it is non-aborting. Where it falls short, ship a stand-in with an
  `UPSTREAM(Ln)` note and file the gap upstream with the numbers (port plan §8).
- **Never skip benchmarks.** Numbers don't lie. Speed is measured, not gated. The dev box is shared: compare with
  pinned, interleaved runs.
- **Tests + benchmarks are the way.** Minimum 80%+ coverage target (`cyrius coverage --exec`).
- **Enums are append-only** with explicit values that are never renumbered (the Cyrius form of `#[non_exhaustive]`).
  Variant names are global, so they carry the `SNG_` prefix. Property functions `match` with an `_ =>` arm.
- **`#must_use` on all pure functions**, plus `#pure` where it applies.
- **No aborts in library code.** `src/` never uses `+?`, `-?` or `*?` (they exit the process), `assert_fatal`,
  `result_unwrap`, `vec_push` / `vec_get` / `vec_set` (they exit on a failed allocation or a bad index), an aborting
  `str_builder` grow, or `alloc_reset`. Errors return a value-form `Result` with an `SNG_ERR_*` code.
- **Result shapes** (ADR-005 amendments, probes 8 and 9):
  - A fallible scalar returns `Result` with the f64's bits as the `Ok` payload. Bind it `var t, v = f();`, then
    `var x: f64 = v;`; a single-variable bind is a compile error.
  - A fallible pair is a declared `(i64, f64, f64)`: the code, then the values. Bind it `var c, a, b = f(...);`;
    parentheses on the bind are refused.
  - Every fallible public function takes a trailing `err: *SngError = 0`, filled only on failure. Never a global or
    thread-local last error.
- **Validation fast path** (M2's review). A fallible function first tests all its arguments' ranges inline
  (finite: `x - x == 0.0`; positive: `x > 0.0 && x < _SNG_F64_INF`; non-negative: `x >= 0.0 && x < _SNG_F64_INF`;
  unit: `x >= 0.0 && x <= 1.0`; a count: `n >= 0`). Only when that fails does it run the `_sng_validate_*` chain,
  in 1.1.0's order, which alone writes the messages; a computed result's finite check is inline too, calling
  `_sng_finite_result` only to fill the record. Write it as `if (!(…)) { chain; if (c != SNG_ERR_NONE) return …; }`
  so a too-strict test only costs speed. A too-loose one fails a golden error row.
- **Guard every integer division.** `x / 0` and `INT64_MIN / -1` kill the process (SIGFPE); every `/` and `%` on
  integers has a divisor already validated non-zero.
- **Every caller-sized allocation is checked** (ADR-008): sizes through the checked-multiply helper, memory from
  `fl_alloc` or the pool, failure as `SNG_ERR_OUT_OF_MEMORY`. Per-call scratch comes from the pool, never the bump
  heap.
- **f64 hygiene.**
  - Bind every builtin/call result to a `: f64` local before using it in an operator or comparison.
  - The left operand decides the operator's type: write `x * 2.0`, never `2 * x`.
  - Where Rust writes `-x`, use unary minus on a typed `f64`, never `0.0 - x` (for x = +0 Rust gives −0).
  - Pass f64 literals as `3.0`, never `3`: an integer keeps its bits in an f64 slot.
  - Never put hex in a `const`: it is an integer.
  - No exponent notation in literals (a compile error at the pin); generated files write decimals positionally.
  - Elements read from a `vec` or untyped word are not f64 until bound to a `: f64` local.
- **Never test an f64 for truth** (`if (x)`, `!x`): it tests the raw bits (−0.0 and NaN are true). Compare explicitly.
- **`>>` is logical and `>>>` arithmetic** in Cyrius — the reverse of C and Java.
- **Results through out-pointers.** Constructors fill the caller's `out: *T` and return a code. `Vec` results go into
  a caller buffer with the count, or a freelist handle with `_drop` (ADR-005 rows 3–4).
- **Toolchain workarounds** (open issues at the pin; port plan §2 item 13).
  - Bind a struct-returning call to a local before storing it into a field (`s.f = g(t.e)` miscompiles).
  - Never put an attribute (`#must_use`, `#inline`) directly before a `var` or `const`; it attaches to the next fn.
  - Where `#must_use` warns falsely on `f()?;`, write the propagation out.
- **Constants and tables are generated, never typed by hand.** They come from `rust-old/`'s source text; `gen.py`
  writes them and `validate.py` checks every value.
- **Names** (ADR-004, P6): `sng_*` functions, `SNG_*` constants, enum members and error codes, `Sng<Type>` structs,
  `_sng_*` private helpers, plus the file-level `private` marker. Methods `Type::m` become `sng_<type>_<m>`.
- **Python hygiene**: always `python3 -I -B`. Model traps: `Fraction` loses a zero's sign, Python's division by zero
  raises, and subnormal results can double-round.
- Lines ≤ 120 characters (`cyrius audit` enforces it).
- Build with `cyrius build`, not raw `cat file | cc5` — the manifest auto-resolves deps
- Source files only need project includes — stdlib auto-resolves from `cyrius.cyml`, and every stdlib module the code
  uses must be listed in `[deps] stdlib` (an unlisted one resolves silently from the toolchain)
- `case` is a reserved word: never a variable name
- `var buf[N]` = N **bytes**, not N entries
- `p + n` on a typed pointer steps `n · sizeof(T)`, not n bytes

## DO NOT

- **Do not commit or push** — the user handles all git operations (commit, push, tag, staging and stash)
- **NEVER use `gh` CLI** — use `curl` to GitHub API only
- **Do not modify or delete `rust-old/`** — it is the functional spec, read as text, until the port is done; the
  maintainer deletes it then. No Rust fixes, no Rust releases, and never compile or run it
- **Do not add Rust to the tooling** — no cargo step, crate or binary in `scripts/`, the gates or CI (ADR-004)
- **Do not drop or defer Rust functionality** — everything ports
- Do not modify `lib/` files (vendored stdlib / dep snapshots)
- Do not hardcode toolchain versions in CI YAML — `cyrius = "X.Y.Z"` in `cyrius.cyml` is the source of truth
- Do not widen a parity tolerance class to make a row pass
- Do not add unnecessary dependencies — keep it lean
- Do not abort or panic in library code
- Do not break backward compatibility without a major version bump (after 2.0.0)
- Do not skip benchmarks before claiming performance improvements
- Do not skip tests before claiming changes work
- Do not commit `build/` or `rust-old/target/`

## Documentation Structure

```
Root files (required):
  README.md          — quick start, features, dependency stack, consumers, license
  CHANGELOG.md       — per-version changes (Added/Changed/Fixed/Removed)
  CLAUDE.md          — this file (development process, principles, DO NOTs)
  CONTRIBUTING.md    — fork, branch, cleanliness check, PR workflow
  SECURITY.md        — supported versions, scope, reporting
  CODE_OF_CONDUCT.md — Contributor Covenant
  LICENSE            — GPL-3.0

docs/:
  development/sangha-port-plan.md  — the port plan of record
  development/state.md             — live state
  development/roadmap.md           — the post-port releases
  development/port-parity.md       — measured parity baselines and probes (from M0 step 8)
  development/accuracy-report.md   — generated by scripts/oracle/exact.py: each float row vs its exact answer
  development/issues/              — upstream issue drafts, for the maintainer to file
  benchmarks-rust-v-cyrius.md      — Rust vs Cyrius benchmark record (from M1)
  adr/NNN-title.md                 — architectural decision records (README.md is the index)
  guides/                          — task-oriented how-tos (Cyrius ones from M7)
  examples/                        — runnable Cyrius examples (M7)
rust-old/                          — the frozen Rust 1.1.0 crate, its docs, benchmarks and CI
```

## CHANGELOG Format

Follow [Keep a Changelog](https://keepachangelog.com/):

```markdown
# Changelog

## [Unreleased]
### Added — new features
### Changed — changes to existing features
### Fixed — bug fixes
### Removed — removed features
### Security — vulnerability fixes
### Performance — benchmark-proven improvements (include numbers)
```

Rules:
- Every change that alters behavior gets a CHANGELOG entry
- Performance claims MUST include benchmark numbers (Rust vs Cyrius where relevant)
- Breaking changes get a **Breaking** section with a migration guide
- Group by module when multiple changes land in one release
- Link the ADR when a change was driven by an architectural decision
