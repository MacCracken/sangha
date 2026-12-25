# Roadmap

sangha 2.x is the Cyrius library. The work after the port runs on three lines, each released on its own:
- **2.0.x, upkeep.** No API change, and the values stay 1.1.0's, bit for bit.
- **2.1, accuracy and model decisions.** The values move from 1.1.0's arithmetic towards the exact answer, and six
  of 1.1.0's model choices are reopened, each as its own decision. No signature changes.
- **2.2 onward, features.** New models and measures, additive only.

Every item lands by the port's method: two independent Python models (`gen.py`, `validate.py`) on MPFR write and
check the golden rows, the port matches them on three targets, and the benchmark record measures the cost.

## v2.0.0 — the Cyrius port (complete 2026-12-03)

sangha is ported to Cyrius; Rust 1.1.0 is the last Rust release and the functional spec, frozen in `rust-old/`. The
plan of record is [`sangha-port-plan.md`](sangha-port-plan.md) (P1–P13 accepted 2026-12-02; ADRs 004–008), and the
record of each milestone is in [`state.md`](state.md) and [`port-parity.md`](port-parity.md). Milestones: M0 prep and
scaffold, M1 foundation, M2 scalar models, M3 social networks, M4 collective choice and coordination, M5 coalitions and
trust, M6 contagion, M7 release 2.0.0, all done.

## v2.0.1 — the P(-1) pass (2026-12-03)

Four independent reviews of `src/` (security, the two halves of the paths the golden corpus can't reach, and
performance), with external research for this roadmap. The repairs: the JSON readers bound their own nesting depth,
two network outputs that could overwrite the network are refused, six record types edited into a malformed slice no
longer crash, the JSON arena and the bump allocator stay within their limits, and a VoteResult document without its
`winner` reads as None, as serde reads it. Nine performance changes, each giving the same bits as before. The
CHANGELOG has the list and the numbers.

## v2.0.2 — bhava's re-pin (2026-12-09)

A patch for bhava's Cyrius port, which pins sangha under its `sociology` feature. pramana 2.0.2's copy of kimiya
2.0.2's correctly rounded set is re-vendored, and sangha's three lookup tables are `const` string literals, as
kimiya's are: a program that includes sangha holds 58,144 B less static data. The migration guide maps bhava 2.1.0's
calls. No API change, and every public function's result is 2.0.1's bit for bit. The CHANGELOG has the numbers.

## v2.0.3 — cyrius 6.7.24, and the stand-ins gone (2026-12-24)

The toolchain moved from cyrius 6.7.18 to 6.7.24, with ganita 1.5.1 and bayan 1.11.7. Those carry every fix that ten of
the port plan's twelve ledger rows waited for, so the vendored `src/crmath.cyr` and `src/fmtf.cyr`, the JSON pre-pass
and the word-by-word copies are gone, and ganita's, bayan's and the stdlib's own functions run in their place. The
generators' lists start in the table's own block, the slab that M3's review had to decline. No API change; every
golden row holds, and two documents that 2.0.2 refused now read as in Rust. The CHANGELOG has the list and the numbers.

## 2.0.x — upkeep

- **Retire `rust-old/`** (the maintainer), after carrying over the architecture overview and the bench baseline.
- **bhava's re-pin.** bhava's Cyrius port has moved to 2.0 and pins 2.0.2. 2.0.3 needs cyrius 6.7.24's stdlib, so
  bhava takes it when its own pin moves.
- **The two open upstream requests.** The port plan's §8 ledger has two open rows: checked arithmetic that reports an
  overflow (L5), and u128 → f64 (L6). Both drafts wait for the maintainer to file them. Each stand-in, a few lines,
  converts when cyrius ships the function, and its parity rows are re-run.
- **Performance, the same bits:**
  - `watts_strogatz` tests a rewiring target with a linear scan of the node's neighbours, so near-complete lattices
    (k ≈ n) cost O(n²) per rewired edge. A marker array makes the test O(1), and the network is the same for every
    seed (P10).
  - A streaming JSON reader. Today a reader builds bayan's whole tree first, in up to about 40 bytes a byte of text
    (SECURITY.md). It no longer waits for bayan: since 1.11.3, `bayan_json_stream_parse_opts_a` reports a
    document's values as it parses, through a caller's Allocator and with a nesting limit. What is left is sangha's:
    readers on events for its 26 types, giving every golden row's answer.
  - 2.0.1 declined two changes, each for a second copy of a loop: the trimmed mean mapping its keys inside its sum
    (about −4 %) and betweenness without its per-entry test (about −5 %). Take them only if a later change makes
    them free.

## 2.1 — accuracy

The accuracy report ([`accuracy-report.md`](accuracy-report.md), `scripts/oracle/exact.py`) measures every float
output of 117 functions against its exact answer: 145,591 of 172,013 are correctly rounded. The rest are 1.1.0's own
arithmetic, which the port reproduces on purpose (P11). 2.1 changes that arithmetic, function by function.

**First, an ADR.** ADR-004 makes each golden value its function in 1.1.0's operation order. 2.1 needs a successor
that makes the exact answer the reference for the functions it changes: the golden row becomes the exact value,
rounded, and the function's tolerance class tightens to match. P11 then binds the functions left as they are, and the
seeded generators stay bit-identical (P10). The 2.0.x line keeps 1.1.0's bits for any consumer that needs them. Each
change is its own decision, with an ADR-005 row and a CHANGELOG entry giving its error before and after.

**The building blocks are in ganita.** They are its private functions, so 2.1 either asks ganita for public names or
writes its own short copies: Knuth's TwoSum (`_gcr_two_sum`), Dekker's TwoProduct with Veltkamp's split
(`_gcr_two_prod`, for |a|, |b| < 2⁹⁹⁶ with no underflow), the correctly rounded sum of three doubles by rounding to odd
(`_gcr_rn3`; Boldo & Melquiond, IEEE TC 57(4), 2008), and an `exp` core that takes a double-double argument
(`_gcr_exp_core`, |xh| < 1180, |xl| ≤ 2⁻⁴²). The stdlib has a fused multiply-add since cyrius 6.7.23, `f64_fma`, the
same bits on every target, so a TwoProduct can also be p = a·b with e = fma(a, b, −p).

### 2.1.0 — exact sums

One kernel serves most of the findings: an exact accumulator, then the mean as the correctly rounded S/n from the
exact sum. Neal's small superaccumulator (arXiv:1505.05571, 2015) is exact and order-independent. Shewchuk's
expansions (DCG 18, 1997) are the method behind Python's `math.fsum`. The quotient: q = RN(S/n), the remainder
S − q·n exactly by TwoProduct, then q corrected. Neumaier's compensated sum is a cheap fallback, but not correctly
rounded. The measured findings it fixes:
- **`math::mean` and every 1.1.0 sum** (`iter::sum` from −0.0, left to right) lose accuracy under cancellation: 65 of
  131 such outputs are off by more than 0.5 ulp, up to 6·10¹⁵ ulp for `mean(1e16, 1, −1e16)` = 0 (exactly 1/3). The
  exact accumulator's range is wider than a double's, so the sum can't overflow either.
- **`mean`'s overflow fallback**, Σ (x / n), overflows itself where x / n rounds up: `wisdom_of_crowds` gives +∞ for
  the mean of [MAX, MAX, MAX] and of twenty MAXes (exactly MAX), where 1.1.0's doc says a mean of finite estimates
  can't overflow. [1, 10¹⁶, −10¹⁶] × 4 gives 0 for 1/3. A power-of-two pre-scale is an exact stopgap.
- **`inequality::gini_coefficient`** computes 2·Σ i·y / (n·Σy) − (n + 1)/n, which cancels for near-equal incomes (its
  `max(0)` hides the sign), and divides every income by the largest, a rounding each. Up to 18 ulp over 1,000–2,000
  incomes. Candidate: G = Σ (2i − n − 1)·y₍ᵢ₎ / (n·Σy), whose integer weights make each product exact in the
  accumulator, then one division; scale by the largest income's power of two, which is exact (Damgaard & Weiner,
  Ecology 81, 2000).
- **`inequality::lorenz_curve`**, up to 18 ulp in its running sums. The incomes are non-negative, so the sums are
  well conditioned: Neumaier prefix sums and the power-of-two scale give about 1.5 ulp (Higham, *Accuracy and
  Stability*, §4.3).
- **`opinion::echo_chamber_index`** divides the variance's sum by a rounded mean. For two opinions one ulp apart the
  mean rounds onto one of them and the index doubles (6.2·10⁻³³ against 3.1·10⁻³³); over 1,000 opinions at the poles
  it loses 131 ulp. Candidate: the corrected two-pass variance Σd² − (Σd)²/n on the exact mean, the squares by a
  compensated dot product (Chan, Golub & LeVeque, Am. Stat. 37(3), 1983; Ogita, Rump & Oishi, SIAM J. Sci. Comput.
  26(6), 2005). Two values an ulp apart then give Δ²/4 exactly.
- **`network::average_clustering_coefficient`** sums rounded coefficients: up to 91.5 ulp from the exact mean over
  Barabási-Albert(2000, 10, 7), 14 over Watts-Strogatz(100, 98, 1). Each coefficient alone is correctly rounded.
  Candidate: each coefficient as a double-double (the quotient and its exact remainder), summed, then one division.
- **`coordination::public_goods_round`**, within 2.9 ulp of the exact (e − cᵢ) + m·Σc/n (825 of 1,352 correctly
  rounded): three roundings, the pool's running sum, the share, the payoff. Candidate: Σc exact, the share in
  double-double, the payoff by `rn3`.
- **`coordination::tragedy_of_commons_round`**, up to 110 ulp from the exact eᵢ·(K − E) − c·eᵢ (393 of 1,285
  correctly rounded). The unit margin (K − E) − c cancels when the extractions nearly exhaust the surplus: a margin of
  −10.9 against E ≈ 361 carries E's rounding into every payoff. Candidate: the margin exact in the accumulator, the
  payoff by TwoProduct and `rn3`. (`repeated_game_discount` is within 1.1 ulp already: its `exp_m1` branch does what
  1.1.0's comment says.)
- **`coalition::shapley_value`**, up to 247 ulp from the exact value (95 of 156 correctly rounded). A player's value is
  a sum of 2ⁿ⁻¹ weighted marginals, and where it is small next to them it carries their rounding: φ = 0.073 from
  marginals near ±10 at n = 7. The weights' recurrence adds a few ulp (the |S|² game's 10 comes out
  10.00000000000002). Candidate: group by coalition size, φᵢ = (1/n)·Σₛ [Σ_{|S|=s} marginal] / C(n − 1, s), each
  inner sum exact, the divisions by exact integers in double-double, one rounding. About 2–3× the cost; Σφ = v(N)
  still need not hold bit for bit.
- **`contagion::mood_propagation`**, up to 17 ulp: m + dt·Σ w(m_j − m) − dt·decay·(m − ½) cancels. Candidate: every
  term into one double-double accumulation, rounded once, at about 10 flops more per edge.

### 2.1.x — the scalar models

Each is a few flops on the building blocks above.
- **`population::logistic_growth`**'s r·N·(1 − N/K) loses up to 97 ulp near N = K. Candidate: r·N·((K − N)/K),
  dividing first; K − N is exact near K (Sterbenz), about 1.5 ulp, and N·(K − N) can't overflow. The step's N + N·g
  by TwoProduct and `rn3`.
- **`population::sir_step`** (βSI − γI, up to 168 ulp; about 33 over a 500-frame trajectory) and
  **`contagion::sis_step`** (up to 5.6 ulp, 0.42 − 1.05). Candidate: the flow as I·RN(βS − γ), with βS − γ by
  TwoProduct and `rn3` (correctly rounded), within about 1 ulp; ds = −di keeps S + I (+ R) conserved (Jeannerod,
  Louvet & Muller, Math. Comp. 82, 2013).
- **`population::herd_immunity_threshold`** (up to 16 ulp near R₀ = 1) and **`contagion::sis_endemic_equilibrium`**
  (6.7 ulp as β nears γ). Candidates: (R₀ − 1)/R₀ and (β − γ)/β. The subtraction is exact where the cancellation
  occurs (Sterbenz), so one rounding remains there.
- **`trust::betrayal_impact`**, up to 6.1 ulp from max(−1, t − s·|t|) (214 of 260 correctly rounded): 0.3 − 0.9·0.3
  gives 0.02999999999999997. Candidate: `rn3`(t, −p, −e) with (p, e) = TwoProduct(s, |t|), correctly rounded for
  every s. (t·(1 − s) is correctly rounded only for s ≥ 0.5.)
- **`trust::trust_decay`**, up to 49.8 ulp from t·e^(−r·s) (114 of 178 correctly rounded). `exp` is correctly rounded,
  but its argument is a rounded product, and `exp` turns the product's absolute error into a relative one |r·s| times
  as large (r·s ≈ 74.5 at the worst row). Candidate: TwoProduct(−r, s) as the core's (xh, xl), the result times t,
  one rounding with Ziv's test. About 1.2× the cost.
- **`opinion::deffuant_interaction`** tests |opinion2 − opinion1| < threshold on the rounded difference: 0.1 and 0.9
  at threshold 0.8 should interact (the doubles differ by 0.8000000000000000166), but the difference rounds to 0.8.
  So do 5e-324 and 0.5 at 0.5: 15 of the corpus's 1,069 rows. Candidate: the rounded test is exact unless
  RN(Δ) = threshold, and there TwoSum's error term decides. About 6 flops, on equality only. The update o + μΔ by
  TwoProduct and `rn3`.
- **`coordination::folk_theorem_threshold`** decides δ ≥ (T − R)/(T − P) on a rounded quotient. Candidate:
  compare δ·(T − P) with T − R exactly. (Not in the accuracy report: it is a decision, not a float output.)
- **`influence::bass_diffusion`** past 2⁵³ people: `adopters as f64` and `population as f64` can round to the same
  double, so F = 1 and the rate is 0 where it is not (2⁵³ + 1 of 2⁵³ + 3). Candidate: N − a in integers, F and
  1 − F as integer ratios in double-double. Low priority.
- **`contagion::hatfield_contagion_step`** with subnormal weights: w·v_j underflows, so 0.8·5·10⁻³²⁴ rounds to
  5·10⁻³²⁴ and the expressed mean comes out 1.0 for 0.8 (3.6·10¹⁴ ulp). Other weights stay within 3.5 ulp. Candidate:
  scale the weights by the largest |w|'s power of two, and form D = Σ w(v_j − vᵢ) directly by a compensated dot
  product, since Σwv − v·Σw cancels.
- **`collective::jury_theorem`**'s log-space sum loses accuracy as the jury grows: about 3 ulp up to n = 5, 59 at 25,
  924 at 101 and 5.9·10⁵ at 5,000 (155 of 522 correctly rounded). Candidate: double-double terms with a separate
  exponent, the first C(n, m)·pᵐ·qⁿ⁻ᵐ by double-double products (q = 1 − p is exact), then
  tₖ₊₁ = tₖ·(n − k)/(k + 1)·(p/q): about 3n·2⁻¹⁰⁴, faithful at any n, O(n) with no `ln` or `exp`. (A regularized
  incomplete beta, TOMS 708, gives about 14 digits from about 1,500 lines.) Also expose 1 − P, which rounds away
  when P ≈ 1.
- **`network::betweenness_centrality`**, up to 4.5 ulp from the exact Σ σ_st(v)/σ_st (22 of 494 not correctly
  rounded). σ is an exact integer below 2⁵³ (add the bound check). Candidate: the δ recursion in double-double and a
  compensated sum across sources, safe since every term is ≥ 0: about 3× the accumulation's flops.
- **`trust::reputation_aggregate`** returns 0 for a network edited to hold a NaN level among the target's relations:
  Σ|t| is NaN, `total > 0.0` fails, and every other relation is discarded. A network read from JSON or built by
  `add_trust` can't hold one. Candidate: validate first and return the error (a NaN result would break the library's
  no-NaN convention).
- **`contagion::contagion_threshold`** stops its power iteration when successive norms differ by 10⁻¹⁰ of the norm,
  which bounds the change, not the error. A symmetric network's threshold is within 7·10⁶ ulp (under 10⁻⁹ relative);
  a directed one's, through the shifted retry, within 2.9·10⁹ ulp (3·10⁻⁷ relative; the 4-cycle 1, 2, 3, 4 gives
  0.4518009849 for 24^(−1/4) = 0.4518010018). Candidate: stop on the Collatz–Wielandt bracket
  min (Ax)ᵢ/xᵢ ≤ ρ ≤ max (Ax)ᵢ/xᵢ, a certified bound for any A ≥ 0 and x > 0 (Horn & Johnson, *Matrix Analysis*,
  §8.1), at O(n) a step; per strongly connected component (Tarjan) for a directed network; for a symmetric one, the
  Rayleigh quotient with a residual bound, which converges twice as fast (Parlett). Expect a certified 10⁻¹³, not a
  correctly rounded result.
- **Low priority:** `group::groupthink_risk` as (4c + 3i + 3b)/10 by TwoProduct, `rn3` and a corrected division (the
  decimal weights 0.4 and 0.3 cost 1.2 ulp); `social_loafing`'s 1 − L·ln n with ln n in double-double.
- **No change needed:** `trust::trust_propagation` is within 1.6 ulp of the exact best walk (254 of 305 correctly
  rounded): each relation rounds twice (value·t, then ·decay). A double-double product per hop would make the maximum
  pick the exactly best walk.

### 2.1 — model decisions

1.1.0's audit left these as they are, since changing them is a design decision, not a bug fix. Each changes what a
function accepts or returns, so each needs its own ADR-005 row and golden rows.
- **Distrust propagation.** `trust::trust_propagation` takes the literal maximum over signed path products. When the
  target is reachable only through distrust, it prefers the *weakest* distrust, including through weaker trust
  prefixes. Candidate: one-step distrust (Guha, Kumar, Raghavan & Tomkins, WWW 2004): distrust ends a path and is
  never propagated.
- **`collective::jury_theorem` for p ≤ 0.5.** The majority-correct probability is well defined for any p; only the
  theorem's monotone improvement needs p > 0.5.
- **`population::herd_immunity_threshold` for R₀ < 1** returns a negative value. Candidate: clamp it to 0.
- **β = 0 and γ = 0.** `population::sir_step`, `r_naught`, `contagion::sis_step` and `sis_endemic_equilibrium` refuse
  them, though they are valid degenerate models (no transmission; the SI model).
- **`coalition::CoalitionStructure`** doesn't check that it is a partition: duplicate or missing players are accepted.
- **Parallel edges.** `network::SocialNetwork::add_edge` allows them. Clustering treats the graph as simple, but
  `degree`, `edge_count` and `density` count every parallel edge. Candidate: refuse them, or document a multigraph.

## 2.2 onward — features

Additive: new functions and types, golden rows from both models for each. In rough priority order, from 1.x's
roadmap and the external research (2026-12-03).
- **Consumer conveniences** (bhava's sibling survey, 2026-12-08). Each is a new public function, so 2.2, not 2.0.x,
  which makes no API change. None changes a value.
  - `sng_adjacency_clear(a)`, every list emptied and its block kept, and `sng_adjacency_reserve(a, node, extra)`, the
    private `_sng_adj_reserve` with the node check. A caller whose topology changes between steps could then rebuild
    an adjacency with no allocation. bhava measured 1,000 nodes × 10 entries: a new build 362–367 µs, reserved first
    235–240 µs, cleared and refilled 154–155 µs. A test must show the heap unmoved across a clear and a rebuild.
    Today a caller keeps its `SngAdjacency`, as the migration guide says.
  - A public read-out of the scratch pool (`_sng_scratch_bytes`, `_sng_scratch_claimed`, `_sng_alloc_live_blocks`),
    and `sng_scratch_release()` to free its idle slots. Each of the eight slots grows to the larger of twice its size
    and the claim (a claim up to 1 MiB), so up to about 2 MiB a slot and 16 MiB in all, and is never freed. A
    long-running consumer's leak test can't measure it through a public name today.
  - `sng_shapley_value_into(game, out, cap)`, the n values into the caller's buffer. The borrowed game is already
    documented (the migration guide): a caller-filled `SngCoalitionGame` checked by `sng_coalition_game_validate`,
    with no copy.
- **Networks:**
  - `betweenness_centrality_all`: Brandes already computes every node's in the pass the single-node function runs;
  - Erdős–Rényi in O(n + m) (Batagelj & Brandes, PRE 71, 2005);
  - communities by **Leiden**, not Louvain, which can return disconnected communities (Traag, Waltman & van Eck,
    Sci. Rep. 9, 2019);
  - closeness, eigenvector and PageRank centrality; connected components and the k-core; global transitivity;
  - weighted paths (Dijkstra): weights are stored today but paths, clustering and betweenness ignore them;
  - the configuration model and the stochastic block model;
  - a directed network type (`DirectedNetwork`), and temporal networks (edge timestamps);
  - power-law degree fitting by maximum likelihood with a KS test, never log-log regression (Clauset, Shalizi &
    Newman, SIAM Rev. 51, 2009); network motifs.
- **Epidemics and diffusion:** SEIR, SIRS and vital dynamics; closed forms (the logistic N(t), the SIR final size by
  Lambert W, the peak); stochastic network SIS/SIR (Gillespie); threshold cascades (Granovetter 1978; Watts, PNAS
  2002); independent cascade and linear threshold (Kempe, Kleinberg & Tardos 2003); Bass's cumulative F(t) and its
  peak time ln(q/p)/(p + q).
- **Opinion:** the voter model; Hegselmann–Krause (JASSS 2002); DeGroot and Friedkin–Johnsen; the q-voter;
  polarization measures (Esteban–Ray); Schelling segregation; Axelrod's culture model.
- **Games:** mixed equilibria (2×2 in closed form, support enumeration beyond); m×n games; iterated tournaments with
  noise, more strategies (WSLS, Grim, GTFT) and custom payoffs; evolutionary dynamics (replicator, Moran).
- **Coordination:** public goods with punishment (Fehr & Gächter, AER 2000); threshold public goods and the stag hunt;
  English, Dutch and all-pay auctions, reserve prices, VCG.
- **Coalitions:** Banzhaf and Shapley–Shubik indices by the weighted-voting recurrence; sampled Shapley values for
  large n (Castro, Gómez & Tejada, Comput. Oper. Res. 36, 2009); the nucleolus and the least core.
- **Collective choice:** approval and instant-runoff voting; Copeland, Schulze and ranked pairs; truncated ballots;
  heterogeneous and correlated juries (Grofman, Owen & Feld 1983; Ladha 1992); the surprisingly popular answer
  (Prelec, Seung & McCoy, Nature 2017).
- **Trust:** EigenTrust (Kamvar, Schlosser & Garcia-Molina 2003); beta reputation and subjective logic (Jøsang &
  Ismail 2002); TidalTrust.
- **Groups and influence:** Latané's social impact I = s·Nᵗ, t < 1 (Am. Psychol. 1981) and its dynamic form (Nowak,
  Szamrej & Latané 1990); Steiner's process loss.
- **Inequality:** Theil and the mean log deviation; Atkinson; Palma and top shares; the weighted Gini.
- **Statistics:** pramana (now Cyrius) where a model needs it, in place of 1.x's retired Rust `pramana` and `hisab`
  features.

## Model caveats (documented, not defects)

What the models are, for a consumer choosing one. Each is 1.1.0's design, and the port keeps it. Notes on these
belong in the docs (2.0.x); new models that lift them are under 2.2.
- `contagion_threshold`'s 1/λ_max is the mean-field (NIMFA) threshold, a lower bound on the exact SIS threshold
  (Van Mieghem, Omic & Kooij, IEEE/ACM ToN 17, 2009).
- `find_nash_equilibria` finds pure equilibria only, so matching pennies has none.
- `folk_theorem_threshold` is the grim-trigger condition.
- `jury_theorem` counts a tied even jury as wrong; some authors count a tie as ½.
- `echo_chamber_index` is the variance normalized by its maximum, 0.25, not a network measure of echo chambers
  (Cinelli et al., PNAS 2021): a 0.3/0.7 split scores 0.16.
- `gini_coefficient` is the population Gini; a sample's is n/(n − 1) times it (Deltas, REStat 85, 2003).
- `social_loafing`'s ln n law never saturates, where Ingham et al. (1974) found the loss levels off after about three
  members. `groupthink_risk` and `collective_intelligence` use modelling weights, not empirical estimates.
- `conformity_threshold`'s 1 − e^(−N/2) is sangha's own saturating form, not a fit to Asch's data (Bond & Smith,
  Psychol. Bull. 1996).
- `hatfield_contagion_step` is sangha's own model: Hatfield, Cacioppo & Rapson (1993) publish no equations.
- The step functions are forward Euler, first order. `sir_step` clamps at zero, which hides an overshoot when dt·β > 1.
  `mood_propagation` with non-negative weights is monotone only when dt·(Σw + decay) ≤ 1, and its clamp to [0, 1]
  hides an overshoot past that.
- `reputation_aggregate` weights each relation by t·|t|, a modelling choice.

## v1.1.0 (released 2026-12-01)

The last Rust release, frozen in `rust-old/`.
- MSRV 1.100, dependency refresh, genuine `no_std + alloc` support; unused `tracing`, `tracing-subscriber`, `hisab`,
  `pramana` dependencies removed.
- P(-1) audit: Watts-Strogatz rewiring probability, Barabási-Albert `m = 1`, tragedy-of-commons payoff consistency,
  signed trust propagation, betrayal direction, panic-free handling of edited and deserialized structures, overflow
  reporting, allocation-free validation on hot paths.
- See the CHANGELOG for the full list.
