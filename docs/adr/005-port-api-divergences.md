# ADR-005: API Differences Between sangha 1.1.0 (Rust) and 2.0.0 (Cyrius)

**Status**: Accepted
**Date**: 2026-12-02

## Context

The port keeps 1.1.0's behaviour (ADR-004), but some Rust shapes have no direct Cyrius form:
- strings in errors;
- `Option` and `Vec` returns;
- types that own vectors;
- `usize`;
- generic closures.

The spec also leaves a few results unspecified, and `powi` is not correctly rounded. Each difference needs a written
mapping, so that golden rows, the migration guide and consumers all read the same rule.

## Decision

The rows below are the 2.0.0 API differences. **Rows are appended, never renumbered.** A change to a row is an
"Amended <date>" note under the table. Each row names how golden rows compare it.

| # | Rust 1.1.0 | Cyrius 2.0.0 | Golden comparison |
|---|---|---|---|
| 1 | `SanghaError` with four variants (`InvalidNetwork`, `InvalidPopulation`, `SimulationFailed`, `ComputationError`) and `String` payloads | `SNG_ERR_*` codes, append-only, in the value-form `Result`. Cyrius-only codes follow the four: `OUT_OF_MEMORY`, `BUFFER_TOO_SMALL`, `DESERIALIZE`. The failure's detail goes to an error record (parameter name, index, requirement, value), and `sng_error_message` renders 1.1.0's Display text from it, byte for byte, with f64s in Rust's Display form. `sng_error_name` gives the variant name. M0 probe 8 decides where the record lives. | code and message, class A; `SanghaError`'s JSON, class A |
| 2 | `Option<T>` returns and fields | Per family: an index or −1 (`condorcet_winner`, `VoteResult.winner`); a found flag with an out-pointer (`get_trust`, `shortest_path`); `SNG_STRATEGY_NONE` for `Option<Strategy>`. | presence class A, value per its class |
| 3 | `Vec<…>` results | A caller buffer `(out, cap)` with the count when the length is known in advance (`SNG_ERR_BUFFER_TOO_SMALL` when `cap` is short). Otherwise, a freelist-owned handle with `_drop`. | element by element |
| 4 | Types that own vectors: `SocialNetwork`, `TrustNetwork`, `CoalitionGame`, `CoalitionStructure`, `RankedBallot`, `VoteResult`, `PublicGoodsOutcome`, `ShapleyValues` | Freelist-owned handles: `sng_<type>_new(&out, …)` returns a code, plus accessors and `sng_<type>_drop` (ADR-008). | fields per class |
| 5 | `usize` parameters (counts, indices, rounds, sizes) | i64. Negative values are refused with `SNG_ERR_*`. Values ≥ 2⁶³, which Rust accepted, cannot be passed; 1.1.0's tests at `usize::MAX` run at `i64::MAX` or expect the refusal. | code, class A |
| 6 | `SocialNetwork::new` and `TrustNetwork::new` panic when allocation fails (documented) | Every allocating constructor returns a code. | class A |
| 7 | `iterated_prisoners_dilemma` generic over `FnMut(Option<Strategy>) -> Strategy` | A function pointer plus a context pointer for each strategy. | the round histories, class T |
| 8 | `powi(δ, n)`: compiler-rt `__powidf2` (repeated squaring, not correctly rounded), or libm `pow` under `no_std` | The correctly rounded `pow(δ, n)` (ADR-006). A δ whose `δⁿ` lies within an ulp of 0.5 may take the other branch of `repeated_game_discount`. | class C against the accurate value |
| 9 | `wisdom_of_crowds` with `TrimmedMean`: the kept values are summed in the order `select_nth_unstable_by` leaves them, which the Rust implementation chooses | Summed in ascending total order. | class B |
| 10 | The sign of a zero from `f64::max`/`min` on ±0: Rust doesn't specify it | IEEE 754-2019 `maximum`/`minimum`: `max(−0, +0) = +0`, `min(−0, +0) = −0`. The Median's `fold(…, f64::max)` and the steps' `.max(0.0)` floors follow it. | the zero's sign, enforced |
| 11 | Tuple and fixed-array fields (`[[(f64, f64); 2]; 2]`, `(usize, f64)`, `(f64, f64)`) | Consecutive fields in row-major order; tuple returns as declared multi-returns. | per field |
| 12 | `#[derive(PartialEq)]` | `sng_<type>_eq` for the handle types (row 4). Plain structs are compared field by field. | class A |
| 13 | `#[derive(Debug)]` (`{:?}` text) | Not carried: JSON is the stable text form. | — |
| 14 | serde_json skips an unknown member's value (`ignore_value`) without checking its depth, its keys' uniqueness or its strings' surrogate escapes | bayan's tree checks all three everywhere, so a document whose ignored members nest past 128 levels, repeat a key, or hold a lone surrogate escape is refused (`SNG_ERR_DESERIALIZE`). No document sangha or 1.1.0 writes has one. | the refusal, accepted where bayan's reason is one of the three |
| 15 | A validating `Deserialize` (`Opinion` first, then the nine types ADR-007 lists) passes a failed `validate()` to `serde::de::Error::custom`: a `serde_json::Error` like any other, whose Display is the `SanghaError`'s (`computation error: opinion must be in [0, 1], got 1.5`) | The validation's own code and record (`SNG_ERR_COMPUTATION_ERROR`), so `sng_error_message` gives the same text. `SNG_ERR_DESERIALIZE` stays for what serde_json refuses itself. The order is serde_json's: the value, its validation, then the trailing text, so `1.5 x` refuses for its range in both. | code and message, class A |

**Amended 2026-12-02 (M0 part 3b, probe 8): where row 1's error record lives.** Every fallible public function
takes a trailing `err: *SngError = 0` (a default argument, Cyrius 6.7.7). A caller that omits it pays nothing and
gets the code alone. One that passes a record gets it filled on failure with six words: the kind (the SanghaError
variant), the message form, the name, the index, the requirement and the value's bits. Nothing is allocated or
formatted on the error path. The record is the caller's, so threads never share one: no thread-local state and no
global last error. `sng_error_message(err, …)` renders 1.1.0's text on request, with Rust's Display of an f64 from the
vendored fmtf. Probe 8 matched the reference on 1,646 lines: 1,629 Display renderings and error.rs's 17 message forms,
on x86_64, aarch64 and PE. A thread-local record was considered and rejected: it needs a process-wide
`thread_local_init` and slots from a namespace shared with other libraries.

**Amended 2026-12-02 (M1 part 1): which code a failed allocation gets.** Where 1.1.0 reports a failed allocation
itself (`try_filled_vec`), the port keeps its `ComputationError` and its text, `cannot allocate {len} elements`.
`SNG_ERR_OUT_OF_MEMORY` is only for the paths where Rust aborts: a `Vec` push or growth with no `try_reserve`. The
validators are private (`_sng_validate_*`, as in 1.1.0, where they are `pub(crate)`), and each returns its code with
the record filled. The messages' parity is class A, against both Python models.

**Amended 2026-12-02 (M0 part 3b, probe 9): result shapes.** A fallible scalar returns the value-form `Result` with
the f64's bits as the `Ok` payload, as pramana's functions do (`var t, v = f(); var x: f64 = v;`). `-0`, NaN payloads,
subnormals and `±∞` survive, and `?` propagates the code. A fallible pair (row 11's tuples, `deffuant_interaction`) is
one declared return `(i64, f64, f64)`: the code, then the two values. Constructors fill caller storage and return a
code (row 4); no struct ever travels in a `Result`.

**Amended 2026-12-24 (2.0.3): row 14 is narrower, and row 10 is sangha's own rule.**
- Of row 14's three, a repeated key is no longer a difference. bayan 1.11 takes an option to keep a repeated member, so
  a document that repeats a key in an ignored member, or repeats an unknown key, reads as it does in Rust. A key that
  names a field twice still refuses, in both. Two rows of the corpus moved from accepted to matching. The nesting
  limit and the lone surrogate escape remain. A string that is not UTF-8 inside an ignored member still reads, as in
  Rust, though bayan now refuses one anywhere (ADR-007's 2.0.3 amendment).
- Row 10 was also the port's answer to a stdlib `f64_max` that dropped a NaN only as its first operand. cyrius 6.7.21
  fixed that. Of ±0 the stdlib returns the second operand, one of the two answers Rust allows, so the row stands and
  sangha keeps `_sng_max`, `_sng_min` and `_sng_clamp` for it.

Not differences, so no rows: `#[inline]`, `#[must_use]` (which becomes `#must_use`), `#[non_exhaustive]` (which
becomes append-only enum values), `Clone`/`Copy`, the `no_std` machinery and the libm shim.

## Consequences

**Positive**:
- Every difference is written down once. The golden rows, `docs/guides/migration-2.0.md` (M7) and bhava's port all
  read this table.
- Rows 9 and 10 give one defined result on every target, where 1.1.0's last bits were whatever its build chose.

**Negative**:
- Consumers move from Rust shapes to codes, buffers and handles. The migration guide covers each row.
- Rows 8–10 can change last bits relative to 1.1.0 for a small set of inputs; the rows that move are named in
  `port-parity.md` as they are found.

**Neutral**:
- More rows will follow as the milestones meet them. Each is appended with its date.

## Alternatives considered

- **Error codes only, no messages** (rasayan, pramana). Rejected (P13): 1.1.0's messages name the failing element,
  and its tests assert them.
- **Carry `Debug`** (pramana did, as its D12). Not carried: nothing in sangha's consumers reads it. A later release
  can add it without breaking anything.
- **Transcribe rustc's `select_nth_unstable` to reproduce row 9's order.** Rejected: about 300 lines that reproduce
  an implementation detail, not a specified result.

**Amended 2026-12-02 (M1 part 3a): row 1's JSON form.** `sng_error_to_json` writes a record as 1.1.0's
`SanghaError` serializes. The payload is the record's message without its Display prefix. Only the four variants
1.1.0 has get a document. A record with `SNG_ERR_NONE`, a Cyrius-only code (`OUT_OF_MEMORY`, `BUFFER_TOO_SMALL`,
`DESERIALIZE`) or a value that is no code is refused with `SNG_ERR_COMPUTATION_ERROR`, and nothing is written. So no
document sangha writes is one 1.1.0 can't read. The record gains form 7, a counted text of `index` bytes at `name`,
for a `String` payload that holds NUL or is longer than `SNG_ERROR_MESSAGE_MAX`.

**Added 2026-12-02 (M2a part 1): row 14.** It was found when the struct reader arrived with `SirState`. Reading
serde_json 1.0.154's source as text, `ignore_value` (de.rs) walks an unknown member iteratively with no recursion
limit, and `ignore_escape` (read.rs) consumes `\uXXXX` without validating it. serde's derive maps every unknown key
to its ignored field, so a repeated unknown key is not a "duplicate field". bayan refuses all three in any position.
Rewriting the text to remove them would mean parsing it twice, so the refusal stands. The parity harness accepts such
a row only when bayan's own error is "nesting too deep", "duplicate key" or one of its four surrogate messages, so any
other refusal still fails. Struct-level duplicates of a known field are refused in both, as serde's "duplicate field".

**Added 2026-12-02 (M2b part 1): row 15.** `Opinion` is the first type whose reader validates. In 1.1.0 every
refusal is a `serde_json::Error`. A custom error carries no position (`make_error` finds no ` at line ` suffix in the
message), so its Display is the `SanghaError`'s text alone. The port returns the validation's code and record instead
of `SNG_ERR_DESERIALIZE`: the message is the same, and a caller can tell a well-formed document with a bad value from
a malformed one. serde_json's `from_str` deserializes the value, then checks that only whitespace follows (`end()`),
so a range refusal wins over trailing text. bayan parses the whole text at once, so the reader first finds where the
leading number ends by serde_json's `parse_number` grammar (`_sng_json_number_end`), reads that prefix, validates it,
then checks the rest. The golden rows include ranges with malformed tails (`1.5]`, `1.5 x`, `1.5\0`).

**Amended 2026-12-02 (M2b part 1): row 5's slices.** A `&[T]` argument is a pointer and an i64 length. A negative
length is refused before anything else with form 9, naming the length (`opinions.len() must be non-negative, got
-2`), and so is a null pointer with a positive length (`a non-empty slice at a null pointer`). A null pointer with
length 0 is the empty slice. Neither can happen in Rust, so no golden row has one; `tests/opinion.tcyr` and
`tests/inequality.tcyr` check both. A `Vec` result whose length is known goes to the caller's buffer (row 3):
`lorenz_curve` writes n + 1 points, flat as x0, y0, x1, y1, …, into `out` of `cap` points and refuses with
`SNG_ERR_BUFFER_TOO_SMALL` when `cap` < n + 1, after the incomes are validated, as 1.1.0 allocates after validating.

**Amended 2026-12-02 (M2b part 2): rows 2, 3, 7 and 11 in `game_theory`.**
- **Row 7, the strategies.** A strategy is `fn(opponent_last, ctx): move`, with `opponent_last` first, unlike probe 6's
  order. Then the context can default to 0, and `sng_tit_for_tat`, `sng_always_cooperate` and `sng_always_defect`
  can be called as 1.1.0's plain functions (`sng_tit_for_tat(SNG_STRATEGY_DEFECT)`) and passed by pointer to the
  game. `sng_iterated_prisoners_dilemma(strategy1, ctx1, strategy2, ctx2, rounds)` returns `(code, score1, score2)`.
  It refuses what Rust's types rule out, with `SNG_ERR_COMPUTATION_ERROR` and `(0.0, 0.0)`:
  - a negative `rounds` (row 5's form 9);
  - a null strategy;
  - a move that is no strategy.
  Each Rust call takes fresh closures, so a stateful strategy's context must be fresh for each game. The golden rows
  check the wiring with stateful test strategies (grim trigger, Pavlov, cycled patterns) that both Python models and
  the harness implement. Every round's moves are compared (class T).
- **Row 2.** `SNG_STRATEGY_NONE` is −1, outside the append-only `SngStrategy` values.
- **Row 3, the equilibria.** `sng_find_nash_equilibria(m, out, cap)` writes into the caller's array of
  `SngNashEquilibrium` and returns Ok(count). `SNG_NASH_MAX` (4) always suffices. More equilibria than `cap` is
  `SNG_ERR_BUFFER_TOO_SMALL`, with nothing written.
- **Row 11, the fields.** `PayoffMatrix.payoffs[i][j]` is `a<i><j>` (player 1's payoff) and `b<i><j>` (player 2's),
  row-major: `a00, b00, a01, b01, a10, b10, a11, b11`. `NashEquilibrium.payoffs` is `payoff1` and `payoff2`.
  `sng_payoff_matrix_new` and `sng_prisoners_dilemma` can fail only for a null `out`, as `sng_sir_state_new` can, so
  they aren't `#must_use`. `sng_nash_equilibrium_new` also refuses a player that is no strategy, which Rust's type
  rules out.

**Amended 2026-12-02 (M2's milestone-end review): null pointers.** A public function refuses a null pointer it would
write through or read, with `SNG_ERR_COMPUTATION_ERROR`, never a crash. The review found three that didn't:
- `sng_sir_step`'s and `sng_sir_state_new`'s state (`sng_sir_state_new` gains the trailing `err`);
- `sng_error_message`'s record, and its buffer when it has room.

Since a null record has nowhere to say why, `sng_error_message` returns the code alone. Rust can pass none of these,
so no golden row has one; `tests/population.tcyr` and `tests/error.tcyr` check them.


**Amended 2026-12-03 (M3a): `SocialNetwork`, a usize's bits, and the distribution's length.**
- **Row 4, the first handle type.** `SocialNetwork` is `SngSocialNetwork { node_count; edges: SngAdjacency }`: 24
  bytes in the caller's storage, its lists owned by the counted allocator. `sng_network_new(&net, n)` fills it and
  `sng_network_drop` frees it. `sng_network_clone` is the derived `Clone`, and `sng_network_eq` is row 12's
  `PartialEq`. The methods are `sng_network_*`, P6's own example. 1.1.0's two fields are public:
  - `node_count` is a field here too;
  - Cyrius can't take `edges`'s address, so `sng_network_edges(&net)` gives it. It is an `SngAdjacency`, read with
    `sng_adjacency_nodes`, `_len` and `_entry`, and extended with `sng_adjacency_push`, which appends anything, as
    `Vec::push` does.

  So a network can be malformed by hand as 1.1.0's can, and each function re-checks it as 1.1.0's do. The adjacency's
  own record is the `Vec`'s internals and not for editing. A constructor or reader overwrites its `out` without
  dropping it.
- **Row 5, node indices and counts.** A usize is an i64 carrying its bits. Where 1.1.0 compares or prints a node index
  or a node count, the port does so unsigned: error forms 4, 5 and the new 10, and the JSON usize writer. So −1 is
  usize::MAX, out of bounds for every network, and is refused with 1.1.0's own message for usize::MAX; `a.max(b)` names
  the larger as usizes. The golden rows carry such indices and counts as their bits.
  - Allocating 2⁶³ or more lists (`sng_network_new`, `sng_adjacency_new`) is `SNG_ERR_OUT_OF_MEMORY`, where Rust's
    `vec!` panics on capacity overflow (row 6).
  - The JSON reader still refuses a usize of 2⁶³ or more. So a network document holding one, as a node count or a
    neighbour, is `SNG_ERR_DESERIALIZE` here, where 1.1.0 reads it and its `validate()` refuses it. The harness
    accepts those rows (4 documents) by this row.
- **Row 3, `degree_distribution`.** Its length, the longest list's plus one, isn't known before the call, but one pass
  over the lists finds it. So the result goes to the caller's buffer `(out, cap)`, with `SNG_ERR_BUFFER_TOO_SMALL` for
  a short one, and a null `out` asks for the length alone. A handle would allocate where nothing needs to.
- **Row 15, the network's reader.** `SocialNetwork` validates on read, inside serde's `Deserialize`, so the
  validation's error wins over text after the document, as Opinion's does. bayan parses a whole text, so the reader
  first finds where the leading object or array ends by its brackets (strings skipped, with their escapes). It reads
  that prefix, validates, then checks the rest. A weight is any JSON number in f64's range, so a document can't carry
  a weight that isn't finite: on read, validation refuses shape mismatches and neighbours out of bounds.
- **Null pointers (M2's review).** The infallible functions have no code to return, so they read a null network as
  the empty one:
  - `average_degree`, `density`: 0.0;
  - `edge_count`: 0;
  - `eq`: not equal;
  - `edges`: 0;
  - `drop`: nothing.

  Every fallible one refuses it with `SNG_ERR_COMPUTATION_ERROR`. `sng_network_clone` also refuses cloning a network
  into its own storage.

**Amended 2026-12-03 (M3b): the seeded generators.** `sng_watts_strogatz_with_seed(out, n, k, beta, seed)`,
`sng_barabasi_albert_with_seed(out, n, m, seed)` and the unseeded forms, which use seed 42, fill the caller's network
(row 4) and return a code; on any failure `out` is the empty network. They draw from the `Lcg` in 1.1.0's order, so
every seed gives 1.1.0's network, list by list and entry by entry. That includes 1.1.0's three recorded
Barabási-Albert fingerprints, which `gen.py` reads from the test text and checks its model against. Their sizes are
usizes (row 5):
- `n < 4`, `k ≥ n` and `m ≥ n` compare unsigned;
- 2⁶³ nodes or more is 1.1.0's `cannot allocate {n} elements` (`try_filled_vec`), printed as the usize;
- the stub count is checked as Rust's `checked_mul` is, through `mulh64`, the unsigned high word, the same on
  x86_64 and aarch64.

Where Rust aborts (a list's growth, the targets' `Vec::with_capacity`), the code is `SNG_ERR_OUT_OF_MEMORY`. The stub
list and the targets are scratch from the pool, given back on every path.

**Amended 2026-12-03 (M3c part 1): `shortest_path`'s `Option<Vec<usize>>`.** A found path holds at least one node,
the source, so the length carries 1.1.0's `None`:
- `sng_shortest_path(net, source, target, out, cap)` returns Ok(the path's length) with the nodes in `out`, or Ok(0)
  for `None` (rows 2 and 3);
- a null `out` asks for the length alone, as `degree_distribution`'s does;
- a shorter `cap` is `SNG_ERR_BUFFER_TOO_SMALL`, with nothing written.

The path is the first shortest one in each list's insertion order (P8). `clustering_coefficient`,
`average_clustering_coefficient` and `average_path_length` return their f64 in the value-form `Result`. All four
refuse what 1.1.0 refuses, in its order:
- a node out of bounds, as a usize;
- a shape mismatch;
- a neighbour out of bounds, where 1.1.0 reads it: the node's own list for one coefficient, every list for the
  average, and a search only when it reaches the list.

Where Rust's `vec!` aborts, the scratch refuses with `SNG_ERR_OUT_OF_MEMORY`. 1.1.0's `u128` path-length sums are two
words with an unsigned carry, converted by `_sng_u128_f64` (ledger L6).

**Amended 2026-12-03 (M3c part 2): `betweenness_centrality`.** `sng_betweenness_centrality(net, node)` returns the
f64 in the value-form `Result`. It refuses as 1.1.0 does:
- a node out of bounds, as a usize;
- a shape mismatch;
- nothing below 3 nodes (0.0, before any search);
- a neighbour out of bounds that a search reaches: every other node's list is read, since each is a source; the
  node's own only when another node lists it;
- a result that is not finite: past about 2¹⁰²⁴ shortest paths, σ overflows and ∞ · 0 makes the dependencies NaN,
  `betweenness centrality is not finite (overflow), got NaN`.

1.1.0's `Vec<Vec<usize>>` of predecessors is one scratch block, each node's slice as long as its in-bound entries. A
predecessor is a distinct node with an entry for it, so the slices are long enough. Where 1.1.0 aborts allocating
them, the port refuses with `SNG_ERR_OUT_OF_MEMORY`.

**Amended 2026-12-03 (M4a part 1): the voting.**
- **Row 4.** `RankedBallot` and `VoteResult` are records in the caller's storage whose vectors the counted allocator
  owns:
  - `SngRankedBallot { ranking; len }`;
  - `SngVoteResult { winner; scores; count }`.

  `_new` copies the caller's words in (a ballot is checked only when it is counted, as in 1.1.0), and `_drop`,
  `_clone` and `_eq` are the derives. `plurality_vote` and `borda_count` fill a `SngVoteResult`, its scores allocated
  as 1.1.0's `try_filled_vec` allocates them, so a size no machine can grant is 1.1.0's `cannot allocate {n}
  elements`. A list of ballots, 1.1.0's `&[RankedBallot]`, is a pointer to records and a count (row 5's slice).
- **Row 2.** A winner is a candidate's index, or `SNG_NO_WINNER` (−1) for 1.1.0's `None`: a tie, or no Condorcet
  winner. `condorcet_winner` returns it in the value-form `Result`. −1 is also usize::MAX's bits, so
  `VoteResult::new(Some(usize::MAX), …)` can't be written. No vote can produce it, since that many candidates' scores
  can't be allocated, and the JSON reader refuses a usize of 2⁶³ or more anyway.
- **`&[bool]`.** `majority_rule`'s votes are words, yes when not 0.
- **Messages.** collective.rs's messages with usizes (`vote index {v} out of bounds for {n} candidates`, `ballot
  length {len} != candidate_count {n}`, `candidate index {c} out of bounds for {n} candidates`, `duplicate candidate
  index {c} in ballot`) are error form 11: a template whose `{}`s take the record's two usizes, printed unsigned. Later
  modules' messages with usizes use the same form.

**Amended 2026-12-03 (M4a part 2): the wisdom of crowds and the jury theorem.**
- **Enums.** `AggregationMethod` is `SngAggregationMethod`: `SNG_AGGREGATION_METHOD_MEAN` (0), `_MEDIAN` (1) and
  `_TRIMMED_MEAN` (2), append-only, with `SNG_AGGREGATION_METHOD_COUNT`, `sng_aggregation_method_name` and its serde
  JSON, as `Strategy` (M2b part 2). A word that is none of them can't be a Rust value, so `wisdom_of_crowds` refuses
  it first, before the slice (`sng_wisdom_of_crowds needs an aggregation method`), as it does a null pointer.
- **Row 9** stands: the trimmed mean sums the kept estimates in ascending total order. The port sorts only the ranks
  it keeps, so the dropped ones are partitioned off and never sorted.
- **Row 10.** The even median's other middle value is 1.1.0's `fold(f64::NEG_INFINITY, f64::max)` over the lower
  half. Over finite estimates that is the greatest by total order, +0 above −0 as the row's `maximum` gives, so the
  port takes the lower half's greatest total-order key. The bits are the same.
- **Row 5.** `jury_theorem`'s `jury_size` is a usize's bits, compared and printed unsigned. Its n + 1 log-factorials,
  1.1.0's `try_reserve_exact(n.saturating_add(1))`, are pool scratch. They are refused as 1.1.0 refuses them, with
  `jury_size {n} is too large` (error form 11): at once when (n + 1) · 8 passes isize::MAX, and otherwise when the
  pool can't have them.

**Amended 2026-12-03 (M4b part 1): the public goods game and the auctions.**
- **Plain structs.** `PublicGoodsGame { player_count, multiplier, endowment }` and `AuctionResult { winner, price }`
  hold no vector. Each is a struct in the caller's storage, filled by `_new` (the game's checks, in 1.1.0's order) and
  written as serde JSON; plain structs are compared field by field (row 12). A function takes a game by pointer and
  runs its `validate()` first, as 1.1.0 does, so a game whose fields were edited is refused.
- **Row 4.** `PublicGoodsOutcome` is `SngPublicGoodsOutcome { payoffs, count, total_contribution }`, its payoffs owned
  by the counted allocator, as `VoteResult`'s scores are. `public_goods_round` fills one.
- **Row 3.** `free_rider_equilibrium` and `social_optimum` return 1.1.0's `Vec<f64>` into a caller buffer `(out, cap)`
  as Ok(player_count). A null out asks for the length alone, as `degree_distribution`'s does. 1.1.0 builds the vector
  with `try_filled_vec`, so a count whose words pass isize::MAX is refused first, with its `cannot allocate {n}
  elements`. A shorter cap is `SNG_ERR_BUFFER_TOO_SMALL`, with nothing written.
- **Enums.** `AuctionType` is `SNG_AUCTION_TYPE_FIRST_PRICE` (0) and `_SECOND_PRICE` (1), append-only, with
  `SNG_AUCTION_TYPE_COUNT`. A word that is neither is refused first, as a null pointer is.
- **Messages.** `contributions[{i}] = {c} exceeds endowment {e}` holds two f64s, so error form 12 is a typed
  template: `{u}` takes the record's usize, `{f}` and `{g}` its two f64s, each in Rust's Display. Later modules'
  messages with f64s use it too.
- **Row 15.** `PublicGoodsGame`'s reader runs `new`'s checks on what serde's derive reads, and refuses with their code
  and message before it looks at the trailing text, as the network's does.

**Amended 2026-12-03 (M4b part 2): the commons, the discount and the folk theorem.**
- **Plain structs.** `TragedyOfCommons { player_count, resource_capacity, extraction_cost }` is a struct in the
  caller's storage, as `PublicGoodsGame` is: `_new` with 1.1.0's checks in order, `_validate` for an edited one, and
  its validating serde JSON (row 15).
- **Row 3.** `tragedy_of_commons_round` returns its `Vec<f64>` of payoffs into a caller buffer `(out, cap)` as Ok(n),
  a null out asking for the length. It writes out only on success. 1.1.0 refuses the first payoff `eᵢ · margin`
  that overflows, so the port tests the greatest extraction's product before writing anything. Rounding is monotone,
  so that product overflows exactly when any does, and every overflowing product is the same ±inf, so the message
  is the same. The two equilibria fill a caller buffer as the public goods game's do, after the same
  `try_filled_vec` check.
- **Row 5.** `repeated_game_discount`'s rounds are a usize's bits. Only rounds of 1 to i32::MAX take the `powi`
  branch, as `i32::try_from` decides. Rounds of 2⁶³ or more take the `exp_m1` branch, as Rust's larger values do.
- **Row 8.** `powi(δ, n)` is the correctly rounded `pow`, as the row says. The port computes it first, as 1.1.0 does,
  so the branch test sees the same power.
- **`Result<bool>`.** `folk_theorem_threshold` returns Ok(1) or Ok(0) in the value-form Result, as `majority_rule`
  does.
- **Messages.** `discount_factor must be in [0, 1], got {…}` and `discount must be in [0, 1], got {…}` are error
  form 12, the f64 in Rust's Display.

**Amended 2026-12-03 (M5a part 1): the coalition game, the Shapley value and the core.**
- **Row 4.** `CoalitionGame { player_count, values: Vec<f64> }` is `SngCoalitionGame { player_count; values; count }`,
  and `ShapleyValues` is `SngShapleyValues { values; count }`. Each is a record whose vector the counted allocator
  owns. `_new` copies the caller's f64s in, after 1.1.0's checks for the game: at most 20 players, 2^player_count
  values, each finite. `shapley_value` fills a `SngShapleyValues`.
- **Edited games.** 1.1.0's analyses run only its O(1) `check_shape`, not the finite check, so the port's do the same.
  A record whose count or player count was edited is refused before it is read past its values. One whose values
  were edited to NaN flows through, as in 1.1.0.
- **Enums and `Result<StabilityStatus>`.** `StabilityStatus` is `SNG_STABILITY_STATUS_STABLE` (0) and `_UNSTABLE` (1),
  append-only. `is_core_stable` returns it in the value-form Result.
- **Row 5.** The player count, `coalition_value`'s members and the lengths are usizes' bits, compared and printed
  unsigned (`player index 18446744073709551615 out of bounds for 3 players`).
- **Scratch.** `is_core_stable`'s 2ⁿ coalition sums, 1.1.0's infallible `vec!`, are pool scratch, refused as
  `SNG_ERR_OUT_OF_MEMORY`. A 20-player check needs 8 MiB.
- **Messages.** `values length {} != 2^{} = {}` holds three usizes, so error form 12 gains `{v}` and `{w}`: the record's
  value and requirement fields read as usizes.

**Amended 2026-12-03 (M5a part 2): the coalition structure.**
- **Row 4.** `CoalitionStructure { coalitions: Vec<Vec<usize>> }` is `SngCoalitionStructure { block; count; total }`.
  1.1.0 gives it no method that changes it (merge and split return new ones), so it is one block from the counted
  allocator: a table of `count` (start, length) word pairs, then the `total` members, the starts counting from the
  first member. A clone is one copy and a drop one free.
- **Construction and access.** `sng_coalition_structure_new(out, members, lens, n)` takes 1.1.0's nested vector as
  flat members and n lengths. A negative length or count is refused (row 5). `sng_coalition_structure_coalition(s,
  k, &len)` returns coalition k's members, owned by s, and `sng_coalition_structure_len(s)` the count.
- **Row 5.** `merge_coalitions`' and `split_coalition`'s indices and split point are usizes' bits, compared unsigned,
  so −1 is out of bounds as usize::MAX is. Members are any words, printed unsigned in the JSON.

**Amended 2026-12-03 (M5b part 1): trust.**
- **Row 4.** `TrustNetwork { agent_count, relations: Vec<Vec<(usize, f64)>> }` is `SngTrustNetwork { agent_count;
  relations: SngAdjacency }`, the network's own layout (ADR-008): one list of (target, level) per agent, in insertion
  order, directed. `sng_trust_network_relations(net)` hands out the adjacency for 1.1.0's public `relations`, as
  `sng_network_edges` does. `TrustRelation` and `ReputationScore` own nothing, so each is a plain struct filled by its
  constructor.
- **Row 2.** `get_trust`'s `Result<Option<f64>>` is Ok(1) with the level at an out-pointer, or Ok(0) for `None`, with
  nothing written.
- **Row 5.** Agents, the agent count and targets are usizes' bits, compared and printed unsigned: `agent index {} out
  of bounds for {} agents` names the larger agent as a usize. A document holding one of 2⁶³ or more is refused as
  serde_json's error. 1.1.0 reads a relation's or a score's (it checks no agent) and refuses a network's for its
  shape or its target; row 5 accepts the port's refusal (4 rows).
- **Row 6.** `TrustNetwork::new(n)` returns `SNG_ERR_OUT_OF_MEMORY` where 1.1.0 panics, and `add_trust` does when a
  list can't grow.
- **Shape.** `add_trust` sets an existing relation in place (1.1.0's fix of 1.0's duplicate). `reputation_aggregate`
  runs no shape check, as in 1.1.0: every list the network holds is read.

**Amended 2026-12-03 (M5b part 2): trust propagation.**
- **Row 5.** `max_hops` is a usize's bits. Only 0 is refused, and any other word runs until the frontier empties,
  2⁶⁴ − 1 hops included. A relation's target out of range that the search reaches is refused as `agent index {} out of
  bounds for {} agents`, the target printed unsigned.
- **Row 6.** The search's scratch (10n words, ADR-008 amended) is one pool claim. Where 1.1.0's `vec!` would panic,
  the port returns `SNG_ERR_OUT_OF_MEMORY`.

**Amended 2026-12-03 (M6 part 1): contagion's types and steps.**
- **Adjacency.** contagion.rs's `&[Vec<(usize, f64)>]` is an `SngAdjacency`, a network's `edges` or one built with
  `sng_adjacency_*`, a neighbour a usize's bits. A neighbour out of range is refused as `InvalidNetwork` (`neighbor
  index {} out of bounds for {} agents`, unsigned) when its agent's turn comes.
- **Row 3.** `hatfield_contagion_step` and `mood_propagation` return a `Vec` of n results; the port writes them into the
  caller's buffer of cap entries and returns Ok(n). A null out or a cap below n is `SNG_ERR_BUFFER_TOO_SMALL`, after
  1.1.0's up-front checks and before anything is written. A later agent's refusal (a neighbour out of range, a weight
  that is not finite, an overflow) leaves the earlier agents written, as `sir_trajectory` does; 1.1.0 returns no
  vector. An out overlapping the input is refused (ADR-008: an output is never its own input).
- **Row 4.** `EmotionalState`, `SisState` and `HatfieldConfig` hold no vector: plain structs in the caller's storage,
  filled by validated constructors, compared field by field. A slice of states is n `SngEmotionalState`s.

**Amended 2026-12-03 (M6 part 2): the epidemic threshold.**
- **Row 6.** `contagion_threshold`'s two n-vectors (1.1.0's `vec!`s, which panic when allocation fails) are one pool
  claim of 2n words. Where the claim can't be had, the port returns `SNG_ERR_OUT_OF_MEMORY`. 1.1.0's `mem::swap(v,
  w)` swaps their pointers.
- **Kinds.** The refusals keep 1.1.0's variants: `empty network` and a weight are ComputationError, a neighbour out of
  range InvalidNetwork, and the iteration's failures (a zero spectral radius, row sums or an iteration that overflow,
  no convergence after 1,000 steps) SimulationFailed.

**Amended 2026-12-03 (2.0.1's P(-1) review): rows 2, 3 and 14.**
- **Row 2.** `VoteResult.winner` is an `Option<usize>`, and serde's derive reads a missing `Option` field as None
  (`missing_field`, whose `deserialize_option` calls `visit_none`). 2.0.0 refused `{"scores":[…]}` as a missing field,
  and both Python models shared the mistake. It now reads as no winner (`SNG_NO_WINNER`). It is 1.1.0's only `Option`
  field in a type with `Deserialize` (ADR-007's 2.0.1 amendment).
- **Row 3.** A negative cap holds nothing. Where the result is empty, `find_nash_equilibria` (no pure equilibrium) and
  `degree_distribution` (no lists) still compare it with the count and refuse it as `SNG_ERR_BUFFER_TOO_SMALL`;
  `shortest_path` (no path) and the contagion steps (no agents) return Ok(0) before they look at the buffer. Every
  other function with a cap has at least one result to write. A buffer laid over a network's table of lists is refused
  as `SNG_ERR_COMPUTATION_ERROR` by `degree_distribution` and `shortest_path`, as the contagion steps refuse one over
  their adjacency's (ADR-008's 2.0.1 amendment).
- **Row 14.** Unchanged in what it accepts. The refusal of nesting past 128 containers is now the pre-pass's own, so
  it no longer depends on bayan's writable `_JP_MAX_DEPTH`. The parity harness counts a document's depth itself to
  accept those rows.
