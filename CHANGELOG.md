# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/),
and this project adheres to [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [2.0.3] - 2026-12-24 — cyrius 6.7.24, and the stand-ins gone

sangha moves from cyrius 6.7.18 to 6.7.24, with ganita 1.5.1 and bayan 1.11.7. Those carry the fixes that ten of the
upstream ledger's twelve rows waited for, so sangha's stand-ins for them go: 2,061 lines of vendored code, the JSON
pre-pass and the word-by-word copies. No public name or signature changes. Every row of the golden corpus gives the
value it gave in 2.0.2, but for two documents that 2.0.2 refused and that now read as they do in Rust: the replay is
61,354 ok and 23 accepted on x86_64 ELF, `--bounds`, PE and aarch64 (2.0.2: 61,352 and 25). The measurements are in
[`port-parity.md`](docs/development/port-parity.md) §42.

### Changed

- **The toolchain is cyrius 6.7.24** (`cyrius.cyml`, `cyrius.lock`, `lib/`). The bundle needs that stdlib: with 6.7.18's
  it does not compile (`undefined variable 'JSON_OPT_KEEP_DUPLICATES'`). Its sidecar, `dist/sangha.deps`, names the
  stdlib modules it calls (`atomic`, `fnptr`, `ganita`, `math` and `string` are new there), and `cyrius deps` brings
  them.
- **ganita's correctly rounded functions replace the vendored copy** (ledger L1; ADR-006 amended). `src/crmath.cyr`,
  `src/crmath_data.cyr` and `scripts/vendor_crmath.py` are gone, and `exp`, `exp_m1`, `ln`, `ln_1p` and `powi` call
  `ganita_f64_*_cr`. Their 16,835 golden rows hold at 0 ulp. The two checks against MPFR now read ganita's code and
  tables as the pin carries them (`scripts/oracle/cr_verify.py`, `crmath_tables.py`).
- **bayan's printer replaces the vendored one** (ADR-007 amended). `src/fmtf.cyr` and `scripts/vendor_fmtf.py` are gone.
  Every written document and message is byte for byte the same.
- **The JSON readers have no pre-pass** (ledger L7, L11). bayan now reads `-0`, integers of 2⁶³ or more and exponents of
  any length as serde_json does, refuses a raw control byte, and takes the nesting limit as an argument.
- **The stdlib's own functions** where sangha had its own: `memcpy` and `memmove` (L12), `f64_from_u64` (half of L6),
  and the non-aborting builder forms (L10).
- **Kept, as sangha's own and no longer as stand-ins:** the sort (L3), faster than the stdlib's new one from 80 elements
  up and without scratch; the adjacency's lists and the pool (L4); and `max`, `min` and `clamp` (L2), for the sign of
  a zero (ADR-005 row 10). ADR-008's amendment has the measurements.
- **The upstream ledger's check** (`scripts/upstream_ledger.py`) holds each closed row against the pin: the row names
  the release that fixed it, and the pin must carry it. An open row whose fix the pin already carries fails, and so does
  a draft that the issues index doesn't link. The twelve closed drafts are in `docs/development/issues/archived/`, each
  under a note on what closed it. Two requests stay open: checked arithmetic that reports an overflow, and u128 → f64.
- **CI downloads the toolchain installer before it runs it**, with retries, so a broken download can't run in part
  (`.github/workflows/ci.yml`, `release.yml`).
- **Static data.** ganita's tables are writable arrays, where sangha 2.0.2's copy of them was `const` literals. The
  first program of [`getting-started.md`](docs/guides/getting-started.md), built with sangha's own manifest (x86_64 ELF,
  `size -A`):

  | | 2.0.2 | 2.0.3 |
  |---|---|---|
  | `.data` + `.bss` | 9,672 B | 62,880 B |
  | the file | 1,484,048 B | 1,006,952 B |
  | `.data` + `.bss`, `CYRIUS_DCE=1` | 9,672 B | 3,984 B |
  | the file, `CYRIUS_DCE=1` | 496,912 B | 50,224 B |

  ganita's eight tables are 53,152 B of the 62,880, and a program that includes ganita already holds them once. With
  `CYRIUS_DCE=1` a program keeps only the tables it reads: none here, and 33,512 B when it calls all five functions
  that sangha uses.

### Fixed

- **A repeated unknown key reads** (`src/json.cyr`; ADR-005 row 14 amended). serde skips an unknown member however often
  it comes, and whatever repeats inside it. Every reader refused both until now. A field given twice still refuses, as
  in Rust.
- **A writer grows a builder through the builder's own Allocator** (every `sng_*_to_json`). It used the default
  allocator whatever had made the builder, so an arena's or a freelist's builder left its allocator at its first growth,
  and the outgrown buffer was never given back.
- **A long document no longer refuses for its length.** A document long enough that one array could have passed the
  stdlib's `VEC_CAP_MAX` elements (2²⁸) was refused before it was parsed. The bound now applies where it is met: an
  array of more elements, or an object of more members, is refused as out of memory.
- **The migration guide pins this release.** Its `[deps.sangha]` block still named 2.0.1 in 2.0.2. The gates' check
  of the guides (`scripts/doc_snippets.py`) now fails when a guide pins a tag other than `VERSION`.
- **The LICENSE notice says version 3 only**, as the manifest and the README always did.

### Performance

- Every one of the 67 benchmarks is faster: 0.29 to 0.93 of 2.0.2's time, the median 0.70. Ten rounds of each binary,
  alternating, the minimum of each in CPU time, on a loaded machine (the whole table is in
  [`benchmarks-rust-v-cyrius.md`](docs/benchmarks-rust-v-cyrius.md)). 2.0.2 is built with cyrius 6.7.18 and 2.0.3 with
  6.7.24, so most of the gain is the compiler's. The rest:
  - **JSON**, from bayan's parser and printer: an error read 4.13 → 1.20 µs, an f64 written 6.38 → 2.46 µs, a network of
    100 nodes read 781 → 414 µs and written 37.8 → 25.0 µs.
  - **The generators** put each list's first block beside the network's table, in one allocation of up to 256 KB:
    `barabasi_albert(100, 3)` 44.4 → 19.6 µs, `watts_strogatz(1000, 10, 0.1)` 604 → 345 µs. The freelist keeps blocks of
    that size since cyrius 6.7.22, so ADR-008's reason to decline this is gone.
  - **The Shapley value** 86.5 → 61.9 µs for 10 players. Its subset walk is a function of its own now: as part of the
    larger one, 6.7.24 kept its subset mask in memory, and it ran 1.3 times as long as in 2.0.2.

### Tests

- 138 more checks (7,695 → 7,833): `json` 99 → 183, `adjacency` 160 → 197, `network` 488 → 503, `population` 60 → 63,
  and `pool` 62 → 61, whose word copies went with the functions they tested. The new ones cover strings that are not
  UTF-8 in skipped and in read members, repeated unknown keys, arrays and objects at the stdlib's bound and one past
  it, the arena's limit, builders on an arena and on a freelist, and every allocation of a generated network refused
  in turn.
- `docs/examples/basic.cyr` prints through bayan's printers, since it had used the vendored one's internals. Its output
  is the same.

### For consumers

- Move your own pin to cyrius 6.7.24 with the sangha tag, then run `cyrius deps`. No call changes.
- bhava: core plus sociology gains ganita's tables as static data (above), unless it includes ganita already. cycc's
  `large static data` advisory starts at 131,072 B.

## [2.0.2] - 2026-12-09 — bhava's re-pin

A patch for bhava's Cyrius port, which pins sangha under its `sociology` feature and re-pins this release. sangha
re-vendors pramana 2.0.2's copy of kimiya 2.0.2's correctly rounded set, and its own three lookup tables become `const`
string literals as kimiya's are. A program that includes sangha holds 58,144 B less static data. No public function
changes. Every public function gives 2.0.1's bits, and no golden row changes: the replay is 61,352 ok and 25 accepted
on x86_64 ELF, `--bounds`, PE and aarch64, and a digest of every result word of every row, by module, is 2.0.1's on
each target. The measurements are in [`port-parity.md`](docs/development/port-parity.md) §41 and ADR-006's amendment.

### Changed

- **Re-vendored through pramana 2.0.2** (`src/crmath.cyr`, `src/crmath_data.cyr`; ledger L1; ADR-006 amended).
  `scripts/vendor_crmath.py` copies from pramana's tag 2.0.2 (`1b34d37`), whose tables are kimiya 2.0.2's: each a
  `const NAME = "\xHH…";   #skip-lint` line, little-endian 64-bit words, word i at `load64(NAME + 8·i)`.
  - The script gathers the data file's `const` items with its `var`s, copies each line byte for byte with only its
    name renamed (`_PMN_KM_` → `_SNG_KM_` keeps the length), and skips a `#skip-lint` line in its 120-column check.
    The copy is 44 functions and 1 constant, with 4 tables and 28 scalars.
  - The vendored functions' 49 table reads, the six of `_sng_log1p_td` among them, come back from the tag without
    `&`. No read of a table in sangha's own code takes `&` now; cyrius refuses `&` on a const.
  - `scripts/oracle/crmath_tables.py` reads each table from its literal's bytes and still recomputes all 32 items
    from MPFR. It refuses an item it cannot parse. A tampered byte, a dropped byte and a broken escape each fail it.
  - Shared bytes: in a program that also includes kimiya 2.0.2's `src/mathx_data.cyr` and pramana 2.0.2's
    `src/crmath_data.cyr`, sangha's four tables resolve to kimiya's and pramana's addresses. The compiler stores
    identical literals once, so sangha's copy adds nothing beside another copy of kimiya 2.0.2's tables.
- **The three lookup tables are `const` string literals** (`src/influence_data.cyr`, `src/group_data.cyr`,
  `src/collective_data.cyr`). `_SNG_EXP_HALF_N`, `_SNG_LN_N` and `_SNG_JURY_LN_FACT` (1,025 words each, 8,200 B) were
  `var` arrays: writable globals, counted as static data and kept by dead-code elimination, read or not.
  - gen.py writes each in kimiya 2.0.2's form: one line, every byte an uppercase `\xHH` escape, little-endian words,
    under a byte-count comment. validate.py reads every word back from the bytes and recomputes it through its own
    MPFR binding. The words are unchanged.
  - The reads in `sng_conformity_threshold`, `sng_social_loafing` and `sng_jury_theorem` drop their `&`, and so do the
    three table tests.
- **Static data.** The `.bss` of a program that includes only `dist/sangha.cyr` with its stdlib leaves (`size -A`):
  | Build | 2.0.1 | 2.0.2 |
  |---|---|---|
  | x86_64 ELF | 67,800 B | 9,656 B |
  | aarch64 | 67,640 B | 9,528 B |

  The seven tables' 58,112 B move to `.rodata`, which cycc 6.7.18's `large static data` advisory (past 131,072 B)
  does not count. `.text` grows 672 B on x86_64 ELF. For bhava, whose core plus sociology measured 115,160 B, this
  takes about 58 KB off that build.
- **The upstream ledger accepts an archived original** (`scripts/upstream_ledger.py`; port plan §8). ganita 1.3.0
  resolved L1's request and bayan 1.11.2 resolved L7's. Both repos moved the issues to `archived/`, and the gate
  failed on the old paths. An archived original is now reported as resolved upstream, not failed. Both rows stay open:
  the cyrius 6.7.18 stdlib carries ganita 1.2.15 and bayan 1.11.1, so each stand-in converts at the toolchain update.

### Fixed

- **A signaling NaN argument to a vendored primitive gives a quiet NaN** (`src/crmath.cyr`, from kimiya 2.0.2 and
  pramana 2.0.2). Each NaN branch of exp, expm1, ln, log1p and pow returns `x + x`, or `x + y` for pow: the NaN
  quieted, its sign and payload kept, as glibc gives it. `pow(sNaN, ±0)` and `pow(+1, sNaN)` are a quiet NaN, not 1.
  `pow(qNaN, +0)` and `pow(+1, qNaN)` are still 1.
  - It can't reach sangha's API. Every public function validates its arguments before it calls a primitive (the
    trust decay, the discount, the jury, loafing and conformity), so no public function passes it a NaN. The golden
    corpus's 2,039 signaling-NaN tokens are all in the `sort` rows, which call no primitive. No row and no test
    expected a signaling NaN back, and no workaround existed to retire.
  - A seeded probe of the 15 entry points and the four shims (7,202,088 calls a target, raw patterns, moderate
    values and a 24-value special list, pairs for pow) returned 1,245 signaling NaNs at 2.0.1 and none at 2.0.2. Over
    every call whose inputs hold no signaling NaN, the results are 2.0.1's bit for bit on x86_64 ELF, PE and aarch64.
  - Inherited from kimiya 2.0.2: pow with one quiet and one signaling NaN operand keeps the first operand on x86 and
    the signaling one on aarch64, as glibc's pow does, so those inputs alone give different NaN bits on the two
    targets. No sangha function can reach them.

### Added

- **The migration guide maps bhava 2.1.0's calls** (`docs/guides/migration-2.0.md`). bhava 2.1.0's bridge makes 14
  sangha calls plus `add_edge`. It no longer calls `emotional_convergence`, which the guide mapped for 2.0.0. It also
  names `DUNBAR_LAYERS`, the three `AggregationMethod` members and the `valence` and `values` fields. The section now
  covers:
  - the trimmed mean's ascending sum (ADR-005 row 9), and that 2.1.0 ran sangha 1.1.0's `exp` and `ln` on the `libm`
    crate;
  - a step's output never overlapping its input: `sng_hatfield_contagion_step` and `sng_mood_propagation` refuse an
    `out` over their states, moods or adjacency on purpose, since every output reads its neighbours' inputs, so a
    caller stepping in place stages its input first, as bhava does;
  - Shapley values with no copy: a caller-filled `SngCoalitionGame`, checked by `sng_coalition_game_validate` and
    never dropped, which `sng_shapley_value` reads in place. A new code block shows it, built and run by the gates.
- **bhava is a Cyrius consumer** (`docs/development/state.md`): it pins 2.0.1 under `sociology` and re-pins 2.0.2.
- **Roadmap, 2.2:** `sng_adjacency_clear` and `sng_adjacency_reserve`, a public read-out and release of the scratch
  pool, and `sng_shapley_value_into`, from bhava's sibling survey. Each is a new public function, so none is in 2.0.x,
  which makes no API change.
- **The fuzz harness covers every public JSON reader** (`tests/sangha.fcyr`). It now also mutates documents for
  `sng_sir_state_from_json` and `sng_tuckman_stage_from_json`, ported at M2a before the harness reached the models,
  from four new seeds: each pass, 96 states and 28 stages are accepted and round-trip to the same bytes and bits. A
  refusal must be serde_json's or out of memory and leave the value untouched; each reader, planted to fill its output
  on refusal, fails the run. No library change.

### Performance

- No change. A focused A/B of the code this release touches, the 2.0.1 and 2.0.2 bundles alternated ten times on one
  pinned core of a shared host (load 7–11). Medians in ns a call, 2.0.1 → 2.0.2: `conformity_threshold(5)` 14.2 →
  14.4, `social_loafing(10)` 16.7 → 17.0, `jury_theorem(101)` 3,235 → 3,187, `exp` 47.1 → 47.1, `ln` 57.8 → 57.4. The
  minimums move by under 2% either way. The full suite, three interleaved rounds, was dominated by the host: untouched
  network benchmarks moved by up to 52% between the trees.

### For bhava, re-pinning 2.0.2

- Move the pin to 2.0.2 and run `cyrius deps`. No sangha name, signature or value bhava calls changes.
- The static data of the sociology build falls by 58,144 B: about 57 KB for core plus sociology on x86_64 ELF, against
  115,160 B measured on 2.0.1. sangha's four kimiya tables then share their bytes with bhava's own copy of kimiya
  2.0.2's tables, once that copy is literals too. A copy at kimiya 2.0.1 would not share, since its tables are `var`
  arrays.
- Nothing to retire: sangha had no signaling-NaN workaround, and its primitives can't be handed a NaN through the
  public API.
- The migration guide's bhava section is now 2.1.0's. bhava keeps its own staging for an in-place contagion step, the
  ADR row for the ascending trimmed-mean sum, and its note that 2.1.0's sociology ran on the `libm` crate.

## [2.0.1] - 2026-12-03 — the P(-1) pass

The P(-1) pass after the port (CLAUDE.md). Four independent reviews read `src/` against 1.1.0, serde and serde_json: a
security review, two reviews of the paths the golden corpus can't reach, and a performance review, with external
research for the roadmap. Each finding was checked against the code here. No public signature changes. Every golden
row gives the result it gave in 2.0.0 but one: a VoteResult document without its `winner` field, which 1.1.0 reads
and 2.0.0 refused. 94 new checks (7,601 → 7,695). Each new test group of a repair was run against 2.0.0's `src/`
and fails there, five of them by crashing; the checks of new code (two pool helpers, two tables) can't compile there.

### Security

- **The JSON readers bound their own nesting depth** (`src/json.cyr`). Their refusal of the 129th nested container
  rested on bayan's `_JP_MAX_DEPTH`, a writable global. Code elsewhere in the process that raised it removed the
  refusal, and a deep document then overflowed the stack in bayan's descent: 27,500 arrays (55 KB) or 9,400 objects
  (47 KB) on an 8 MiB stack. The pre-pass now counts open containers outside strings and refuses the 129th, bayan's
  own rule, whatever the global says. Every document reads or refuses as before. `tests/json.tcyr` checks 128 and 129
  levels under bayan's limit and with it raised to 10⁸, and 64,000 levels of arrays and of objects; on 2.0.0 the
  129-level document reads and the 64,000-level one crashes. bodh 2.0.1 made the same change.
- **Writing over a network's lists** (`network`). `degree_distribution` and `shortest_path` wrote an out laid over the
  network's table of lists. The distribution zeroed list records, then read their lengths; a path overwrote a list
  pointer; and the network's drop then freed a wild pointer. Both now refuse that out as `SNG_ERR_COMPUTATION_ERROR`
  (`… out overlaps its network`) before anything is written, as the contagion steps refuse one over their adjacency.
- **Records edited into a malformed slice** (`collective`, `coordination`, `coalition`). The ballot, the vote result,
  the public-goods outcome, the coalition game, the Shapley values and the coalition structure read a null vector with
  a positive count through the null pointer in `_eq` and `_to_json` (SIGSEGV), and the game's and the structure's
  `_clone` copied from it. A negative count was reported as `SNG_ERR_OUT_OF_MEMORY`. `_eq` now answers 0, and
  `_to_json` and `_clone` refuse the record as a malformed slice, with the constructor's message
  (`payoffs.len() must be non-negative, got -3`).
- **The JSON arena stops at its limit.** Its claim doubled while bayan ran out, and the last doubling could pass the
  documented 128 bytes a byte (plus 64 KiB) by up to 64 KiB. It is now clamped to the limit.
- **The bump allocator compares before it rounds.** A size within 7 of 2⁶³ rounded to a negative step, passed the fit
  test and moved the cursor back by 2⁶³. Nothing asks for one today: bayan's sizes are bounded by the text.
- **SECURITY.md** now says what untrusted input costs: a JSON reader builds the whole tree first, in up to about 66
  bytes a byte of text even for a document it then refuses (a 30 MB `[[],[],…]` peaked at 1.99 GB); and
  `trust_propagation` on some valid networks runs all `max_hops` layers, as 1.1.0 does. Bound both for input you did
  not make. It also lists the process-wide state in-process code can write.

### Fixed

- **`VoteResult::from_json` reads a missing `winner` as None** (`collective`). serde's derive reads a missing
  `Option` field as None (`missing_field` calls `visit_none`), so 1.1.0 reads `{"scores":[1.5]}` as no winner. 2.0.0
  refused it, and both Python models shared the mistake. The struct reader takes a mask of optional fields
  (`_sng_json_struct_opt`). The golden row for `{"scores":[]}` changes from `E:Deserialize`, and six rows join it
  (61,371 → 61,377). `winner` is 1.1.0's only `Option` field in a `Deserialize` type. ADR-005 row 2 and ADR-007 are
  amended.
- **`lorenz_curve` with out overlapping incomes** (`inequality`). It copied the incomes forwards into out's upper half,
  so an out whose upper half began inside the incomes, past their start, gave wrong points. The copy now moves them as
  memmove would (`_sng_move_words`), and every overlap gives the same points. The doc forbade the overlap; it is now
  allowed.
- **`tragedy_of_commons_round` with out inside extractions** (`coordination`). An out inside the extractions past
  their start overwrote extractions before reading them. It now writes the payoffs last first there; each payoff is
  the same one product.
- **`sng_public_goods_outcome_drop`** leaves the total contribution 0.0, as its doc's "then empty" says. 2.0.0 kept it.

### Performance

Eleven candidates from the performance review, each measured pinned and interleaved against the code before it
(`taskset -c 2`, alternating binaries, the lowest of five to seven rounds at load 3.7–5.1). Nine are kept, two
declined; every result is the same bits as before (the golden corpus on three targets, and the changed paths
compared directly: below).
- **Tables of correctly rounded values** (ADR-006 amended): `social_loafing` reads ln n and `conformity_threshold`
  reads e^(−0.5·n) from generated tables for groups up to 1,024 (`src/group_data.cyr`, `src/influence_data.cyr`,
  written by gen.py from MPFR and recomputed word for word by validate.py). A correctly rounded value is unique, so
  each word is the shim's bits; the tests compare all 2,049. `social_loafing` 76.6 → 15.7 ns, `conformity_threshold`
  68.2 → 13.5 ns.
- **The JSON writers write into the reserved room.** An integral f64 below 2⁵³ is written as its digits and `.0`
  (its shortest round-trip digits are the integer's, and serde_json writes it positionally), skipping fmtf's exact
  printer; the adjacency's writer stores its bytes straight into the builder it has reserved. Compared with fmtf's
  printer on 2,000,322 values (733,923 on the fast path): no difference. `network/to_json_100` 215 → 18.7 µs; a
  non-integral f64 is unchanged (3.07 → 3.09 µs).
- **`repeated_game_discount` skips a `powi` it would discard** when n·(1 − δ) ≤ 0.25 (Bernoulli: δⁿ ≥ 0.75 there).
  `repeated_discount_near_one` 265 → 127 ns.
- **`average_path_length`** checks every neighbour once up front, then searches without the per-entry test (any bad
  entry is still refused, by the checked search, with the same message), and sums each source's distances in an i64
  before its one u128 addition: 60.8 → 41.9 µs.
- **Gini and Lorenz sort the incomes' bits as integers.** Validated incomes are +x or −0, whose bits order as
  total_cmp orders them, so the two key passes go: Gini 1,818 → 1,309 ns.
- **The sort's partition swaps inline:** `sort/f64_1e6` 127 → 116 ms, the median 12.3 → 10.8 µs, the trimmed mean
  36.1 → 32.6 µs, Lorenz (with the previous item) 50.4 → 41.6 µs.
- **`is_core_stable` takes its masks four at a time.** Only the sums of masks that are multiples of 4 are ever read
  again, so masks 4k + 1, + 2 and + 3 come from locals and a quarter-size block holds the rest. Against the old loop
  on 40,000 random games built to fail at every depth: the same status every time. 6.75 → 5.54 µs.
- **`sir_step` and `sis_step`** write `max(x, 0.0)` out for their finite x: 52.4 → 43.6 ns and 46.5 → 38.5 ns.
- **The JSON pre-pass** compares an integer with 2⁶³ − 1 only when it has 19 digits, and rewrites an exponent only
  when the token has one: `json/read_f64` 1,021 → 944 ns, `network/from_json_100` 391 → 369 µs.

Declined, measured or estimated:
- `#inline` on the correctly rounded shims: no change (exp 45.4 → 45.2 ns), so the shims stay plain functions.
- The trimmed mean mapping its keys back inside its sum loop: about −4 % estimated, for a second copy of `_sng_mean`'s
  overflow fallback.
- Betweenness skipping its per-entry test: the excluded node's own list is read only if another search reaches it,
  so a bad entry there need not be an error, and the test could go only when no entry at all is bad: about −5 %
  estimated, for a second copy of the Brandes loop.
- From the security review, a check of a document's first byte before parsing: the same memory cost comes in through
  an unknown member.

### Changed

- **Documented:** a negative cap with an empty result is `SNG_ERR_BUFFER_TOO_SMALL` for `find_nash_equilibria` and
  `degree_distribution`, and Ok(0) for `shortest_path` (no path) and the contagion steps (no agents) (ADR-005 row 3);
  `trust_propagation`'s time on networks whose values never settle.
- **The roadmap is replanned** into three 2.x lines ([`docs/development/roadmap.md`](docs/development/roadmap.md),
  the port plan's §9). 2.0.x is upkeep, with no API or value change. 2.1 takes the accuracy report's findings, each
  with a candidate fix built on the TwoSum, TwoProduct and `rn3` already in `src/crmath.cyr` and an exact accumulator
  for the sums, and reopens six of 1.1.0's model choices; it needs an ADR first, since it departs from 1.1.0's
  operation order. 2.2 onward adds features, from 1.x's roadmap and the external research (Leiden communities, more
  centralities, mixed equilibria, Banzhaf, EigenTrust, Hegselmann–Krause, Theil and Atkinson, among others). A new
  section lists the models' documented caveats (the mean-field epidemic threshold is a lower bound, only pure Nash
  equilibria, the population Gini, and others).

## [2.0.0] - 2026-12-03 — the Cyrius port

sangha 2.0.0 is the Cyrius port of the Rust crate 1.1.0. It has a counterpart for:
- every module;
- every public item, 197 of them (the [API map](docs/guides/api-map.md));
- every Rust test, 426 of 426;
- every benchmark, 39 twins;
- the example.

Each function computes 1.1.0's expression in its operation order. A golden corpus of 61,371 rows pins every value. Two
independent Python models write and check those rows on MPFR, and the port reproduces every one bit for bit on x86_64
ELF, aarch64 and Windows PE. No Rust runs anywhere.

Rust 1.1.0 is the last Rust release. It stays frozen in `rust-old/` as the functional spec and on crates.io for Rust
consumers. Plan of record: [`docs/development/sangha-port-plan.md`](docs/development/sangha-port-plan.md).

### Breaking

- **The library is Cyrius.** Rust consumers stay on 1.1.0; Cyrius consumers include `dist/sangha.cyr`. Migration:
  [`docs/guides/migration-2.0.md`](docs/guides/migration-2.0.md) explains the rules, and
  [ADR-005](docs/adr/005-port-api-divergences.md) lists every deliberate difference, row by row.
  - The names are `sng_*`, `SNG_*` and `Sng<Type>`, a method `sng_<type>_<m>`.
  - Results are the value-form `Result` with `SNG_ERR_*` codes, and the message is in an optional `SngError` record.
  - A vector goes into a caller buffer, or is a record with `_drop`.
  - A slice is a pointer and a count, and an index is a usize's bits.
- **Behaviour that differs on purpose:**
  - an allocation failure is `SNG_ERR_OUT_OF_MEMORY`, where 1.1.0 panicked;
  - transcendentals are correctly rounded, the same bits on every target (ADR-006), so a class-C function can differ
    from a given Rust build's libm by an ulp;
  - the trimmed mean's order and the sign of a zero from `max`/`min` are definite;
  - a JSON document holding a usize of 2⁶³ or more is refused;
  - the JSON reader also refuses a few malformed documents serde_json skips inside an unknown member;
  - an output that is its own input is refused;
  - `Debug` text is not carried.

### Added

- The port plan, and ADRs [004](docs/adr/004-cyrius-port-accuracy-reference.md) (the method: Rust as the functional
  spec, accuracy as the reference, no Rust in the tooling), [005](docs/adr/005-port-api-divergences.md) (API
  differences), [006](docs/adr/006-correctly-rounded-primitives.md) (correctly rounded primitives),
  [007](docs/adr/007-serde-compatible-json.md) (serde-compatible JSON) and
  [008](docs/adr/008-adjacency-pool-and-ownership.md) (adjacency, scratch pool, fallible allocation).
- M0 part 1: the Cyrius scaffold (`cyrius port`, Cyrius 6.7.18), `cyrius.cyml`, the vendored stdlib (`lib/`) and
  `cyrius.lock`, `docs/development/state.md`, the Cyrius CI, a Cyrius getting-started guide, and
  `docs/benchmarks-rust-v-cyrius.md` with the final Rust 1.1.0 column (39 benchmarks).
- M0 part 2a: the math check (`scripts/probes/p1_math.cyr`, its Python reference, `run.sh`: identical on x86_64,
  aarch64 and PE); the reference tooling (`scripts/oracle/`: the format-1 codec, the MPFR binding, the Rust-source
  reader, `gen.py`, the independent `validate.py`); the first golden modules (`constants`, `lcg`, `math`: 24,788
  rows); the CI `reference` job (Python and MPFR, no Rust); `docs/development/port-parity.md`.
- M0 part 2b: `src/constants.cyr`, generated from the Rust text (8 consts, 10 pinned inline literals, every
  exponent-notation literal proved covered) and checked by `validate.py`; the parity harness (`tests/parity.tcyr`,
  `tests/parity_core.cyr`, `tests/ulp.cyr`), replaying the corpus on x86_64, aarch64 and PE.
- M0 part 3a: `scripts/gates.sh` (every check, one target at a time); probes 2–5. The adjacency is per-node arrays
  (ADR-008 amended). The fallible-allocation pattern is checked sizes plus a counted, fault-injectable freelist
  wrapper. Sorting is sangha's own total-order sort and select. The u128 path-length sum is two words with its own
  round-to-nearest conversion.
- M0 part 3b: `src/fmtf.cyr` (impetus's shortest-digit printer, vendored by `scripts/vendor_fmtf.py`); probes 6
  (strategies), 8 (error messages; the optional `err` record, ADR-005 amended), 9 (result shapes, ADR-005 amended), 10
  (f64 hygiene) and 11 (names and the bundle).
- M0 part 3c, completing M0: probe 7 (serde_json's bytes for all 26 serde types and reading them back, with a pre-pass
  for bayan's integer gaps; ADR-007 amended); the upstream drafts (`docs/development/issues/`) and the port plan's §8
  ledger.
- M1 part 1: `src/error.cyr` (the `SNG_ERR_*` codes, the `SngError` record, 1.1.0's validators and messages,
  `sng_error_name`, `sng_error_message`); the golden `error` module (1,603 rows); `tests/error.tcyr`; `[lib]` and
  `dist/sangha.cyr`; the Rust-test ledger, surface parity and coverage gates.
- M1 part 2a: `src/math.cyr`, with Rust's f64 semantics where the stdlib's differ (`_sng_max`, `_sng_min`,
  `_sng_clamp`, `_sng_total_cmp`, `_sng_midpoint`, the −0.0-seeded `_sng_sum`, `_sng_is_nan`, `_sng_is_finite`),
  1.1.0's `clamp01` and `mean`, and the seeded `SngLcg`. The `lcg` module and the `math` A/B rows replay with 0
  failures, plus 122 new golden rows for `clamp01` and `mean`. `tests/math.tcyr` ports 4 of `math.rs`'s 7 tests.
  `scripts/upstream_ledger.py` joins the gates and CI. The first Cyrius benchmarks: the `Lcg` draws, `mean` and
  `clamp01`.
- M1 part 2b: the correctly rounded `exp`, `expm1`, `ln`, `log1p` and `pow`
  ([ADR-006](docs/adr/006-correctly-rounded-primitives.md)), vendored from pramana 2.0.1's tag as `src/crmath.cyr`
  and `src/crmath_data.cyr` by `scripts/vendor_crmath.py` (44 functions and 32 tables, renamed `_sng_cr_*`; ledger
  L1's note). `src/math.cyr` gains 1.1.0's float shims over them (`_sng_exp`, `_sng_exp_m1`, `_sng_ln`,
  `_sng_ln_1p`, `_sng_powi`, `_sng_sqrt`). The 16,835 class-C `math` rows now replay at 0 ulp, so all 26,523 golden
  rows pass on four targets with none pending.
  `scripts/oracle/crmath_tables.py` recomputes every vendored table from MPFR, and `scripts/oracle/cr_verify.py`
  checks each primitive against MPFR: 6,746,689 arguments per target, 0 mismatches, identical on x86_64, aarch64
  and PE. `tests/math.tcyr` now ports all 7 of `math.rs`'s tests. Benchmarks for the five shims, with the stdlib's
  `f64_exp` and `f64_ln` beside them.
- M1 part 2c: the accuracy report, `scripts/oracle/exact.py` and the generated
  `docs/development/accuracy-report.md`. Every float output of the golden corpus is measured against the exact
  answer of its function's definition (exact rationals, or MPFR at 256 bits), in ulps. The distances are not
  gated; a stale report, or a float function with no exact model, is. It joins the gates and CI's reference job.
  First reading: 24,438 of 24,503 outputs are correctly rounded. Every one of the 65 others is 1.1.0's
  left-to-right `sum` or `mean` (up to 6·10¹⁵ ulp under cancellation), now a 2.1.x item on the roadmap.
- M1 part 3a: the JSON writers ([ADR-007](docs/adr/007-serde-compatible-json.md), amended), `src/json.cyr`. They
  append serde_json 1.0.154's text to the caller's `str_builder`: f64s through the vendored fmtf, usizes, escaped
  strings, keys, unit and newtype variants, `null`. Each piece reserves its room first, so a failed grow returns
  `SNG_ERR_OUT_OF_MEMORY` instead of ending the process (ledger L10, with a cyrius addendum drafted).
  `sng_error_to_json` writes a record as 1.1.0's `SanghaError` serializes; a Cyrius-only code has no such form and is
  refused. The error record gains form 7, a counted text that may hold NUL. A new golden `json` module of 5,649 rows
  (f64, usize, String, `SanghaError`), both models in agreement, replays byte-identical on four targets.
  `tests/json.tcyr` (50 assertions) and two benchmarks.
- M1 part 3b: the pool and the JSON readers.
  - `src/pool.cyr` ([ADR-008](docs/adr/008-adjacency-pool-and-ownership.md), amended) holds the checked sizes, a
    counted freelist allocator with fault injection, pramana's eight-slot scratch pool with a bump allocator over a
    claim, and 1.1.0's `try_filled_vec`.
  - `src/json.cyr`'s readers ([ADR-007](docs/adr/007-serde-compatible-json.md), amended) start with a pre-pass for
    bayan's gaps: `-0`, integers of 2⁶³ or more, raw control bytes in strings, and exponents of seven or more
    digits. bayan's tree is built in a pool-claimed arena. On it sit the f64, usize, String and newtype-variant
    readers, and `sng_error_from_json`.
  - 5,652 golden read rows, agreed by two separate models, replay on four targets. Two rows are accepted under
    ADR-005 row 5: a usize of 2⁶³ or more, which Rust reads and sangha refuses.
  - error.rs's last two tests are ported. `tests/pool.tcyr` adds 50 assertions; `tests/json.tcyr` grows to 84, with
    fault injection at every allocation of a decode and a 10⁵-decode soak. `tests/sangha.fcyr` fuzzes 20,000
    documents twice under `--poison --bounds`.
  - Upstream ledger: row L11 is new, and rows L4, L5 and L7 now point at their stand-ins in `src/`.
- M1 part 4, completing M1: the adjacency and the sort.
  - `src/adjacency.cyr` ([ADR-008](docs/adr/008-adjacency-pool-and-ownership.md), amended) is probe 2's per-node
    arrays on the counted allocator. Each list keeps insertion order. `add_edge`'s pair of pushes is reserved
    all-or-nothing. It also has find, update, `retain`, and 1.1.0's derived equality and clone. In
    `tests/adjacency.tcyr`, refusing each of a 50-node build's 101 allocations in turn refuses the build with nothing
    leaked, and 10⁵ build/drop cycles leave the heap unmoved.
  - `src/sort.cyr` (ledger L3) is an in-place introsort and introselect on total-order keys, with no allocation. A new
    golden `sort` module of 764 rows (both models) replays on four targets. `tests/sort.tcyr` checks the NaN order
    bit for bit.
  - Benchmarks: 10⁶ doubles sort in 129 ms. Probe 4's stand-in took 614 ms on its own array, where the new sort takes
    152 ms, measured together.
- M2a part 1: `population`. `src/population.cyr` has 1.1.0's `logistic_growth`, `logistic_growth_step`, `sir_step`,
  `r_naught`, `herd_immunity_threshold` and `sir_trajectory` (into a caller buffer), and `SirState` with `new` and
  its serde JSON. Each function keeps 1.1.0's validation order, operation order and messages.
  - The JSON layer gains serde's struct reader: the map form, with unknown members skipped and duplicate or missing
    fields refused, and the sequence form.
  - [ADR-005](docs/adr/005-port-api-divergences.md) row 14 records the one divergence. serde_json skips an unknown
    member without checking its depth, repeated keys or lone surrogates, and bayan refuses them.
  - A golden `population` module of 2,597 rows, agreed by both models, replays on four targets. It is class B for the
    scalar models, class T (every frame) for `sir_trajectory`, and class A for `SirState`. Four rows are accepted
    under row 14.
  - population.rs's 21 tests and the 3 integration tests that use only it are ported.
  - The Rust twins run at 89 ns (`sir_step`, Rust 7.84 ns) and 33 ns (`logistic_growth`, Rust 3.46 ns).
  - The accuracy report now covers the models' cancellation: up to 168 ulp in `sir_step` and 97 in
    `logistic_growth`.
- M2a part 2, completing M2a: `influence` and `group`.
  - `src/influence.cyr` has `conformity_threshold` (with the correctly rounded exp), `social_proof_weight` and
    `bass_diffusion`.
  - `src/group.cyr` has `TuckmanStage` (append-only values in declaration order, its name, its serde JSON),
    `social_loafing` (the correctly rounded ln), `groupthink_risk` and `collective_intelligence`.
  - The error record gains influence.rs's adopters message (form 8) and the port's refusal of a negative count,
    "{name} must be non-negative, got {n}" (form 9, ADR-005 row 5), which `sir_trajectory` now uses too. The JSON
    layer gains serde's unit-variant reader.
  - Golden modules `influence` (2,323 rows) and `group` (1,200), agreed by both models, replay on four targets.
  - The two modules' 31 tests are ported (73 of 425 in all).
  - The Rust twins: `conformity_threshold` 83 ns (Rust 9.98), `bass_diffusion` 42 ns (4.95), `social_loafing`
    109 ns (8.06).
- M2b part 1: `opinion` and `inequality`.
  - `src/opinion.cyr` has `Opinion` (an f64: `sng_opinion_new` clamps into [0, 1], NaN to 0; its JSON a bare number),
    `deffuant_interaction` (a declared `(code, f64, f64)` return), `echo_chamber_index` and `has_consensus`.
  - `src/inequality.cyr` has `gini_coefficient` (its sorted copy from the scratch pool) and `lorenz_curve` (n + 1
    points into the caller's buffer, sorted inside it: no allocation).
  - The `Opinion` reader is the first that validates. A number outside [0, 1] refuses with the validation's code and
    1.1.0's message, which is serde_json's error text; everything else serde_json refuses is `SNG_ERR_DESERIALIZE`.
    It keeps serde_json's order, so `1.5 x` refuses for its range
    ([ADR-005](docs/adr/005-port-api-divergences.md) row 15, [ADR-007](docs/adr/007-serde-compatible-json.md)
    amended). The fuzz harness now runs it against the f64 reader's verdict on every mutated document.
  - A slice is a pointer and a length; a negative length or a null pointer with elements is refused first (ADR-005
    row 5, amended).
  - Golden modules `opinion` (2,269 rows) and `inequality` (844), agreed by both models, replay on four targets.
  - The modules' 41 tests and the `test_gini_equal` integration test are ported (115 of 425 in all).
  - The accuracy report finds Deffuant's threshold test deciding on a rounded difference (15 rows interact or not
    against the exact answer), the echo chamber's rounded mean doubling the index of two opinions an ulp apart, and
    up to 18 ulp in Gini's and Lorenz's sums. They go on the roadmap; the port keeps 1.1.0's algorithms.
  - Ledger row L12: `memcpy` moves a byte at a time (7.9× slower than a word loop on 1,000 doubles), so the copies
    use `_sng_copy_words`; an addendum to cyrius's open issue is drafted.
  - The Rust twins, measured at load 20 (the M2a twins ran 1.6–2.2× slow in the same runs; re-measured at M2's
    review): `deffuant_interaction` 88 ns (Rust 7.28), `echo_chamber_index_100` 2.23 µs (156 ns),
    `gini_coefficient_100` 4.73 µs (321 ns), `lorenz_curve_1000` 116 µs (14.9 µs).
- M2b part 2, completing M2: `game_theory`.
  - `src/game_theory.cyr` has `SngStrategy` (append-only values, `SNG_STRATEGY_NONE` for `None`), `SngPayoffMatrix`
    (eight payoffs, row-major) with `new` and `prisoners_dilemma`, `SngNashEquilibrium` with `new`,
    `find_nash_equilibria` (into the caller's array of up to `SNG_NASH_MAX`), the iterated prisoner's dilemma and
    1.1.0's three strategies, plus serde JSON for all three types.
  - A strategy is a function pointer and a context, `fn(opponent_last, ctx)`. The context defaults to 0, so the
    built-in strategies are also plain functions. Negative rounds, a null strategy or a move that is no strategy are
    refused ([ADR-005](docs/adr/005-port-api-divergences.md) rows 2, 3, 7 and 11, amended).
  - The JSON layer gains serde's tuples and fixed arrays: exactly n values, never an object
    ([ADR-007](docs/adr/007-serde-compatible-json.md) amended). The fuzz harness runs the three new readers.
  - A golden `game_theory` module of 2,477 rows, agreed by both models, replays on four targets: class A for the
    types, their JSON and the equilibria; class T for the iterated prisoner's dilemma, every round's moves compared,
    with stateful test strategies (grim trigger, Pavlov, cycled patterns) checking what each player is given.
  - game_theory.rs's 16 tests and the `test_prisoners_dilemma_nash` integration test are ported (132 of 425 in all).
  - Every output is correctly rounded against its exact answer (the accuracy report now covers 45 functions).
  - The Rust twin: `find_nash_equilibria` 72 ns (Rust 21.2) at load 18; a Cyrius-only IPD benchmark, 47 µs for 1,000
    rounds of tit-for-tat against always-defect.
- M2's milestone-end review.
  - Every fallible function ported so far tests its arguments' ranges inline, and runs 1.1.0's validators, in order,
    only to name a failure (see Performance; CLAUDE.md gains the rule).
  - `sng_sir_step` and `sng_sir_state_new` refuse a null state, and `sng_error_message` a null record or buffer, with
    `SNG_ERR_COMPUTATION_ERROR`. Before, they wrote through or read the null pointer. `sng_sir_state_new` gains the
    trailing `err` every fallible function takes.
  - A soak test: 10⁴ small and 20 large Gini coefficients move neither the bump heap, the freelist's arena, the live
    blocks nor the pool.
  - The ten Rust twins re-measured at load 1.4–2.7: 1.3–9.1× Rust (the M2b readings at load 18–20 ran about 2× slow).
- M3a: `network`'s type, its methods, `density`, `degree_distribution` and its JSON. The generators come in M3b,
  clustering, paths and betweenness in M3c.
  - `src/network.cyr` has `SngSocialNetwork`, the first type that owns vectors. It holds `node_count` and an
    `SngAdjacency` in place, in the caller's storage, with its lists on the counted allocator. Its functions are
    `sng_network_new`, `_drop`, `_edges`, `_validate`, `_add_edge`, `_degree`, `_average_degree`, `_edge_count`,
    `_eq` (the derived `PartialEq`), `_clone` (the derived `Clone`), `_to_json` and `_from_json`, plus
    `sng_density` and `sng_degree_distribution`. The distribution goes into the caller's buffer, and a null `out`
    asks for its length.
  - The adjacency gains a public API, `sng_adjacency_new`, `_drop`, `_nodes`, `_len`, `_entry` and `_push`: how a
    caller reads 1.1.0's public `edges` field, builds one, or malforms a network by hand as 1.1.0 allows. Every
    network function re-checks the shape and the neighbours, in 1.1.0's order.
  - A node index or count is a usize's bits, compared and printed unsigned. So −1 is usize::MAX, out of bounds for
    every network, with 1.1.0's own message for it. Error forms 4 and 5 print unsigned, form 10 is the shape mismatch
    (`edges length 2 != node_count 3`), and the JSON usize writer is unsigned. `src/math.cyr` gains `_sng_uge`,
    `_sng_umax` and a correctly rounded `_sng_usize_f64`. ([ADR-005](docs/adr/005-port-api-divergences.md) rows 3,
    4, 5 and 15 and its null-pointer rule are amended.)
  - The reader validates as 1.1.0's does, inside `Deserialize`, so a malformed network is refused before text after
    the document is. `_sng_json_value_end` finds the end of the leading object or array, and `_sng_json_open_sized`
    sizes the arena per reader ([ADR-007](docs/adr/007-serde-compatible-json.md) amended).
  - A golden `network` module of 2,952 rows, agreed by both models, replays on four targets, 6 of them accepted:
    ADR-005 row 5's usizes past 2⁶³ in a document, and row 14's ignored members. It covers 1.1.0's tests' networks,
    complete graphs, stars, paths, rings, self-loops, parallel edges, the special weights, 14 networks malformed by
    hand, 120 seeded ones, bhava's `new` plus `add_edge` shape, and 77 documents. The `error` module gains 8 rows
    past 2⁶³.
  - 15 of network.rs's 62 tests are ported (147 of 425 in all); 19 wait for M3b, and 28 with both integration tests
    for M3c. `tests/network.tcyr` refuses each allocation of a build, clone and read in turn, and runs a
    10³-round build/JSON/drop soak with the heap unmoved. The fuzz harness reads every mutated document as a network.
  - Every network float output is correctly rounded against its exact answer (the accuracy report covers 50
    functions).
  - The `density_100` twin takes 770 ns (Rust 225 ns, 3.4×) on the β = 0 lattice until the generator ports (Rust times
    it on `watts_strogatz(100, 4, 0.3)`; the same 100 lists and 400 entries). Cyrius-only benchmarks time a 1,000-node
    lattice built through `add_edge`, a 100-node network written and read as JSON, and its distribution.
  - An addendum to bayan's open parse-speed issue is drafted: number-dense documents cost 175–285 ns a value.
- M3b: `network`'s seeded generators.
  - `sng_watts_strogatz_with_seed`, `sng_barabasi_albert_with_seed` and the unseeded `sng_watts_strogatz` and
    `sng_barabasi_albert` (seed 42) fill the caller's network. They draw from the `Lcg` in 1.1.0's order, so every
    seed gives 1.1.0's network bit for bit, 1.1.0's three recorded Barabási-Albert fingerprints among them. Sizes
    compare as usizes, and 2⁶³ nodes or more is 1.1.0's `cannot allocate {n} elements`
    ([ADR-005](docs/adr/005-port-api-divergences.md) amended). The stub list and the targets are pool scratch.
  - The golden `network` module gains 397 generator rows, agreed by both models, which replay on four targets:
    - whole networks to 30 nodes over the lattice shapes, rewiring probabilities from the smallest double to 1 and
      ten seeds;
    - trees and cliques;
    - 1.1.0's tests' calls and every refusal;
    - 40 fingerprints of networks to 10⁴ nodes, among them the benchmarks' inputs.
  - network.rs's 19 generator tests are ported (166 of 425 in all). The port's own tests cover the refusals and their
    messages, the default seed, each allocation refused in turn, and a 10³-round soak with the heap unmoved.
  - Every generated weight is 1, on the documented number of edges, in the accuracy report (54 functions).
  - The Rust twins, at load 7: `barabasi_albert_100_3` 21.4 µs (Rust 6.66), `watts_strogatz_1000_10` 291 µs
    (112), and `density_100`, now on `watts_strogatz(100, 4, 0.3)`, 826 ns (225).
- M3c part 1: `network`'s clustering and paths.
  - `sng_clustering_coefficient` and `sng_average_clustering_coefficient` follow 1.1.0's two paths: up to 16 entries,
    neighbours deduplicated as they are collected and each pair tested; past that, sorted, with a 64-bit mask to
    k = 64 and a sorted list beyond.
  - `sng_shortest_path` returns the first shortest path in each list's insertion order into a caller buffer:
    Ok(length), Ok(0) for 1.1.0's `None`, and a null `out` asks for the length.
  - `sng_average_path_length` sums in two-word u128s, converted by `_sng_u128_f64` (ledger L6's note, which also
    covers M3a's `_sng_usize_f64`).
  - Neighbours out of bounds are refused where 1.1.0 reads them
    ([ADR-005](docs/adr/005-port-api-divergences.md) amended).
  - The golden `network` module gains 434 rows, agreed by both models, which replay on four targets at 0 ulp:
    - 103 networks, each clustered node by node, averaged, joined pair by pair, and averaged by path length;
    - hubs either side of 16 and 64 neighbours, with one-way links among them;
    - 1.1.0's tests' networks;
    - the benchmarks' and tests' generated networks, to 10⁴ nodes.
  - validate.py states clustering as a definition (who asks whom whether a pair is linked) and searches level by
    level.
  - 20 of network.rs's tests and both remaining integration tests are ported (188 of 425 in all). The port's own
    tests cover the malformed networks' order of refusals, the path buffer, the u128 conversion's ties and every
    scratch claim refused.
  - The accuracy report (63 functions): every single coefficient and path length is correctly rounded.
    `average_clustering_coefficient` sums rounded coefficients, up to 91.5 ulp from the exact mean on
    Barabási-Albert(2000, 10); that goes on the roadmap with 1.1.0's other sums.
  - The Rust twins, at load 3.4–4.0: `clustering_coefficient` 156 ns (Rust 36.8), `average_clustering_ba_500`
    310 µs (84.4), `shortest_path_100` 1.46 µs (532 ns), `average_path_length_50` 59.1 µs (14.5). Re-measured at the
    same load, M3b's are `barabasi_albert_100_3` 19.8 µs, `watts_strogatz_1000_10` 275 µs and `density_100` 748 ns.
- M3c part 2, completing M3: `network`'s betweenness.
  - `sng_betweenness_centrality` transcribes 1.1.0's Brandes accumulation: σ summed as predecessors are found,
    dependencies pushed back farthest first, a parallel entry and a self-loop never a second predecessor. Each node's
    predecessors are a slice of one scratch block, sized by its in-bound entries. It refuses in 1.1.0's order, and
    refuses a result that is not finite (σ past about 2¹⁰²⁴ paths)
    ([ADR-005](docs/adr/005-port-api-divergences.md) amended).
  - The golden `network` module gains 109 rows, agreed by both models and replaying at 0 ulp on four targets: every
    clustering network's nodes, and generated networks, among them the benchmark's input. validate.py accumulates
    from a stack over the levels.
  - network.rs's last 8 tests are ported, among them 1.1.0's malformed-network test, which needed every function: all
    62, with both integration tests (196 of 425 in all). The port's own tests cover where a malformed list is read, a
    chain of 1,030 diamonds whose 2¹⁰³⁰ paths overflow σ (1.1.0's message, `got NaN`), and the scratch refused.
  - Betweenness is within 4.5 ulp of the exact Σ σ_st(v)/σ_st (22 of 494 outputs not correctly rounded, 1.1.0's
    float accumulation; on the roadmap). The accuracy report covers 66 functions.
  - The last network twin: `betweenness_centrality_50` 143 µs (Rust 40.5) at load 4. Absolute slice addresses
    measured 2.4 % faster, within that load's noise, so the simpler form stays.
- M3's milestone-end review.
  - The first-block slab left open at M3b was built and measured: one block holding the table and every list's first
    block made builds 12–18 % slower (Watts-Strogatz(1000, 10) 272 → 305 µs, Barabási-Albert(100, 3)
    20.1 → 23.8 µs). The freelist maps and unmaps every block over 4 KB, and a fresh mapping faults on first touch,
    while small blocks come back warm. So the lists keep their own blocks
    ([ADR-008](docs/adr/008-adjacency-pool-and-ownership.md) amended), and a consumer note on cyrius's open issue
    about blocks over 4 KB is drafted.
  - A soak runs every path query (clustering, the mean, a path, the mean path length, betweenness) 10² times on a
    120-node network with hubs past 64 neighbours, with the heap and the pool unmoved.
  - All eight network twins re-measured together at load 3.0–3.6, 2.5–4.3× Rust, each within 3 % of its M3c reading.
- M4a part 1: `collective`'s voting.
  - `src/collective.cyr` has `SngRankedBallot` and `SngVoteResult`, records whose vectors the counted allocator
    owns (`_new`, `_drop`, `_clone`, `_eq` and serde JSON for each). It also has `sng_plurality_vote` and
    `sng_borda_count` (into a `SngVoteResult`), `sng_condorcet_winner` (its pairwise matrix pool scratch) and
    `sng_majority_rule`. A winner is an index or `SNG_NO_WINNER` (−1) for `None`
    ([ADR-005](docs/adr/005-port-api-divergences.md) amended).
  - Error form 11 renders a module's message template with its usizes, unsigned (`vote index 18446744073709551615
    out of bounds for 3 candidates`).
  - `_sng_copy_words` moves to `src/pool.cyr` with its third user (ledger L12's note with it).
  - A golden `collective` module of 365 rows, agreed by both models, replays on four targets:
    - plurality over 78 vote lists;
    - Borda and Condorcet over 100 ballot profiles: 1.1.0's tests' and the benchmarks', cycles, pairwise ties, and
      every kind of invalid ballot at every position;
    - majority over 38;
    - the two types' JSON.

    2 rows are accepted by ADR-005 row 5, now for every reader: a usize of 2⁶³ or more in a document.
  - 25 of collective.rs's tests and `test_borda_elects_broadly_preferred` are ported (222 of 425 in all), with the
    port's own: messages and their order, owned copies, the JSON forms, refused allocations and a 10³-round soak.
    The fuzz harness runs the two new readers.
  - The Rust twins at load 4: `borda_count_50v_5c` 3.36 µs (Rust 818 ns) and `condorcet_50v_10c` 10.8 µs (2.17 µs).
- M4a part 2, completing `collective`: the wisdom of crowds and the jury theorem.
  - `src/collective.cyr` adds `SngAggregationMethod` (`SNG_AGGREGATION_METHOD_MEAN`, `_MEDIAN`, `_TRIMMED_MEAN`, with
    its name and serde JSON), `sng_wisdom_of_crowds` and `sng_jury_theorem`
    ([ADR-005](docs/adr/005-port-api-divergences.md) amended).
    - The median and the trimmed mean select and sort the total-order keys of a pool copy. The trimmed mean sums what
      it keeps in ascending total order (row 9).
    - The jury theorem is 1.1.0's log-space sum, transcribed with the correctly rounded `ln` and `exp`. Its size is a
      usize, and its log-factorials are pool scratch, refused as 1.1.0's `jury_size {n} is too large`.
  - `src/sort.cyr` sorts a window of ranks (`_sng_sort_i64_window`), leaving the ranges outside it only partitioned,
    and copies f64s as their keys in one pass (`_sng_copy_keys`).
  - Golden `collective` gains 1,333 rows, agreed by both models, and replays on four targets:
    - `wisdom_of_crowds` (B), 714 rows, each method over 238 crowds: 1.1.0's tests' (its sorted-reference crowds
      among them), bhava's calls, the benchmark's, non-finite estimates, signed zeros, overflowing sums, every size
      across the trim's steps, and seeded crowds;
    - `jury_theorem` (C), 593 rows, gated at 0 ulp: a grid of p by size to 5,000 jurors, every check's edges, usizes
      no machine can allocate;
    - `AggregationMethod`'s JSON (A), 26 rows.
  - The accuracy report finds two more of 1.1.0's algorithms' limits (roadmap):
    - `mean`'s overflow fallback can itself overflow: +∞ for three `f64::MAX`;
    - the jury's log-space sum drifts with the jury's size: 924 ulp at 101, 5.9·10⁵ at 5,000.
  - collective.rs's last 20 tests and `test_jury_theorem_increases_with_size` are ported (243 of 425 in all), with
    the port's own: the messages and their order, the JSON forms, a refused scratch for each, and the soak. The fuzz
    harness runs `AggregationMethod`'s reader.
  - The Rust twins at load 4: `jury_theorem_101` 8.33 µs (Rust 889 ns, its 103 correctly rounded `ln` and 51 `exp`
    are 8.2 µs), `wisdom_median_1001` 12.0 µs (2.47 µs) and `wisdom_trimmed_mean_1001` 35.1 µs (4.51 µs).
- M4b part 1: `coordination`'s public goods game and auctions.
  - `src/coordination.cyr` has five types:
    - `SngPublicGoodsGame`, with `_new`, `_validate` and serde JSON. Its reader validates through `new` before it
      checks the trailing text (ADR-005 row 15).
    - `SngPublicGoodsOutcome`, a record whose payoffs the counted allocator owns (`_new`, `_drop`, `_clone`, `_eq`,
      JSON).
    - `SngAuctionType`, an append-only enum with its name and JSON.
    - `SngAuctionResult`, with `_new` and JSON.
  - It also has the functions:
    - `sng_public_goods_round`, which fills an outcome;
    - `sng_free_rider_equilibrium` and `sng_social_optimum`, into a caller buffer, a null `out` asking the length
      (ADR-005 amended). A player count whose words pass isize::MAX is 1.1.0's own `cannot allocate {n} elements`;
    - `sng_sealed_bid_auction` and `sng_mechanism_efficiency`.
  - Error form 12, a typed template, renders `contributions[{i}] = {c} exceeds endowment {e}` with the f64s in Rust's
    Display.
  - Golden `coordination`, 780 rows agreed by both models, replays on four targets. 3 rows are accepted by
    ADR-005 row 5 (a usize of 2⁶³ or more in a document). The rows cover:
    - every check's edges and its order;
    - edited games;
    - the excess tolerance's last accepted double and the next;
    - MPCR one ulp either side of 1;
    - ties and signed zeros in the auctions;
    - the five types' JSON, the validating reader's tails among them.

    `public_goods_round` is within 2.9 ulp of its exact payoffs (roadmap).
  - 31 of coordination.rs's tests and `test_public_goods_social_dilemma` are ported (275 of 425 in all), with the
    port's own: messages and their order, the buffers, the JSON forms, every allocation refused and a soak. The fuzz
    harness runs the four new readers.
  - The Rust twins at load 3.6: `public_goods_100` 792 ns (Rust 172 ns) and `auction_100` 557 ns (179 ns).
- M4b part 2, completing `coordination` and M4: the tragedy of the commons, the discount and the folk theorem.
  - `src/coordination.cyr` adds `SngTragedyOfCommons` (`_new`, `_validate`, its validating serde JSON) and these
    functions:
    - `sng_tragedy_of_commons_round`, into a caller buffer, written only on success. 1.1.0 checks each payoff for
      overflow; rounding is monotone, so one product, the greatest extraction's, decides that check first;
    - `sng_commons_nash_equilibrium` and `sng_commons_social_optimum`, into a caller buffer;
    - `sng_repeated_game_discount`, 1.1.0's three branches with the correctly rounded `powi`, `exp_m1` and `ln_1p`
      (class C), its rounds a usize;
    - `sng_folk_theorem_threshold`.

    ADR-005 and ADR-007 are amended. The range messages with an f64 use error form 12.
  - Golden `coordination` gains 756 rows (1,536 in all), agreed by both models, and replays on four targets:
    - the commons' type, round and equilibria, with 1.1.0's best-response grid and each overflow;
    - 275 discount rows, gated at 0 ulp: each branch's edges (δ^r at 0.5, rounds at i32::MAX and past it, δ at ±0
      and one ulp below 1);
    - 153 folk-theorem rows.

    The accuracy report puts the discount within 1.1 ulp of the exact sum. It finds the commons' payoffs up to 110
    ulp off, where the unit margin K − E − c cancels (roadmap).
  - The last 29 of coordination.rs's tests and `test_tragedy_of_commons_demonstrates_tragedy` are ported (305 of 425
    in all), with the port's own: the messages and their order, the buffer, the JSON forms, the soak. The fuzz
    harness runs the commons' reader.
  - The Rust twins at load 4.9: `tragedy_100` 774 ns (Rust 385 ns), `folk_theorem` 18 ns (8.26 ns),
    `repeated_discount` 174 ns (11.4 ns) and `repeated_discount_near_one` 272 ns (27.2 ns). The two discounts are their
    correctly rounded primitives: `powi` is 133 ns, `ln_1p` 94 and `exp_m1` 52, where 1.1.0's `powi` is compiler-rt's
    repeated squaring.
- M5a part 1: `coalition`'s game and its analyses.
  - `src/coalition.cyr` has three types:
    - `SngCoalitionGame`, a record whose 2ⁿ values the counted allocator owns (`_new` with 1.1.0's checks, `_validate`,
      `_drop`, `_clone`, `_eq`, its validating JSON);
    - `SngShapleyValues`, likewise (JSON);
    - `SngStabilityStatus`, an append-only enum.
  - It also has the functions:
    - `sng_shapley_value`, 1.1.0's weight recurrence and increasing subset walk, transcribed;
    - `sng_coalition_value`;
    - `sng_is_core_stable`, its coalition sums in pool scratch.

    They run only 1.1.0's shape check, so an edited game is refused before it is read past its values (ADR-005,
    ADR-007 amended). Error form 12 gains `{v}` and `{w}` (a third usize) for `values length {} != 2^{} = {}`.
  - `_sng_popcount` moves to `src/math.cyr` as a constant-time SWAR count, and serde_json's trailing-text check to
    `src/json.cyr` (`_sng_json_tail_ok`), each now used by more than one module.
  - Golden `coalition`, 398 rows agreed by both models, replays on four targets; 1 is accepted by ADR-005 row 5. The
    rows cover:
    - 1.1.0's tests' games (the majority, glove, dictator and permutation games);
    - the benchmark's |S|² game;
    - seeded games of every scale to 11 players;
    - edited games;
    - each check's edges, the core's tolerance edge and overflowing magnitudes;
    - the three types' JSON.

    The accuracy report finds the Shapley value up to 247 ulp off where a small φ cancels larger marginals (roadmap).
  - 26 of coalition.rs's tests and `test_shapley_symmetric_players_equal` are ported (332 of 425 in all), with the
    port's own: messages and their order, the JSON forms, a 14-player game, every allocation refused and a soak. The
    fuzz harness runs the three new readers.
  - The Rust twins at load 4: `shapley_value_10p` 48.1 µs (Rust 15.8 µs) and `is_core_stable_10p` 8.77 µs (988 ns);
    the Cyrius-only 20-player Shapley value takes 102 ms.
- M5a part 2, completing `coalition`: the coalition structure.
  - `src/coalition.cyr` adds `SngCoalitionStructure`, 1.1.0's `Vec<Vec<usize>>` held in one block: a table of
    (start, length) pairs, then every member. It has `_new` from flat members and a lengths array, `_len`,
    `_coalition` (an accessor), `_drop`, `_clone`, `_eq` and serde JSON. `sng_merge_coalitions` and
    `sng_split_coalition` each build a new structure (ADR-005 amended).
  - `_sng_json_w_usizes` moves to `src/json.cyr`, now that two modules write usize arrays.
  - Golden `coalition` gains 1,234 rows (1,632 in all), agreed by both models, and replays on four targets; 2 more
    are accepted by ADR-005 row 5. They cover every index pair and split point of 1.1.0's tests' and seeded
    structures, indices of 2⁶³ and usize::MAX, empty coalitions and structures, and the JSON in every form.
  - coalition.rs's last 6 tests are ported (338 of 425 in all), with the port's own: the messages and their order,
    the accessor's bounds, the JSON forms, copies, every allocation refused, and a 10³-round soak. The fuzz harness
    runs the structure's reader.
- M5b part 1, `trust`'s types and scalar models.
  - `src/trust.cyr` holds:
    - `SngTrustRelation`, validated, with its validating JSON;
    - `SngTrustNetwork`, the network's layout with directed relations. It has `_new`, `_add_trust` (an existing
      relation set in place, 1.1.0's fix), `_get_trust` (a found flag), `_validate`, `_relations`, `_drop`,
      `_clone`, `_eq` and its validating JSON;
    - `SngReputationScore`, with its JSON;
    - `sng_trust_decay` (class C, its correctly rounded `exp`), `sng_betrayal_impact` and
      `sng_reputation_aggregate`.

    ADR-005 and ADR-007 are amended.
  - The adjacency's JSON writer and reader move from `src/network.cyr` to `src/adjacency.cyr`, now that the network
    and the trust network share them; every network row is unchanged.
  - Golden `trust`, 1,131 rows agreed by both models, replays on four targets; 4 are accepted by ADR-005 row 5. The
    rows cover 1.1.0's tests' and benchmark's networks, 30 seeded add sequences and 15 seeded dense networks, edited
    networks (short, out-of-range targets, levels past [-1, 1] or NaN), the scalar models on grids and at their
    edges, and the three types' JSON. `trust_decay` is gated at 0 ulp.

    The accuracy report finds three things in 1.1.0's arithmetic (roadmap):
    - `trust_decay` is up to 49.8 ulp off, from the rounded exponent −rate·steps;
    - `betrayal_impact` is up to 6.1 ulp off, from t − s·|t| cancelling as s nears 1;
    - `reputation_aggregate` gives 0 for a network edited to hold a NaN level, whatever the other relations hold.
  - 27 of trust.rs's tests are ported (365 of 425 in all), with the port's own: the messages and their order, the
    JSON forms, copies, every allocation refused and a soak. The propagation's 12 tests and the integration test
    port with it in part 2. The fuzz harness runs the three new readers.
  - The Rust twins at load 5: `reputation_aggregate_100` 559 ns (Rust 108 ns) and `trust_decay` 67 ns (7.77 ns),
    most of it the correctly rounded `exp`.
- M5b part 2, completing `trust`: `sng_trust_propagation`, 1.1.0's layered signed search, transcribed.
  - Each layer keeps every node's (max, min) decayed path value. A node joins the next frontier only when its
    committed max rises (or, in a signed network, its min falls), so the result is the best walk's and doesn't
    depend on the order of the relations.
  - The checks run in 1.1.0's order: the agents, the shape, `max_hops`, then the decay. A relation's target out of
    range is refused when the search reaches it.
  - The scratch is one pool block of 10n words, refused as out of memory (ADR-005, ADR-008 amended). `touched`
    lists a node once per layer, where 1.1.0 lists it again after NaN-only visits; those repeats change nothing,
    so the port does the same floating-point operations in the same order.
  - Golden `trust` gains 336 rows (1,467 in all), agreed by both models, and replays on four targets. They cover:
    - 1.1.0's tests' and benchmarks' networks, the integration test's chain, and the first 40 of its xorshift
      networks at hops 1 to 4;
    - each check's edges and order, and `max_hops` of 2⁶³ and 2⁶⁴ − 1;
    - edited networks: a target out of range reached or not, NaN and infinite levels, levels of ±2 that grow to ±∞
      over 3,000 hops, and a node reached first by NaN;
    - signed zeros;
    - 30 seeded signed networks.

    validate.py also compares 256 of the rows with a brute-force maximum over every walk, and every one agrees
    exactly. The accuracy report puts every output within 1.6 ulp of the exact best walk.
  - trust.rs's last 12 tests and the integration test `test_trust_chain_decay` are ported (378 of 425 in all), with
    the port's own: the messages and their order, `max_hops` as a usize, signed zeros, a node first reached by NaN,
    a refused scratch, and propagation in the soak.
  - The Rust twins at load 4: `propagation_100_chain` 3.15 µs (Rust 890 ns) and `propagation_signed_50` 5.79 µs
    (1.17 µs).
- M6 part 1, `contagion`'s types and steps.
  - `src/contagion.cyr` holds `SngEmotionalState`, `SngSisState` and `SngHatfieldConfig`, each with a validated
    constructor and a validating JSON reader; the state and the config have `_validate` too. It also holds:
    - `sng_hatfield_contagion_step` and `sng_mood_propagation` on an `SngAdjacency`, into a caller buffer;
    - `sng_sis_step` and `sng_sis_endemic_equilibrium`;
    - `sng_emotional_convergence`.

    1.1.0's checks run in its order, a neighbour out of range is `InvalidNetwork`, and the formulas keep 1.1.0's
    operation order (ADR-005, ADR-007 amended). The ten validating types of 1.1.0 are now all ported.
  - Golden `contagion`, 743 rows agreed by both models, replays on four targets. They cover:
    - 1.1.0's tests' and benchmarks' calls, and the integration test's 200-step run;
    - each check's order and edges;
    - out-of-range neighbours and non-finite weights at each agent;
    - negative, cancelling, huge and subnormal weights, and an overflow before a later refusal;
    - edited states and configs, signed zeros, the SIS tolerance either side of 10⁻⁶;
    - seeded networks;
    - the three types' JSON.

    The accuracy report finds four things in 1.1.0's arithmetic (roadmap):
    - subnormal weights collapse the Hatfield step's expressed mean (0.8·w rounds to w, so the mean is 1.0);
    - the endemic equilibrium's 1 − γ/β cancels near β = γ (6.7 ulp);
    - the mood step's sum cancels (17 ulp);
    - the SIS step's flow cancels (5.6 ulp).
  - 37 of contagion.rs's tests and `test_hatfield_emotions_converge` are ported (416 of 425 in all), with the port's
    own: the messages and their order, the buffer (too small, overlapping, partly written on a later refusal), null
    pointers, the JSON forms and a soak. The threshold's 9 tests port with it in part 2. The fuzz harness runs the
    three new readers.
  - The Rust twins at load 3.5: `hatfield_100` 6.9 µs (Rust 788 ns), `sis_step` 46 ns (9.23 ns) and
    `mood_propagation_100` 3.67 µs (439 ns).
- M6 part 2, completing `contagion` and the port's functions: `sng_contagion_threshold`, 1.1.0's power iteration,
  transcribed.
  - It runs up to 1,000 steps on A from the unit vector. Each row's Σ weight·v_j and Σ w_i² are folded from −0, and it
    stops when |norm − λ| ≤ 10⁻¹⁰·norm. A periodic matrix's estimate never settles, so it retries on A + sI, s the
    largest row sum.
  - The checks and their error kinds are 1.1.0's, in order. The two vectors are one pool claim (ADR-005 amended).
  - Golden `contagion` gains 97 rows (840 in all), agreed by both models, and replays on four targets bit for bit.
    They cover:
    - 1.1.0's tests' networks and the benchmark's `watts_strogatz(200, 6, 0.1)`;
    - each check's order, the special values as weights, usize neighbours;
    - known spectra, directed cycles of 2 to 6, the periodic pair and 3-cycle (the retry), two retries that don't
      converge;
    - nilpotent and zero matrices, overflowing and underflowing weights;
    - 36 seeded networks.

    The accuracy report measures each threshold against 1/ρ, the Perron root isolated from the characteristic
    polynomial in rationals. 1.1.0 stops on a small change between steps, not a small error, so a symmetric network's
    threshold is within 7·10⁶ ulp (under 10⁻⁹ relative) and a directed network's retry within 3·10⁻⁷ (roadmap).
  - contagion.rs's last 9 tests are ported: all 425 of 1.1.0's unit and integration tests now are. The port's own
    cover the messages, the refusals' order and kinds, the retry that doesn't converge, a refused scratch and the
    soak.
  - The last Rust twin, `contagion_threshold_ws_200`, takes 659 µs (Rust 96.4 µs) at load 4: 101 steps over 1,200
    entries.
- M7 part 1, the doc test and the example.
  - `tests/sangha.tcyr` replaces the scaffold's smoke test with `src/lib.rs`'s doc test: the herd immunity threshold
    at R₀ = 3 and the Gini coefficient of an equal distribution. It goes through the [lib] bundle,
    `dist/sangha.cyr`, as a consumer would. The rust-test ledger counts doc tests, so all 426 of 1.1.0's tests are
    ported.
  - `docs/examples/basic.cyr` is `examples/basic.rs` in Cyrius, section by section, through the bundle. It covers
    networks, game theory, coordination, coalitions, collective choice, trust, contagion, population and inequality.
    Rust's `{:.p}` is printed exactly (half to even on the double's exact value, on fmtf's bignum) and `{:?}` of an
    f64 with its ".0".
  - gen.py writes `docs/examples/basic.expected` from the same calls on its models, each modelled line pinned to
    `basic.rs`'s text. The gates build and run the example and compare its output byte for byte.
- M7 part 2, the user documentation.
  - `docs/guides/migration-2.0.md` maps the Rust API onto the Cyrius one. It covers:
    - getting the library, names, results and errors, `Option`s, vectors, owned records and slices, counts and
      indices;
    - what changed on purpose;
    - bhava's sociology calls, item by item, with its Hatfield wrapper in Cyrius.
  - `docs/guides/api-map.md` lists all 197 public items of 1.1.0 beside their Cyrius names. `scripts/surface_parity.py`
    writes it (`--write`) and its check, in the gates, fails when the map is stale.
  - `README.md` and `docs/guides/getting-started.md` are rewritten for 2.0.0: the modules, the consumers, a quick start,
    the API's shapes, accuracy and speed.
  - `scripts/doc_snippets.py` builds and runs every Cyrius block in the README and the guides, which must be whole
    programs, warning-free, exiting 0. It is a gate.
- M7 part 3, the release: `VERSION` 2.0.0 (the bundle's header with it), this section, `SECURITY.md`'s supported
  versions and its record-editing note, `CONTRIBUTING.md` for the finished port, and the release gates.

### Changed

- The Rust crate, its scripts, benchmark record, CI and Rust-era guides moved to `rust-old/`.

### Fixed

- M5's milestone-end review: a clone, merge or split whose output is its own input is refused
  (`SNG_ERR_COMPUTATION_ERROR`, "… needs two distinct …"), the input untouched (ADR-008 amended). Before, the
  coalition game's and the structure's clones, `sng_merge_coalitions` and `sng_split_coalition` emptied their input
  and leaked its block. The ballot's, vote result's, outcome's and Shapley values' clones leaked it. The network's
  and the trust network's clones already refused it.
- The doc comments of `sng_is_core_stable` and `sng_coalition_value` now give the order the code checks in: a null
  game, the slice, then the game's shape. `sng_coalition_game_validate`'s says it doesn't check the values pointer.
- M6's milestone-end review: `sng_hatfield_contagion_step` and `sng_mood_propagation` refuse a buffer overlapping the
  adjacency's table ("… out overlaps its adjacency"). Before, a buffer laid over the table overwrote a list record,
  and the next row read a wild pointer (ADR-008 amended). Three doc comments are corrected: the steps take no buffer
  for n = 0, and `sng_contagion_threshold` claims its vectors before it iterates.

### Performance

- M6 part 2: the power iteration folds Σ w_i² as it makes each w_i, in the same index order, and steps its
  pointers: `contagion_threshold_ws_200` went from 674 to 652 µs interleaved and pinned, three runs each, every golden
  row unchanged.
- M5's milestone-end review: `sng_is_core_stable` takes its masks in pairs. An odd mask's lowest member is player 0
  and its base is the even mask just summed, so half the masks need neither the lowest-member scan nor a load. The
  additions are 1.1.0's, in its order, and every golden row is unchanged. `is_core_stable_10p` went from 18.3 to
  14.1 µs interleaved at load 12, and the six M5 twins measured together at load 4 give 6.59 µs (8.77 before; Rust
  988 ns).
- M5b part 1: `reputation_aggregate` steps a pointer through the lists' records instead of indexing them, as the
  network's `edge_count` does: 750 → 540 ns on Rust's 100-agent twin, interleaved and pinned, three runs each, every
  golden row unchanged.
- M5a part 1's review, interleaved and pinned, three runs each, every golden row unchanged:
  - the core check finds each coalition's lowest member by an inline scan (half the masks are odd, so one step on
    average) and steps its pointers: `is_core_stable_10p` 15.8 → 9.1 µs;
  - the Shapley value counts each subset's members with the SWAR count inline: `shapley_value_10p` 57.2 → 49.2 µs.
- M4's milestone-end review: `jury_theorem`'s running log-factorials up to 1,024 are a generated table,
  `src/collective_data.cyr`, with the same bits as 1.1.0's loop (ADR-006 amended). gen.py writes it from MPFR,
  validate.py recomputes every word, and every golden row is unchanged. `jury_theorem_101` went from 8.66 to 2.97 µs
  interleaved, 9.4× Rust to 3.3×.
- M4b part 1's review, interleaved and pinned, three runs each, every golden row unchanged:
  - the contribution and bid loops step a pointer;
  - a contribution's two checks are one test, 0 ≤ c ≤ hi. hi is the excess limit, or `f64::MAX` when the limit
    overflows, so NaN, ±inf, a negative and an excess all fail it, and then 1.1.0's chain names the failure.

  `public_goods_round` on 100 players went from 1.00 to 0.77 µs, and the 100-bid auction from 590 to 563 ns.
- M4a part 2's review, against the plain forms (a full sort; a select, then the `f64::max` fold), interleaved and
  pinned, three runs each, every golden row unchanged:
  - the wisdom of crowds copies the estimates as total-order keys in one pass, and maps back only what it returns;
  - the trimmed mean sorts only the ranks it keeps. The introsort stops at a range wholly outside them, which the
    partitions have already filled with its own ranks;
  - an even median's lower middle value is the lower half's greatest key, which over finite estimates is 1.1.0's
    `f64::max` fold.

  `wisdom_median_1001` went from 16.2 to 12.2 µs and `wisdom_trimmed_mean_1001` from 41.1 to 35.5 µs. The full
  sorts, which now run through the windowed introsort, measured 1–1.5 % slower: 73.8 against 72.9 µs for 1,000
  doubles, and Lorenz 49.6 against 48.9 µs.
- M4a part 1's review: a ballot's index test written out as the usize test it is once the length has matched
  (`x < 0 || x >= n`), with a stepped pointer: Condorcet's benchmark 11.3 → 10.0 µs interleaved, Borda's 3.94 → 3.36
  µs. Hoisting a ballot's fields into locals for the pair loop measured slower (12.2 µs), so the loop stays indexed.
- M3c part 1's review, interleaved and pinned, three runs each, every golden row unchanged:
  - the small clustering path uses a stack buffer and tests each pair inline, with no pool claim (213 → 163 ns);
  - the large path searches inline and skips the entries no larger than the neighbour, which no later neighbour can
    be (379 → 327 µs on Barabási-Albert(500, 3));
  - the path-length sums keep their u128 words in locals (75 → 62 µs).
- M3b's review, interleaved and pinned, every golden row unchanged
  ([ADR-008](docs/adr/008-adjacency-pool-and-ownership.md) amended):
  - The counted allocator adds plainly until the stdlib arms `_threads_active`, as the stdlib's own allocators skip
    their locks. Two atomic adds were a third of an allocate-and-free pair (68 ns against 45). Builds ran 10 % faster.
  - Watts-Strogatz reserves each lattice list's k entries before building: one block per list where growing took
    three (497 → 355 µs on the benchmark's network).
  - The pair push writes its two entries in place (203 → 169 µs for 5,000 pushes), and the `Lcg` writes its step
    out in `next_f64` and `next_index` (9 → 6–7 ns a draw).
  - Together, `watts_strogatz_with_seed(1000, 10, 0.1, 42)` went from 493 to 291 µs. A slab for every list's first
    block, about a third of what is left, is a candidate for M3's review.
- M3a's review, interleaved and pinned, three runs each, every golden row unchanged:
  - `_sng_adj_push_pair` and `_sng_adj_push` call the reserve only for a full list and write in place, where
    `add_edge` used to reserve each list twice. A 5,000-edge build went from 493 to 313 µs, 181 µs of which is
    allocation. M1's adjacency benchmarks went from 4.1 to 2.97 ms (10⁴ nodes) and from 20 to 9.9 µs (50 nodes,
    built and dropped).
  - `edge_count` and `validate` step a pointer through each list: `edge_count` on 400 entries went from 823 to 704 ns
    (an unrolled form measured 742).
  - The network reader starts its arena at 48 bytes per byte of text, where the default of 24 made bayan parse every
    network twice: a 100-node network reads in 381 µs, not 608.
- M2's review: the validation fast path. A function tests all its arguments inline first and calls the validators
  only on a failure, which they then name in 1.1.0's order, with 1.1.0's message. Pinned, three runs each, load 1.4–2.7,
  before → after: `sir_step` 76 → 51 ns, `logistic_growth` 29 → 22, `conformity_threshold` 76 → 65, `bass_diffusion`
  38 → 27, `social_loafing` 98 → 73, `deffuant_interaction` 43 → 20, `echo_chamber_index_100` 1.00 → 0.74 µs,
  `gini_coefficient_100` 2.03 → 1.77 µs, `lorenz_curve_1000` 51.4 → 48.6 µs. Every golden row is unchanged. An
  interleaved A/B first compared it with only inlining the validators' bit test: `logistic_growth` 29 ns now, 26 with
  that, 18 with the fast path.
- M2b part 2: `find_nash_equilibria` reads the eight payoffs once and tests the four cells inline, in 1.1.0's order,
  rather than reading four payoffs per cell through a helper: 254 ns to 70 ns (interleaved, pinned, three runs each
  at load 18; every equilibrium row still bit-identical).
- M2b part 1: the sort (`_sng_sort_i64`, under every f64 sort) first measures the run its input starts with, as
  Rust's does: an input already ascending is done in one pass, one strictly descending reversed. 100 sorted doubles
  went from 3.5 µs to 2.2 µs and 100 descending from 4.2 to 2.9 µs; 1,000 scrambled were unchanged within noise
  (interleaved, pinned, three runs each at load 18; every sort row still bit-identical).
- M1 part 2a: `_sng_max` and `_sng_min` test a NaN with the IEEE comparison `x != x` rather than a bit-test call:
  `clamp01` went from 24 ns to 13 ns (three pinned runs each, x86_64), with every `max`, `min`, `clamp01` and `mean`
  row still bit-identical.

## [1.1.0] - 2026-12-01

P(-1) audit release: toolchain and dependency refresh, genuine `no_std`
support, and correctness repairs from a module-by-module review against the
cited literature. No public items were removed or changed signature.

### Behaviour changes (outputs differ for valid inputs)

- `network::watts_strogatz` / `watts_strogatz_with_seed` rewire each edge
  with probability `beta`. 1.0 drew its uniform from `[0, 0.5)`, so it rewired
  about `2·beta` of the edges (all of them for `beta >= 0.5`): `n = 1000,
  k = 10, beta = 0.3` rewired 2969 of 5000 edges, now ≈ 1500. Rewiring now
  follows Watts & Strogatz (1998) exactly — lap by lap, redrawing a target
  that would create a self-loop or duplicate instead of skipping the edge.
  Seeded networks differ from 1.0.
- `network::barabasi_albert` / `barabasi_albert_with_seed` with `m = 1`
  return a tree with `n − 1` edges; 1.0 returned a graph with no edges. For
  `m >= 2` seeded networks are bit-identical to 1.0 (fingerprint-tested), so
  existing world seeds keep their shape.
- `network::clustering_coefficient` / `average_clustering_coefficient` and
  `betweenness_centrality` treat the network as a simple graph: self-loops
  and parallel edges are ignored (they previously inflated neighbor and
  shortest-path counts; a doubled edge in a 4-cycle moved betweenness from
  1/6 to 2/9). Unchanged for simple graphs.
- `coordination::tragedy_of_commons_round` computes
  `π_i = e_i·(K − E) − c·e_i`, the payoff that `commons_nash_equilibrium`,
  `commons_social_optimum` and the `c < K` validation already assumed. 1.0
  computed `e_i·(1 − E/K) − c·e_i`, under which the "Nash" extraction lost
  money (`n = 5, K = 1000, c = 10`: −1621 per player, while extracting nothing
  paid 0). It now earns 27225 and is a verified best response. Every game that
  was valid stays valid.
- `trust::betrayal_impact` never raises trust: it subtracts
  `severity·|trust|`, so existing distrust deepens (`−0.5`, severity `0.5`:
  `−0.75`, was `−0.25`), floored at −1. Positive trust is unchanged.
- `trust::TrustNetwork::add_trust` updates an existing relation in place. 1.0
  appended a duplicate, so `get_trust` kept returning the stale first value
  and `reputation_aggregate` counted both.
- `trust::trust_propagation` is exact and order-independent on signed
  networks. 1.0 kept only the best partial product per node, so a distrust
  path that a later distrust edge would turn into the best one was dropped
  whenever a weaker trust path was explored first. Results for networks
  without negative edges are unchanged. The search now runs layer by layer
  with at most two frontier entries per node, so each hop costs `O(n + E)`
  even on adversarial graphs. Cross-checked against brute-force walk
  enumeration on 200 random signed graphs.
- `coordination::repeated_game_discount` evaluates `1 − δ^rounds` as
  `−expm1(rounds·ln δ)` for `δ >= 0.5`, so it stays accurate as `δ → 1`
  (payoff 1, 1000 rounds, `δ = 1 − 1e-12`: 1.0 returned exactly 1000.0,
  losing the whole discount; the exact value 999.9999995005 is now returned
  to the last digit), and `rounds > i32::MAX` no longer wraps the exponent
  negative.
- `coalition::is_core_stable` uses a rounding tolerance of
  `1e-9·max(1, |v(N)|, Σ|allocation|)` instead of an absolute `1e-9`, so
  large-valued games are not rejected for floating-point noise. Identical for
  games with values up to 1.
- `inequality::gini_coefficient` treats only exactly-zero totals as all-zero
  (`[1e-20, 0, 0]` gave 0.0, now 2/3) and clamps rounding noise below zero to
  0.0.
- `opinion::Opinion::new(NaN)` returns `Opinion(0.0)` instead of NaN.
- `contagion::contagion_threshold` rejects negative weights (the
  Perron-Frobenius threshold is defined for non-negative matrices) and now
  converges on periodic directed matrices, where plain power iteration
  oscillates (`[[0, 1], [0.25, 0]]` returned `SimulationFailed`; now 2.0):
  it falls back to iterating on `A + sI`, `s` the largest row sum.

### Fixed

- Panics on malformed input. `SocialNetwork` and `TrustNetwork` derived an
  unvalidated `Deserialize`, and their public fields can be edited, so a
  short adjacency list or out-of-range neighbor made `degree`, `add_edge`,
  `clustering_coefficient`, `shortest_path`, `average_path_length`,
  `betweenness_centrality`, `trust_propagation`, `get_trust` and `add_trust`
  index out of bounds. Both types now validate on deserialization, and every
  algorithm re-checks the structure it indexes and returns an error.
  `CoalitionGame` with edited fields likewise panicked in `shapley_value`,
  `coalition_value` and `is_core_stable` (out-of-range index, `1 << n`
  overflow); it now errors.
- Sizes that come from callers no longer panic on capacity overflow (or
  abort when out of memory); they return `ComputationError`:
  `sir_trajectory` steps, `jury_theorem` jury size, `plurality_vote` /
  `borda_count` / `condorcet_winner` candidate counts (`borda_count` now
  validates ballots before allocating), the player count in
  `free_rider_equilibrium`, `social_optimum`, `commons_nash_equilibrium` and
  `commons_social_optimum`, and node counts in `watts_strogatz` /
  `barabasi_albert`. `SocialNetwork::new` / `TrustNetwork::new` document the
  panic they share with `Vec::with_capacity`. `sir_trajectory` also validates
  the initial state when `steps == 0`.
- Products that overflow `usize` on 32-bit targets (wasm32, embedded) are
  computed in `f64` or checked: the betweenness normalization (past ~65k
  nodes), clustering pair counts, and the Condorcet pairwise matrix.
- `network::betweenness_centrality` returns `ComputationError` instead of
  `Ok(NaN)` if shortest-path counts overflow `f64`.
- `opinion::echo_chamber_index` returned `Ok(1.0)` for NaN opinions
  (`f64::min` drops NaN) and silently clamped out-of-range ones; it now
  requires opinions in `[0, 1]`.
- `inequality::gini_coefficient` / `lorenz_curve` rescale by the largest
  income, so values near `f64::MAX` no longer overflow to NaN or a flat curve.
- `collective::wisdom_of_crowds` `Mean` and `Median` no longer overflow for
  large finite estimates (two `f64::MAX` gave `inf`).
- `contagion::hatfield_contagion_step` and `mood_propagation` reject
  non-finite edge weights (they produced NaN valences, which `clamp` keeps);
  `hatfield_contagion_step` also validates its states and config.
- `contagion::contagion_threshold` uses a relative convergence tolerance (an
  absolute `1e-10` could never be met for large weights) and only reports a
  zero spectral radius for an exactly zero norm (weights near `1e-12` were
  mistaken for a zero matrix); it validates weights up front.
- `collective::condorcet_winner` validates ballots for a single candidate.
- Input validation now matches the documentation:
  `opinion::deffuant_interaction` (`threshold >= 0`, `mu` in `[0, 0.5]`
  — Deffuant et al. 2000), `opinion::has_consensus` (finite opinions),
  `group::social_loafing` (`loss_factor >= 0`), `influence::bass_diffusion`
  (`p, q >= 0`), `influence::social_proof_weight` and `bass_diffusion`
  (`adopters <= population`), `network::watts_strogatz` (`beta` in `[0, 1]`),
  `network::SocialNetwork::add_edge` (finite weight).
- Functions that documented "returns error if the game is invalid" now check
  it: `free_rider_equilibrium`, `social_optimum`, `public_goods_round`,
  `tragedy_of_commons_round`, `commons_nash_equilibrium`,
  `commons_social_optimum`.
- Overflow is reported as `ComputationError` instead of `Ok(±inf)` or
  `Ok(NaN)` in `logistic_growth`, `logistic_growth_step`, `sir_step`,
  `r_naught`, `herd_immunity_threshold`, `sis_step`, `bass_diffusion`,
  `deffuant_interaction`, `public_goods_round`, `tragedy_of_commons_round`,
  `repeated_game_discount`, `hatfield_contagion_step` and `mood_propagation`.
- Documentation corrected: `group::collective_intelligence` cited Woolley et
  al. (2010) for what are Surowiecki's (2004) criteria; Asch conformity
  *plateaus* rather than peaks at 3–4 opponents; `jury_theorem` counts an
  even-jury tie as incorrect; the Shapley subset walk is not Gosper's hack;
  `contagion_threshold` is the critical `β/γ` for SIS; second-price auctions
  with one bidder have no reserve price; the integration guide's `no_std`
  example now actually builds `no_std`.

### Added

- `no_std` support: without the default `std` feature the crate is
  `#![no_std]` + `alloc`, with float math through `libm`. CI builds for
  `thumbv7em-none-eabihf` and `wasm32-unknown-unknown` and tests the `libm`
  path.
- `network::SocialNetwork::validate`; validated `Deserialize` for
  `SocialNetwork`, `TrustNetwork` and `Opinion` (`Opinion` still uses the
  newtype-struct encoding, so formats such as RON round-trip).
- `PartialEq` on every public struct (`Eq` where all fields allow it) and on
  `SanghaError`.
- Reference-value tests: Shapley values against the `n!`-ordering
  definition and the glove game (2/3, 1/6, 1/6) and its single-point core;
  ring-lattice clustering `3(k−2)/(4(k−1))`; betweenness on paths and cycles;
  Watts-Strogatz rewiring rate; Barabási-Albert 1.0 fingerprints; star and
  ring spectral radii; Gini closed forms; Bass peak `(p+q)²/(4q)`; jury
  theorem `n = 5, p = 0.6` → 0.68256; selection-based median and trimmed mean
  against a full sort; Nash best-response and welfare-optimum checks for the
  commons. Serde round-trips compare whole values and cover every enum
  variant.
- 9 benchmarks (39 total): Watts-Strogatz generation, scale-free average
  clustering, Lorenz curve, Condorcet, median and trimmed mean, contagion
  threshold, signed trust propagation, near-unity discounting.

### Changed

- MSRV raised to 1.100; dependency floors raised to the latest releases
  (`serde` 1.0.229, `thiserror` 2.0.21, `criterion` 0.8.2, `serde_json`
  1.0.154); `libm` 0.2.16 added. Runtime dependencies are now `serde`,
  `thiserror` and `libm` only.
- Validation errors are built in cold, out-of-line functions, and per-element
  checks no longer `format!` an element name unless they fail.
- CI: current action versions, MSRV job pinned with `cargo +1.100`,
  `--no-default-features` clippy and tests, `no_std`/WASM job, deprecated
  feature build; release checks that VERSION, Cargo.toml and the tag agree.
- `deny.toml` allow-list pruned to the licenses actually in the graph.
- `scripts/bench-history.sh` labels runs on an uncommitted tree as
  `<commit>-dirty`; benchmarks are registered grouped by module.
- `Makefile`: `nostd` target; `check` also runs `deny` and `doc`.

### Performance

Same-session A/B against 1.0 on identical inputs (Barabási-Albert graphs,
which are unchanged for `m >= 2`):

| Benchmark | 1.0 | 1.1 | Change |
|-----------|-----|-----|--------|
| `average_path_length` (BA 50) | 59.9 µs | 17.4 µs | −71% |
| `betweenness_centrality` (BA 50) | 172 µs | 77.4 µs | −55% |
| `average_clustering_coefficient` (BA 500) | 153 µs | 86.0 µs | −44% |
| `shortest_path` (BA 100) | 955 ns | 660 ns | −31% |
| `density` (BA 100) | 329 ns | 304 ns | −8% |
| `echo_chamber_index` (100) | 146 ns | 158 ns | +8% |
| `clustering_coefficient` (lattice node, k = 4) | 23 ns | 39 ns | +70% |

From the tracked suite (`benchmarks.md`), consistent across runs:
`public_goods_100` and `auction_100` −95% (3.6 µs → ~180 ns: per-element
`format!` removed), `mood_propagation_100` −89%, `tragedy_100` −88%,
`is_core_stable_10p` −87% (O(2^n) subset sums), `hatfield_100` −21% (one pass
over each neighborhood), `propagation_100_chain` −20%, and most scalar
functions 15–55% faster (single-comparison validators). `shortest_path_100`,
`density_100`, `average_path_length_50` and `betweenness_centrality_50` run
on Watts-Strogatz graphs whose shape changed with the rewiring fix, so use the
A/B rows above for those.

Regressions, accepted: single-node clustering on a low-degree node pays for
self-loop and parallel-edge handling (+16 ns); `echo_chamber_index` now
validates every opinion (~0.1 ns each). `repeated_game_discount` is unchanged
when `δ^rounds <= 0.5` and takes ~25 ns on the accurate near-unity path.

Few-nanosecond benchmarks vary by up to ±50% between runs on the
measurement machine. The final tracked run hit a load spike across
`influence`, `group` and `collective`; re-measured, those are at or below
baseline (`borda_count_50v_5c` 801 ns vs 916 ns, `jury_theorem_101` 851 ns
vs 872 ns).

### Deprecated

- Features `logging`, `hisab`, `pramana` are now no-ops kept for
  compatibility. sangha never used these crates, so `tracing`,
  `tracing-subscriber`, `hisab` and `pramana` are no longer dependencies.

## [1.0.0] - 2026-03-30

### Added

#### New Modules

- **`collective`** — Group decision-making: `plurality_vote`, `borda_count`, `condorcet_winner`, `majority_rule`, `wisdom_of_crowds` (Mean/Median/TrimmedMean), `jury_theorem` (Condorcet)
- **`coalition`** — Coalition game theory: `shapley_value` (O(n*2^n), n<=20), `is_core_stable`, `coalition_value`, `merge_coalitions`, `split_coalition`; types: `CoalitionGame`, `ShapleyValues`, `StabilityStatus`, `CoalitionStructure`
- **`coordination`** — N-player mechanisms: `PublicGoodsGame`, `public_goods_round`, `free_rider_equilibrium`, `social_optimum`, `sealed_bid_auction` (first/second price), `mechanism_efficiency`, `TragedyOfCommons`, `tragedy_of_commons_round`, `commons_nash_equilibrium`, `commons_social_optimum`, `repeated_game_discount`, `folk_theorem_threshold`
- **`contagion`** — Emotional/behavioral contagion: `hatfield_contagion_step` (mimicry + feedback), `sis_step` (with S+I=1 renormalization), `sis_endemic_equilibrium`, `mood_propagation` (linear diffusion + decay), `contagion_threshold` (power iteration), `emotional_convergence`; types: `EmotionalState`, `SisState`, `HatfieldConfig`
- **`trust`** — Trust and reputation: `TrustNetwork` (directed, asymmetric), `trust_propagation` (bounded BFS, discounted path product), `reputation_aggregate` (weighted mean by |trust|), `trust_decay` (exponential), `betrayal_impact`; types: `TrustRelation`, `TrustNetwork`, `ReputationScore`

#### Network Extensions

- `barabasi_albert` / `barabasi_albert_with_seed` — preferential attachment scale-free generator (Barabasi & Albert 1999)
- `shortest_path` — unweighted BFS, returns full path or None
- `average_path_length` — mean over all reachable pairs, O(n*(n+E))
- `betweenness_centrality` — Freeman (1977), Brandes-style BFS, O(n*(n+E))
- `density` — fraction of possible edges
- `watts_strogatz_with_seed` — reproducible small-world generation

#### Safety & Correctness

- Validated `Deserialize` impls on 7 types: `CoalitionGame`, `PublicGoodsGame`, `TragedyOfCommons`, `EmotionalState`, `SisState`, `HatfieldConfig`, `TrustRelation` — invalid JSON is rejected at deserialization
- `validate()` methods on all types with invariants for non-serde construction paths
- Ballot permutation validation in `borda_count` and `condorcet_winner` — rejects duplicate candidates
- `#[non_exhaustive]` on all public structs and enums
- Constructors (`new()`) for `PayoffMatrix`, `NashEquilibrium`, `SirState`
- `gini_coefficient` and `lorenz_curve` validate non-negative finite incomes

#### Infrastructure

- CI: Windows added to test matrix; feature-gate tests (`--no-default-features`, `--features std`); benchmark job; 3-way version verification (VERSION + Cargo.toml + tag)
- `scripts/coverage-check.sh` — enforces 70% minimum line coverage
- `scripts/bench-history.sh` — generates `benchmarks.md` with 3-point tracking
- `Makefile` — added `coverage-check` target
- `.editorconfig` — Rust 4sp/100col, TOML/YAML 2sp, Makefile tabs
- `codecov.yml` — fixed: ignores tests/, consistent thresholds (5% project, 70% patch)

#### Documentation

- `docs/architecture/overview.md` — full 13-module map, dependency graph, conventions
- `docs/development/roadmap.md` — v1.1/v1.2 planned features
- `docs/adr/001` — flat module architecture
- `docs/adr/002` — adjacency slice pattern (cross-module data without coupling)
- `docs/adr/003` — bitmask coalition games (O(1) lookup, n<=20)
- `docs/guides/usage.md` — patterns for every module
- `docs/guides/integration.md` — per-consumer wiring guide (kiran, agnosai, bhava, bodh)
- Expanded `CONTRIBUTING.md` — Makefile targets, adding-a-module guide, code conventions
- Expanded `SECURITY.md` — design principles, input validation, supply chain

#### Testing & Benchmarks

- 326 tests (was 65): 311 unit + 14 integration + 1 doctest
- 30 benchmarks (was 5) across all 13 modules
- All formulas verified against published literature (12/12 correct or acceptable)

### Fixed

- `watts_strogatz` rewiring propagates `add_edge` errors (was silently dropped)
- `watts_strogatz` rewiring rejects duplicate edges (no multi-edges)
- `edge_count()` correctly handles self-loops
- `logistic_growth` doc corrected: returns rate of change, not new population
- `sis_step` renormalizes S+I=1 after Euler integration (prevents drift)
- `contagion_threshold` errors on out-of-bounds neighbors (was silently ignored)
- `HatfieldConfig::feedback_strength` now implemented (was declared but unused)
- `public_goods_round` contribution tolerance uses scaled epsilon (was `f64::EPSILON`)

### Changed

- `has_consensus` signature: `-> bool` to `-> Result<bool>` (validates epsilon)
- `SisState::new` signature: `-> Self` to `-> Result<Self>` (validates s+i=1)
- `#[inline]` added to hot-path functions across all modules

## [0.1.0] - 2026-03-29

### Added

- Initial scaffold: `network`, `game_theory`, `opinion`, `group`, `population`, `influence`, `inequality`, `error` modules
- Watts-Strogatz small-world generator, clustering coefficient, degree distribution
- Nash equilibria (2x2), prisoner's dilemma, iterated games, tit-for-tat
- Deffuant bounded confidence, echo chamber index, consensus detection
- Tuckman stages, social loafing (Ringelmann), groupthink risk, collective intelligence
- Logistic growth, SIR model, herd immunity threshold
- Conformity (Asch), social proof, Bass diffusion
- Gini coefficient, Lorenz curve
- Criterion benchmarks (5)
- CI/CD workflows (GitHub Actions)
- 65 tests with known-good reference values
