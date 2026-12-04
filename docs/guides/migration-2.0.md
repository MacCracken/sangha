# Migrating from sangha 1.1.0 (Rust) to 2.0.0 (Cyrius)

sangha 2.0.0 is the Cyrius port of the Rust crate 1.1.0. It has the same models, the same checks in the same order and
the same error messages. Every function computes 1.1.0's expression in 1.1.0's operation order, and every Rust test is
ported (`docs/development/rust-test-ledger.md`: 426 of 426).

Where to look:
- [`api-map.md`](api-map.md) lists every public item of 1.1.0 beside its Cyrius name;
- [ADR-005](../adr/005-port-api-divergences.md) lists every deliberate difference, row by row.

The Rust crate stays on crates.io at 1.1.0 for Rust consumers. It gets no further releases.

## Getting the library

Declare sangha in your `cyrius.cyml`, pinned by tag, and include its bundle:

```toml
[deps.sangha]
git = "https://github.com/MacCracken/sangha.git"
tag = "2.0.1"
modules = ["dist/sangha.cyr"]
```

```cyrius
include "dist/sangha.cyr"

fn main(): i64 {
    alloc_init();
    # Herd immunity threshold for R0 = 3: 2/3.
    var t, v = sng_herd_immunity_threshold(3.0);
    var h: f64 = v;
    var shown: f64 = h * 100.0;
    fmt_float(load64(&shown), 1);
    print("%\n", 2);
    return 0;
}

var r = main();
sys_exit_group(r);
```

There is one bundle and no feature split. Rust's `std`, `no_std + alloc` and `libm` paths become one library that
gives the same bits on every target (x86_64 ELF, aarch64 and Windows PE). [`docs/examples/basic.cyr`](../examples/basic.cyr)
is 1.1.0's `examples/basic.rs` in Cyrius, its output gated byte for byte against Rust's format.

## Names (ADR-004 P6)

| Rust 1.1.0 | Cyrius 2.0.0 |
|---|---|
| a module function, `trust::trust_decay(t, s, r)` | `sng_trust_decay(t, s, r)` |
| a type, `TrustNetwork` | `SngTrustNetwork` |
| a method, `net.add_trust(a, b, w)` | `sng_trust_network_add_trust(&net, a, b, w)` |
| a constructor, `TrustNetwork::new(n)` | `sng_trust_network_new(&net, n)`, filling your record |
| a constant, `network::DUNBAR_LAYERS` | `SNG_DUNBAR_LAYERS` (and `SNG_DUNBAR_LAYERS_LEN`) |
| an enum variant, `AggregationMethod::Median` | `SNG_AGGREGATION_METHOD_MEDIAN`, an explicit, append-only value |
| `SanghaError::InvalidNetwork` | `SNG_ERR_INVALID_NETWORK` |
| serde's `to_string` / `from_str` | `sng_<type>_to_json(&x, sb)` / `sng_<type>_from_json(text, n, &out)` |

Private helpers are `_sng_*`. A Rust item whose name no rule gives is listed in the API map.

## Results and errors (ADR-005 rows 1 and 2)

- **`Result<f64>`** is a value-form `Result`. Bind it with two names, then the value to an `f64`:
  `var t, v = sng_jury_theorem(0.6, 101); var p: f64 = v;`. When `is_err_result(t)` is 1, `v` is the `SNG_ERR_*` code.
- **`Result<()>` and constructors** return the code itself: `SNG_ERR_NONE` (0) or the failure.
- **`Result<bool>`** is `Ok(1)` or `Ok(0)`.
- **The message.** Every fallible function takes a trailing, optional `err: *SngError`. On failure it fills the
  record, and `sng_error_message(&e, buf, cap)` writes 1.1.0's Display text, for example `computation error:
  trust_level must be in [-1, 1], got 1.5`. `SNG_ERROR_MESSAGE_MAX` bytes always suffice, and `sng_error_name(code)`
  is the variant's name.
- **New codes.** The codes are append-only. 2.0.0 adds `SNG_ERR_OUT_OF_MEMORY`, `SNG_ERR_BUFFER_TOO_SMALL` and
  `SNG_ERR_DESERIALIZE` after 1.1.0's four.
- **`Option<T>`.** Each family has one form, documented at the function:
  - a winner is an index or `SNG_NO_WINNER` (−1);
  - `get_trust` and `shortest_path` return `Ok(1)` with the value at an out-pointer, or `Ok(0)` for `None`;
  - a strategy's missing last move is `SNG_STRATEGY_NONE`.

```cyrius
include "dist/sangha.cyr"

fn main(): i64 {
    alloc_init();
    var e: SngError;
    var rel: SngTrustRelation;
    var c = sng_trust_relation_new(&rel, 0, 1, 1.5, &e);
    if (c != SNG_ERR_NONE) {
        var msg[SNG_ERROR_MESSAGE_MAX];
        var t, n = sng_error_message(&e, &msg, SNG_ERROR_MESSAGE_MAX);
        print(&msg, n);                     # computation error: trust_level must be in [-1, 1], got 1.5
        print("\n", 1);
    }
    return 0;
}

var r = main();
sys_exit_group(r);
```

## Vectors, owned types and slices (rows 3 and 4)

- **A `Vec` result of known length** goes into your buffer. You pass `(out, cap)` and get `Ok(count)`, or
  `Err(SNG_ERR_BUFFER_TOO_SMALL)` with nothing written; the function's doc gives the length:
  - `lorenz_curve` writes n + 1 points;
  - `sir_trajectory` writes `steps + 1` states;
  - `hatfield_contagion_step` writes n states;
  - `find_nash_equilibria` writes at most `SNG_NASH_MAX`.
- **A type that owns vectors** is a record whose blocks sangha allocates: `SocialNetwork`, `TrustNetwork`,
  `CoalitionGame`, `CoalitionStructure`, `RankedBallot`, `VoteResult`, `PublicGoodsOutcome` and `ShapleyValues`.
  - `sng_<type>_new(&out, …)` fills it and `sng_<type>_drop(&x)` frees it; the drop is safe twice.
  - `_clone` and `_eq` are `Clone` and `PartialEq`.
  - Plain structs (`SirState`, `EmotionalState`, …) are values in your storage.
- **The adjacency.** A network's lists are an `SngAdjacency` (`sng_network_edges(&net)`,
  `sng_trust_network_relations(&net)`), read and built with `sng_adjacency_*`. Contagion's
  `&[Vec<(usize, f64)>]` is one too, so `&net.edges` in Rust is `sng_network_edges(&net)`.
- **A slice** is a pointer and a count: `gini_coefficient(&incomes)` is `sng_gini_coefficient(&incomes, n)`. A
  slice of states is n records of 16 bytes.
- **Outputs and inputs.** A clone, merge or split into its source is refused. So is a buffer that overlaps a
  contagion step's input or lies over a network's table of lists (ADR-008). `lorenz_curve` and
  `tragedy_of_commons_round` give the same result for any overlap (2.0.1).

## Counts and indices (row 5)

A `usize` is an i64 whose bits are the usize. Indices are compared unsigned, so −1 is out of range as `usize::MAX`
is, and printed unsigned in messages. A count that only a negative i64 could make (a slice length, a step count) is
refused. A JSON document holding a usize of 2⁶³ or more is refused as serde_json's error, where 1.1.0 read it.

## What changed on purpose

- **Allocation failures** return `SNG_ERR_OUT_OF_MEMORY`, where 1.1.0 panicked or aborted (row 6). Every
  caller-sized allocation is checked.
- **Transcendentals are correctly rounded** (ADR-006): `exp`, `ln`, `exp_m1`, `ln_1p` and `pow`, the same bits on
  every target. The class-C functions (`jury_theorem`, `social_loafing`, `repeated_game_discount`, `trust_decay`) give
  1.1.0's algorithm on exactly rounded primitives. A Rust build on a given libm can differ by an ulp there.
  `powi` is the correctly rounded `pow` (row 8).
- **Unspecified orders made definite:** the trimmed mean sums in ascending order (row 9), and `max`/`min` on ±0 follow
  IEEE 754-2019 (row 10).
- **Strategies** for the iterated prisoner's dilemma are a function pointer and a context:
  `fn(opponent_last, ctx): i64`, returning `SNG_STRATEGY_COOPERATE` or `SNG_STRATEGY_DEFECT` (row 7).
- **JSON** is serde_json 1.0.154's text, byte for byte (ADR-007). The validating types check after reading, as
  1.1.0's `Deserialize` impls do. The reader also refuses a few malformed documents serde_json skips inside an unknown
  member (row 14).
- **`Debug`** is not carried; JSON is the stable text form (row 13).

## bhava: the sociology feature, call by call

bhava's `sociology` module calls sangha at twenty places, through the items below. Each maps as shown; the fallbacks
bhava applies on an error stay bhava's.

| bhava calls (Rust 1.1.0) | Cyrius 2.0.0 |
|---|---|
| `EmotionalState::new(v, s)` | `sng_emotional_state_new(&st, v, s)`, or fill an `SngEmotionalState` array directly and let the step validate it |
| `HatfieldConfig::new(r, f)` | `sng_hatfield_config_new(&cfg, r, f)` |
| `hatfield_contagion_step(&states, adjacency, &cfg, dt)` | `sng_hatfield_contagion_step(states, n, adj, &cfg, dt, out, cap)`: Ok(n), the new states in `out` |
| `emotional_convergence(&states, epsilon)` | `sng_emotional_convergence(states, n, epsilon)`: Ok(1) or Ok(0) |
| `mood_propagation(moods, adjacency, decay, dt)` | `sng_mood_propagation(moods, n, adj, decay, dt, out, cap)` |
| `contagion_threshold(adjacency)` | `sng_contagion_threshold(adj)` |
| `SocialNetwork::new(n)`, `add_edge(i, j, w)` | `sng_network_new(&net, n)`, `sng_network_add_edge(&net, i, j, w)`, then `sng_network_drop(&net)` |
| `clustering_coefficient(&network, node)` | `sng_clustering_coefficient(&net, node)` |
| `DUNBAR_LAYERS` | `SNG_DUNBAR_LAYERS`, `SNG_DUNBAR_LAYERS_LEN` entries |
| `conformity_threshold(c, p, size)` | `sng_conformity_threshold(c, p, size)`: Ok(1) or Ok(0) |
| `social_proof_weight(adopters, population)` | `sng_social_proof_weight(adopters, population)` |
| `social_loafing(size, effort, loss)` | `sng_social_loafing(size, effort, loss)` |
| `groupthink_risk(c, i, b)` | `sng_groupthink_risk(c, i, b)` |
| `wisdom_of_crowds(estimates, AggregationMethod::Median)` | `sng_wisdom_of_crowds(estimates, n, SNG_AGGREGATION_METHOD_MEDIAN)` |
| `CoalitionGame::new(n, values)`, `shapley_value(&game)` | `sng_coalition_game_new(&g, n, values, count)`, `sng_shapley_value(&g, &sv)`; `sv.values`, `sv.count`, then both `_drop`s |

bhava's adjacency, a `&[Vec<(usize, f64)>]` it builds per call, becomes an `SngAdjacency` it builds once and keeps.
The Hatfield wrapper, for example:

```cyrius
include "dist/sangha.cyr"

fn main(): i64 {
    alloc_init();
    # Two agents, linked both ways; bhava's states are valences with susceptibility 0.8.
    var adj: SngAdjacency;
    if (sng_adjacency_new(&adj, 2) != SNG_ERR_NONE) { return 1; }
    var c = sng_adjacency_push(&adj, 0, 1, 1.0) + sng_adjacency_push(&adj, 1, 0, 1.0);
    var states[32];
    var next[32];
    c = c + sng_emotional_state_new(&states, 0.9, 0.8) + sng_emotional_state_new(&states + 16, 0.1, 0.8);
    var cfg: SngHatfieldConfig;
    c = c + sng_hatfield_config_new(&cfg, 0.5, 0.2);
    if (c != SNG_ERR_NONE) { return 1; }
    var t, n = sng_hatfield_contagion_step(&states, 2, &adj, &cfg, 0.1, &next, 2);
    if (is_ok(t) == 1) {
        var v0: f64 = load64(&next);          # agent 0's new valence; agent 1's is at &next + 16
        fmt_float(load64(&v0), 3);
        print("\n", 1);
    }
    sng_adjacency_drop(&adj);
    return 0;
}

var r = main();
sys_exit_group(r);
```
