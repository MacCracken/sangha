# Getting started with sangha (Cyrius)

sangha 2.0.3 is a Cyrius library: one bundle, `dist/sangha.cyr`, holding every module. This guide shows how to depend
on it, and the few shapes every function comes in. Coming from the Rust crate 1.1.0? The
[migration guide](migration-2.0.md) maps the API, and the [API map](api-map.md) lists it item by item.

## Depend on it

Declare sangha in your `cyrius.cyml`, pinned by tag. `cyrius deps` fetches it with the stdlib modules it needs:

```toml
[deps.sangha]
git = "https://github.com/MacCracken/sangha.git"
tag = "2.0.3"
modules = ["dist/sangha.cyr"]
```

2.0.3 needs cyrius 6.7.24's stdlib, so pin that toolchain with it (`cyrius = "6.7.24"`).

## A first program

```cyrius
include "dist/sangha.cyr"

fn main(): i64 {
    alloc_init();
    # The Gini coefficient of five incomes.
    var incomes[40];
    var k = 0;
    while (k < 5) {
        var x: f64 = f64_from(10 * (k + 1));
        store64(&incomes + k * 8, load64(&x));
        k = k + 1;
    }
    var t, v = sng_gini_coefficient(&incomes, 5);
    if (is_err_result(t) == 1) { return 1; }
    var g: f64 = v;
    fmt_float(load64(&g), 3);                # 0.267
    print("\n", 1);
    return 0;
}

var r = main();
sys_exit_group(r);
```

## The shapes

Every function is one of a few shapes:
- **A number** comes back in a value-form `Result`. Bind it with two names, `var t, v = sng_…(…)`, then the value to an
  `f64`. When `is_err_result(t)` is 1, `v` is an `SNG_ERR_*` code instead.
- **A yes or no** is `Ok(1)` or `Ok(0)`: `sng_conformity_threshold`, `sng_folk_theorem_threshold`,
  `sng_emotional_convergence`.
- **A record** is filled by its constructor, which returns `SNG_ERR_NONE` or a code. A record that owns memory (a
  network, a game, a ballot) has `_drop`, which is safe to call twice. Records that own nothing (`SngSirState`,
  `SngEmotionalState`, …) are plain values.
- **A list** goes into your buffer. Pass the buffer and its capacity, and get `Ok(count)`, or
  `Err(SNG_ERR_BUFFER_TOO_SMALL)` with nothing written. Each function's doc says how much room it needs.
- **The reason for a failure.** Every fallible function takes a trailing, optional `err: *SngError`. On failure
  `sng_error_message(&e, buf, cap)` gives the text, the same message the Rust crate's `Display` gives.

A network, built, measured, searched and written as JSON:

```cyrius
include "dist/sangha.cyr"

fn main(): i64 {
    alloc_init();
    # A seeded Watts-Strogatz small world: 20 nodes, 4 neighbours each, 10 % rewired. The same seed is the same
    # network on every target, and the same as the Rust crate's.
    var net: SngSocialNetwork;
    var e: SngError;
    if (sng_watts_strogatz_with_seed(&net, 20, 4, 0.1, 7, &e) != SNG_ERR_NONE) { return 1; }
    print("edges: ", 7);
    fmt_int(sng_network_edge_count(&net));
    var tc, vc = sng_average_clustering_coefficient(&net);
    var cc: f64 = vc;
    print(", clustering: ", 14);
    fmt_float(load64(&cc), 3);
    # The first shortest path from node 0 to node 10, into a buffer of up to 20 nodes.
    var path[160];
    var tp, len = sng_shortest_path(&net, 0, 10, &path, 20);
    if (is_ok(tp) == 1 && len > 0) {
        print(", hops 0 -> 10: ", 16);
        fmt_int(len - 1);
    }
    print("\n", 1);
    # serde_json's text, as the Rust crate writes it.
    var sb = str_builder_new();
    if (sng_network_to_json(&net, sb) == SNG_ERR_NONE) {
        print(load64(sb), 24);
        print("...\n", 4);
    }
    sng_network_drop(&net);
    return 0;
}

var r = main();
sys_exit_group(r);
```

[`docs/examples/basic.cyr`](../examples/basic.cyr) walks every module the same way: games, voting, coalitions, trust,
contagion, population and inequality.

## What the numbers are

Each function computes the Rust crate 1.1.0's expression in its operation order. Its transcendentals (`exp`, `ln`,
`pow`) are correctly rounded, so a result has the same bits on every target. A golden corpus pins every function's
values (`tests/golden/`). The [accuracy report](../development/accuracy-report.md) measures them against exact answers,
and the [roadmap](../development/roadmap.md) lists where 1.1.0's own arithmetic loses accuracy.

## Building sangha itself

```sh
cyrius deps                                   # resolve dependencies (vendors lib/)
cyrius build src/main.cyr build/sangha        # compile
cyrius test                                   # tests/*.tcyr, the golden parity corpus among them
cyrius distlib                                # the bundle, dist/sangha.cyr
bash scripts/gates.sh                         # every gate, on x86_64 ELF, PE and aarch64
```

The layout:
- `src/` holds one file per module (and the shared layers: errors, the pool, JSON, the adjacency, the sort);
- `tests/` holds the tests, the benchmarks, the fuzz harness and the golden corpus;
- `scripts/oracle/` holds the reference models (Python 3 and MPFR);
- `rust-old/` holds the frozen Rust crate, read as the port's spec.

The names follow one rule: public functions are `sng_*`, constants and enum members `SNG_*`, structs `Sng<Type>`, and a
Rust method `Type::m` is `sng_<type>_<m>`.
