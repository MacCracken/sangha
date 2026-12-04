# Roadmap

## v2.0.0 — the Cyrius port (complete 2026-12-03)

sangha is ported to Cyrius; Rust 1.1.0 is the last Rust release and the functional spec, frozen in `rust-old/`. The
plan of record is [`sangha-port-plan.md`](sangha-port-plan.md) (P1–P13 accepted 2026-12-02; ADRs 004–008), and the
record of each milestone is in [`state.md`](state.md) and [`port-parity.md`](port-parity.md). Milestones: M0 prep and
scaffold, M1 foundation, M2 scalar models, M3 social networks, M4 collective choice and coordination, M5 coalitions and
trust, M6 contagion, M7 release 2.0.0, all done.

After 2.0.0: 2.0.x changes no API (retiring `rust-old/`, bhava's move, the upstream conversions); 2.1.x takes the known
model limitations below, each as its own decision; the v1.2/v1.3 feature lists below carry over as 2.2.x onward.

## v1.1.0 (released 2026-12-01)

- MSRV 1.100, dependency refresh, genuine `no_std + alloc` support; unused
  `tracing`, `tracing-subscriber`, `hisab`, `pramana` dependencies removed
- P(-1) audit: Watts-Strogatz rewiring probability, Barabási-Albert `m = 1`,
  tragedy-of-commons payoff consistency, signed trust propagation, betrayal
  direction, panic-free handling of edited/deserialized structures, overflow
  reporting, allocation-free validation on hot paths
- See CHANGELOG for the full list

## Known model limitations (documented, not yet changed)

Found during the 1.1 audit and left as-is because changing them is a design
decision rather than a bug fix:

- `trust::trust_propagation` takes the literal maximum over signed path
  products. When the target is reachable only through distrust, it prefers
  the *weakest* distrust (including via weaker trust prefixes). Candidate:
  one-step distrust (Guha, Kumar, Raghavan & Tomkins, 2004), where distrust
  ends a path but is never propagated.
- `math::mean` (and every 1.1.0 sum: `iter::sum` from −0.0, left to right) loses accuracy under cancellation. The
  port's accuracy report (`docs/development/accuracy-report.md`, M1 part 2c) measures 65 of 131 such outputs off
  by more than 0.5 ulp, up to 6·10¹⁵ ulp for `mean(1e16, 1, −1e16) = 0` (exactly 1/3). Candidate: correctly rounded
  sums and means (exact accumulation), as the port plan's P12 anticipates. The port reproduces 1.1.0's sums.
- The accuracy report (M2a part 1) also measures cancellation in 1.1.0's models: `logistic_growth`'s `r·N·(1 − N/K)`
  loses up to 97 ulp near N = K, `sir_step`'s `βSI − γI` up to 168 ulp, and `herd_immunity_threshold` up to 16 ulp
  near R₀ = 1. Candidate: forms that avoid the cancellation (r·N·(K − N)/K, for one), each its own decision, since
  the port reproduces 1.1.0's forms. And `bass_diffusion` past 2⁵³ people: `adopters as f64` and
  `population as f64` can round to the same double, so F = 1 and the rate is 0 where it is not (2⁵³ + 1 of 2⁵³ + 3).
  Candidate: F computed from the exact ratio of the integers.
- The accuracy report (M2b part 1) finds a decision and two statistics that rounding moves:
  - `opinion::deffuant_interaction` tests `|opinion2 − opinion1| < threshold` on the rounded difference. 0.1 and 0.9
    with threshold 0.8 should interact, since the doubles differ by 0.8000000000000000166, but the difference rounds to
    0.8 and they don't. So do 5e-324 and 0.5 at threshold 0.5. That is 15 of the corpus's 1,069 Deffuant rows.
    Candidate: compare the exact difference (a two-sum gives it). Otherwise the steps stay within 8 ulp of exact.
  - `opinion::echo_chamber_index` divides the variance's sum by a rounded mean. For two opinions one ulp apart, the
    mean rounds onto one of them and the index doubles (6.2·10⁻³³ against 3.1·10⁻³³). Over 1,000 opinions at the
    poles it loses 131 ulp. Candidate: a compensated or exact two-pass variance.
  - `inequality::gini_coefficient` and `lorenz_curve` lose up to 18 ulp in their running sums over 1,000–2,000
    incomes. Candidate: exact accumulation, as for `mean`.
- The accuracy report (M3c part 1) finds `network::average_clustering_coefficient` summing rounded coefficients:
  up to 91.5 ulp from the exact mean over Barabási-Albert(2000, 10, 7), 14 over Watts-Strogatz(100, 98, 1). Each
  coefficient alone is correctly rounded. Candidate: exact accumulation of the rationals, as for `mean`.
- The accuracy report (M3c part 2) finds `network::betweenness_centrality`'s float accumulation (σ and δ summed in
  binary64 over Brandes's order) up to 4.5 ulp from the exact Σ σ_st(v)/σ_st; 22 of 494 outputs are not correctly
  rounded. Candidate: exact path counts (integers) and rational dependencies, or a compensated sum.
- The accuracy report (M4a part 2) finds two more in `collective`:
  - `math::mean`'s overflow fallback, Σ (x / n), can overflow itself, since x / n can round up. So
    `wisdom_of_crowds` gives +∞ for the mean of [MAX, MAX, MAX] and of twenty MAXes (exactly MAX), where 1.1.0's doc
    says a mean of finite estimates can't overflow (its test's two MAXes halve exactly). Candidate: scale by a power
    of two, which is exact, before summing, or the exact mean. Cancellation reaches it too, as for `mean`:
    [1, 10¹⁶, −10¹⁶] × 4 gives 0 for 1/3.
  - `collective::jury_theorem`'s log-space sum loses accuracy as the jury grows. The running log-factorials' rounding
    grows with n, and `exp` turns an absolute error in a logarithm into a relative one: about 3 ulp up to n = 5, 59 at
    25, 924 at 101 and 5.9·10⁵ at 5000, with 155 of 522 outputs correctly rounded. Candidate: the terms by the
    recurrence C(n, k + 1) = C(n, k)·(n − k)/(k + 1) with a compensated sum, or a regularized incomplete beta function.
- The accuracy report (M4b part 1) finds `coordination::public_goods_round` within 2.9 ulp of the exact payoffs
  (e − cᵢ) + m·Σc/n, with 825 of 1,352 outputs correctly rounded. There are three roundings: the pool's running sum,
  the share's product and quotient, and the payoff's subtraction and addition. Candidate: exact accumulation, as for
  `mean`.
- The accuracy report (M4b part 2) finds `coordination::tragedy_of_commons_round`'s payoffs up to 110 ulp from the
  exact eᵢ · (K − E) − c · eᵢ, with 393 of 1,285 outputs correctly rounded. The unit margin (K − E) − c cancels when
  the extractions nearly exhaust the surplus: a margin of −10.9 against E ≈ 361 carries E's rounding error into every
  payoff. Candidate: an exact (or compensated) sum and margin. `repeated_game_discount`, in contrast, is within 1.1
  ulp: its `exp_m1` branch does what 1.1.0's comment says.
- The accuracy report (M5a part 1) finds `coalition::shapley_value` up to 247 ulp from the exact Σ_S |S|!(n − |S| −
  1)!/n! · (v(S ∪ {i}) − v(S)), with 95 of 156 outputs correctly rounded. A player's value is a sum of 2ⁿ⁻¹ weighted
  marginals, and where it is small next to them it carries their rounding: φ = 0.073 from marginals near ±10 at n = 7.
  The weights' recurrence adds a few ulp of its own (the |S|² game's 10 comes out 10.00000000000002). Candidate: exact
  accumulation, or the weights as exact rationals.
- The accuracy report (M5b part 1) finds three things in trust.rs:
  - `trust::trust_decay` is up to 49.8 ulp from the exact t · e^(−r·s), with 114 of 178 outputs correctly rounded.
    `exp` is correctly rounded, but its argument −r·s is a rounded product, and `exp` turns the product's absolute
    error into a relative one of |r·s| times it (r·s ≈ 74.5 at the worst row). Candidate: the product split exactly
    (an fma or Dekker's two-product) and e^(hi + lo) as e^hi · (1 + lo).
  - `trust::betrayal_impact` is up to 6.1 ulp from the exact max(−1, t − s·|t|), with 214 of 260 outputs correctly
    rounded. t − s·|t| cancels as s nears 1 (0.3 − 0.9·0.3 gives 0.02999999999999997). Candidate: t·(1 − s) for
    t ≥ 0 and t·(1 + s) for t < 0; 1 − s is exact for s ≥ 0.5 (Sterbenz), so one rounding remains.
  - `trust::reputation_aggregate` returns 0 for a network edited to hold a NaN level among the target's relations: Σ|t|
    is NaN, `total > 0.0` is false, and the score falls back to "no trusters", discarding every other relation. A
    network read from JSON or built by `add_trust` can't hold one. Candidate: run `validate()` first, or return
    NaN.
- The accuracy report (M5b part 2) finds `trust::trust_propagation` within 1.6 ulp of the exact best walk, with 254 of
  305 outputs correctly rounded. Each relation rounds twice (value · t, then · decay), so a walk of k relations
  carries 2k roundings. Candidate: none needed. Multiplying by the decay once per walk length, or carrying the
  product exactly, would round once.
- The accuracy report (M6 part 1) finds four things in contagion.rs:
  - `contagion::hatfield_contagion_step` with subnormal weights: w · v_j underflows, so 0.8 · 5·10⁻³²⁴ rounds to
    5·10⁻³²⁴ and the expressed mean Σw·v_j / Σw comes out 1.0 instead of 0.8 (3.6·10¹⁴ ulp on the agent's new
    valence). Other weights stay within 3.5 ulp. Candidate: scale the weights by the largest |w|, a power of two, before
    summing.
  - `contagion::sis_endemic_equilibrium` is up to 6.7 ulp off: 1 − γ/β cancels as β nears γ. Candidate: (β − γ)/β,
    whose subtraction is exact when γ ≥ β/2 (Sterbenz), one rounding.
  - `contagion::mood_propagation` is up to 17 ulp off: m + dt·Σ w(m_j − m) − dt·decay·(m − ½) cancels. Candidate:
    exact accumulation, as for `mean`.
  - `contagion::sis_step` is up to 5.6 ulp off: the flow βSI − γI cancels (0.42 − 1.05), as `sir_step`'s does.
- The accuracy report (M6 part 2) measures `contagion::contagion_threshold` against 1/ρ, ρ the Perron root isolated
  from the characteristic polynomial in rationals. The power iteration stops when successive norms differ by 10⁻¹⁰
  of the norm, which bounds the change, not the error: where the estimate converges slowly the error is that change
  over (1 − r), r the convergence ratio. A symmetric network's threshold is within 7·10⁶ ulp (under 10⁻⁹ relative);
  a directed network's, through the shifted retry, within 2.9·10⁹ ulp (3·10⁻⁷ relative; the 4-cycle 1, 2, 3, 4
  gives 0.4518009849 for 24^(−1/4) = 0.4518010018). Candidate: stop on the residual ‖Av − λv‖, extrapolate (Aitken),
  or, for a directed network, an eigenvalue solver; the threshold is a spreading-rate estimate, so 10⁻⁷ rarely matters.
- `collective::jury_theorem` rejects `p <= 0.5`, although the majority-correct
  probability is well defined for any `p` (only the theorem's monotone
  improvement needs `p > 0.5`).
- `population::herd_immunity_threshold` returns a negative value for
  `R0 < 1` instead of clamping to 0.
- `population::sir_step`, `r_naught`, `contagion::sis_step` and
  `sis_endemic_equilibrium` reject `beta = 0` / `gamma = 0`, which are valid
  degenerate models (no transmission; SI model).
- `coalition::CoalitionStructure` does not check that it is a partition
  (duplicate or missing players are accepted).
- `network::SocialNetwork::add_edge` allows parallel edges. Clustering treats
  the graph as simple, but `degree`, `edge_count` and `density` count every
  parallel edge.
- `network::watts_strogatz` checks a candidate rewiring target with a
  linear scan of the node's neighbors, so near-complete lattices
  (`k ≈ n`) cost `O(n²)` per rewired edge. A marker array would make it O(1).
- `group::social_loafing` (log model with a 10% floor), `groupthink_risk` and
  `collective_intelligence` use modelling weights, not empirical estimates.
  Candidate: Latané (1981) social impact power law `I ∝ N^t`, `t < 1`.

## v1.2.0 (Next)

- [ ] `betweenness_centrality_all` — Brandes computes every node's
      centrality in the same pass that the single-node function already runs
- [ ] Erdos-Renyi random graph generator
- [ ] Community detection (modularity-based Louvain)
- [ ] SEIR epidemiological model
- [ ] Voter model simulation
- [ ] Multi-round evolutionary game theory
- [ ] Approval voting, instant-runoff voting

## v1.3.0 (Future)

- [ ] Directed network type (`DirectedNetwork`)
- [ ] Temporal/dynamic networks (edge timestamps)
- [ ] Schelling segregation model
- [ ] Axelrod culture model
- [ ] Power-law degree distribution fitting
- [ ] Network motif detection
- [ ] `hisab` integration for advanced math (re-add the dependency when used)
- [ ] `pramana` integration for statistics (re-add the dependency when used)
