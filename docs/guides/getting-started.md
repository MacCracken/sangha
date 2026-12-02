# Getting started with sangha (Cyrius)

sangha is mid-port: the Cyrius library is built module by module in `src/`, in the order of the
[port plan](../development/sangha-port-plan.md) (§6). Until a module lands, use the Rust 1.1.0 crate from crates.io;
its guides are in `rust-old/docs/guides/`.

## Build

```sh
cyrius deps                                   # resolve dependencies (vendors lib/)
cyrius build src/main.cyr build/sangha        # compile
cyrius test                                   # run tests/*.tcyr
cyrius bench                                  # run the benchmarks
```

## Layout

- `src/main.cyr` — the entry point. Library modules (`src/<module>.cyr`) join the `[lib]` list in `cyrius.cyml` from M1.
- `tests/` — `.tcyr` tests, `.bcyr` benchmarks and `.fcyr` fuzz harnesses; the golden corpus and its parity harness
  arrive at M0 step 7.
- `scripts/oracle/` — the reference tooling (Python + MPFR, from M0 step 5).
- `rust-old/` — the frozen Rust 1.1.0 crate: the functional spec, read as text, never built or run (ADR-004).

## Names

Public functions are `sng_*`, constants and enum members `SNG_*`, structs `Sng<Type>`; a Rust method `Type::m` becomes
`sng_<type>_<m>`. The differences from the Rust API are listed in [ADR-005](../adr/005-port-api-divergences.md).
