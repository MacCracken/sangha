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

