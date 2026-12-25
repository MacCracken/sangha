<!-- Draft addendum: appended to cyrius/docs/development/issues/2026-11-09-field-store-of-struct-call-copies-a-field-argument.md -->

> **Closed in cyrius 6.7.19; seen fixed in sangha 2.0.3 (2026-12-24, cyrius 6.7.24).** Probe 9's direct store,
> `ln2.a = p9_half(ln2.b)`, gives the halves on x86_64, aarch64 and PE. The probe recorded that result and now requires
> it, so the rule to bind the call to a local first is no longer needed.

## Still reproduces: sangha (2026-12-02, cyrius 6.7.18)

sangha's probe 9 (`sangha/docs/development/port-parity.md` §5) reproduces it on x86_64, aarch64 and PE with a
nested-struct shape: `ln2.a = p9_half(ln2.b)`, where `p9_half` returns a 16-byte struct, stores `ln2.b` itself, not
its halves. The workaround (bind the call to a local, then store) gives the right value on all three targets. sangha's
CLAUDE.md carries it as a rule, since the port's state-stepping code (SIR, SIS and the contagion steps) has this shape.
