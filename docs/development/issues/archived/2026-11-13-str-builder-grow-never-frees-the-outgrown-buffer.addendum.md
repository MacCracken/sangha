<!-- Draft addendum: appended to cyrius/docs/development/issues/2026-11-13-str-builder-grow-never-frees-the-outgrown-buffer.md -->

> **Closed in cyrius 6.7.21; the stand-in went in sangha 2.0.3 (2026-12-24, cyrius 6.7.24).** A builder remembers its
> Allocator and gives back the buffer it outgrows, and `str_builder_add_json_str_a` and `str_builder_add_a` answer −1
> for a refused grow. sangha's writers use them, and grow a caller's builder through the Allocator it was made with;
> until 2.0.3 they grew it through the default one. A document still reserves its whole length first, so that a builder
> gets all of it or nothing.

## Also needed: sangha (2026-12-02, cyrius 6.7.18)

sangha's JSON writers (`sangha/src/json.cyr`, M1 part 3a) hit both halves of this issue, as pramana's did:
- **They need the non-aborting forms pramana asked for.** Its f64 text comes from impetus's printer, which sangha
  vendors too (`src/fmtf.cyr`, written on `str_builder_putc`). Its strings go through `str_builder_add_json_str`,
  which is exactly serde_json's escaper (sangha's probe 7 and 150 golden rows). Neither has a form that returns −1.
- **The workaround is the same.** sangha makes room with `_sb_grow_a` before each piece: 32 bytes before an f64, and
  the exact escaped length before a string. Its error document (`sng_error_to_json`) reserves its whole exact length
  first, so a builder gets the whole document or nothing. Every one of the 5,649 `json` golden rows is byte-identical
  to serde_json 1.0.154's text on x86_64, aarch64 and PE.
- **The workaround reaches into a private name.** `_sb_grow_a` is the stdlib's internal grow. Public
  `str_builder_putc_a` and `str_builder_add_json_str_a` would let sangha, pramana and pravash drop their reservations
  and the ledger rows that track them (sangha's L10).

The freeing half applies as written: sangha documents that a caller should reuse one cleared builder.
