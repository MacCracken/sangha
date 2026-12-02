<!-- Draft addendum: appended to ganita/docs/development/issues/2026-11-09-correctly-rounded-exp-sin-cos-hypot.md -->

## Also needed: sangha (2026-12-02, cyrius 6.7.18)

sangha's port takes accuracy as its reference (its ADR-004), so it needs correctly rounded `exp`, `ln`, `expm1`,
`log1p` and `pow`. That is 1.1.0's `exp` (3 sites), `ln` (4), `exp_m1` (1), `ln_1p` (1), and `powi`, which sangha
evaluates as the correctly rounded `pow` (its ADR-006). Without a shared module it will vendor pramana's
`src/crmath.cyr` + `crmath_ext.cyr` at M1, the only sibling copy with `log1p`. That makes it the seventh private copy
(after impetus, kimiya, pravash, ushma, pramana and rasayan). A public correctly rounded tier in ganita, with `expm1`
and `log1p` among its functions, would let sangha depend on it instead.
