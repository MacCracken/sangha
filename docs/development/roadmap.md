# Roadmap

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
