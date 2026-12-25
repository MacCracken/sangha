<!-- Draft addendum: appended to ganita/docs/development/issues/2026-11-09-correctly-rounded-exp-sin-cos-hypot.md -->

> **Closed in ganita 1.3.0; the stand-in went in sangha 2.0.3 (2026-12-24, cyrius 6.7.24, whose ganita is 1.5.1).**
> ganita has the tier: `ganita_f64_{exp,expm1,ln,log1p,pow}_cr`. sangha calls it, and the vendored `src/crmath.cyr`,
> `src/crmath_data.cyr` and `scripts/vendor_crmath.py` are gone. No golden row moved. `scripts/oracle/cr_verify.py`
> now checks ganita's five functions against MPFR, and `scripts/oracle/crmath_tables.py` recomputes the 32 tables and
> scalars they read (ADR-006's 2.0.3 amendment).

## Also needed: sangha (2026-12-02, cyrius 6.7.18)

sangha's port takes accuracy as its reference (its ADR-004), so it needs correctly rounded `exp`, `ln`, `expm1`,
`log1p` and `pow`. That is 1.1.0's `exp` (3 sites), `ln` (4), `exp_m1` (1), `ln_1p` (1), and `powi`, which sangha
evaluates as the correctly rounded `pow` (its ADR-006). With no shared module, it vendored pramana 2.0.1's
`src/crmath.cyr` + `crmath_ext.cyr` at M1 part 2b (2026-12-02), the only sibling copy with `log1p`. The copy is 44
functions and 32 tables, with an `UPSTREAM(L1)` note. That makes it the seventh private copy (after impetus, kimiya,
pravash, ushma, pramana and rasayan).

sangha checks its copy against MPFR on 6,746,689 arguments per target (`scripts/oracle/cr_verify.py`). It finds 0
mismatches, with identical bits on x86_64, aarch64 and PE. A public correctly rounded tier in ganita, with `expm1`
and `log1p` among its functions, would let sangha depend on it instead.
