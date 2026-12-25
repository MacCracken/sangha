<!-- Draft addendum: appended to cyrius/docs/development/issues/2026-11-17-f64-parse-drops-exponent-digits-past-six.md -->

> **Closed in cyrius 6.7.20; the stand-in went in sangha 2.0.3 (2026-12-24, cyrius 6.7.24).** The parser takes an
> exponent of any length. `_sng_json_big_exp` is gone from `src/json.cyr`, and `tests/json.tcyr` still reads the 1 MB
> token below as 1e299 bit for bit and refuses it with the exponent raised by 100.

## Also needed: sangha (2026-12-02, cyrius 6.7.18)

sangha's JSON readers (`sangha/src/json.cyr`, M1 part 3b) take untrusted documents, so they reach this too. Through
bayan's tree, `0.` + 999,700 zeros + `1e1000000` (exactly 1e299) reads as 0.0, as pramana found. serde_json, whose
documents sangha reads, gives 1e299.

sangha's stand-in is pramana's rewrite, `_sng_json_big_exp` (its ledger row L11). In the pre-pass, a number whose
exponent has seven or more significant digits becomes the same value with a small exponent. Past 10⁴⁰⁰ it becomes
±1e400, which the reader refuses as serde_json's "number out of range", and below 10⁻⁴⁰⁰ a signed zero. sangha's tests
read the 1 MB token above as 1e299 bit for bit and refuse it with the exponent raised by 100. Its golden corpus has
5,466 number texts. Among them are `1e1000000`, `1e-1000000` and `1e0000001`, a seven-digit exponent with leading
zeros, which the parser reads correctly. Each reads as serde_json reads it, correctly rounded, on x86_64, aarch64 and
PE.

A parser that sums the exponent with the mantissa's offset before it saturates would let sangha and pramana drop the
rewrite.
