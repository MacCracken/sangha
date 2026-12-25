<!-- Draft addendum: appended to cyrius/docs/development/issues/2026-11-11-vec-keeps-outgrown-buffer-and-aborts.md -->

> **Closed in cyrius 6.7.21 (bayan 1.11.5); no longer an upstream row since sangha 2.0.3 (2026-12-24, cyrius 6.7.24).**
> A `vec` through a freeing Allocator frees what it outgrows, `vec_push_a` answers −1 for a refused grow and past
> `VEC_CAP_MAX`, and `vec_free_a` releases one. So the document-size guard in front of bayan is gone: an array or an
> object past `VEC_CAP_MAX` is out of memory where bayan meets it (`tests/json.tcyr`). The adjacency's lists and the
> counted freelist with its scratch pool stay as sangha's own design, for the reasons in ADR-008's 2.0.3 amendment.

## Also needed: sangha (2026-12-02, cyrius 6.7.18)

sangha keeps `vec` out of its library for the same reasons. Its adjacency (`Vec<Vec<(usize, f64)>>` in Rust) is
per-node arrays on the freelist instead, each grown by doubling with the old block freed, and `add_edge` reserves both
lists before writing either (ADR-008). Its probes (`sangha/docs/development/port-parity.md` §3) show what a
non-aborting, freeing `vec` would need to match:
- zero heap growth over 10⁵ build/drop cycles (bump heap, freelist arena and live blocks unchanged);
- every one of 87 injected allocation failures in a build refused cleanly, with no leak;
- `fl_alloc` returning 0 for 2⁴⁰, 2⁶² and 2⁶³ − 1 bytes.

A `vec_push` that returns a failure, a `vec_free`, and growth that frees the outgrown buffer would let sangha use `vec`.

**Since then** (M1 part 3b, 2026-12-02). sangha's JSON readers meet the third abort pramana reported: bayan's arrays
grow through `vec_push_a`, which ends the process past `VEC_CAP_MAX`. `sangha/src/json.cyr` refuses a document long
enough to reach it as out of memory, before parsing. Its pool (`sangha/src/pool.cyr`, pramana's design) and counted
freelist wrapper are the stand-ins for the rest. They passed a 10⁵-decode soak with the bump heap, the freelist's arena
and the live blocks unchanged, and a refused allocation at every point of a decode surfaced as `SNG_ERR_OUT_OF_MEMORY`
with nothing leaked.
