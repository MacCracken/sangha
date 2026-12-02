<!-- Draft addendum: appended to cyrius/docs/development/issues/2026-11-11-vec-keeps-outgrown-buffer-and-aborts.md -->

## Also needed: sangha (2026-12-02, cyrius 6.7.18)

sangha keeps `vec` out of its library for the same reasons. Its adjacency (`Vec<Vec<(usize, f64)>>` in Rust) is
per-node arrays on the freelist instead, each grown by doubling with the old block freed, and `add_edge` reserves both
lists before writing either (ADR-008). Its probes (`sangha/docs/development/port-parity.md` §3) show what a
non-aborting, freeing `vec` would need to match:
- zero heap growth over 10⁵ build/drop cycles (bump heap, freelist arena and live blocks unchanged);
- every one of 87 injected allocation failures in a build refused cleanly, with no leak;
- `fl_alloc` returning 0 for 2⁴⁰, 2⁶² and 2⁶³ − 1 bytes.

A `vec_push` that returns a failure, a `vec_free`, and growth that frees the outgrown buffer would let sangha use `vec`.
