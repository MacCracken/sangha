# scripts/oracle — sangha's reference: golden rows and their checks

The reference is **accuracy** (ADR-004). Every golden value is its function evaluated in binary64, in the operation
order of sangha 1.1.0's source, with every primitive correctly rounded (MPFR). It is never an implementation's printed
bits. `rust-old/` is the **functional spec**: these tools read its source as text and run no Rust. There is no cargo
step, crate or binary anywhere in the tooling. The parity harness (`tests/parity.tcyr`, from M0 step 7) replays every
row against the Cyrius port, the second implementation.

```sh
python3 -I -B scripts/oracle/gen.py --write .     # write tests/golden/*.tsv and modules.txt
python3 -I -B scripts/oracle/gen.py --check .     # regenerate in memory; every file byte-identical
python3 -I -B scripts/oracle/validate.py .        # every golden row against an independent model
python3 -I -B scripts/oracle/exact.py . --check   # the accuracy report (docs/development/accuracy-report.md)
python3 -I -B scripts/oracle/mpfr.py              # the MPFR binding's self-checks
python3 -I -B scripts/oracle/crmath_tables.py     # ganita's 32 tables and scalars that sangha reads, against MPFR
python3 -I -B scripts/oracle/cr_verify.py --quick # ganita's five primitives against MPFR (needs cyrius)
```

Needs Python 3 (standard library only) and MPFR (`libmpfr.so.6`; `apt install libmpfr6`), called through ctypes.
Always run with `-I -B`: `-I` keeps the working directory off the import path, and `-B` writes no `__pycache__`.

## Files

- **`golden.py`** — the format-1 codec and writer: tokens, Rust's `{:?}` text for the notes, the header. It is
  rasayan 2.0.1's, with sangha's names. The format is unchanged, so the harness copied at M0 step 7 reads it as is.
- **`mpfr.py`** — the correctly rounded primitives: `exp`, `ln` (`log`), `exp_m1` (`expm1`), `ln_1p` (`log1p`),
  `powi` (ADR-006: the correctly rounded `pow`). MPFR at 53 bits with binary64's exponent range and `subnormalize`.
- **`rustsrc.py`** — gen.py's reader of `rust-old/src`: the library part of each file with comments removed, every
  `const` item, and a constant evaluator for exactly the forms sangha uses. Anything else stops the generator.
- **`gen.py`** — the generator: each module's input vectors and their accurate outputs. `--check` compares bytes.
- **`validate.py`** — an independent model of every row: its own token reader, its own reader of the Rust source
  (brace-depth scoping, Python's `ast`, its own regexes for the literal sites), its own MPFR binding, its own
  statement of Rust's f64 semantics and of the `Lcg`. It shares no code with gen.py. Two readings agreeing at 0 ulp
  is the proof (ADR-004). It also reads `src/constants.cyr` back under its own name table, and fails if a `.cr.tsv`
  correction file exists.

- **`exact.py`** — the accuracy report: every float output of the corpus against the exact answer of its function's
  definition (exact rationals, or MPFR at 256 bits with its own binding and the widest exponent range), in ulps of the
  exact value. It writes `docs/development/accuracy-report.md`; `--check` fails when that is stale or a float
  function has no model, never on a distance. `--golden DIR` measures another copy and prints (the self-test).
- **`crmath_tables.py`** — recomputes every table and scalar that ganita's correctly rounded `exp`, `expm1`, `ln`,
  `log1p` and `pow` read (`lib/ganita.cyr`, the pinned toolchain's copy; ADR-006) from MPFR at 400 bits and exact
  rationals, with rasayan's generator and its assertions, and compares each word. It finds what the five read by
  following their calls, so an item it can't recompute fails. `--data FILE` checks another copy (the self-test).
- **`cr_verify.py`** — the dense sweep: builds a Cyrius driver on x86_64, aarch64 (qemu) and PE (wine), calls
  `exp`, `expm1`, `ln`, `log1p` and `pow` (each whole, fast path and accurate path) on about 1.3 million seeded
  arguments each, and compares every result with MPFR bit for bit and every target with the first. rasayan's
  families, pramana's for log1p, sangha's call sites and every class-C golden argument. `--quick` takes a fixed tenth;
  `--tamper <f>` must fail.

gen.py also writes **`src/constants.cyr`** (port plan §4 step 6): every constant row's value under its Cyrius name,
f64s as positional decimals. And (M4's milestone-end review) **`src/collective_data.cyr`**: `jury_theorem`'s running
log-factorials 0 … 1024, Σ ln i from +0 in 1.1.0's order with MPFR's correctly rounded ln, as hex words; validate.py
recomputes every word through its own binding.
And (M7) **`docs/examples/basic.expected`**: `examples/basic.rs`'s output, the same calls on gen.py's models, each
value in Rust's format (`{:.p}` half to even on the exact value, `{:?}` with its ".0"), every modelled line of the
example pinned to its text; the gates run `docs/examples/basic.cyr` and compare its output byte for byte.

## Format 1

One row per call:

```
fn <TAB> class <TAB> inputs <TAB> outputs <TAB> note
```

`inputs` and `outputs` are space-separated typed tokens (`-` when empty). `note` is a human-readable rendering of the
same call for review; the harness ignores it. Each file starts with five header lines: the module, the reference
statement (with the MPFR version), the regenerate command, the column names, and the row count.

| Token | Meaning |
|---|---|
| `f:<16 hex>` | an f64's IEEE-754 bits, lowercase |
| `i:<decimal>` | an integer; a boolean is 0 / 1; a u64 is the decimal of its i64 bit pattern (`usize::MAX` is `i:-1`) |
| `e:<Enum>.<Variant>` | an enum variant by name |
| `s:<pct>` | percent-encoded UTF-8 (every byte outside printable ASCII, and `%`) |
| `n:` | `None` |
| `E:<Variant>` | `Err(SanghaError::<Variant>)` |
| `v:<len>` | a sequence; its elements' tokens follow |

| Class | Rule (port plan §5.2) |
|---|---|
| A | bit-identical; equal integers, codes and bytes; a NaN matches any NaN |
| B | ≤ 2 ulp, expected 0 (`+ − × ÷ √` only) |
| C | 0 ulp against the accurate value (correctly rounded primitives on both sides) |
| D | relative ≤ 1e-12, only where an ADR names a path that can't be transcribed (none planned) |
| T | a trajectory: the full state at every frame, bit for bit |

A zero must carry the reference's sign in every class.

## Modules

| Module | Rows | What |
|---|---|---|
| `constants` | 18 | every `const` item of `rust-old/src` (8 `const` rows) and the inline literals the port needs by name (10 `literal` rows, each read from a pinned snippet), class A. Two completeness proofs: every `const` item and every exponent-notation float literal of the library code has a row, in gen.py and again in validate.py |
| `error` | 1,611 | error.rs's validators over special and seeded values (each a code and 1.1.0's message), `finite_result`, `node_out_of_bounds`, `allocation_failed` and `SanghaError`'s Display, class A (M1 part 1); the last two at usizes past 2⁶³ too, their tokens the i64 with the usize's bits (M3a) |
| `lcg` | 262 | the `Lcg` of `src/math.rs` (P10): 40 seeds × 256 raw words, 40 × 32 `next_f64`, 16 seeds × 11 moduli × 32 `next_index`, and FNV-1a digests of 10⁶ words for 6 seeds. A u64 word is an `i:` token of its i64 bits |
| `math` | 24,640 | `exp`, `ln`, `exp_m1`, `ln_1p`, `powi` (class C) at special values, sangha's argument ranges (the jury's log-factorials and terms, conformity's `exp(−0.5 n)`, the discount's `expm1(n · log1p(δ − 1))`, δⁿ on both sides of 0.5) and seeded grids; `sqrt`, `abs`, `max`, `min`, `clamp`, `total_cmp` (A); `midpoint` and the −0.0-seeded `sum` (B); math.rs's own `clamp01` (A, 45 rows) and `mean` (B, 77, the overflow branch included), each read from a pinned snippet (M1 part 2a) |
| `json` | 11,301 | serde_json 1.0.154's text (ADR-007), class A. Writes (M1 part 3a): `json::f64` over special values, every decimal exponent and its neighbours, powers of two and seeded bits (5,369); `json::usize` (50); `json::str`, every ASCII character and escapes, UTF-8 and long texts (150); `SanghaError::to_json`, every variant with 20 payloads, its derive line pinned and error.rs free of `#[serde]` (80). validate.py's f64 model finds the shortest digits with exact decimals, and its string model is Python's `json.dumps`. Reads (M1 part 3b), each the value or `E:Deserialize`: `json::read_f64`, every written text read back and the number grammar's edges (5,466); `json::read_usize` (71: Rust's 2⁶³ … 2⁶⁴ − 1 are ADR-005 row 5's accepted divergence); `SanghaError::from_json` (115). gen.py reads with Python's json module and hooks for serde_json's differences, validate.py with a strict parser of serde_json's grammar written by hand |
| `population` | 2,597 | src/population.rs (M2a part 1): `logistic_growth`, `logistic_growth_step`, `sir_step`, `r_naught`, `herd_immunity_threshold` (B), each argument over the special values with the others typical, seeded grids and the overflow edges, each failure its code and 1.1.0's message; `sir_trajectory` (T: 50 whole trajectories, up to 500 frames, every state compared); `SirState::new`, its JSON written and read (A: the map and sequence forms, refusals, and the ignored-member cases of ADR-005 row 14, which Rust reads and sangha refuses). Each function's snippets are pinned in gen.py; validate.py states the formulas separately |
| `influence` | 2,323 | src/influence.rs (M2a part 2): `conformity_threshold` (A, its boolean; the conviction at the pressure term and either side for sizes 0 … 100: the strict `>`; the boolean barely sees the exp's last bit, since once e^(−0.5n) < 0.5 the subtraction absorbs it), `social_proof_weight` and `bass_diffusion` (B, with 1.1.0's InvalidPopulation messages) |
| `group` | 1,200 | src/group.rs (M2a part 2): `social_loafing` (C, its ln), `groupthink_risk` and `collective_intelligence` (B, the clamps), and TuckmanStage's JSON (A), its variants read from the source |
| `opinion` | 2,269 | src/opinion.rs (M2b part 1): `deffuant_interaction` (B: each argument over the special values, the strict `<` at the threshold and either side, mu's range and its message, overflowing differences), `echo_chamber_index` (B) and `has_consensus` (A, its boolean: slices at epsilon's boundary, and wide values that send math.rs's mean to its fallback), over the same slices; `Opinion::new` and its JSON (A), read in serde_json's order: the number by its `parse_number` grammar, then `validate_unit` (a range refusal is ComputationError with its message), then the trailing text. gen.py transcribes `parse_number`; validate.py uses a regex and the byte after the match |
| `inequality` | 844 | src/inequality.rs (M2b part 1): `gini_coefficient` and `lorenz_curve` (B, every point), over 1.1.0's test inputs, the scale extremes (1e-300, 1e-20, 1e300, `f64::MAX`), signed zeros, n copies of 0.1, special values, seeded slices to 2,000 incomes and the benchmark's input; validate.py sorts by value with −0 first, its own form of total order |
| `game_theory` | 2,477 | src/game_theory.rs (M2b part 2), class A: Strategy's JSON (its variants read from the source), `PayoffMatrix::new`, `prisoners_dilemma` (the pinned literal), `find_nash_equilibria` (`v:count`, then each equilibrium's players and payoffs; 1.1.0's games, each payoff at the special values, signed-zero and NaN ties, 460 seeded games), PayoffMatrix's and NashEquilibrium's JSON written and read (tuples and fixed arrays exactly); class T: `iterated_prisoners_dilemma` between 1.1.0's three strategies and stateful test strategies (grim trigger, Pavlov, cycled patterns), both scores and every round's moves (`2·move1 + move2`). validate.py plays Pavlov as win-stay, lose-shift on the payoffs, gen.py as "cooperate when both moves matched" |
| `network` | 3,892 | src/network.rs (M3a, M3b, M3c), class A, B where named: `SocialNetwork::new`, the methods `validate`, `edge_count`, `average_degree` (B), `degree` (a `v:` list of nodes, one result each) and `add_edge` (the result, then the whole network after), `density` (B), `degree_distribution`, the derived `PartialEq`, the JSON written and read (serde's derive of `Raw`, then `validate()`, then the trailing text), and `new` with an `add_edge` sequence, every result kept (`SocialNetwork::add_edge*`, bhava's shape among them). A network is `i:node_count v:lists`, each list `v:len` and its `i:neighbour f:weight` entries. Over 1.1.0's tests' networks, complete graphs, stars, paths, rings, self-loops, parallel edges, weights at the special values, 14 malformed by hand (shape, bounds, weights, usizes past 2⁶³), 120 seeded and 77 documents. gen.py ends a document's value with Python's `raw_decode`, validate.py with its own parser. M3b adds the seeded generators, drawn as 1.1.0 draws from the `Lcg`: `watts_strogatz_with_seed`, `barabasi_albert_with_seed` and the unseeded forms, as whole networks to 30 nodes (the lattice shapes, saturated ones among them, at rewiring probabilities from 5e-324 to 1, ten seeds) and as `fingerprint(…)` rows (the edge count and 1.1.0's test fingerprint) for 40 networks to 10⁴ nodes; 1.1.0's three recorded Barabási-Albert fingerprints, read from its test text, must come out of gen.py's model; every refusal, sizes to usize::MAX. validate.py has its own `Lcg` stream, generators and fingerprint. M3c part 1 adds `clustering_coefficient` (a `v:` list of nodes), `average_clustering_coefficient`, `shortest_path` (a `v:` list of pairs; each a `v:len` path, `n:` for None, or the refusal) and `average_path_length` (B; `shortest_path` A) on 103 networks and on generated ones (`kind(generator)`, the generator's arguments first) to 10⁴ nodes: hubs either side of 16 and 64 neighbours, one-way links among them, the benchmarks' and tests' networks. gen.py transcribes clustering's two paths; validate.py states clustering as a definition (who asks whom whether a pair is linked) and searches level by level. M3c part 2 adds `betweenness_centrality` (B, a `v:` list of nodes) on the same 103 networks and on six generated ones, the benchmark's WS(50, 4, 0.3) among them; gen.py transcribes Brandes with a queue, validate.py builds the levels and pushes the dependencies back from a stack, every f64 operation in 1.1.0's order |
| `collective` | 1,698 | src/collective.rs (M4a), class A: `plurality_vote` (78 vote lists: 1.1.0's tests', ties of every width, votes out of bounds at each position and as usize::MAX, no votes, no candidates, candidate counts past isize::MAX, seeded), `borda_count` and `condorcet_winner` (100 ballot profiles each: 1.1.0's tests' and the benchmarks', cycles, pairwise ties, ballots too short, out of bounds and repeating at each position, seeded), `majority_rule` (38), `RankedBallot` and `VoteResult` with `new` and their JSON written and read. A ballot list is `v:n`, then each ballot `v:len` and its indices; a result is its winner (`i:`, or `n:` for none), `v:count` and the scores. The messages are pinned from the source. validate.py counts Condorcet's head-to-heads from each ballot's positions rather than a matrix. And (part 2) `wisdom_of_crowds` (B; 714 rows: each `AggregationMethod`, an `e:` token, over 238 crowds: 1.1.0's tests', bhava's calls, the benchmark's, non-finite estimates, signed zeros, overflowing sums, the trim's steps, seeded; the trimmed mean summed ascending, P12a), `jury_theorem` (C, gated at 0 ulp; 593 rows: a grid of p by size to 5,000 jurors, every check's edges, usizes no machine can allocate; MPFR's `ln` and `exp` in 1.1.0's order) and `AggregationMethod`'s JSON (A, 26), its variants read from the source. validate.py takes the even median's lower value from its sort rather than the fold, and builds the log-factorials with `itertools.accumulate` |
| `coordination` | 1,536 | src/coordination.rs (M4b part 1): `PublicGoodsGame` (A: `new` and `validate` over each check's edges and their order, its JSON written and read, the validating reader's refusals before its tails, player counts either side of 2⁶³), `public_goods_round` (B; 135 rounds: 1.1.0's tests' and the benchmark's, each refusal at each place, the excess tolerance's last accepted double and the next, a share that overflows, edited games, seeded), `free_rider_equilibrium` and `social_optimum` (A; MPCR one ulp either side of 1, counts to 1,000 and past isize::MAX's words), `sealed_bid_auction` (A; each `AuctionType`, an `e:` token, over 125 bid lists: ties at every rank, signed zeros, refusals, seeded), `mechanism_efficiency` (B; the clamp's ends, −0, an overflowing ratio), and `PublicGoodsOutcome`, `AuctionType` and `AuctionResult` with their JSON (A). A game is `i:player_count f:multiplier f:endowment`; an outcome `v:n`, the payoffs, then the total; a result `i:winner f:price`. The messages are pinned from the source, the excess one with Rust's Display of both f64s. validate.py reads the tolerance's literals from the source, sums with `itertools.accumulate`, and takes the second price from the other bids. And (part 2) `TragedyOfCommons` (A, as the game; 16 documents read), `tragedy_of_commons_round` (B; 128 rounds: 1.1.0's tests' and its best-response grid, the benchmark's, each refusal, the margin's and a payoff's overflow, signed zeros, seeded), `commons_nash_equilibrium` and `commons_social_optimum` (B; 38 games each), `repeated_game_discount` (C, gated at 0 ulp; 275 calls: each branch's edges, a grid of δ by rounds to 10¹² and past i32::MAX, usize rounds, seeded; MPFR's `powi`, `exp_m1` and `ln_1p` in 1.1.0's order) and `folk_theorem_threshold` (A; 153 calls: the threshold met exactly and missed by an ulp, each check's order, overflowing differences). A commons is `i:player_count f:resource_capacity f:extraction_cost`. validate.py states the discount's branch with its own `pow` |
| `coalition` | 1,632 | src/coalition.rs (M5a part 1): `CoalitionGame` (A: `new` and `validate` over each check's edges and their order, values at the special values, its validating JSON read before its tail, a count of 2⁶³), `shapley_value` (B; 61 games to 11 players: 1.1.0's tests' (the majority, glove, dictator and permutation games), the benchmark's \|S\|², seeded games of every scale and sign, edited games, through which a NaN value flows), `coalition_value` (A; member lists with repeats, out of range, usize::MAX), `is_core_stable` (A, its status an `e:` token; each game's Shapley value and equal split, the tolerance's edge, overflowing magnitudes, refusals, seeded), and `ShapleyValues` and `StabilityStatus` with their JSON (A). A game is `i:player_count v:count` and its values. validate.py walks every s without i in increasing order and folds each coalition's allocation from its highest member down, the order 1.1.0's lowest-member recurrence adds them in. And (part 2) `CoalitionStructure` (A: `new` and its JSON written and read), `merge_coalitions` (A; 681 rows) and `split_coalition` (A; 492 rows) over every index pair and split point of 1.1.0's tests' and seeded structures, out of range as 2⁶³ and usize::MAX. A structure is `v:n`, then each coalition `v:len` and its members. validate.py merges and splits with list comprehensions |
| `trust` | 1,131 | src/trust.rs (M5b part 1): `TrustRelation` (A: `new` over the level's edges and the special values, its JSON written and read, a NaN level written as `null`), `TrustNetwork` (A: `add_trust` sequences from `new(n)`, each result kept, then the network, 30 seeded; `validate`, `get_trust` (a found level or `n:`) and the JSON over 1.1.0's tests' and benchmark's networks, 15 seeded dense ones and 9 edited ones: short, an out-of-range target, levels past [-1, 1] or NaN, a count of 2⁶³), `reputation_aggregate` (B; each network's agents 0, 1, 2, the last, the count, 99 and usize::MAX), `trust_decay` (C, gated at 0 ulp: 1.1.0's tests' and benchmark's calls, each check's edges and order, a 5 × 4 × 4 grid, 60 seeded), `betrayal_impact` (B: 1.1.0's tests' calls, its 21 × 11 grid, each check's edges, signed zeros) and `ReputationScore` with its JSON (A). And (part 2) `trust_propagation` (B; 336 rows: 1.1.0's tests' and benchmarks' networks, the first 40 of its xorshift networks at hops 1 to 4, each check's edges and order, `max_hops` of 2⁶³ and 2⁶⁴ − 1, edited networks (a target out of range reached or not, NaN, infinite and growing levels, a node reached first by NaN), signed zeros, 30 seeded signed networks). A trust network is the network's tokens; a propagation row adds source, target, max_hops and decay. validate.py sets relations through a target-index lookup, sums the reputation in a generator, and runs the propagation over a dict per layer that lists each node once (gen.py keeps 1.1.0's repeated `touched` entries), checking 256 rows against a brute-force walk maximum besides |
| `contagion` | 743 | src/contagion.rs (M6 part 1): `EmotionalState`, `SisState` and `HatfieldConfig` (A: `new` and `validate` over each check's edges and order and the special values in each field, the SIS sum's tolerance either side of 10⁻⁶, their JSON written and read), `hatfield_contagion_step` and `mood_propagation` (B: 1.1.0's tests' and benchmarks' calls, the integration run's steps 0, 1, 50 and 199, each check's order, out-of-range neighbours and non-finite weights at each agent, negative, cancelling, huge and subnormal weights, an overflow before a later refusal, 40 seeded networks each), `sis_step` (B: 1.1.0's tests' and benchmark's calls, each check, the clamp and renormalisation, the empty state, a grid, 40 seeded), `sis_endemic_equilibrium` (B) and `emotional_convergence` (A, its boolean: the strict `<` at epsilon, unchecked NaN valences). And (part 2) `contagion_threshold` (B; 97 rows: 1.1.0's tests' networks and the benchmark's `watts_strogatz(200, 6, 0.1)`, each check's order, the special values as weights, known spectra, directed cycles, periodic matrices and their retry (two that don't converge), nilpotent, overflowing and underflowing matrices, 36 seeded networks; validate.py iterates over a pair of buffers swapped by index). States are `v:n` and each `f:valence f:susceptibility`; an adjacency is `v:lists` and the network's list tokens. validate.py reads the tokens with a cursor and keeps its own sums |
| `sort` | 764 | Rust's slice sorts by total order (M1 part 4), class A: `sort_unstable_by(f64::total_cmp)` (148) and `select_nth_unstable_by(k, f64::total_cmp)` (546, up to four k per array) over special values (NaNs of both signs and several payloads, ±0, ±inf, subnormals), duplicates, the orders that stress an introsort and seeded bits, up to 1,000 elements; `sort_unstable` on usize (70). gen.py orders with its `total_cmp`, validate.py with its own `r_total_cmp`. The harness matches a NaN with any NaN, so tests/sort.tcyr checks the NaNs' order bit for bit |

Seeded grids use rasayan's xorshift64* generator (`gen.Rng`), with the seed recorded beside each use. The `Lcg` under
test never draws a grid.
