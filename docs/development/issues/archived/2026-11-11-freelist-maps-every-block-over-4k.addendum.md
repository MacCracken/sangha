<!-- Draft addendum: appended to cyrius/docs/development/issues/2026-11-11-freelist-maps-every-block-over-4k.md -->

> **Closed in cyrius 6.7.22 (2026-12-24, sangha 2.0.3, cyrius 6.7.24).** The freelist keeps a freed block of up to 256 KB
> for the next request. Built with each toolchain and run alternating on one core of a loaded machine,
> `fl_alloc(24000)` + `fl_free` takes 71 ns where 6.7.18's took 9.4 µs. The slab that lost here now wins, so sangha
> took it: a generated network of up to 256 KB has its lists' first blocks beside its table, in one allocation. WS(1000,
> 10, 0.1) went from 348 to 295 µs and BA(100, 3) from 25.8 to 22.1 µs (min of 1,200 on the same loaded machine;
> ADR-008's 2.0.3 amendment).

## Notes from the consumer (sangha M3's milestone-end review, 2026-12-03)

sangha's social networks keep a table of 24 bytes per node and a freelist block per node's adjacency list
(`sangha/src/adjacency.cyr`). So any network of more than 170 nodes maps its table, and any list past 256 entries (a
hub) maps its block. A `watts_strogatz(1000, 10, 0.1)` build and drop pays the cycle for its 24 KB table every time:
`fl_alloc(24000)` + `fl_free` measured 9.5 µs, pinned, at a load average of 4–6.

The review tried the obvious remedy: one block holding the table and every list's first block (a slab), freed once,
in place of 1,000 small class allocations. Pinned to one core, three interleaved rounds within 2 %, load 2–3:

| Build and drop | Per-list blocks | One block (table + slab) |
|---|---|---|
| Watts-Strogatz(1000, 10, 0.1): 1,000 lists of 10 | 272 µs | 305 µs (+12 %) |
| Barabási-Albert(100, 3): 100 lists of about 6 | 20.1 µs | 23.8 µs (+18 %) |

The slab passes 4 KB, so it is a fresh mapping each time, and its untouched pages fault on first write (160 KB for
the first). The small class blocks it replaced came back warm from the freelist. With a size-class cache to
256 KB, the slab would be one recycled block, and the table's 9.5 µs would go too. sangha keeps per-list blocks until
then (`sangha/docs/adr/008-adjacency-pool-and-ownership.md`, M3's review). Rust's glibc malloc builds the same network
in 112 µs.
