<!-- Draft addendum: appended to cyrius/docs/development/issues/2026-11-02-memcpy-memset-byte-loops-dominate-frame-copies.md -->

## Also measured: sangha (2026-12-02)

sangha's Rust → Cyrius port (M2b part 1, the inequality module; sangha ledger L12), pinned to one core on x86_64
Linux, 6.7.18, interleaved three times on a loaded machine. `gini_coefficient` sorts a copy of its incomes, as 1.1.0's
`incomes.to_vec()` does, and `lorenz_curve` copies them into the caller's buffer to sort there:

| Copy of 8,000 B (1,000 doubles) | Time |
|---|---|
| `memcpy` (byte loop) | **27.8 µs** (32.0 on the first pass) |
| a `load64` / `store64` word loop | 3.5 µs (7.9× faster) |

sangha copies f64 arrays through a word loop of its own (`_sng_copy_words`, `src/inequality.cyr`), as pramana does,
and converts it back to `memcpy` once `memcpy` moves words.
