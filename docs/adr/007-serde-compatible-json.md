# ADR-007: serde-Compatible JSON

**Status**: Accepted
**Date**: 2026-12-02

## Context

Every sangha 1.1.0 type derives `Serialize` and `Deserialize`, and 10 of them validate on read: `SocialNetwork`,
`TrustNetwork`, `TrustRelation`, `CoalitionGame`, `Opinion`, `EmotionalState`, `SisState`, `HatfieldConfig`,
`PublicGoodsGame` and `TragedyOfCommons`. Each checks its shape in O(1), then runs `validate()`. Consumers save and
exchange networks, game states and simulation states as JSON.

Cyrius 6.7.18 gives three options, none of which fits as-is:
- `#derive(Serialize)` can't express sangha's shapes: it has no u64, no fixed arrays, no tuples, `Option` or
  newtypes, and it skips enum fields. It also has five open bugs.
- bayan's Grisu2 printer round-trips but is not shortest, so its bytes differ from serde_json's.
- `f64_parse_n` drops exponent digits past six.

rasayan's ADR 0004 showed the way out. The vendored fmtf printer matched serde_json and Rust's Display on 330,628
doubles.

## Decision

- **Writers** emit serde_json's exact bytes for serde's derive rules:
  - structs as objects in field order;
  - unit enums as `"Variant"`;
  - `SanghaError` externally tagged (`{"InvalidNetwork":"…"}`, with the message from ADR-005 row 1);
  - `Opinion` as a bare number;
  - tuples and fixed arrays as arrays;
  - `Option::None` as `null`;
  - f64 in Rust's shortest round-trip form with `.0` on integral values, via the vendored **fmtf** (impetus's,
    through rasayan's `scripts/vendor_fmtf.py`, sha256-pinned).
  
  Writers go through `str_builder` after reserving their worst case (a failed grow aborts). Non-finite values are
  written as `null`, as serde_json does.
- **Readers** run on bayan's value tree with serde's derive rules: missing fields refused, unknown fields ignored,
  integers range-checked. Then come 1.1.0's own validation, check order and messages. Non-finite values and `null` in
  place of an f64 are refused.
- **bayan's gaps** (integer `-0`, integers ≥ 2⁶³, a duplicate key in an ignored member, nesting deeper than 128) are
  closed by pramana's text pre-pass. It is a stand-in with an `UPSTREAM` note in the ledger.
- **Golden rows** compare a written document byte for byte (class A). A read compares the decoded value per its class,
  or the refusal code. Where serde_json (without `float_roundtrip`) would misread a number, the row records the
  correctly rounded value (ADR-004).

## Consequences

**Positive**:
- Documents round-trip between sangha 1.1.0 (Rust) and 2.0.0 (Cyrius). bhava and any saved state move across the
  port unchanged.

**Negative**:
- Hand-written codecs for 26 types. The JSON golden rows and the fuzz harness carry the load.

**Neutral**:
- If `#derive` grows the missing shapes upstream, the codecs can be regenerated against the same rows.

## Alternatives considered

- **`#derive(Serialize)` with documents compared as parsed values.** Rejected: it can't express half of sangha's
  types, and the bytes would differ from 1.x's.
- **bayan's printer.** Rejected: not shortest, so the bytes differ from serde_json's on about 5 % of doubles
  (rasayan's count).

## Amendment, 2026-12-02 (M0 part 3c): probe 7

Probe 7 (`port-parity.md` §6) reads every serde type from the Rust text: 20 structs, `Opinion`, 4 unit enums and
`SanghaError`. It writes 1,040 seeded documents from the pieces this ADR names: fmtf's serde_json form, the stdlib's
`str_builder_add_json_str`, integers, `null`, and unit variants as strings. Every document is byte-identical to
serde_json 1.0.154's, and every one reads back exactly through bayan's tree, on x86_64, aarch64 and PE.

The stdlib's escaper is serde_json's, so the codecs use it directly.

bayan's two integer gaps, `-0` read as +0 and integers ≥ 2⁶³ refused, are closed by the text pre-pass this ADR names.
It is cut to what sangha needs: `-0` and any integer of 2⁶³ or more get `.0`, so an f64 reader gets serde_json's value
and a usize reader refuses as ADR-005 row 5 requires. With it, 44 hard number texts read correctly rounded. Ledger row
L7; an addendum is drafted for bayan.


## Amendment, 2026-12-02 (M1 part 3a): the writers

- **Writers append to the caller's `str_builder`** and return `SNG_ERR_NONE` or `SNG_ERR_OUT_OF_MEMORY`. Nothing
  aborts. `str_builder_putc` (under fmtf's printer) and `str_builder_add_json_str` end the process on a failed grow
  and have no non-aborting form. So each piece first makes room with the stdlib's `_sb_grow_a`, which returns −1:
  - 32 bytes before an f64;
  - the exact escaped length before a string.

  This is ledger row L10's stand-in, with a cyrius addendum drafted. Literals, keys and integers go through
  `str_builder_add_a`, which has a non-aborting form. A grow never frees the outgrown buffer, so callers reuse one
  cleared builder.
- **The error document.** `sng_error_to_json` writes a record as 1.1.0's `SanghaError` serializes:
  `{"<Variant>":"<payload>"}`. The payload is the record's message without its Display prefix, which is 1.1.0's
  `String`. It reserves the document's exact length first, so the builder gets the whole document or nothing. A
  record whose kind has no `SanghaError` variant is refused with `SNG_ERR_COMPUTATION_ERROR` and nothing written.
  That covers `SNG_ERR_NONE`, the Cyrius-only codes and any non-code (ADR-005 row 1, amended). So every document
  sangha writes is one 1.1.0 reads.
- **A counted text.** The error record gains form 7: the `index` bytes at `name`, NUL included. A `String` payload can
  hold any byte, which form 6's C string can't. The readers (part 3b) fill it from a decoded document.
- **Golden rows.** A `json` module of 5,649 rows, class A, is serde_json 1.0.154's text:
  - `json::f64` (5,369 rows) over special values, every decimal exponent and its neighbours, and seeded bits;
  - `json::usize` (50 rows);
  - `json::str` (150 rows): every ASCII character, escapes, UTF-8, and texts longer than 1,024 bytes;
  - `SanghaError::to_json` (80 rows): every variant with 20 payloads.

  gen.py's f64 model is probe 7's, built on Python's `repr`. validate.py's is separate: it searches for the shortest
  digits with exact decimal arithmetic. For strings, gen.py uses an explicit escape table and validate.py uses
  Python's `json.dumps`. The two agree on every row, and the port is byte-identical on x86_64, `--bounds`, aarch64
  and PE.
- **Cost.** fmtf's printer is exact, built on Burger and Dybvig's bignum method with no tables. It writes an f64 in
  about 3.0 µs. That is part 3b's re-measurement; part 3a's first reading, 7.1 µs, was taken under heavier load.
  pramana measured serde_json's table-driven zmij at about 20 ns for the same job. The cost is recorded here, not
  changed, because fmtf is impetus's file, vendored by hash.

## Amendment, 2026-12-02 (M1 part 3b): the readers

- **The pre-pass** (`_sng_json_lift`) is probe 7's, extended by what reading untrusted text found. bayan's tree
  differs from serde_json in four ways:
  - it reads `-0` as +0, so the pre-pass rewrites it to `-0.0`;
  - it refuses integers of magnitude 2⁶³ or more, so the pre-pass gives them `.0`. An f64 reader then gets them
    correctly rounded, and a usize reader refuses them;
  - it accepts a raw control byte in a string, which the pre-pass refuses. serde_json refuses it too;
  - its number parser drops exponent digits past six, so the pre-pass rewrites such a number to the same value with
    a small exponent (pramana's `_big_exp`).

  These are ledger rows L7 and L11, with bayan and cyrius addenda drafted. bayan also accepts invalid UTF-8 inside a
  string, so the String reader checks for it, as serde_json does for a string it reads. bayan refuses lone
  surrogates, bad escapes, `NaN`, leading zeros, trailing commas and trailing text, as serde_json does, so the
  pre-pass leaves them to it.
- **The tree** is built in an arena: a bump allocator over a pool claim (ADR-008). The claim starts at 24 times the
  text and doubles while bayan runs out of room. A document long enough to reach `VEC_CAP_MAX`, where bayan's
  `vec_push_a` would end the process, is refused as out of memory before parsing (L4).
- **The readers.**
  - An f64 is any number, correctly rounded; ±∞ refuses, as serde_json's "number out of range".
  - A usize is an integer from 0 to 2⁶³ − 1. Rust reads up to 2⁶⁴ − 1, so the two golden rows at 2⁶³ and 2⁶⁴ − 1 are
    accepted divergences under ADR-005 row 5. A float, `-0` included, refuses, as serde_json's parser makes `-0` a
    float.
  - A String must be UTF-8.
  - A newtype variant is a one-member object; the bare string refuses.

  The struct and unit-variant readers wait for M2's first struct (third-instance rule). They will also need serde's
  answers for duplicate keys and deep nesting inside ignored members, where bayan refuses either way.
- **`sng_error_from_json`** reads the four 1.1.0 variants and refuses the Cyrius-only names. The payload is copied
  into the caller's buffer, and the record gets a counted text (form 7) pointing at it. A short buffer is
  `SNG_ERR_BUFFER_TOO_SMALL`, and the record is left untouched on every failure.
- **Golden rows.** There are 5,652 read rows:
  - `json::read_f64`: 5,466 rows. These are every finite text the writer rows wrote, read back, plus the number
    grammar's edges and malformed forms;
  - `json::read_usize`: 71 rows;
  - `SanghaError::from_json`: 115 rows. These are every written document, plus escaped keys and payloads, surrogate
    pairs, the shapes serde refuses, invalid UTF-8 and raw controls.

  gen.py reads them with Python's json module, with hooks for where serde_json differs: `-0` and an underflowing
  integer are floats, and `NaN` and lone surrogates refuse. validate.py reads them with a strict parser written by
  hand from serde_json's grammar. Both agree on every row. `exact.py` measures every number read against the decimal
  it spells: all 5,425 are correctly rounded.
- **Checks beyond the corpus** (part 3b):
  - fault injection at every allocation of a decode: each decode either succeeds or returns
    `SNG_ERR_OUT_OF_MEMORY`, with nothing leaked;
  - a 10⁵-decode soak that leaves the bump heap, the freelist's arena, the live blocks and the pool unmoved;
  - the fuzz harness, `tests/sangha.fcyr`: 20,000 mutated documents twice under `--poison --bounds`, with every
    acceptance round-tripping and the second pass identical.

## Amendment, 2026-12-02 (M2a part 1): the struct reader

`SirState`, the first struct, brings `_sng_json_struct`, serde derive's rules for a struct:
- **The map form:** every key is read, so it must be UTF-8. A key naming a field fills it; a field named twice
  refuses ("duplicate field"), and so does one never named ("missing field"). An unknown member is skipped.
- **The sequence form:** an array of exactly as many values as fields, in declaration order.

Reading serde_json 1.0.154's source as text showed how it skips an unknown member: iteratively, with no depth limit,
and without checking `\uXXXX` escapes. serde's derive sends every unknown key to one ignored field, so a repeated
unknown key is accepted. bayan's tree checks all three anywhere, so sangha refuses such documents. That is ADR-005
row 14; the harness accepts a row under it only when bayan's own error names one of those checks. Each type's codec
lives in its module, `sng_<type>_to_json` and `sng_<type>_from_json`, on this layer.

## Amendment, 2026-12-02 (M2b part 1): the first validating reader

`Opinion` is a newtype struct. serde_json reads one as its content, so the document is a bare number, and 1.1.0's
`Deserialize` then runs `validate_unit(value, "opinion")`. Three rules come from serde_json's source, read as text:

- **Order.** `from_str` deserializes the value, and only then checks that nothing but whitespace follows (`end()`).
  A value that fails validation is refused for that, whatever text comes after it.
- **Grammar.** A number ends at the first byte that can't continue `-? (0 | [1-9][0-9]*) (. [0-9]+)? ([eE] [+-]?
  [0-9]+)?`. A digit after a leading `0`, or a `.` or exponent marker with no digit after it, is refused while the
  number is being read, before any validation (`2.` refuses as JSON, `2x` for its range).
- **The message.** `Error::custom` takes the `SanghaError`'s Display, and with no position its own Display is that
  text alone.

bayan parses a whole text, so the reader finds the number's end first (`_sng_json_number_end`), reads text[0, end)
through the usual path (the pre-pass, the tree, `_sng_json_f64`), validates it, then checks the tail. A failed range
is the validation's code and record (ADR-005 row 15); everything else is `SNG_ERR_DESERIALIZE`. gen.py models the
grammar as a transcription of `parse_number`, validate.py as a regex plus the byte after the match. The `opinion`
module's 220 read rows include ranges with malformed tails and malformed numbers with good ones. The other nine
validating types are structs, whose extent the same rule needs when they arrive.

## Amendment, 2026-12-02 (M2b part 2): tuples and fixed arrays

`PayoffMatrix.payoffs` (`[[(f64, f64); 2]; 2]`) and `NashEquilibrium.payoffs` (`(f64, f64)`) bring serde's tuples and
fixed arrays. serde reads both as a sequence of exactly their length. A shorter array is "invalid length", a longer
one fails serde_json's `end_seq` ("trailing characters"), and an object is refused. Unlike a struct, which also
accepts the map form, `_sng_json_fixed_array(v, n, slots)` takes only an array of exactly n values. The writers emit
`[x,y]` (`_sng_json_w_pair`) and nest it. `Strategy` reads through the unit-variant reader, also as a struct field.
gen.py models the arrays on Python's json module, validate.py on its own tagged tree. The `game_theory` corpus reads
52 PayoffMatrix and 37 NashEquilibrium documents: rows of one and three cells, a triple for a pair, an object for an
array, a null or out-of-range payoff, duplicate fields, the sequence forms and integers read as doubles. The fuzz
harness now runs all three readers on every mutated document and round-trips what they accept.


## Amendment, 2026-12-03 (M3a): a validating struct, and the arena's starting size

`SocialNetwork` is the first struct whose `Deserialize` validates: serde's derive reads 1.1.0's private
`Raw { node_count: usize, edges: Vec<Vec<(usize, f64)>> }`, then `validate()` runs, and only then does serde_json's
`from_str` check the trailing text. As for Opinion (ADR-005 row 15), the reader must refuse a document for its value
before it refuses it for what follows. For an object or an array, `_sng_json_value_end` finds where the leading value
ends by its brackets, skipping strings with their escapes. The reader parses only that prefix, validates, and then
checks that the rest is whitespace. Where serde_json reads a well-formed value, its end is the brackets' end. Where the
prefix is malformed, both refuse it before validation runs.

The two models end the value differently: gen.py with Python's `raw_decode`, its character index mapped back to bytes;
validate.py by reading one value with its own parser and stopping where it stops. The `network` corpus has 77
documents beside the round trips, among them:
- the sequence form, members in any order, unknown members holding brackets inside strings and 200 levels of nesting;
- every wrong type for each field, entries of one and three values, `null`, `-0` and `1.0` as neighbours;
- weights past f64's range, and integers as weights;
- the validation's refusals followed by a second brace, a bracket, a NUL or text;
- valid documents followed by the same;
- usizes either side of 2⁶³.

**The arena's starting size.** `_sng_json_open` claims an arena of 24 bytes per byte of text and doubles it, parsing
again, until bayan's tree fits. A network's documents are denser in values than M1's measured ones:
- a weighted network needs about 28 bytes per byte;
- bare `[0,0]` entries need 41;
- empty lists need 66.

So every network was parsed twice. `_sng_json_open_sized(doc, text, n, factor)` takes the starting size, which is
only a hint: a low one costs a parse, a high one memory. The network reader starts at 48. A 100-node network now reads
in 381 µs, not 608. About 275 µs of that is bayan's own parse, which runs about 70 ns per byte of these documents even
on the stdlib's allocator: a roadmap finding.

## Amendment, 2026-12-03 (M4b part 1): the second validating struct

`PublicGoodsGame`'s `Deserialize` reads 1.1.0's private `Raw { player_count: usize, multiplier: f64, endowment: f64 }`
by serde's derive and passes it to `new`, whose error goes through `Error::custom`. The reader follows M3a's rule:
`_sng_json_value_end` finds the leading value's end, the prefix is read and checked, and only then must the rest be
whitespace. So `{"player_count":0,…} x` refuses for its player count, and the same document with a valid count
refuses for its tail. `PublicGoodsOutcome` and `AuctionResult` are plain derives (map or sequence form), and
`AuctionType` reads through the unit-variant reader. The `coordination` corpus reads 25 game documents, among them the
sequence form, each field's wrong types, a missing and a repeated field, unknown members, `-0.0` endowments, player
counts either side of 2⁶³, and the validation's refusals with tails.

## Amendment, 2026-12-03 (M4b part 2): the third validating struct

`TragedyOfCommons` reads 1.1.0's private `Raw { player_count: usize, resource_capacity: f64, extraction_cost: f64 }`
and passes it to `new`, by the same rule as `PublicGoodsGame` (M4b part 1). The corpus reads 16 documents:
- the sequence form;
- a cost above the capacity, followed by a malformed tail;
- a valid document with the same tail;
- a −0 capacity and a −1e-300 cost;
- a missing field, unknown members, a capacity past f64's range, and a count of 2⁶³.

Six of the ten validating types remain, in M5 and M6: `TrustNetwork`, `TrustRelation`, `CoalitionGame`,
`EmotionalState`, `SisState` and `HatfieldConfig`.

## Amendment, 2026-12-03 (M5a part 1): a validating struct with a vector

`CoalitionGame` reads 1.1.0's private `Raw { player_count: usize, values: Vec<f64> }` and passes it to `new`
(`validate()`: the shape, then each value finite) by the same rule as the network's and the games'. Its values are read
into a fresh block, freed if the check or the trailing text refuses. The `coalition` corpus reads 16 documents:
- the sequence form;
- a wrong length, followed by a tail;
- a valid document with a tail;
- a count of 2⁶³, which 1.1.0 reads and then refuses for its size (ADR-005 row 5 accepts the port's refusal);
- null and out-of-range values;
- missing fields and unknown members.

`ShapleyValues` is a plain derive, and `StabilityStatus` reads through the unit-variant reader. Five validating types
remain: `TrustNetwork` and `TrustRelation` (M5b), and `EmotionalState`, `SisState` and `HatfieldConfig` (M6).

## Amendment, 2026-12-03 (M5b part 1): the trust relation and the trust network

`TrustRelation` reads 1.1.0's private `Raw { truster: usize, trustee: usize, trust_level: f64 }` and passes it to
`new` (the level finite, then in [-1, 1]). `TrustNetwork` reads `Raw { agent_count: usize, relations:
Vec<Vec<(usize, f64)>> }` and runs `validate()`: the shape, then each list's targets and levels in order. Both follow
M3a's rule: the leading value's end, then the prefix read and checked, then the trailing text. The network's lists
come through the adjacency reader it shares with `SocialNetwork` (`_sng_adj_from_json`, moved to
`src/adjacency.cyr`), into an arena sized to parse once. The `trust` corpus reads 13 relation and 17 network
documents:
- the sequence forms;
- each check's refusal, with and without a malformed tail, and a valid document with a tail;
- agents and targets of 2⁶³ (ADR-005 row 5 accepts the port's refusal);
- null, out-of-range and −0 levels, a level past f64's range;
- triples for pairs, bare numbers for pairs, missing fields and unknown members.

`ReputationScore` is a plain derive (11 documents). Three validating types remain, all in M6: `EmotionalState`,
`SisState` and `HatfieldConfig`.

## Amendment, 2026-12-03 (M6 part 1): the last three validating structs

`EmotionalState`, `SisState` and `HatfieldConfig` each read 1.1.0's private two-f64 `Raw` by serde's derive and pass
it to `new`, under M3a's rule: the leading value's end, then the prefix read and checked, then the trailing text. They
share one reader (`_sng_ct_r_pair`) and one writer (`_sng_ct_w_pair`). The `contagion` corpus reads 14, 13 and 11
documents:
- the sequence forms;
- each check's refusal, with and without a malformed tail, and a valid document with a tail;
- −0 and subnormal fields, a field past f64's range, null fields;
- missing fields, unknown members and the wrong arity.

The ten validating types of 1.1.0 are now all ported.

## Amendment, 2026-12-03 (2.0.1's P(-1) review): a missing `Option`, the depth bound, and what a document costs

**A missing `Option` field reads as None.** serde's derive does not refuse every missing field. It calls
`missing_field(name)`, whose deserializer answers `deserialize_option` with `visit_none` and everything else with the
"missing field" error (serde-1.0.229, `src/private/de.rs`). So a missing `Option<T>` field is None. M2a's struct
reader, and both models', refused it. `_sng_json_struct_opt` takes a mask of the fields that are `Option`s, whose slots
stay 0 when missing. `VoteResult.winner` is the only such field in 1.1.0's `Deserialize` types (a grep of
`rust-old/src` for `Option<` in a field). The golden row `VoteResult::from_json('{"scores":[]}')` changes from
`E:Deserialize` to no winner and no scores, and six rows join it: a missing winner with scores, or beside an unknown
member, and the refusals that remain (no `scores`, no fields, a sequence of one).

**The pre-pass bounds nesting itself.** The refusal of the 129th nested container was bayan's (`_JP_MAX_DEPTH`, 128,
counting the root). That limit is a public, writable global. Code elsewhere in the process that raised it removed the
refusal, and bayan's descent then overflowed the stack: about 305 bytes a level for arrays and 888 for objects, so
27,500 arrays or 9,400 objects on an 8 MiB stack, and 2,300 objects on a 2 MiB thread stack. `_sng_json_lift` now
counts open containers outside strings and refuses the 129th, bayan's own rule, whatever the global says. Every
document reads or refuses as before. bodh 2.0.1 made the same change. A global lowered below 128 still makes bayan
refuse documents that sangha would read; nothing in sangha lowers it.

**What a document costs.** The readers build bayan's whole tree before they look at it. A document's tree takes up to
about 65.7 bytes of arena a byte of text (an array of empty arrays, measured), and a reader can refuse the document
only after building it: a 30 MB `[[],[],…]` given to `sng_error_from_json` peaked at 1.99 GB resident. serde_json reads
as it parses and refuses that document at its first byte, and it skips an unknown member's value without building it.
A root-byte check would catch the wrong-type document, but not the same array hidden in an unknown member, so it was
not added. The arena's growth now stops at its stated limit (128 bytes a byte plus 64 KiB): 2.0.0 doubled the last
claim past it, by up to 64 KiB. A caller reading untrusted JSON bounds the document's length (SECURITY.md). A reader
that builds only the value it reads is on the roadmap.

## Amendment, 2026-12-24 (2.0.3): bayan's printer, no pre-pass, and a builder's own Allocator

cyrius 6.7.24 carries bayan 1.11.7, which closes every gap this ADR worked around. No golden row moved, but for the two
of ADR-005 row 14 that now read.

- **The printer.** bayan 1.11.2 writes the shortest digits: `bayan_f64_to_json_serde` is serde_json's form and
  `bayan_f64_to_display` Rust's Display. The vendored `src/fmtf.cyr` and `scripts/vendor_fmtf.py` are gone. The
  alternative this ADR rejected, "bayan's printer: not shortest", was right about the printer of its day.
  `_sng_json_f64_int` keeps 2.0.1's path for whole numbers.
- **The reader has no pre-pass** (ledger rows L7, L11). bayan reads `-0` as −0.0, an integer from 2⁶³ to 2⁶⁴ − 1 as
  itself (`JTAG_UINT`), any other integer past an i64 as the nearest f64, and any exponent; it refuses a raw control
  byte; and it takes the nesting limit as an argument, so no global can raise it (the 2.0.1 review's finding).
  Two options leave to the reader what serde_json judges only where it reads a value:
  `JSON_OPT_KEEP_DUPLICATES` and `JSON_OPT_KEEP_OUT_OF_RANGE`.
- **A string that is not UTF-8.** bayan 1.11.7 refuses one anywhere, and has no option to keep it. serde_json refuses it
  only where it reads a string or a key; inside an ignored member it is skipped. So a document that bayan refuses at a
  byte that is not ASCII is parsed again from a copy in which such bytes are marked (`_sng_json_mark`), and the reader
  refuses a marked string when it reads one. Such a document costs a second parse, and no other pays anything.
- **The document-size guard is gone** (ledger row L4). An array of more than `VEC_CAP_MAX` elements, or an object of
  more members, no longer ends the process: bayan answers "out of memory", and so does the reader.
- **What a document costs.** bayan's tree takes less: up to 40 bytes of arena a byte of text (arrays nested one in the
  other), 37 for the array of empty arrays that took 66, 8 to 17 for a weighted network. The arena starts at 24 bytes
  a byte as before (the network reader's at 40, where it was 48), and its limit is 64 bytes a byte, where it was 128.
- **The writers** use the stdlib's non-aborting forms (ledger row L10). They grow the caller's builder through the
  Allocator it was made with. Until 2.0.3 they grew it through the default allocator whatever made it, so a builder on
  an arena or a freelist left it at its first growth, and the outgrown buffer was never given back.
