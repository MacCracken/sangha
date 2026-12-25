# Issues — sangha

sangha's issues folder, as every project in the ecosystem keeps one. It holds the issues sangha raises in other
repositories; sangha's own issues are added here in the same format. An open one's file is here, a closed one's in
`archived/`.

The drafts are written in the target repository's own issue format: `# title — open`, `**Status:**`, `**Placement:**`,
`**Discovered:**`, `**Severity:**`, `**Affects:**`, then Summary, Reproduction, Proposed fix and Consumer-side
workaround. Before drafting, each target's open and archived issues were searched (cyrius's 1,216 archived and its open
ones, ganita's and bayan's). Where the defect was already filed and open, the draft is an `.addendum.md`: the section to
append, naming its target file in its first line, in the style of that issue's earlier addenda. **None was filed**: the
maintainer files them, as rasayan's were.

## Open

| Draft | Target | Kind | Evidence | sangha's stand-in |
|---|---|---|---|---|
| [no checked arithmetic that reports overflow](2026-12-02-no-checked-arithmetic-that-reports-overflow.md) | cyrius `lib/overflow.cyr` | new (feature request) | probe 3 | `_sng_sz_add`, `_sng_sz_mul` (`src/pool.cyr`), ledger L5 |
| [no u128 → f64 conversion](2026-12-02-no-u128-to-f64-conversion.md) | cyrius | new (feature request) | probe 5 | `_sng_u128_add`, `_sng_u128_f64` (`src/math.cyr`), ledger L6 |

## Closed

Twelve addenda, each to an issue a sibling had filed first. All twelve issues are closed and archived upstream, and
cyrius 6.7.24, sangha's pin since 2.0.3 (2026-12-24), carries every fix, with ganita 1.5.1 and bayan 1.11.7. Each file
opens with a note on what closed it and what sangha did. `scripts/upstream_ledger.py --check` holds each ledger row
against the pin.

| Draft | Target | Fixed in | Ledger | In sangha 2.0.3 |
|---|---|---|---|---|
| [memcpy and memset move a byte at a time](archived/2026-11-02-memcpy-memset-byte-loops-dominate-frame-copies.addendum.md) | cyrius | 6.7.19 | L12 | `_sng_copy_words`, `_sng_move_words` removed |
| [cyrius port clobbers project docs](archived/2026-11-08-cyrius-port-clobbers-project-docs-and-omits-bench.addendum.md) | cyrius | 6.7.20 | L9 | nothing to change: the port was one event |
| [correctly rounded exp, …](archived/2026-11-09-correctly-rounded-exp-sin-cos-hypot.addendum.md) | ganita | 1.3.0 | L1 | the vendored `src/crmath*.cyr` and `scripts/vendor_crmath.py` removed |
| [field store of a struct call](archived/2026-11-09-field-store-of-struct-call-copies-a-field-argument.addendum.md) | cyrius | 6.7.19 | L8 | the rule to bind the call first is no longer needed; probe 9 gates the fix |
| [JSON integer above i64 max](archived/2026-11-09-json-integer-above-i64-max-refuses-the-document.addendum.md) | bayan | 1.11.2 | L7 | the pre-pass `_sng_json_lift` removed |
| [f64_min / f64_max NaN and ±0](archived/2026-11-11-f64-min-max-drop-nan-only-as-first-operand.addendum.md) | cyrius | 6.7.21 | L2 | `_sng_min`, `_sng_max`, `_sng_clamp` kept: the sign of a zero is sangha's own rule |
| [freelist maps every block over 4 KB](archived/2026-11-11-freelist-maps-every-block-over-4k.addendum.md) | cyrius | 6.7.22 | — | a generated network's first list blocks share its table's |
| [no stable sort](archived/2026-11-11-no-stable-sort.addendum.md) | cyrius | 6.7.21 | L3 | `src/sort.cyr` kept: faster, and it needs no scratch |
| [vec keeps outgrown buffers and aborts](archived/2026-11-11-vec-keeps-outgrown-buffer-and-aborts.addendum.md) | cyrius | 6.7.21 | L4 | the document-size guard removed; the adjacency and the pool kept as sangha's design |
| [str_builder grow never frees, and aborts](archived/2026-11-13-str-builder-grow-never-frees-the-outgrown-buffer.addendum.md) | cyrius | 6.7.21 | L10 | the writers use the `_a` forms |
| [JSON value parse is 15–25 ns a byte](archived/2026-11-14-json-value-parse-is-15-to-25-ns-per-byte.addendum.md) | bayan | 1.11.2 | — | nothing to change: a read is faster |
| [f64 parse drops exponent digits past six](archived/2026-11-17-f64-parse-drops-exponent-digits-past-six.addendum.md) | cyrius | 6.7.20 | L11 | `_sng_json_big_exp` removed |

## Not drafted

Nothing new was found, or sangha isn't affected:
- `no-scoped-allocator-for-alloc`: the freelist and pool cover sangha (ADR-008).
- the exponent-literal diagnostics: the generated constants avoid exponent literals.
- the `#derive` JSON shapes: sangha writes its codecs by hand (ADR-007).
