# No u128 → f64 conversion (Rust's `u128 as f64`) — open

**Status:** 🟡 **OPEN** (feature request) — verified on cyrius 6.7.18, 2026-12-02.
**Placement:** unpinned — 6.x-line backlog.
**Discovered:** 2026-12-02, by sangha's Rust → Cyrius port (M0 probe 5; `sangha/docs/development/port-parity.md` §3).
**Reporter:** sangha 2.0.0 port.
**Severity:** **Low.** Few libraries need it; the hand-written conversion is 40 lines with ties at every scale.
**Affects:** the `u128` type and the f64 builtins (6.7.18).
**2026-12-24, cyrius 6.7.24:** half closed. `lib/math.cyr` has `f64_from_u64` (6.7.21), Rust's `u as f64`, and sangha
uses it since 2.0.3. Nothing converts a `u128`: sangha's `_sng_u128_add` / `_sng_u128_f64` (ledger row L6) wait for
an `f64_from_u128`.

## Summary

`u128` locals add and compare with carries (guide "u128"), but nothing converts one to f64. Rust's `u128 as f64` rounds
to nearest, ties to even. sangha's `average_path_length` sums BFS distances into `u128` totals and returns
`total as f64 / pairs as f64`, so the port writes the conversion itself. A u64 at or above 2⁶³ has the same gap, since
`f64_from` is the signed conversion.

## Reproduction

There is no builtin or stdlib function to call: `f64_from` takes an i64, and no `u128` → `f64` form exists in
`lib/math.cyr`, `lib/overflow.cyr` or bayan's `bayan_u128_*`.

## Proposed fix

`f64_from_u64(w)` and `f64_from_u128(hi, lo)` (or a `u128` operand of `f64_from`), round to nearest even. sangha's
probe 5 (`scripts/probes/p5_u128.cyr`, with a Python reference) checks the cases such a function must meet: every tie
at 2⁵⁴, 2⁶³ and 2⁶⁴, at 2¹⁰⁰, 2¹²⁷ and 2¹²⁸ − 1, 300 random values, and carrying sums. It is identical to Python's
`float(int)` on x86_64, aarch64 and PE.

## Consumer-side workaround

Keep the top 53 bits, compare the remainder with half an ulp, and write the exponent and fraction as bits
(`p5_to_f64` in sangha's probe 5).
