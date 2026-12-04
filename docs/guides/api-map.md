# sangha 1.1.0 → 2.0.0: the API map

> **Generated** by `python3 -I -B scripts/surface_parity.py . --write`; the gates check it is current. Every
> public item of the Rust crate 1.1.0 (`rust-old/src/`) beside the Cyrius names that carry it, module by
> module. The [migration guide](migration-2.0.md) explains the rules;
> [ADR-005](../adr/005-port-api-divergences.md) lists every deliberate difference.

## `error`

| Rust 1.1.0 | Cyrius 2.0.0 |
|---|---|
| `enum SanghaError` | `SngErr` |
| `SanghaError: Serialize` | `sng_error_to_json(…)` |
| `SanghaError: Deserialize` | `sng_error_from_json(…)` |
| `SanghaError: Display` | `sng_error_message(…)`, `sng_error_name(…)`, `SngError` |
| `type Result` | lib/result.cyr's value-form Result, with SNG_ERR_* codes (ADR-005 row 1) |
| `SanghaError::InvalidNetwork` | `SNG_ERR_INVALID_NETWORK` |
| `SanghaError::InvalidPopulation` | `SNG_ERR_INVALID_POPULATION` |
| `SanghaError::SimulationFailed` | `SNG_ERR_SIMULATION_FAILED` |
| `SanghaError::ComputationError` | `SNG_ERR_COMPUTATION_ERROR` |

## `population`

| Rust 1.1.0 | Cyrius 2.0.0 |
|---|---|
| `logistic_growth` | `sng_logistic_growth(…)` |
| `logistic_growth_step` | `sng_logistic_growth_step(…)` |
| `struct SirState` | `SngSirState` |
| `SirState: Serialize` | `sng_sir_state_to_json(…)` |
| `SirState: Deserialize` | `sng_sir_state_from_json(…)` |
| `SirState::new` | `sng_sir_state_new(…)` |
| `sir_step` | `sng_sir_step(…)` |
| `r_naught` | `sng_r_naught(…)` |
| `herd_immunity_threshold` | `sng_herd_immunity_threshold(…)` |
| `sir_trajectory` | `sng_sir_trajectory(…)` |

## `influence`

| Rust 1.1.0 | Cyrius 2.0.0 |
|---|---|
| `conformity_threshold` | `sng_conformity_threshold(…)` |
| `social_proof_weight` | `sng_social_proof_weight(…)` |
| `bass_diffusion` | `sng_bass_diffusion(…)` |

## `group`

| Rust 1.1.0 | Cyrius 2.0.0 |
|---|---|
| `enum TuckmanStage` | `SngTuckmanStage` |
| `TuckmanStage: Serialize` | `sng_tuckman_stage_to_json(…)` |
| `TuckmanStage: Deserialize` | `sng_tuckman_stage_from_json(…)` |
| `social_loafing` | `sng_social_loafing(…)` |
| `groupthink_risk` | `sng_groupthink_risk(…)` |
| `collective_intelligence` | `sng_collective_intelligence(…)` |
| `TuckmanStage::Forming` | `SNG_TUCKMAN_STAGE_FORMING` |
| `TuckmanStage::Storming` | `SNG_TUCKMAN_STAGE_STORMING` |
| `TuckmanStage::Norming` | `SNG_TUCKMAN_STAGE_NORMING` |
| `TuckmanStage::Performing` | `SNG_TUCKMAN_STAGE_PERFORMING` |
| `TuckmanStage::Adjourning` | `SNG_TUCKMAN_STAGE_ADJOURNING` |

## `opinion`

| Rust 1.1.0 | Cyrius 2.0.0 |
|---|---|
| `struct Opinion` | `sng_opinion_new(…)`, `sng_opinion_to_json(…)`, `sng_opinion_from_json(…)` |
| `Opinion: Serialize` | `sng_opinion_to_json(…)` |
| `Opinion: Deserialize` | `sng_opinion_from_json(…)` |
| `Opinion::new` | `sng_opinion_new(…)` |
| `deffuant_interaction` | `sng_deffuant_interaction(…)` |
| `echo_chamber_index` | `sng_echo_chamber_index(…)` |
| `has_consensus` | `sng_has_consensus(…)` |

## `inequality`

| Rust 1.1.0 | Cyrius 2.0.0 |
|---|---|
| `gini_coefficient` | `sng_gini_coefficient(…)` |
| `lorenz_curve` | `sng_lorenz_curve(…)` |

## `game_theory`

| Rust 1.1.0 | Cyrius 2.0.0 |
|---|---|
| `struct PayoffMatrix` | `SngPayoffMatrix` |
| `PayoffMatrix: Serialize` | `sng_payoff_matrix_to_json(…)` |
| `PayoffMatrix: Deserialize` | `sng_payoff_matrix_from_json(…)` |
| `PayoffMatrix::new` | `sng_payoff_matrix_new(…)` |
| `enum Strategy` | `SngStrategy` |
| `Strategy: Serialize` | `sng_strategy_to_json(…)` |
| `Strategy: Deserialize` | `sng_strategy_from_json(…)` |
| `struct NashEquilibrium` | `SngNashEquilibrium` |
| `NashEquilibrium: Serialize` | `sng_nash_equilibrium_to_json(…)` |
| `NashEquilibrium: Deserialize` | `sng_nash_equilibrium_from_json(…)` |
| `NashEquilibrium::new` | `sng_nash_equilibrium_new(…)` |
| `prisoners_dilemma` | `sng_prisoners_dilemma(…)` |
| `find_nash_equilibria` | `sng_find_nash_equilibria(…)` |
| `iterated_prisoners_dilemma` | `sng_iterated_prisoners_dilemma(…)` |
| `tit_for_tat` | `sng_tit_for_tat(…)` |
| `always_cooperate` | `sng_always_cooperate(…)` |
| `always_defect` | `sng_always_defect(…)` |
| `Strategy::Cooperate` | `SNG_STRATEGY_COOPERATE` |
| `Strategy::Defect` | `SNG_STRATEGY_DEFECT` |

## `network`

| Rust 1.1.0 | Cyrius 2.0.0 |
|---|---|
| `struct SocialNetwork` | `SngSocialNetwork` |
| `SocialNetwork: Serialize` | `sng_network_to_json(…)` |
| `SocialNetwork: Deserialize` | `sng_network_from_json(…)` |
| `SocialNetwork::new` | `sng_network_new(…)` |
| `SocialNetwork::validate` | `sng_network_validate(…)` |
| `SocialNetwork::add_edge` | `sng_network_add_edge(…)` |
| `SocialNetwork::degree` | `sng_network_degree(…)` |
| `SocialNetwork::average_degree` | `sng_network_average_degree(…)` |
| `SocialNetwork::edge_count` | `sng_network_edge_count(…)` |
| `watts_strogatz` | `sng_watts_strogatz(…)` |
| `watts_strogatz_with_seed` | `sng_watts_strogatz_with_seed(…)` |
| `clustering_coefficient` | `sng_clustering_coefficient(…)` |
| `average_clustering_coefficient` | `sng_average_clustering_coefficient(…)` |
| `const DUNBAR_LAYERS` | `SNG_DUNBAR_LAYERS` |
| `degree_distribution` | `sng_degree_distribution(…)` |
| `density` | `sng_density(…)` |
| `shortest_path` | `sng_shortest_path(…)` |
| `average_path_length` | `sng_average_path_length(…)` |
| `betweenness_centrality` | `sng_betweenness_centrality(…)` |
| `barabasi_albert` | `sng_barabasi_albert(…)` |
| `barabasi_albert_with_seed` | `sng_barabasi_albert_with_seed(…)` |

## `collective`

| Rust 1.1.0 | Cyrius 2.0.0 |
|---|---|
| `struct RankedBallot` | `SngRankedBallot` |
| `RankedBallot: Serialize` | `sng_ranked_ballot_to_json(…)` |
| `RankedBallot: Deserialize` | `sng_ranked_ballot_from_json(…)` |
| `RankedBallot::new` | `sng_ranked_ballot_new(…)` |
| `struct VoteResult` | `SngVoteResult` |
| `VoteResult: Serialize` | `sng_vote_result_to_json(…)` |
| `VoteResult: Deserialize` | `sng_vote_result_from_json(…)` |
| `VoteResult::new` | `sng_vote_result_new(…)` |
| `enum AggregationMethod` | `SngAggregationMethod` |
| `AggregationMethod: Serialize` | `sng_aggregation_method_to_json(…)` |
| `AggregationMethod: Deserialize` | `sng_aggregation_method_from_json(…)` |
| `plurality_vote` | `sng_plurality_vote(…)` |
| `borda_count` | `sng_borda_count(…)` |
| `condorcet_winner` | `sng_condorcet_winner(…)` |
| `majority_rule` | `sng_majority_rule(…)` |
| `wisdom_of_crowds` | `sng_wisdom_of_crowds(…)` |
| `jury_theorem` | `sng_jury_theorem(…)` |
| `AggregationMethod::Mean` | `SNG_AGGREGATION_METHOD_MEAN` |
| `AggregationMethod::Median` | `SNG_AGGREGATION_METHOD_MEDIAN` |
| `AggregationMethod::TrimmedMean` | `SNG_AGGREGATION_METHOD_TRIMMED_MEAN` |

## `coordination`

| Rust 1.1.0 | Cyrius 2.0.0 |
|---|---|
| `struct PublicGoodsGame` | `SngPublicGoodsGame` |
| `PublicGoodsGame: Serialize` | `sng_public_goods_game_to_json(…)` |
| `PublicGoodsGame: Deserialize` | `sng_public_goods_game_from_json(…)` |
| `PublicGoodsGame::new` | `sng_public_goods_game_new(…)` |
| `PublicGoodsGame::validate` | `sng_public_goods_game_validate(…)` |
| `struct PublicGoodsOutcome` | `SngPublicGoodsOutcome` |
| `PublicGoodsOutcome: Serialize` | `sng_public_goods_outcome_to_json(…)` |
| `PublicGoodsOutcome: Deserialize` | `sng_public_goods_outcome_from_json(…)` |
| `PublicGoodsOutcome::new` | `sng_public_goods_outcome_new(…)` |
| `enum AuctionType` | `SngAuctionType` |
| `AuctionType: Serialize` | `sng_auction_type_to_json(…)` |
| `AuctionType: Deserialize` | `sng_auction_type_from_json(…)` |
| `struct AuctionResult` | `SngAuctionResult` |
| `AuctionResult: Serialize` | `sng_auction_result_to_json(…)` |
| `AuctionResult: Deserialize` | `sng_auction_result_from_json(…)` |
| `AuctionResult::new` | `sng_auction_result_new(…)` |
| `public_goods_round` | `sng_public_goods_round(…)` |
| `free_rider_equilibrium` | `sng_free_rider_equilibrium(…)` |
| `social_optimum` | `sng_social_optimum(…)` |
| `sealed_bid_auction` | `sng_sealed_bid_auction(…)` |
| `mechanism_efficiency` | `sng_mechanism_efficiency(…)` |
| `struct TragedyOfCommons` | `SngTragedyOfCommons` |
| `TragedyOfCommons: Serialize` | `sng_tragedy_of_commons_to_json(…)` |
| `TragedyOfCommons::new` | `sng_tragedy_of_commons_new(…)` |
| `TragedyOfCommons::validate` | `sng_tragedy_of_commons_validate(…)` |
| `TragedyOfCommons: Deserialize` | `sng_tragedy_of_commons_from_json(…)` |
| `tragedy_of_commons_round` | `sng_tragedy_of_commons_round(…)` |
| `commons_nash_equilibrium` | `sng_commons_nash_equilibrium(…)` |
| `commons_social_optimum` | `sng_commons_social_optimum(…)` |
| `repeated_game_discount` | `sng_repeated_game_discount(…)` |
| `folk_theorem_threshold` | `sng_folk_theorem_threshold(…)` |
| `AuctionType::FirstPrice` | `SNG_AUCTION_TYPE_FIRST_PRICE` |
| `AuctionType::SecondPrice` | `SNG_AUCTION_TYPE_SECOND_PRICE` |

## `coalition`

| Rust 1.1.0 | Cyrius 2.0.0 |
|---|---|
| `struct CoalitionGame` | `SngCoalitionGame` |
| `CoalitionGame: Serialize` | `sng_coalition_game_to_json(…)` |
| `CoalitionGame: Deserialize` | `sng_coalition_game_from_json(…)` |
| `CoalitionGame::new` | `sng_coalition_game_new(…)` |
| `CoalitionGame::validate` | `sng_coalition_game_validate(…)` |
| `struct ShapleyValues` | `SngShapleyValues` |
| `ShapleyValues: Serialize` | `sng_shapley_values_to_json(…)` |
| `ShapleyValues: Deserialize` | `sng_shapley_values_from_json(…)` |
| `ShapleyValues::new` | `sng_shapley_values_new(…)` |
| `enum StabilityStatus` | `SngStabilityStatus` |
| `StabilityStatus: Serialize` | `sng_stability_status_to_json(…)` |
| `StabilityStatus: Deserialize` | `sng_stability_status_from_json(…)` |
| `struct CoalitionStructure` | `SngCoalitionStructure` |
| `CoalitionStructure: Serialize` | `sng_coalition_structure_to_json(…)` |
| `CoalitionStructure: Deserialize` | `sng_coalition_structure_from_json(…)` |
| `CoalitionStructure::new` | `sng_coalition_structure_new(…)` |
| `shapley_value` | `sng_shapley_value(…)` |
| `coalition_value` | `sng_coalition_value(…)` |
| `is_core_stable` | `sng_is_core_stable(…)` |
| `merge_coalitions` | `sng_merge_coalitions(…)` |
| `split_coalition` | `sng_split_coalition(…)` |
| `StabilityStatus::Stable` | `SNG_STABILITY_STATUS_STABLE` |
| `StabilityStatus::Unstable` | `SNG_STABILITY_STATUS_UNSTABLE` |

## `trust`

| Rust 1.1.0 | Cyrius 2.0.0 |
|---|---|
| `struct TrustRelation` | `SngTrustRelation` |
| `TrustRelation: Serialize` | `sng_trust_relation_to_json(…)` |
| `TrustRelation: Deserialize` | `sng_trust_relation_from_json(…)` |
| `TrustRelation::new` | `sng_trust_relation_new(…)` |
| `struct TrustNetwork` | `SngTrustNetwork` |
| `TrustNetwork: Serialize` | `sng_trust_network_to_json(…)` |
| `TrustNetwork: Deserialize` | `sng_trust_network_from_json(…)` |
| `TrustNetwork::new` | `sng_trust_network_new(…)` |
| `TrustNetwork::add_trust` | `sng_trust_network_add_trust(…)` |
| `TrustNetwork::get_trust` | `sng_trust_network_get_trust(…)` |
| `TrustNetwork::validate` | `sng_trust_network_validate(…)` |
| `struct ReputationScore` | `SngReputationScore` |
| `ReputationScore: Serialize` | `sng_reputation_score_to_json(…)` |
| `ReputationScore: Deserialize` | `sng_reputation_score_from_json(…)` |
| `ReputationScore::new` | `sng_reputation_score_new(…)` |
| `trust_decay` | `sng_trust_decay(…)` |
| `betrayal_impact` | `sng_betrayal_impact(…)` |
| `reputation_aggregate` | `sng_reputation_aggregate(…)` |
| `trust_propagation` | `sng_trust_propagation(…)` |

## `contagion`

| Rust 1.1.0 | Cyrius 2.0.0 |
|---|---|
| `struct EmotionalState` | `SngEmotionalState` |
| `EmotionalState: Serialize` | `sng_emotional_state_to_json(…)` |
| `EmotionalState: Deserialize` | `sng_emotional_state_from_json(…)` |
| `EmotionalState::new` | `sng_emotional_state_new(…)` |
| `EmotionalState::validate` | `sng_emotional_state_validate(…)` |
| `struct SisState` | `SngSisState` |
| `SisState: Serialize` | `sng_sis_state_to_json(…)` |
| `SisState: Deserialize` | `sng_sis_state_from_json(…)` |
| `SisState::new` | `sng_sis_state_new(…)` |
| `struct HatfieldConfig` | `SngHatfieldConfig` |
| `HatfieldConfig: Serialize` | `sng_hatfield_config_to_json(…)` |
| `HatfieldConfig: Deserialize` | `sng_hatfield_config_from_json(…)` |
| `HatfieldConfig::new` | `sng_hatfield_config_new(…)` |
| `HatfieldConfig::validate` | `sng_hatfield_config_validate(…)` |
| `hatfield_contagion_step` | `sng_hatfield_contagion_step(…)` |
| `sis_step` | `sng_sis_step(…)` |
| `sis_endemic_equilibrium` | `sng_sis_endemic_equilibrium(…)` |
| `mood_propagation` | `sng_mood_propagation(…)` |
| `contagion_threshold` | `sng_contagion_threshold(…)` |
| `emotional_convergence` | `sng_emotional_convergence(…)` |

197 items in 13 modules (math.rs's helpers are crate-private).
