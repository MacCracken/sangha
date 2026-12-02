# ADR-008: One Adjacency Type, a Scratch Pool, and Fallible Allocation

**Status**: Accepted. The adjacency representation is settled at M0 probe 2 and recorded here as an amendment.
**Date**: 2026-12-02

## Context

ADR-002 has network-shaped functions take `&[Vec<(usize, f64)>]`, which is exactly `SocialNetwork::edges` and
`TrustNetwork::relations`, so `contagion` never imports `network`. In 1.1.0 each node's neighbour order is observable:
- it decides which path `shortest_path` returns among equal lengths;
- it sets the summation order in Brandes betweenness, clustering and the contagion steps;
- it is part of the seeded generators' output.

Cyrius 6.7.18's memory model differs from Rust's in three ways that matter here:
- `alloc` is a bump allocator with no `free`;
- `vec_get`, `vec_set` and `vec_push` exit the process on a bad index or a failed allocation, and growth abandons
  the old buffer;
- nothing lets a caller contain what a library allocates (issue `no-scoped-allocator-for-alloc`).

1.1.0 reports allocation failure as an error ("cannot allocate N elements"), never a panic. Its algorithms allocate
scratch per call: BFS queues, Brandes arrays, 2ⁿ subset sums, power-iteration vectors and trust layers.

## Decision

- **One adjacency type, `SngAdjacency`**, carries ADR-002 over:
  - it serves as `SocialNetwork.edges` and `TrustNetwork.relations`, and as the `adjacency` parameter of
    `hatfield_contagion_step`, `mood_propagation` and `contagion_threshold`;
  - each node's `(neighbour, weight)` list keeps insertion order;
  - `add_edge` is amortised O(1);
  - a failed allocation returns `SNG_ERR_OUT_OF_MEMORY` and leaves the adjacency unchanged;
  - reuse doesn't grow the heap.

  M0 probe 2 compares per-node arrays with explicit capacity on the freelist against one packed edge array with
  per-node chains. The winner is recorded here.
- **Every allocation sized by a caller is checked.** Size products use a checked helper on `mulh64` (`*?` would exit
  the process). Memory comes from `fl_alloc` or the pool, both of which return 0 on failure. `src/` never calls
  `vec_push`, `vec_get`, `vec_set`, the aborting `str_builder` growth or `alloc_reset`.
- **Owned results are freelist handles** with a `_drop`. Constructors fill caller storage and return a code (ADR-005
  rows 3, 4 and 6).
- **Per-call scratch comes from a pool the caller can reuse**, never the bump heap. The pattern is pramana's
  `src/pool.cyr` (and kimiya's ADR 0007). Each algorithm family gets a 10⁶-call soak in its milestone, which must
  show zero heap growth.
- **ADR-001 stands.** `adjacency`, `pool`, `sort`, `json`, `math`, `crmath`, `error` and `constants` form the
  foundation layer the domain modules share. Domain modules still never use each other.

## Consequences

**Positive**:
- A long simulation that calls `sng_betweenness_centrality` or `sng_shapley_value` in a loop doesn't grow, and no
  caller-sized input can kill the process.
- The neighbour-order guarantee makes paths, sums and seeded networks the same bits as 1.1.0.

**Negative**:
- The library manages its own memory explicitly (handles, drops, pool), and consumers must drop what they own.
- Allocation-failure tests need `fail_after_n_allocs` and the probe-3 sizes.

**Neutral**:
- If upstream ships a scoped allocator or non-aborting `vec` verbs (ledger rows L4–L5), the pool and the handles can
  move onto them without an API change.

## Alternatives considered

- **`vec`-of-`vec` adjacency.** Rejected: it aborts on a failed allocation and has no `free`.
- **A CSR snapshot.** Reads are faster, but `add_edge` after a read means a rebuild; it stays open as an internal
  cache if probe 2's numbers call for it.
- **Plain `alloc` per call.** Rejected: unbounded heap growth in long simulations.
