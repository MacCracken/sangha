# Sangha

**सङ्घ** (Sanskrit: community, assembly) — Sociology engine for social networks, game theory, and group dynamics.

Part of the [AGNOS](https://github.com/MacCracken/agnosticos) science crate ecosystem.

> **Cyrius 2.0.2.** The Cyrius library in `src/` is the port of the Rust crate **1.1.0**. 1.1.0 is frozen in
> [`rust-old/`](rust-old/) as the port's functional spec and stays on [crates.io](https://crates.io/crates/sangha) for
> Rust consumers.
>
> Every Rust module, public item, test, benchmark and the example has a Cyrius counterpart. The
> [migration guide](docs/guides/migration-2.0.md) explains the API and the [API map](docs/guides/api-map.md) lists
> it item by item. The [state](docs/development/state.md) and the [port plan](docs/development/sangha-port-plan.md)
> record how it was verified.

## Modules

| Module | What it models |
|--------|----------------|
| `network` | Social networks: Watts-Strogatz small worlds and Barabási-Albert scale-free networks (seeded, the same graphs for every seed as 1.1.0), clustering, shortest paths, mean path length, betweenness centrality, degree distribution, density, Dunbar's layers |
| `game_theory` | 2×2 games: Nash equilibria, the prisoner's dilemma, the iterated game with tit-for-tat and its rivals |
| `coordination` | N-player public goods, sealed-bid auctions (first and second price), the tragedy of the commons, repeated-game discounting, the folk theorem |
| `coalition` | Coalition games: the Shapley value, core stability, coalition values, coalition structures with merge and split |
| `collective` | Collective choice: plurality, Borda, Condorcet, majority rule, the wisdom of crowds, the Condorcet jury theorem |
| `trust` | Directed trust networks: signed trust propagation, reputation, decay, betrayal |
| `contagion` | Emotional contagion (Hatfield, with feedback), SIS dynamics, mood propagation, convergence, the epidemic threshold |
| `opinion` | Deffuant bounded confidence, echo chambers, consensus |
| `group` | Tuckman's stages, social loafing (Ringelmann), groupthink risk, collective intelligence |
| `population` | Logistic growth, the SIR model, R₀, herd immunity |
| `influence` | Conformity (Asch), social proof, Bass diffusion |
| `inequality` | The Gini coefficient, the Lorenz curve |

Every value type has serde_json's JSON both ways, and the types that validate check what they read.

## Consumers

[bhava](https://github.com/MacCracken/bhava) uses sangha for the social context of emotion. Its Cyrius port pins
the Cyrius library under its `sociology` feature; the Rust bhava on crates.io uses the Rust crate 1.1.0. The
[migration guide](docs/guides/migration-2.0.md) maps bhava 2.1.0's calls one by one. sangha is also meant for
kiran and joshua (NPC social behaviour, faction dynamics), agnosai (multi-agent coordination) and bodh (group
decision-making).

## Quick Start

```cyrius
include "dist/sangha.cyr"

fn main(): i64 {
    alloc_init();
    # Herd immunity threshold for R0 = 3: about 66.7 %.
    var th, vh = sng_herd_immunity_threshold(3.0);
    # The Condorcet jury theorem: 101 jurors, each right 60 % of the time.
    var tj, vj = sng_jury_theorem(0.6, 101);
    # The Shapley values of the 3-player majority game: 1/3 each.
    var values[64];
    var zero: f64 = 0.0;
    var one: f64 = 1.0;
    var mask = 0;
    while (mask < 8) {
        var v: f64 = zero;
        if (mask == 3 || mask >= 5) { v = one; }
        store64(&values + mask * 8, load64(&v));
        mask = mask + 1;
    }
    var game: SngCoalitionGame;
    var sv: SngShapleyValues;
    if (sng_coalition_game_new(&game, 3, &values, 8) != SNG_ERR_NONE) { return 1; }
    if (sng_shapley_value(&game, &sv) != SNG_ERR_NONE) { return 1; }
    var phi: f64 = load64(sv.values);
    fmt_float(load64(&phi), 4);              # 0.3333
    print("\n", 1);
    sng_shapley_values_drop(&sv);
    sng_coalition_game_drop(&game);
    return 0;
}

var r = main();
sys_exit_group(r);
```

[`docs/examples/basic.cyr`](docs/examples/basic.cyr) is the Rust crate's `examples/basic.rs`, every section of it,
with its output in `basic.expected`. [Getting started](docs/guides/getting-started.md) shows how to depend on sangha
and use each kind of function. For Rust 1.1.0, use `sangha = "1"` in `Cargo.toml` (see
[`rust-old/README.md`](rust-old/README.md)).

## Accuracy and speed

- **Accuracy is the reference** (ADR-004). Every function computes 1.1.0's expression in its operation order, and a
  golden corpus of 61,371 rows holds each value: the function evaluated in binary64 with correctly rounded
  primitives (MPFR). Two independent Python models write and check every row. The port reproduces every row bit for
  bit on x86_64, aarch64 and Windows PE. No Rust runs anywhere.
- **The same bits everywhere.** Transcendentals are correctly rounded (ADR-006). The seeded generators give 1.1.0's
  networks for every seed.
- **Measured against exact answers.** The [accuracy report](docs/development/accuracy-report.md) measures each float
  output against its function's exact answer, rationals or MPFR at 256 bits. The places where 1.1.0's own arithmetic
  loses accuracy are on the [roadmap](docs/development/roadmap.md).
- **Speed** against Rust 1.1.0, for all 39 of its benchmarks, is in
  [`docs/benchmarks-rust-v-cyrius.md`](docs/benchmarks-rust-v-cyrius.md): 1.3–16× Rust's time. The widest gap is the
  correctly rounded `pow` in the repeated-game discount (about 15×).

## Development

```sh
cyrius deps                                   # resolve dependencies (vendors lib/)
cyrius build src/main.cyr build/sangha        # compile
cyrius test                                   # tests/*.tcyr, the golden parity corpus among them
cyrius bench                                  # the benchmarks
cyrius distlib                                # the [lib] bundle, dist/sangha.cyr
bash scripts/gates.sh                         # every gate, on x86_64 ELF, PE and aarch64
```

The reference side is Python 3 and `libmpfr.so.6` (`scripts/oracle/`). [CONTRIBUTING.md](CONTRIBUTING.md) has the
cleanliness check, and [CLAUDE.md](CLAUDE.md) the full process.

## License

GPL-3.0-only. See [LICENSE](LICENSE).
