<!-- Draft addendum: appended to cyrius/docs/development/issues/2026-11-08-cyrius-port-clobbers-project-docs-and-omits-bench.md -->

> **Closed in cyrius 6.7.20; seen fixed in sangha 2.0.3 (2026-12-24, cyrius 6.7.24).** Run again on a small Rust crate
> that had each of the files named here, `cyrius port` kept `CLAUDE.md`, the roadmap, `state.md`, `docs/adr/README.md`
> and `docs/adr/template.md` as they were, and wrote `version = "${file:VERSION}"` and `bench` in `[test] stdlib`.
> `--dry-run` names every file it would move, `target/` with a hint to run `cargo clean` first. The scaffold then
> builds, and `cyrius audit` passes. sangha itself needed nothing: its port was a single event.

## Seen again: sangha (2026-12-02, cyrius 6.7.18)

sangha's port hit items 1–3 and 5, found by rehearsing on a `git archive` copy before the real run (sangha's port
plan §4 step 1). Beyond the files listed above, the scaffold also:
- **overwrites `docs/adr/README.md` and creates `docs/adr/template.md`** over a project's existing ADR index (sangha
  had ADRs 001–008 and its own three-digit template);
- **moves, unannounced,** `Makefile`, `deny.toml`, `codecov.yml`, `rust-toolchain.toml`, `benchmarks.md` and
  `bench-history.csv` into `rust-old/`. That is the right place, but the dry run names none of them;
- **moves `target/`** (1.6 GB here) unless it is removed first.

sangha backed up `CLAUDE.md`, the roadmap, every doc and the Rust workflows first, then restored them. It set
`version = "${file:VERSION}"`, added `bench` to `[test] stdlib`, and documented the stub functions; after that, build,
test, bench, audit and `deps --locked` passed.
