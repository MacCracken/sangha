<!-- Draft addendum: appended to bayan/docs/development/issues/2026-11-09-json-integer-above-i64-max-refuses-the-document.md -->

> **Closed in bayan 1.11.2; the stand-in went in sangha 2.0.3 (2026-12-24, cyrius 6.7.24, whose bayan is 1.11.7).**
> bayan reads `-0` as −0.0, an integer from 2⁶³ to 2⁶⁴ − 1 as itself (`JTAG_UINT`), any other integer past an i64 as
> the nearest f64, and refuses a raw control byte in a string. The pre-pass `_sng_json_lift` is gone from
> `src/json.cyr`. All 44 number texts of probe 7 read right with no pre-pass, and every JSON row of the corpus holds.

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

**Since then** (M1 part 3b, 2026-12-02). sangha's readers, `sangha/src/json.cyr`, carry the pre-pass as
`_sng_json_lift`. Reading untrusted documents found a third gap: bayan's tree accepts a raw control byte (below 0x20)
inside a string. serde_json refuses it ("control character (\u0000-\u001F) found while parsing a string"), so the
pre-pass refuses it too. bayan also accepts invalid UTF-8 inside a string; sangha's String reader checks for that, as
serde_json does when it reads one. With these, the readers agree with serde_json on all of sangha's 5,652 golden read
rows (numbers, usizes and `SanghaError` documents), and on 20,000 fuzzed documents with no crash.
