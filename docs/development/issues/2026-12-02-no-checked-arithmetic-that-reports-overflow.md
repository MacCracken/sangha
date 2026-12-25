# lib/overflow.cyr's checked operators exit the process; a library has no checked arithmetic that reports overflow — open

**Status:** 🟡 **OPEN** (feature request) — verified on cyrius 6.7.18, 2026-12-02.
**Placement:** unpinned — 6.x-line backlog.
**Discovered:** 2026-12-02, by sangha's Rust → Cyrius port (M0 probe 3; `sangha/docs/development/port-parity.md` §3).
**Reporter:** sangha 2.0.0 port.
**Severity:** **Low.** Every port writes the same few lines itself, and a mistake in them is an unchecked size.
**Affects:** `lib/overflow.cyr` (6.7.18).
**2026-12-24, cyrius 6.7.24:** still open. `lib/overflow.cyr` has the wrapping, the saturating and the exiting forms,
and none that reports the overflow. sangha's `_sng_sz_add` / `_sng_sz_mul` (ledger row L5) wait for one.

## Summary

`+?`, `-?` and `*?` check for overflow and then exit the process with code 57 (`lib/overflow.cyr`, "the checked-panic
path"). A library can't use them: a size computed from a caller's input (`n * n` for a matrix, `2 * m * n` for a
stub list, `count * 8` for a buffer) must come back as an error, as Rust's `checked_mul` lets it. So each port writes
its own: pramana's `_pmn_sz_add` / `_pmn_sz_mul` (`src/pool.cyr`), sangha's in probe 3, rasayan's inline checks. Each is
a divide-back test, easy to get subtly wrong at the edges.

## Reproduction

```
include "lib/overflow.cyr"
fn main() { var n = 3037000500; var bytes = n *? n; return 0; }   # exits 57: no way to learn of the overflow
```

## Proposed fix

A non-aborting form beside the checked operators, e.g. `mul_checked(a, b, out): i64` (1 and `*out = a·b` when it
fits, 0 otherwise), with `add_checked` / `sub_checked`, signed and unsigned. sangha's probe 3 checks the edges such a
function must meet: `n²` fits at n = 3,037,000,499 and overflows at 3,037,000,500; `2·m·n` exact at 2⁶³ − 1 and refused
one step past; negative operands refused.

## Consumer-side workaround

The divide-back test: `if (a > 0 && b > 9223372036854775807 / a) { overflow }` for non-negative sizes, as
pramana's `_pmn_sz_mul` does.
