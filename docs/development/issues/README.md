# Issues — sangha

sangha's issues folder, as every project in the ecosystem keeps one. It holds the issues sangha raises in other
repositories; sangha's own issues are added here in the same format.

## Drafted for other repositories (M0 step 10, 2026-12-02)

The port plan's §4 step 10 and §8: what sangha's M0 probes found in the toolchain and the libraries it builds on. Each
is written in the target repository's own issue format: `# title — open`, `**Status:**`, `**Placement:**`,
`**Discovered:**`, `**Severity:**`, `**Affects:**`, then Summary, Reproduction, Proposed fix and Consumer-side
workaround. **None is filed**: the maintainer files them, as rasayan's were.

Before drafting, each target's open and archived issues were searched (cyrius's 1,216 archived and its open ones,
ganita's and bayan's). Where the defect was already filed and open, the draft is an `.addendum.md`: the section to
append, naming its target file in its first line, in the style of that issue's earlier addenda.

| Draft | Target | Kind | Evidence |
|---|---|---|---|
| [no checked arithmetic that reports overflow](2026-12-02-no-checked-arithmetic-that-reports-overflow.md) | cyrius `lib/overflow.cyr` | new (feature request) | probe 3 |
| [no u128 → f64 conversion](2026-12-02-no-u128-to-f64-conversion.md) | cyrius | new (feature request) | probe 5 |
| [f64_min / f64_max NaN and ±0](2026-11-11-f64-min-max-drop-nan-only-as-first-operand.addendum.md) | cyrius | addendum | probe 1 |
| [no stable sort](2026-11-11-no-stable-sort.addendum.md) | cyrius | addendum | probe 4 |
| [vec keeps outgrown buffers and aborts](2026-11-11-vec-keeps-outgrown-buffer-and-aborts.addendum.md) | cyrius | addendum | probes 2, 3 |
| [cyrius port clobbers project docs](2026-11-08-cyrius-port-clobbers-project-docs-and-omits-bench.addendum.md) | cyrius | addendum (seen again) | M0 step 1 |
| [field store of a struct call](2026-11-09-field-store-of-struct-call-copies-a-field-argument.addendum.md) | cyrius | addendum (still reproduces) | probe 9 |
| [correctly rounded exp, …](2026-11-09-correctly-rounded-exp-sin-cos-hypot.addendum.md) | ganita | addendum | ADR-006 |
| [JSON integer above i64 max](2026-11-09-json-integer-above-i64-max-refuses-the-document.addendum.md) | bayan | addendum | probe 7 |
| [str_builder grow never frees, and aborts](2026-11-13-str-builder-grow-never-frees-the-outgrown-buffer.addendum.md) | cyrius | addendum (M1 part 3a) | the JSON writers, ledger L10 |
| [f64 parse drops exponent digits past six](2026-11-17-f64-parse-drops-exponent-digits-past-six.addendum.md) | cyrius | addendum (M1 part 3b) | the JSON readers, ledger L11 |
| [memcpy and memset move a byte at a time](2026-11-02-memcpy-memset-byte-loops-dominate-frame-copies.addendum.md) | cyrius | addendum (M2b part 1) | the inequality module's copies, ledger L12 |
| [JSON value parse is 15–25 ns a byte](2026-11-14-json-value-parse-is-15-to-25-ns-per-byte.addendum.md) | bayan | addendum (M3a) | the network reader: 175–285 ns a value in number-dense documents |
| [freelist maps every block over 4 KB](2026-11-11-freelist-maps-every-block-over-4k.addendum.md) | cyrius | addendum (M3's review) | a network's table past 170 nodes, and the slab that lost 12–18 % to mapping and faults |

Not drafted, because nothing new was found or sangha isn't affected:
- `no-scoped-allocator-for-alloc`: the freelist and pool cover sangha (ADR-008).
- the exponent-literal diagnostics: the generated constants avoid exponent literals.
- the `#derive` JSON shapes: sangha writes its codecs by hand (ADR-007).
