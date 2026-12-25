<!-- Draft addendum: appended to cyrius/docs/development/issues/2026-11-11-f64-min-max-drop-nan-only-as-first-operand.md -->

> **Closed in cyrius 6.7.21; no longer an upstream row since sangha 2.0.3 (2026-12-24, cyrius 6.7.24).** `f64_max` and
> `f64_min` now ignore a NaN on either side, as Rust's do: `f64_max(1, NaN)` and `f64_min(1, NaN)` give 1 on x86_64,
> aarch64 and PE. On +0 and −0 they still return the second operand, which Rust allows, since it leaves that sign open.
> sangha does not: `max(−0, +0) = +0` and `min(−0, +0) = −0` on every target is its own rule (ADR-005 row 10), and
> the corpus enforces it. So `_sng_max`, `_sng_min` and `_sng_clamp` stay as sangha's own functions, not as stand-ins.

## Also needed: sangha (2026-12-02, cyrius 6.7.18)

sangha's probe 1 (`sangha/docs/development/port-parity.md` §0.3) measured the same on x86_64 and aarch64:
`f64_max(1, NaN)` and `f64_min(1, NaN)` give NaN, where Rust gives 1. It adds the signed-zero case: on `+0` / `−0`
both return their **second** operand (`f64_max(−0, +0)` = +0, `f64_max(+0, −0)` = −0). Rust 1.100 documents that
case as unspecified ("either input may be returned non-deterministically"). sangha fixes it to IEEE 754-2019
`maximum`/`minimum` (`max(−0, +0) = +0`, `min(−0, +0) = −0`) so the same bits come out on every target.

sangha 1.1.0's library code calls `min` / `max` / `clamp` at 4 / 15 / 11 sites, plus 3 `fold(…, f64::max)`. Its
`clamp01` relies on `f64::max(NaN, 0.0) = 0.0`. The stand-ins are `_sng_min` / `_sng_max` / `_sng_clamp` (M1), checked
over every pair of 16 special values. A stdlib form with maximumNumber's NaN rule and IEEE 754-2019's zero would retire
them.
