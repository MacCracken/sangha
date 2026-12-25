# ADR-008: One Adjacency Type, a Scratch Pool, and Fallible Allocation

**Status**: Accepted. **Amended 2026-12-02 (M0 part 3a):** the adjacency is per-node arrays (probe 2), and the
allocation pattern is a counted wrapper over the freelist with a checked-size helper (probe 3); see the amendment
at the end.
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

## Amendment, 2026-12-02 (M0 part 3a): probes 2 and 3

**The representation is per-node arrays** (probe 2, `scripts/probes/p2_adjacency.cyr`; `port-parity.md` §3). Each
node has a `{data, len, cap}` record in one table of n records. Its `(neighbour, weight bits)` entries (16 bytes each)
live in a freelist block that starts at 4 entries, as Rust's `Vec` does, and doubles; the outgrown block is freed.
`add_edge` reserves room in both lists before writing either. Probe 2 also built the alternative: one packed entry
array with per-node insertion-ordered chains. The two agreed on every BFS (distance sums and visit order), but per-node
arrays were faster on every workload (pinned, under load):

| | per-node arrays | packed chains |
|---|---|---|
| build, BA-like (n = 10⁴, m = 3) | 4.4 ms | 5.4–5.6 ms |
| build, ring (n = 10⁴, k = 10) | 7.3–7.4 ms | 8.2–9.0 ms |
| BFS, BA-like | 0.90 ms | 1.33–1.37 ms |
| BFS, ring | 0.78–0.79 ms | 0.90 ms |
| build + drop, n = 50 | 20 µs | 44 µs |

Both left the bump heap, the freelist arena and the live-block count unchanged over 10⁵ build/drop cycles, on x86_64,
aarch64 and PE. Per-node arrays are also Rust's own shape (`Vec<Vec<(usize, f64)>>`), so the JSON codecs, the
validated readers and the contagion functions' `adjacency` map onto them directly.

**Allocation** (probe 3, `scripts/probes/p3_alloc.cyr`). The pattern:
- size products and sums go through checked helpers that return −1 past 2⁶³ − 1 (pramana's `_pmn_sz_mul` /
  `_pmn_sz_add`);
- blocks come from `fl_alloc` through a counted wrapper. The wrapper is also the test hook: it can refuse its k-th
  allocation.

Results:
- The freelist returns 0, never aborting, for 2⁴⁰, 2⁶² and 2⁶³ − 1 bytes and for sizes ≤ 0.
- Refusing each of the 87 allocations of a 50-node build in turn refused the build every time, and leaked nothing.
- With its second reservation refused, `add_edge` left both lists bit-for-bit as before.

`freelist` (with `mmap`) joins `[deps] stdlib`.

## Amendment, 2026-12-02 (M1 part 3b): the pool, as built

`src/pool.cyr` holds the allocation pattern probe 3 settled and the scratch pool:
- **Checked sizes.** `_sng_sz_add` and `_sng_sz_mul` return −1 past 2⁶³ − 1. This is L5's stand-in.
- **The counted allocator.** `_sng_alloc` and `_sng_free` sit over `fl_alloc` and `fl_free`. They count the live
  blocks, and `_sng_alloc_fail_after(k)` is the test hook that refuses the allocation k calls from now. The counters
  use atomic adds, so concurrent callers keep them exact.
- **The pool** is pramana's design: eight slots claimed by compare-and-swap. A free slot grows to at least twice its
  size through the counted allocator and frees the buffer it outgrew. Past the eighth concurrent claim, or for a claim
  over 1 MiB, the claim gets a block of its own, freed on release. A bump allocator over a claim gives bayan's `_a`
  calls a stdlib Allocator, with its vtable and state in the caller's storage, and counts what it refused.
- **`_sng_try_filled`** is 1.1.0's `try_filled_vec`. It returns a block of `len` copies of a word, or 1.1.0's
  `ComputationError`, "cannot allocate {len} elements". It lives here rather than in `src/error.cyr` because it needs
  the allocator. error.rs's test for it is ported in `tests/pool.tcyr`.

The JSON decode is the first family to get the soak this ADR asks for. A one-off run of 10⁶ error-document decodes,
after a warm-up, left the bump heap, the freelist's arena, the live blocks and the pool's buffers unchanged (2.3 s on
x86_64). The test suite keeps a shorter one, 10⁵ decodes of each of two documents, because it also runs under qemu and
wine. The fuzz harness repeats
that over 20,000 mutated documents under `--poison --bounds`. A claim and release with a slot already big enough
costs 20 ns. pramana's threaded test of the pool, four racing threads, is not ported: sangha has no thread library in
its dependencies yet. It joins with the first consumer that calls sangha from several threads.

## Amendment, 2026-12-02 (M1 part 4): the adjacency, as built

`src/adjacency.cyr` is probe 2's form A on the counted allocator. `SngAdjacency` is `{n, table}`: a table of n records
`{data, len, cap}`, and per node a block of 16-byte `(neighbour, weight bits)` entries that starts at 4 and doubles,
freeing the block it outgrew. It carries the storage 1.1.0's `Vec<Vec<(usize, f64)>>` gives `network`, `trust` and
the contagion steps, and nothing of their validation:
- reads: length, neighbour and weight by index;
- `push`;
- `push_pair`, `add_edge`'s two pushes (one for a self-loop), with both reservations made before either write;
- `find`, the first entry for a neighbour;
- `set_weight`, `add_trust`'s update of an existing relation;
- `remove_all`, the generators' `retain`, keeping order;
- `eq`, the derived `PartialEq`, with weights compared as f64s so that 0.0 equals −0.0 and a NaN equals nothing;
- `clone`, all-or-nothing.

No operation sorts or dedups a list, so insertion order is kept (P8).

`tests/adjacency.tcyr` repeats probes 2 and 3 on the module. A 50-node build makes 101 allocations: the table, and two
blocks per node (4 entries, then 8). Refusing each in turn refused the build with `SNG_ERR_OUT_OF_MEMORY` and nothing
leaked. A refused second reservation left both lists of a pair bit for bit as they were. A refused clone left nothing
behind. 10⁵ build/drop cycles moved neither the bump heap, the freelist's arena nor the live blocks.

A 50-node build and drop takes 14.8 µs, against probe 2's 20 µs. The counted allocator's atomic adds, two per
allocation and one per free, cost 3% of that: 15.1 µs against 14.7 µs with plain increments, interleaved. They keep
the counts exact under concurrent callers and are the fault-injection hook, so they stay.

## Amendment, 2026-12-02 (M2b part 1): the sorted copies

1.1.0's `gini_coefficient` and `lorenz_curve` sort a copy of the incomes (`incomes.to_vec()`), and Rust aborts if
that allocation fails.

- **`gini_coefficient`** claims its copy from the scratch pool: n · 8 bytes through `_sng_sz_mul`, given back on
  every path. A refused claim is `SNG_ERR_OUT_OF_MEMORY`. `tests/inequality.tcyr` refuses it with 2·10⁵ incomes,
  past the slot cap so the claim is a block of its own. The call fails, the next one succeeds, and no block is left
  live.
- **`lorenz_curve`** allocates nothing. The caller's buffer holds 2n + 2 words, and the sort runs in its upper half,
  words n + 2 to 2n + 1. Point k + 1 (words 2k + 2 and 2k + 3) is written only after income k is read. Since
  2k + 3 < n + 2 + (k + 1) for every k < n, no income is overwritten before it is read. A scrambled input gives
  the same points as the same incomes sorted beforehand. So `lorenz_curve` can't fail for memory, and its only
  Cyrius-only refusal is the buffer's size (ADR-005 row 3). `out` must not overlap the incomes.


## Amendment, 2026-12-03 (M3a): the network owns an adjacency

`SngSocialNetwork` holds its `SngAdjacency` in place, after `node_count`. `_sng_net_adj(net)` is `net + 8`, the one
warning-free typed form of a field's address. The adjacency gains its public functions:
- `sng_adjacency_new`, `_drop`, `_nodes`, `_len`, `_entry` and `_push`, each checking its node index against the
  lists;
- `_push` appends any neighbour and weight, as `Vec::push` does.

They are how a caller reads 1.1.0's public `edges` and malforms a network by hand. The contagion functions (M6) will
take the same type.

`_sng_adj_push_pair` and `_sng_adj_push` now call `_sng_adj_reserve` only for a full list, and write in place after
both reservations. Before, `add_edge` reserved each list twice. Both lists are still made ready before either is
written, so a refused allocation leaves both holding what they held: capacity was never observable. A 5,000-edge build
went from 493 to 313 µs, of which 181 µs is the allocations (pinned, interleaved, three runs each). M1's adjacency
benchmarks moved too: the 10⁴-node build from 4.1 to 2.97 ms, and 50 nodes built and dropped from 20 to 9.9 µs.

The network's soak (`tests/network.tcyr`): after a warm-up, 10³ rounds each build a 50-node network, write it as JSON,
read it back, compare and drop both. They move neither the bump heap, the freelist's arena, the live blocks nor the
pool. Each allocation of `new`, `add_edge`, `clone` and `from_json` is refused in turn, and each call is refused
cleanly with nothing leaked. The fuzz harness also reads every mutated document as a network, under
`--poison --bounds`.

## Amendment, 2026-12-03 (M3b): what the generators cost, and what was cut

The generators are mostly allocation and pushes. Interleaved A/Bs pinned to one core, every golden row unchanged:
- **Plain counters while single-threaded.** `_sng_alloc` and `_sng_free` counted with two atomic adds: an
  allocate-and-free pair cost 68 ns, against the freelist's own 45. Now they add plainly until the stdlib's
  `_threads_active` is armed. `thread_create` sets it before a child runs; the stdlib's allocators skip their locks
  on the same flag. Builds ran 10 % faster: Watts-Strogatz(1000, 10) 510 → 465 µs, Barabási-Albert(100, 3)
  26.6 → 23.9 µs.
- **Each lattice list reserved once.** Every Watts-Strogatz lattice list ends with k entries, so the generator reserves
  k in each before building: one block per list where growing from empty took three. The benchmark's network went
  from 497 to 355 µs.
- **The pair push written out.** `_sng_adj_push_pair` and `_sng_adj_push` write their entries in place rather than
  through a helper: 5,000 pushes into reserved lists went from 203 to 169 µs.
- **The Lcg's step written out** in `next_f64` and `next_index`: 9 → 6–7 ns a draw.

Together, `watts_strogatz_with_seed(1000, 10, 0.1, 42)` went from 493 to about 290 µs, against Rust's 112, at load 7.

**Left for M3's review: a slab for the first blocks.** What remains is about one allocation and one free per list:
- 1,000 for the Watts-Strogatz benchmark, about 70 µs of its 290;
- about 100 for Barabási-Albert's, a third of its time.

The table could carry one block holding every list's first block. Lists would leave it as they grow, and `drop` would
free it once. That changes the adjacency's ownership rules, so it waits for the milestone-end review, measured
against the M3c functions that read the lists.

## Amendment, 2026-12-03 (M3's milestone-end review): the first-block slab, measured and declined

M3b left one candidate: a slab holding every list's first block, freed once. The review built it as one block holding
the table and the slab, so a network makes one allocation where it made n + 1. Then it compared builds and drops,
pinned to one core, three interleaved rounds within 2 %, load 2–3:

| Build and drop | Per-list blocks | One block (table + slab) |
|---|---|---|
| Watts-Strogatz(1000, 10, 0.1) | 272 µs | 305 µs (+12 %) |
| Barabási-Albert(100, 3) | 20.1 µs | 23.8 µs (+18 %) |

The slab is slower. The stdlib freelist has size classes only up to 4 KB. Anything larger is a fresh `mmap` and
`munmap` each time, whose untouched pages fault on first write (160 KB for the first network). The small blocks it
replaced came back warm from the freelist's classes. The same boundary already costs every network of more than 170
nodes about 9.5 µs to map and unmap its table.

So the lists keep their own blocks. The finding joins cyrius's open issue on blocks over 4 KB as a consumer note
(`docs/development/issues/`). Once the freelist caches large blocks, the slab is worth measuring again; nothing in the
adjacency's interface would change.

The review also soaked every path query: 10² rounds of clustering, the mean clustering, a shortest path, the mean
path length and betweenness on a 120-node network with hubs past 64 neighbours. They moved neither the bump heap, the
freelist's arena, the live blocks nor the pool (`tests/network.tcyr`).

## Amendment, 2026-12-03 (M5b part 2): trust propagation's scratch, bounded by n

1.1.0's `trust_propagation` allocates `best` and `layer` (n (max, min) pairs each) and grows two `Vec`s as it goes:
`touched` and the frontier. The port claims one pool block of 10n words instead, refused as
`SNG_ERR_OUT_OF_MEMORY` (a size past 2⁶³ through the checked multiply):
- `best` and `layer`, 2n words each;
- a mark per node, n words;
- `touched`, n words;
- the frontier, 4n words, (node, value) pairs.

The frontier is bounded because each node pushes at most two entries per layer (its new max, and in a signed
network its new min). `touched` is bounded because the port lists a node once per layer, at its first visit.
1.1.0 pushes a node again whenever the scan finds its slot unseen, which happens only after every candidate so far
was NaN (max and min ignore NaN). The commit empties the slot at the node's first entry, and every later entry finds
it unseen and changes nothing. So the frontier is the same in the same order, and every floating-point operation is
1.1.0's. gen.py keeps 1.1.0's repeated entries, validate.py lists each node once, and the two agree on every row,
the networks that reach a node by NaN first among them.

## Amendment, 2026-12-03 (M5's milestone-end review): an output is never its own input

1.1.0's clones, merges and splits return new values, so Rust can't hand one of them its own input to fill. The port's
versions write into a record the caller passes, and that record can be the input. The network's and the trust
network's clones refused this from the start; M5's review found the others did not:
- the coalition game's clone, the structure's clone, `merge_coalitions` and `split_coalition` emptied `out` before
  reading it, which destroyed the input and leaked its block;
- the clones that delegate to their constructor (the ballot's, the vote result's, the outcome's, the Shapley values')
  copied correctly, but overwrote `out` without dropping it, which leaked the input's old block.

Every one now refuses `out == input` with `SNG_ERR_COMPUTATION_ERROR` ("… needs two distinct …") and leaves the input
untouched. 1.1.0's `s = merge_coalitions(&s, i, j)` becomes a merge into a second structure, then a drop of s.

## Amendment, 2026-12-03 (M6's milestone-end review): a step's buffer and its adjacency

The contagion steps write agent by agent into the caller's buffer while they read the states (or moods) and the
adjacency. They refused a buffer overlapping the states from the start. M6's review found the adjacency was not
tested: an out laid over the adjacency's table overwrote a list record, and the next row read a wild pointer. The steps
now also refuse an out overlapping the table (n records of 24 bytes; one range test).

An out laid over a list's entries is not tested. Walking the n records measured +8–12 % on a 100-agent step, a cost
every call would pay for a misuse that needs `table`'s internals. It stays memory-safe: an overwritten neighbour is a
double's bits, far past n, and is refused as InvalidNetwork. Its result is unspecified, and the steps' docs say so.

## Amendment, 2026-12-03 (2.0.1's P(-1) review): overlaps, edited records, and two allocator bounds

**An output and its input, function by function.** 2.0.1's reviews tested every public function that writes a caller's
buffer of a given capacity while it reads another input. Two rules now apply, the same as kimiya's 2.0.1:
- **An overlap the loop can survive at no cost is allowed, and the result is the same.** `lorenz_curve` moves the
  incomes into its buffer's upper half with `_sng_move_words` (memmove's rule: last word first when the destination
  lies inside the source past its start). 2.0.0 copied forwards, so an out whose upper half began inside the incomes
  gave wrong points; its doc forbade the overlap, and every overlap now works. `tragedy_of_commons_round` writes its
  payoffs last first when out lies inside the extractions past their start. 2.0.0 wrote first to last there and gave
  wrong payoffs. `tests/inequality.tcyr` and `tests/coordination.tcyr` try every word offset.
- **An overlap that would corrupt what the caller keeps is refused.** `degree_distribution` and `shortest_path` now
  refuse an out laid over the network's table of lists (`_sng_overlap`, one range test, before anything is written),
  as the contagion steps do. 2.0.0 wrote it: the distribution zeroed list records and then read their lengths, a
  path overwrote a list pointer, and the network's drop then freed a wild pointer. The clones, merge and split keep
  refusing `out == input`. The overlap test moved from contagion to `src/pool.cyr` for the network to share.

The other functions with an out (`find_nash_equilibria`, the coordination fills, `sir_trajectory`) read all their
inputs before they write, so every overlap gives the same result.

**Records edited into a malformed slice.** A record holds its vector as a (pointer, count) pair the caller can write.
The six with their own pair (the ballot, the vote result, the outcome, the coalition game, the Shapley values and the
coalition structure) now check it where they read it (`_sng_slice_ok`, `_sng_cs_ok`): `_eq` answers 0, and `_to_json`
and `_clone` refuse it as a malformed slice, with the constructor's message. 2.0.0 read a null pointer with a positive
count (SIGSEGV) and reported a negative count as out of memory. A pointer edited to some other wrong address still
can't be detected (SECURITY.md).

**Two allocator bounds.**
- `_sng_bump_alloc` compares a size with the room left before it rounds it to 8 bytes. A size within 7 of 2⁶³
  wrapped negative when rounded, passed the fit test and moved the cursor back by 2⁶³. No reader asks for one, since
  bayan's sizes are bounded by the text, but `tests/pool.tcyr` checks all eight.
- The JSON arena's last claim is its limit (ADR-007's 2.0.1 amendment).

## Amendment, 2026-12-24 (2.0.3): what cyrius 6.7.24 changed, and what stays sangha's

Everything this ADR worked around in the stdlib is fixed in cyrius 6.7.24, except checked arithmetic that reports an
overflow (ledger row L5). Each stand-in was compared with its replacement again. The numbers here are minima on one
core of a loaded machine, old and new alternating.

**The first-block slab, measured again and taken.** M3's review declined it because every block past 4 KB was a fresh
mapping, and said to measure it again once the freelist kept large blocks. cyrius 6.7.22 keeps a freed block of up to
256 KB, so `fl_alloc(24000)` with its `fl_free` takes 71 ns where it took 9.4 µs. Now one block wins:

| Build and drop | A block a list | One block (table + first blocks) |
|---|---|---|
| Watts-Strogatz(1000, 10, 0.1) | 348–378 µs | 295–333 µs |
| Watts-Strogatz(1000, 10, 0) | 195–209 µs | 115–133 µs |
| Watts-Strogatz(100, 4, 0.1) | 17.5–19.8 µs | 12.3–12.6 µs |
| Barabási-Albert(100, 3) | 25.8–29.8 µs | 22.1–24.5 µs |
| Barabási-Albert(1000, 3) | 267–292 µs | 207–230 µs |

(Four rounds each; best of 300 runs a round.) At 10,000 nodes the one block, 1.8 MB, is past what the freelist keeps,
and a build took 5.5 to 8.8 ms against 4.8 to 5.2 ms. So only a block of up to 256 KB is shared
(`_SNG_ADJ_ONE_BLOCK_MAX`), and a larger network's lists take a block each, as before.

The ownership rules that change with it:
- A table's block starts with one word, the end of the block when first blocks lie in it and 0 when none do. `table`
  points past that word.
- A list's block is freed only by `_sng_adj_free_list`, which leaves one that lies in the table's block alone. A list
  that outgrows such a block moves to one of its own, and the room it leaves goes back with the table.
- Only the generators ask for it, since they know what each list will hold: k entries for a lattice, 4 (`Vec`'s first
  capacity) for Barabási-Albert. `sng_network_new`, the readers and the clones give each list its own block.

The two generators' failures are the same codes and messages, at fewer allocations: each one is refused in turn in
`tests/network.tcyr`, and the lists' move out of the shared block in `tests/adjacency.tcyr`.

**The sort stays** (ledger row L3). `lib/sort.cyr` now has `f64_sort_stable(ptr, n, tmp)`, the total order on a slice.
On n = 8, 80, 800, 8,000 and 80,000 incomes it took 36–52 ns, 580–625 ns, 7.3–8.4 µs, 91–100 µs and 2.15–2.24 ms;
sangha's introsort took 40 ns, 345–470 ns, 6.0 µs, 75–82 µs and 1.74–1.96 ms, and it needs no scratch, where the
stdlib's needs n words. Equal keys are equal bits here, so stability changes nothing.

**The lists stay** (ledger row L4). `vec` through a freeing Allocator now frees what it outgrows, and `vec_push_a`
answers −1 instead of ending the process. sangha's lists do two things a `vec` doesn't: an entry is two words, and
`add_edge` reserves in two lists before it writes to either. The pool and the counted freelist are the design above,
not a stand-in; the fault injection in every module's tests runs on the counter.

**`memcpy` and `memmove` replace** `_sng_copy_words` and `_sng_move_words` (ledger row L12): 8,000 B copy in 2.1 µs,
against 22 µs with 6.7.18's `memcpy`.

Also changed in the tests: this machine's kernel now grants a 2⁴⁰-byte mapping (`vm.overcommit_memory` is 1), which M0's
did not, so probe 3 and the pool's tests ask for 2⁴⁸ bytes, past every target's address space, and the adjacency's for a
table of 2⁴⁴ nodes, which is more.
