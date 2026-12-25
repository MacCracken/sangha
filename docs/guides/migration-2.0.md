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
tag = "2.0.3"
modules = ["dist/sangha.cyr"]
```

2.0.3 needs cyrius 6.7.24's stdlib, so pin that toolchain with it (`cyrius = "6.7.24"`), then run `cyrius deps`.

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
  1.1.0's `Deserialize` impls do. The reader also refuses two things that serde_json skips inside an unknown member:
  nesting past 128 levels, and a lone surrogate escape (row 14).
- **`Debug`** is not carried; JSON is the stable text form (row 13).

## bhava: the sociology feature, call by call

bhava 2.1.0 (tagged 2026-12-04) is the version bhava's Cyrius port follows. The bodies of its `src/sociology.rs` call
sangha at fourteen paths and one method, `add_edge`. They also name `DUNBAR_LAYERS`, three `AggregationMethod` members
and two fields, `valence` and `values`. Each maps as shown below. The fallbacks bhava applies on an error (its input,
0.0, 1.0, an equal split) stay bhava's.

| bhava 2.1.0 calls (Rust sangha 1.1.0) | Cyrius 2.0.x |
|---|---|
| `contagion::EmotionalState::new(v, 0.8)` | `sng_emotional_state_new(&st, v, 0.8)`, or fill the `SngEmotionalState` records directly and let the step check each one |
| `contagion::HatfieldConfig::new(r, f)` | `sng_hatfield_config_new(&cfg, r, f)` |
| `contagion::hatfield_contagion_step(&states, adjacency, &cfg, dt)`, then each result's `valence` | `sng_hatfield_contagion_step(states, n, adj, &cfg, dt, out, cap)`: Ok(n), the new states in `out`; agent i's valence is the f64 at `out + 16·i` (`SngEmotionalState.valence`) |
| `contagion::mood_propagation(moods, adjacency, decay, dt)` | `sng_mood_propagation(moods, n, adj, decay, dt, out, cap)`: Ok(n) |
| `contagion::contagion_threshold(adjacency)` | `sng_contagion_threshold(adj)` |
| `network::SocialNetwork::new(n)`, `network.add_edge(a, b, w)` | `sng_network_new(&net, n)`, `sng_network_add_edge(&net, a, b, w)`, then `sng_network_drop(&net)` |
| `network::clustering_coefficient(&network, node)` | `sng_clustering_coefficient(&net, node)` |
| `network::DUNBAR_LAYERS`, its `.iter()` and `.len()` | `SNG_DUNBAR_LAYERS`, `SNG_DUNBAR_LAYERS_LEN` entries |
| `influence::conformity_threshold(c, p, size)` | `sng_conformity_threshold(c, p, size)`: Ok(1) or Ok(0) |
| `influence::social_proof_weight(adopters, population)` | `sng_social_proof_weight(adopters, population)` |
| `group::social_loafing(size, effort, loss)` | `sng_social_loafing(size, effort, loss)` |
| `group::groupthink_risk(c, i, b)` | `sng_groupthink_risk(c, i, b)` |
| `collective::AggregationMethod::{Mean, Median, TrimmedMean}` | `SNG_AGGREGATION_METHOD_MEAN`, `SNG_AGGREGATION_METHOD_MEDIAN`, `SNG_AGGREGATION_METHOD_TRIMMED_MEAN` |
| `collective::wisdom_of_crowds(estimates, method)` | `sng_wisdom_of_crowds(estimates, n, method)` |
| `coalition::CoalitionGame::new(n, values.to_vec())`, `coalition::shapley_value(&game)`, then `.values` | `sng_coalition_game_new(&g, n, values, count)`, `sng_shapley_value(&g, &sv)`; `sv.values`, `sv.count`, then both `_drop`s. Or the borrowed game below, with no copy |

What changed since the guide first mapped bhava 2.0.0:
- **`emotional_convergence` is not called.** 2.1.0 computes convergence itself: it returns false for a non-finite
  value or an epsilon that is not finite and positive, and it does not clamp. It names sangha's function only in a doc
  comment. `sng_emotional_convergence(states, n, epsilon)` is still there for other callers.
- **The trimmed mean's order.** sangha 2.0 sums the kept estimates in ascending order (ADR-005 row 9). 1.1.0 summed
  them in the order `select_nth_unstable_by` left. With ten or more estimates the last bits can differ from 2.1.0's.
  The mean and the median are 1.1.0's bit for bit.
- **The transcendentals.** bhava 2.1.0 builds sangha with `default-features = false`, so sangha 1.1.0's `exp` and `ln`
  were the `libm` crate's there. sangha 2.0 rounds them correctly (ADR-006). `conformity_threshold` (exp) and
  `social_loafing` (ln) can differ from 2.1.0's by an ulp. A conformity decision can flip only where the pressure
  term is within an ulp of the conviction.

**The adjacency.** 2.1.0 takes a `&[Vec<(usize, f64)>]` on every call. In Cyrius it is an `SngAdjacency`. Building one
allocates a list per node, which costs more than a step, so build it once and keep it. 2.1.0's own benchmark does
the same (its adjacency is built outside the timed loop).

**A step's output never overlaps its input.** `sng_hatfield_contagion_step` and `sng_mood_propagation` refuse an `out`
that overlaps their states or moods, or the adjacency's table, with ComputationError. They refuse it before anything is
written (ADR-008). This is deliberate. Every agent's new value reads its neighbours' old ones, so a step written in
place would read values it had already overwritten. 1.1.0 returned a new `Vec`, so the question never came up. To
update an array in place, copy it to a scratch buffer and step from the copy into the array. bhava stages its input
this way on its side.

**Shapley values without a copy.** `sng_coalition_game_new` copies the 2ⁿ values, as 2.1.0's `values.to_vec()` does.
A caller that already holds them can fill an `SngCoalitionGame` itself:
- set `player_count`, `values` (a pointer to its own f64s, `values[mask]` = v(S)) and `count` (2ⁿ);
- `sng_coalition_game_validate(&g)` runs 1.1.0's constructor checks without copying: at most 20 players, 2ⁿ values,
  each one finite;
- `sng_shapley_value(&g, &sv)` reads the values in place. It runs only the O(1) shape check, so validate first;
- never `sng_coalition_game_drop` such a game, since the values are the caller's. The result `sv` is sangha's: drop
  it.

```cyrius
include "dist/sangha.cyr"

fn main(): i64 {
    alloc_init();
    # A two-player game the caller holds: v({}) = 0, v({0}) = v({1}) = 1, v({0, 1}) = 3.
    var values[32];
    var one: f64 = 1.0;
    var three: f64 = 3.0;
    store64(&values, 0);
    store64(&values + 8, load64(&one));
    store64(&values + 16, load64(&one));
    store64(&values + 24, load64(&three));
    var g: SngCoalitionGame;
    g.player_count = 2;
    g.values = &values;
    g.count = 4;
    if (sng_coalition_game_validate(&g) != SNG_ERR_NONE) { return 1; }
    var sv: SngShapleyValues;
    if (sng_shapley_value(&g, &sv) != SNG_ERR_NONE) { return 1; }
    var phi: f64 = load64(sv.values);          # each player's value is 1.5
    fmt_float(load64(&phi), 3);
    print("\n", 1);
    sng_shapley_values_drop(&sv);              # the result is sangha's; the game's values are not
    return 0;
}

var r = main();
sys_exit_group(r);
```

The Hatfield wrapper, with the adjacency built once and the result in a separate buffer:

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
