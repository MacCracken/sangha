<!-- Draft addendum: appended to bayan/docs/development/issues/2026-11-09-json-integer-above-i64-max-refuses-the-document.md -->

## Also needed: sangha (2026-12-02, bayan as vendored by cyrius 6.7.18)

sangha's probe 7 (`sangha/docs/development/port-parity.md`) reads 44 number texts with bayan, against the correctly
rounded double (what serde_json 1.0.154 gives for an f64). Two differ, the two this issue and its addenda name:
- the integer `-0` reads as +0, where serde_json gives −0.0;
- `123456789012345678901234567890` refuses the document, where serde_json reads `1.2345678901234568e29`.

The other 42 are identical, among them `5e-324`, `2.2250738585072011e-308`, `1.7976931348623158e308`, a 61-digit `π`,
and `1e±1000000`.

sangha's stand-in is pramana's pre-pass, cut to what its readers need: `-0` and any integer of 2⁶³ or more get `.0`
appended before bayan parses them. With it, all 44 and every one of 1,040 documents of sangha's 26 serde types read
back exactly. A tree that keeps a signed zero and reads a large integer as a float (or as u64) would retire it.
