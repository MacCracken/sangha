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
  about 7.1 µs. pramana measured serde_json's table-driven zmij at about 20 ns for the same job. The cost is recorded
  here, not changed, because fmtf is impetus's file, vendored by hash.
