# Rust-test ledger

> **Generated** by `python3 -I -B scripts/rust_test_ledger.py .`; `--check` gates it (port plan §6). Every test
> of the frozen Rust spec (`rust-old/`, sangha 1.1.0) ports to a Cyrius test whose doc comment names it
> (`# rust <file>: <test>`), at its module's milestone. Nothing is deferred: a test not ported yet is one whose
> milestone (or part) hasn't come. The golden corpus (`tests/golden/`) checks every ported function on its grid
> besides. The doc test (`src/lib.rs`) and the example (`examples/basic.rs`) port at M7.

**425 Rust tests:** 275 ported; 30 at M4b part 2, 33 at M5a, 40 at M5b, 47 at M6.

| Rust file | Tests | Ported | Due, unported | Later (milestone) |
|---|---:|---:|---:|---|
| `src/coalition.rs` | 32 | 0 | 0 | 32 (M5a) |
| `src/collective.rs` | 45 | 45 | 0 | — |
| `src/contagion.rs` | 46 | 0 | 0 | 46 (M6) |
| `src/coordination.rs` | 60 | 31 | 0 | 29 (M4b part 2) |
| `src/error.rs` | 11 | 11 | 0 | — |
| `src/game_theory.rs` | 16 | 16 | 0 | — |
| `src/group.rs` | 16 | 16 | 0 | — |
| `src/inequality.rs` | 18 | 18 | 0 | — |
| `src/influence.rs` | 15 | 15 | 0 | — |
| `src/math.rs` | 7 | 7 | 0 | — |
| `src/network.rs` | 62 | 62 | 0 | — |
| `src/opinion.rs` | 23 | 23 | 0 | — |
| `src/population.rs` | 21 | 21 | 0 | — |
| `src/trust.rs` | 39 | 0 | 0 | 39 (M5b) |
| `tests/integration.rs` | 14 | 10 | 0 | 1 (M4b part 2), 1 (M5a), 1 (M5b), 1 (M6) |
| **Total** | **425** | **275** | **0** | |

## Where each is ported

| Rust test | Cyrius test |
|---|---|
| `src/collective.rs` `test_aggregation_method_serde_roundtrip` | `tests/collective.tcyr` `test_aggregation_method_serde_roundtrip` |
| `src/collective.rs` `test_borda_duplicate_candidate_error` | `tests/collective.tcyr` `test_borda_duplicate_candidate_error` |
| `src/collective.rs` `test_borda_empty_error` | `tests/collective.tcyr` `test_borda_empty_error` |
| `src/collective.rs` `test_borda_known_result` | `tests/collective.tcyr` `test_borda_known_result` |
| `src/collective.rs` `test_borda_tie` | `tests/collective.tcyr` `test_borda_tie` |
| `src/collective.rs` `test_borda_wrong_ballot_length_error` | `tests/collective.tcyr` `test_borda_wrong_ballot_length_error` |
| `src/collective.rs` `test_condorcet_clear_winner` | `tests/collective.tcyr` `test_condorcet_clear_winner` |
| `src/collective.rs` `test_condorcet_cycle_no_winner` | `tests/collective.tcyr` `test_condorcet_cycle_no_winner` |
| `src/collective.rs` `test_condorcet_duplicate_candidate_error` | `tests/collective.tcyr` `test_condorcet_duplicate_candidate_error` |
| `src/collective.rs` `test_condorcet_pairwise_tie_no_winner` | `tests/collective.tcyr` `test_condorcet_pairwise_tie_no_winner` |
| `src/collective.rs` `test_condorcet_single_candidate` | `tests/collective.tcyr` `test_condorcet_single_candidate` |
| `src/collective.rs` `test_condorcet_single_candidate_still_validates` | `tests/collective.tcyr` `test_condorcet_single_candidate_still_validates` |
| `src/collective.rs` `test_condorcet_zero_candidates_error` | `tests/collective.tcyr` `test_condorcet_zero_candidates_error` |
| `src/collective.rs` `test_huge_candidate_count_is_error_not_panic` | `tests/collective.tcyr` `test_huge_candidate_count_is_error_not_panic` |
| `src/collective.rs` `test_jury_theorem_even_jury` | `tests/collective.tcyr` `test_jury_theorem_even_jury` |
| `src/collective.rs` `test_jury_theorem_high_accuracy` | `tests/collective.tcyr` `test_jury_theorem_high_accuracy` |
| `src/collective.rs` `test_jury_theorem_p_one_error` | `tests/collective.tcyr` `test_jury_theorem_p_one_error` |
| `src/collective.rs` `test_jury_theorem_p_too_low_error` | `tests/collective.tcyr` `test_jury_theorem_p_too_low_error` |
| `src/collective.rs` `test_jury_theorem_reference_values` | `tests/collective.tcyr` `test_jury_theorem_reference_values` |
| `src/collective.rs` `test_jury_theorem_single_juror` | `tests/collective.tcyr` `test_jury_theorem_single_juror` |
| `src/collective.rs` `test_jury_theorem_three_jurors` | `tests/collective.tcyr` `test_jury_theorem_three_jurors` |
| `src/collective.rs` `test_jury_theorem_zero_jurors_error` | `tests/collective.tcyr` `test_jury_theorem_zero_jurors_error` |
| `src/collective.rs` `test_majority_empty_error` | `tests/collective.tcyr` `test_majority_empty_error` |
| `src/collective.rs` `test_majority_even_split_false` | `tests/collective.tcyr` `test_majority_even_split_false` |
| `src/collective.rs` `test_majority_false` | `tests/collective.tcyr` `test_majority_false` |
| `src/collective.rs` `test_majority_true` | `tests/collective.tcyr` `test_majority_true` |
| `src/collective.rs` `test_plurality_clear_winner` | `tests/collective.tcyr` `test_plurality_clear_winner` |
| `src/collective.rs` `test_plurality_empty_error` | `tests/collective.tcyr` `test_plurality_empty_error` |
| `src/collective.rs` `test_plurality_out_of_bounds_error` | `tests/collective.tcyr` `test_plurality_out_of_bounds_error` |
| `src/collective.rs` `test_plurality_single_voter` | `tests/collective.tcyr` `test_plurality_single_voter` |
| `src/collective.rs` `test_plurality_tie` | `tests/collective.tcyr` `test_plurality_tie` |
| `src/collective.rs` `test_plurality_zero_candidates_error` | `tests/collective.tcyr` `test_plurality_zero_candidates_error` |
| `src/collective.rs` `test_ranked_ballot_serde_roundtrip` | `tests/collective.tcyr` `test_ranked_ballot_serde_roundtrip` |
| `src/collective.rs` `test_vote_result_serde_roundtrip` | `tests/collective.tcyr` `test_vote_result_serde_roundtrip` |
| `src/collective.rs` `test_wisdom_empty_error` | `tests/collective.tcyr` `test_wisdom_empty_error` |
| `src/collective.rs` `test_wisdom_extreme_values_do_not_overflow` | `tests/collective.tcyr` `test_wisdom_extreme_values_do_not_overflow` |
| `src/collective.rs` `test_wisdom_matches_sorted_reference` | `tests/collective.tcyr` `test_wisdom_matches_sorted_reference` |
| `src/collective.rs` `test_wisdom_mean` | `tests/collective.tcyr` `test_wisdom_mean` |
| `src/collective.rs` `test_wisdom_median_even` | `tests/collective.tcyr` `test_wisdom_median_even` |
| `src/collective.rs` `test_wisdom_median_odd` | `tests/collective.tcyr` `test_wisdom_median_odd` |
| `src/collective.rs` `test_wisdom_median_unsorted_even_and_odd` | `tests/collective.tcyr` `test_wisdom_median_unsorted_even_and_odd` |
| `src/collective.rs` `test_wisdom_nan_error` | `tests/collective.tcyr` `test_wisdom_nan_error` |
| `src/collective.rs` `test_wisdom_single_estimate` | `tests/collective.tcyr` `test_wisdom_single_estimate` |
| `src/collective.rs` `test_wisdom_trimmed_mean` | `tests/collective.tcyr` `test_wisdom_trimmed_mean` |
| `src/collective.rs` `test_wisdom_trimmed_mean_small_input` | `tests/collective.tcyr` `test_wisdom_trimmed_mean_small_input` |
| `src/coordination.rs` `test_auction_empty_error` | `tests/coordination.tcyr` `test_auction_empty_error` |
| `src/coordination.rs` `test_auction_negative_bid_error` | `tests/coordination.tcyr` `test_auction_negative_bid_error` |
| `src/coordination.rs` `test_auction_result_serde_roundtrip` | `tests/coordination.tcyr` `test_auction_result_serde_roundtrip` |
| `src/coordination.rs` `test_auction_single_bidder` | `tests/coordination.tcyr` `test_auction_single_bidder` |
| `src/coordination.rs` `test_auction_tied_bids` | `tests/coordination.tcyr` `test_auction_tied_bids` |
| `src/coordination.rs` `test_auction_type_serde_roundtrip` | `tests/coordination.tcyr` `test_auction_type_serde_roundtrip` |
| `src/coordination.rs` `test_first_price_auction` | `tests/coordination.tcyr` `test_first_price_auction` |
| `src/coordination.rs` `test_free_rider_equilibrium_high_mpcr` | `tests/coordination.tcyr` `test_free_rider_equilibrium_high_mpcr` |
| `src/coordination.rs` `test_free_rider_equilibrium_low_mpcr` | `tests/coordination.tcyr` `test_free_rider_equilibrium_low_mpcr` |
| `src/coordination.rs` `test_free_rider_equilibrium_mpcr_exactly_one` | `tests/coordination.tcyr` `test_free_rider_equilibrium_mpcr_exactly_one` |
| `src/coordination.rs` `test_game_invalid_multiplier` | `tests/coordination.tcyr` `test_game_invalid_multiplier` |
| `src/coordination.rs` `test_game_zero_players` | `tests/coordination.tcyr` `test_game_zero_players` |
| `src/coordination.rs` `test_mechanism_efficiency_clamp_above_one` | `tests/coordination.tcyr` `test_mechanism_efficiency_clamp_above_one` |
| `src/coordination.rs` `test_mechanism_efficiency_clamp_negative` | `tests/coordination.tcyr` `test_mechanism_efficiency_clamp_negative` |
| `src/coordination.rs` `test_mechanism_efficiency_half` | `tests/coordination.tcyr` `test_mechanism_efficiency_half` |
| `src/coordination.rs` `test_mechanism_efficiency_perfect` | `tests/coordination.tcyr` `test_mechanism_efficiency_perfect` |
| `src/coordination.rs` `test_mechanism_efficiency_zero_optimal_error` | `tests/coordination.tcyr` `test_mechanism_efficiency_zero_optimal_error` |
| `src/coordination.rs` `test_public_goods_all_contribute` | `tests/coordination.tcyr` `test_public_goods_all_contribute` |
| `src/coordination.rs` `test_public_goods_deserialize_rejects_invalid` | `tests/coordination.tcyr` `test_public_goods_deserialize_rejects_invalid` |
| `src/coordination.rs` `test_public_goods_excess_contribution_error` | `tests/coordination.tcyr` `test_public_goods_excess_contribution_error` |
| `src/coordination.rs` `test_public_goods_free_rider` | `tests/coordination.tcyr` `test_public_goods_free_rider` |
| `src/coordination.rs` `test_public_goods_game_serde_roundtrip` | `tests/coordination.tcyr` `test_public_goods_game_serde_roundtrip` |
| `src/coordination.rs` `test_public_goods_negative_contribution_error` | `tests/coordination.tcyr` `test_public_goods_negative_contribution_error` |
| `src/coordination.rs` `test_public_goods_none_contribute` | `tests/coordination.tcyr` `test_public_goods_none_contribute` |
| `src/coordination.rs` `test_public_goods_outcome_serde_roundtrip` | `tests/coordination.tcyr` `test_public_goods_outcome_serde_roundtrip` |
| `src/coordination.rs` `test_public_goods_wrong_length_error` | `tests/coordination.tcyr` `test_public_goods_wrong_length_error` |
| `src/coordination.rs` `test_second_price_auction` | `tests/coordination.tcyr` `test_second_price_auction` |
| `src/coordination.rs` `test_second_price_tie_pays_tied_bid` | `tests/coordination.tcyr` `test_second_price_tie_pays_tied_bid` |
| `src/coordination.rs` `test_social_dilemma_gap` | `tests/coordination.tcyr` `test_social_dilemma_gap` |
| `src/coordination.rs` `test_social_optimum_direct` | `tests/coordination.tcyr` `test_social_optimum_direct` |
| `src/coordination.rs` `test_social_optimum_full_contribution` | `tests/coordination.tcyr` `test_social_optimum_full_contribution` |
| `src/error.rs` `test_error_display` | `tests/error.tcyr` `test_error_display` |
| `src/error.rs` `test_error_serde_roundtrip` | `tests/json.tcyr` `test_error_serde_roundtrip` |
| `src/error.rs` `test_finite_result` | `tests/error.tcyr` `test_finite_result` |
| `src/error.rs` `test_indexed_validators_name_the_element` | `tests/error.tcyr` `test_indexed_validators_name_the_element` |
| `src/error.rs` `test_node_out_of_bounds_variant` | `tests/error.tcyr` `test_node_out_of_bounds_variant` |
| `src/error.rs` `test_non_finite_reported_as_finite_by_range_validators` | `tests/error.tcyr` `test_non_finite_reported_as_finite` |
| `src/error.rs` `test_try_filled_vec` | `tests/pool.tcyr` `test_try_filled_vec` |
| `src/error.rs` `test_validate_finite` | `tests/error.tcyr` `test_validate_finite` |
| `src/error.rs` `test_validate_non_negative` | `tests/error.tcyr` `test_validate_non_negative` |
| `src/error.rs` `test_validate_positive` | `tests/error.tcyr` `test_validate_positive` |
| `src/error.rs` `test_validate_unit` | `tests/error.tcyr` `test_validate_unit` |
| `src/game_theory.rs` `test_coordination_game_two_equilibria` | `tests/game_theory.tcyr` `test_coordination_game_two_equilibria` |
| `src/game_theory.rs` `test_iterated_pd_always_defect_dominates` | `tests/game_theory.tcyr` `test_iterated_pd_always_defect_dominates` |
| `src/game_theory.rs` `test_iterated_pd_tft_vs_always_cooperate` | `tests/game_theory.tcyr` `test_iterated_pd_tft_vs_always_cooperate` |
| `src/game_theory.rs` `test_iterated_pd_zero_rounds` | `tests/game_theory.tcyr` `test_iterated_pd_zero_rounds` |
| `src/game_theory.rs` `test_matching_pennies_has_no_pure_equilibrium` | `tests/game_theory.tcyr` `test_matching_pennies_has_no_pure_equilibrium` |
| `src/game_theory.rs` `test_nan_payoff_cell_is_not_an_equilibrium` | `tests/game_theory.tcyr` `test_nan_payoff_cell_is_not_an_equilibrium` |
| `src/game_theory.rs` `test_nash_equilibrium_new` | `tests/game_theory.tcyr` `test_nash_equilibrium_new` |
| `src/game_theory.rs` `test_nash_equilibrium_pd` | `tests/game_theory.tcyr` `test_nash_equilibrium_pd` |
| `src/game_theory.rs` `test_nash_equilibrium_serde_roundtrip` | `tests/game_theory.tcyr` `test_nash_equilibrium_serde_roundtrip` |
| `src/game_theory.rs` `test_payoff_matrix_new` | `tests/game_theory.tcyr` `test_payoff_matrix_new` |
| `src/game_theory.rs` `test_payoff_matrix_serde_roundtrip` | `tests/game_theory.tcyr` `test_payoff_matrix_serde_roundtrip` |
| `src/game_theory.rs` `test_prisoners_dilemma_payoffs` | `tests/game_theory.tcyr` `test_prisoners_dilemma_payoffs` |
| `src/game_theory.rs` `test_strategy_serde_roundtrip` | `tests/game_theory.tcyr` `test_strategy_serde_roundtrip` |
| `src/game_theory.rs` `test_tit_for_tat_copies` | `tests/game_theory.tcyr` `test_tit_for_tat_copies` |
| `src/game_theory.rs` `test_tit_for_tat_first_move` | `tests/game_theory.tcyr` `test_tit_for_tat_first_move` |
| `src/game_theory.rs` `test_tit_for_tat_vs_always_defect` | `tests/game_theory.tcyr` `test_tit_for_tat_vs_always_defect` |
| `src/group.rs` `test_collective_intelligence` | `tests/group.tcyr` `test_collective_intelligence` |
| `src/group.rs` `test_collective_intelligence_boundaries` | `tests/group.tcyr` `test_collective_intelligence_boundaries` |
| `src/group.rs` `test_groupthink_high_risk` | `tests/group.tcyr` `test_groupthink_high_risk` |
| `src/group.rs` `test_groupthink_low_risk` | `tests/group.tcyr` `test_groupthink_low_risk` |
| `src/group.rs` `test_groupthink_risk_boundaries` | `tests/group.tcyr` `test_groupthink_risk_boundaries` |
| `src/group.rs` `test_groupthink_risk_clamping` | `tests/group.tcyr` `test_groupthink_risk_clamping` |
| `src/group.rs` `test_social_loafing_group` | `tests/group.tcyr` `test_social_loafing_group` |
| `src/group.rs` `test_social_loafing_individual` | `tests/group.tcyr` `test_social_loafing_individual` |
| `src/group.rs` `test_social_loafing_minimum_floor` | `tests/group.tcyr` `test_social_loafing_minimum_floor` |
| `src/group.rs` `test_social_loafing_nan_error` | `tests/group.tcyr` `test_social_loafing_nan_error` |
| `src/group.rs` `test_social_loafing_negative_loss_factor_error` | `tests/group.tcyr` `test_social_loafing_negative_loss_factor_error` |
| `src/group.rs` `test_social_loafing_reference_value` | `tests/group.tcyr` `test_social_loafing_reference_value` |
| `src/group.rs` `test_social_loafing_zero_group` | `tests/group.tcyr` `test_social_loafing_zero_group` |
| `src/group.rs` `test_tuckman_ordering` | `tests/group.tcyr` `test_tuckman_ordering` |
| `src/group.rs` `test_tuckman_serde_roundtrip` | `tests/group.tcyr` `test_tuckman_serde_roundtrip` |
| `src/group.rs` `test_tuckman_serde_roundtrip_all_variants` | `tests/group.tcyr` `test_tuckman_serde_roundtrip_all_variants` |
| `src/inequality.rs` `test_gini_all_zeros` | `tests/inequality.tcyr` `test_gini_all_zeros` |
| `src/inequality.rs` `test_gini_empty` | `tests/inequality.tcyr` `test_gini_empty` |
| `src/inequality.rs` `test_gini_equal_incomes_never_negative` | `tests/inequality.tcyr` `test_gini_equal_incomes_never_negative` |
| `src/inequality.rs` `test_gini_high_inequality` | `tests/inequality.tcyr` `test_gini_high_inequality` |
| `src/inequality.rs` `test_gini_moderate` | `tests/inequality.tcyr` `test_gini_moderate` |
| `src/inequality.rs` `test_gini_nan_error` | `tests/inequality.tcyr` `test_gini_nan_error` |
| `src/inequality.rs` `test_gini_negative_income_error` | `tests/inequality.tcyr` `test_gini_negative_income_error` |
| `src/inequality.rs` `test_gini_perfect_equality` | `tests/inequality.tcyr` `test_gini_perfect_equality` |
| `src/inequality.rs` `test_gini_reference_values` | `tests/inequality.tcyr` `test_gini_reference_values` |
| `src/inequality.rs` `test_gini_scale_invariant_at_extremes` | `tests/inequality.tcyr` `test_gini_scale_invariant_at_extremes` |
| `src/inequality.rs` `test_gini_single` | `tests/inequality.tcyr` `test_gini_single` |
| `src/inequality.rs` `test_lorenz_curve_all_zero_is_equality_line` | `tests/inequality.tcyr` `test_lorenz_curve_all_zero_is_equality_line` |
| `src/inequality.rs` `test_lorenz_curve_empty_error` | `tests/inequality.tcyr` `test_lorenz_curve_empty_error` |
| `src/inequality.rs` `test_lorenz_curve_equality` | `tests/inequality.tcyr` `test_lorenz_curve_equality` |
| `src/inequality.rs` `test_lorenz_curve_huge_values` | `tests/inequality.tcyr` `test_lorenz_curve_huge_values` |
| `src/inequality.rs` `test_lorenz_curve_negative_error` | `tests/inequality.tcyr` `test_lorenz_curve_negative_error` |
| `src/inequality.rs` `test_lorenz_curve_shape` | `tests/inequality.tcyr` `test_lorenz_curve_shape` |
| `src/inequality.rs` `test_lorenz_curve_single` | `tests/inequality.tcyr` `test_lorenz_curve_single` |
| `src/influence.rs` `test_adopters_exceeding_population_error` | `tests/influence.tcyr` `test_adopters_exceeding_population_error` |
| `src/influence.rs` `test_bass_diffusion_early` | `tests/influence.tcyr` `test_bass_diffusion_early` |
| `src/influence.rs` `test_bass_diffusion_midpoint` | `tests/influence.tcyr` `test_bass_diffusion_midpoint` |
| `src/influence.rs` `test_bass_diffusion_peak_reference` | `tests/influence.tcyr` `test_bass_diffusion_peak_reference` |
| `src/influence.rs` `test_bass_diffusion_saturated` | `tests/influence.tcyr` `test_bass_diffusion_saturated` |
| `src/influence.rs` `test_bass_diffusion_zero_pop` | `tests/influence.tcyr` `test_bass_diffusion_zero_pop` |
| `src/influence.rs` `test_bass_negative_coefficients_error` | `tests/influence.tcyr` `test_bass_negative_coefficients_error` |
| `src/influence.rs` `test_conformity_group_size_zero` | `tests/influence.tcyr` `test_conformity_group_size_zero` |
| `src/influence.rs` `test_conformity_high_pressure` | `tests/influence.tcyr` `test_conformity_high_pressure` |
| `src/influence.rs` `test_conformity_low_pressure` | `tests/influence.tcyr` `test_conformity_low_pressure` |
| `src/influence.rs` `test_conformity_nan_error` | `tests/influence.tcyr` `test_conformity_nan_error` |
| `src/influence.rs` `test_conformity_size_effect_plateaus` | `tests/influence.tcyr` `test_conformity_size_effect_plateaus` |
| `src/influence.rs` `test_social_proof_full_adoption` | `tests/influence.tcyr` `test_social_proof_full_adoption` |
| `src/influence.rs` `test_social_proof_weight` | `tests/influence.tcyr` `test_social_proof_weight` |
| `src/influence.rs` `test_social_proof_zero_pop` | `tests/influence.tcyr` `test_social_proof_zero_pop` |
| `src/math.rs` `clamp01_sanitizes` | `tests/math.tcyr` `test_clamp01_sanitizes` |
| `src/math.rs` `lcg_is_deterministic_and_in_range` | `tests/math.tcyr` `test_lcg_is_deterministic_and_in_range` |
| `src/math.rs` `lcg_uniform_spans_unit_interval` | `tests/math.tcyr` `test_lcg_uniform_spans_unit_interval` |
| `src/math.rs` `matches_reference_values` | `tests/math.tcyr` `test_matches_reference_values` |
| `src/math.rs` `mean_avoids_overflow` | `tests/math.tcyr` `test_mean_avoids_overflow` |
| `src/math.rs` `special_values_propagate` | `tests/math.tcyr` `test_special_values_propagate` |
| `src/math.rs` `std_and_libm_paths_agree` | `tests/math.tcyr` `test_std_and_libm_paths_agree` |
| `src/network.rs` `test_add_edge` | `tests/network.tcyr` `test_add_edge` |
| `src/network.rs` `test_add_edge_out_of_bounds` | `tests/network.tcyr` `test_add_edge_out_of_bounds` |
| `src/network.rs` `test_add_edge_rejects_non_finite_weight` | `tests/network.tcyr` `test_add_edge_rejects_non_finite_weight` |
| `src/network.rs` `test_average_clustering_empty` | `tests/network.tcyr` `test_average_clustering_empty` |
| `src/network.rs` `test_average_clustering_matches_per_node` | `tests/network.tcyr` `test_average_clustering_matches_per_node` |
| `src/network.rs` `test_average_path_length_complete` | `tests/network.tcyr` `test_average_path_length_complete` |
| `src/network.rs` `test_average_path_length_disconnected` | `tests/network.tcyr` `test_average_path_length_disconnected` |
| `src/network.rs` `test_average_path_length_line` | `tests/network.tcyr` `test_average_path_length_line` |
| `src/network.rs` `test_barabasi_albert_deterministic` | `tests/network.tcyr` `test_barabasi_albert_deterministic` |
| `src/network.rs` `test_barabasi_albert_different_seeds` | `tests/network.tcyr` `test_barabasi_albert_different_seeds` |
| `src/network.rs` `test_barabasi_albert_edge_count` | `tests/network.tcyr` `test_barabasi_albert_edge_count` |
| `src/network.rs` `test_barabasi_albert_invalid_params` | `tests/network.tcyr` `test_barabasi_albert_invalid_params` |
| `src/network.rs` `test_barabasi_albert_m1_is_a_tree` | `tests/network.tcyr` `test_barabasi_albert_m1_is_a_tree` |
| `src/network.rs` `test_barabasi_albert_node_count` | `tests/network.tcyr` `test_barabasi_albert_node_count` |
| `src/network.rs` `test_barabasi_albert_power_law` | `tests/network.tcyr` `test_barabasi_albert_power_law` |
| `src/network.rs` `test_barabasi_albert_seeded_output_unchanged_from_1_0` | `tests/network.tcyr` `test_barabasi_albert_seeded_output_unchanged_from_1_0` |
| `src/network.rs` `test_betweenness_centrality_leaf` | `tests/network.tcyr` `test_betweenness_centrality_leaf` |
| `src/network.rs` `test_betweenness_centrality_line_middle` | `tests/network.tcyr` `test_betweenness_centrality_line_middle` |
| `src/network.rs` `test_betweenness_centrality_out_of_bounds` | `tests/network.tcyr` `test_betweenness_centrality_out_of_bounds` |
| `src/network.rs` `test_betweenness_centrality_path_of_five` | `tests/network.tcyr` `test_betweenness_centrality_path_of_five` |
| `src/network.rs` `test_betweenness_centrality_split_paths` | `tests/network.tcyr` `test_betweenness_centrality_split_paths` |
| `src/network.rs` `test_betweenness_centrality_star_center` | `tests/network.tcyr` `test_betweenness_centrality_star_center` |
| `src/network.rs` `test_betweenness_ignores_parallel_edges_and_self_loops` | `tests/network.tcyr` `test_betweenness_ignores_parallel_edges_and_self_loops` |
| `src/network.rs` `test_clustering_coefficient_complete` | `tests/network.tcyr` `test_clustering_coefficient_complete` |
| `src/network.rs` `test_clustering_coefficient_isolated` | `tests/network.tcyr` `test_clustering_coefficient_isolated` |
| `src/network.rs` `test_clustering_coefficient_out_of_bounds` | `tests/network.tcyr` `test_clustering_coefficient_out_of_bounds` |
| `src/network.rs` `test_clustering_ignores_self_loops_and_parallel_edges` | `tests/network.tcyr` `test_clustering_ignores_self_loops_and_parallel_edges` |
| `src/network.rs` `test_clustering_large_neighborhood_with_parallel_edges` | `tests/network.tcyr` `test_clustering_large_neighborhood_with_parallel_edges` |
| `src/network.rs` `test_clustering_small_and_large_paths_agree` | `tests/network.tcyr` `test_clustering_small_and_large_paths_agree` |
| `src/network.rs` `test_clustering_star_hub_is_zero` | `tests/network.tcyr` `test_clustering_star_hub_is_zero` |
| `src/network.rs` `test_degree_distribution` | `tests/network.tcyr` `test_degree_distribution` |
| `src/network.rs` `test_degree_distribution_empty` | `tests/network.tcyr` `test_degree_distribution_empty` |
| `src/network.rs` `test_degree_out_of_bounds` | `tests/network.tcyr` `test_degree_out_of_bounds` |
| `src/network.rs` `test_density_complete_graph` | `tests/network.tcyr` `test_density_complete_graph` |
| `src/network.rs` `test_density_empty` | `tests/network.tcyr` `test_density_empty` |
| `src/network.rs` `test_density_single_node` | `tests/network.tcyr` `test_density_single_node` |
| `src/network.rs` `test_dunbar_layers` | `tests/network.tcyr` `test_dunbar_layers` |
| `src/network.rs` `test_empty_network` | `tests/network.tcyr` `test_empty_network` |
| `src/network.rs` `test_huge_generators_are_error_not_panic` | `tests/network.tcyr` `test_huge_generators_are_error_not_panic` |
| `src/network.rs` `test_malformed_network_errors_instead_of_panicking` | `tests/network.tcyr` `test_malformed_network_errors_instead_of_panicking` |
| `src/network.rs` `test_network_deserialize_rejects_malformed` | `tests/network.tcyr` `test_network_deserialize_rejects_malformed` |
| `src/network.rs` `test_network_serde_roundtrip` | `tests/network.tcyr` `test_network_serde_roundtrip` |
| `src/network.rs` `test_self_loop_edge_count` | `tests/network.tcyr` `test_self_loop_edge_count` |
| `src/network.rs` `test_shortest_path_direct` | `tests/network.tcyr` `test_shortest_path_direct` |
| `src/network.rs` `test_shortest_path_indirect` | `tests/network.tcyr` `test_shortest_path_indirect` |
| `src/network.rs` `test_shortest_path_no_path` | `tests/network.tcyr` `test_shortest_path_no_path` |
| `src/network.rs` `test_shortest_path_out_of_bounds` | `tests/network.tcyr` `test_shortest_path_out_of_bounds` |
| `src/network.rs` `test_shortest_path_self` | `tests/network.tcyr` `test_shortest_path_self` |
| `src/network.rs` `test_shortest_path_takes_shortcut` | `tests/network.tcyr` `test_shortest_path_takes_shortcut` |
| `src/network.rs` `test_watts_strogatz_clustering` | `tests/network.tcyr` `test_watts_strogatz_clustering` |
| `src/network.rs` `test_watts_strogatz_different_seeds_differ` | `tests/network.tcyr` `test_watts_strogatz_different_seeds_differ` |
| `src/network.rs` `test_watts_strogatz_error_k_ge_n` | `tests/network.tcyr` `test_watts_strogatz_error_k_ge_n` |
| `src/network.rs` `test_watts_strogatz_error_odd_k` | `tests/network.tcyr` `test_watts_strogatz_error_odd_k` |
| `src/network.rs` `test_watts_strogatz_error_too_few_nodes` | `tests/network.tcyr` `test_watts_strogatz_error_too_few_nodes` |
| `src/network.rs` `test_watts_strogatz_full_rewiring` | `tests/network.tcyr` `test_watts_strogatz_full_rewiring` |
| `src/network.rs` `test_watts_strogatz_invalid_beta` | `tests/network.tcyr` `test_watts_strogatz_invalid_beta` |
| `src/network.rs` `test_watts_strogatz_no_multi_edges` | `tests/network.tcyr` `test_watts_strogatz_no_multi_edges` |
| `src/network.rs` `test_watts_strogatz_regular` | `tests/network.tcyr` `test_watts_strogatz_regular` |
| `src/network.rs` `test_watts_strogatz_rewiring_rate_matches_beta` | `tests/network.tcyr` `test_watts_strogatz_rewiring_rate_matches_beta` |
| `src/network.rs` `test_watts_strogatz_saturated_node_terminates` | `tests/network.tcyr` `test_watts_strogatz_saturated_node_terminates` |
| `src/network.rs` `test_watts_strogatz_with_seed_deterministic` | `tests/network.tcyr` `test_watts_strogatz_with_seed_deterministic` |
| `src/network.rs` `test_zero_node_network` | `tests/network.tcyr` `test_zero_node_network` |
| `src/opinion.rs` `test_deffuant_at_exact_threshold` | `tests/opinion.tcyr` `test_deffuant_at_exact_threshold` |
| `src/opinion.rs` `test_deffuant_conserves_mean` | `tests/opinion.tcyr` `test_deffuant_conserves_mean` |
| `src/opinion.rs` `test_deffuant_mu_range` | `tests/opinion.tcyr` `test_deffuant_mu_range` |
| `src/opinion.rs` `test_deffuant_nan_error` | `tests/opinion.tcyr` `test_deffuant_nan_error` |
| `src/opinion.rs` `test_deffuant_outside_threshold` | `tests/opinion.tcyr` `test_deffuant_outside_threshold` |
| `src/opinion.rs` `test_deffuant_overflowing_difference_is_error` | `tests/opinion.tcyr` `test_deffuant_overflowing_difference_is_error` |
| `src/opinion.rs` `test_deffuant_within_threshold` | `tests/opinion.tcyr` `test_deffuant_within_threshold` |
| `src/opinion.rs` `test_echo_chamber_consensus` | `tests/opinion.tcyr` `test_echo_chamber_consensus` |
| `src/opinion.rs` `test_echo_chamber_empty` | `tests/opinion.tcyr` `test_echo_chamber_empty` |
| `src/opinion.rs` `test_echo_chamber_polarized` | `tests/opinion.tcyr` `test_echo_chamber_polarized` |
| `src/opinion.rs` `test_echo_chamber_reference_value` | `tests/opinion.tcyr` `test_echo_chamber_reference_value` |
| `src/opinion.rs` `test_echo_chamber_rejects_invalid_opinions` | `tests/opinion.tcyr` `test_echo_chamber_rejects_invalid_opinions` |
| `src/opinion.rs` `test_echo_chamber_single_opinion` | `tests/opinion.tcyr` `test_echo_chamber_single_opinion` |
| `src/opinion.rs` `test_has_consensus_empty` | `tests/opinion.tcyr` `test_has_consensus_empty` |
| `src/opinion.rs` `test_has_consensus_false` | `tests/opinion.tcyr` `test_has_consensus_false` |
| `src/opinion.rs` `test_has_consensus_invalid_epsilon` | `tests/opinion.tcyr` `test_has_consensus_invalid_epsilon` |
| `src/opinion.rs` `test_has_consensus_rejects_nan` | `tests/opinion.tcyr` `test_has_consensus_rejects_nan` |
| `src/opinion.rs` `test_has_consensus_true` | `tests/opinion.tcyr` `test_has_consensus_true` |
| `src/opinion.rs` `test_opinion_clamping` | `tests/opinion.tcyr` `test_opinion_clamping` |
| `src/opinion.rs` `test_opinion_deserialize_rejects_out_of_range` | `tests/opinion.tcyr` `test_opinion_deserialize_rejects_out_of_range` |
| `src/opinion.rs` `test_opinion_deserializes_as_newtype_struct` | `tests/opinion.tcyr` `test_opinion_deserializes_as_newtype_struct` |
| `src/opinion.rs` `test_opinion_new_maps_nan_into_range` | `tests/opinion.tcyr` `test_opinion_new_maps_nan_into_range` |
| `src/opinion.rs` `test_opinion_serde_roundtrip` | `tests/opinion.tcyr` `test_opinion_serde_roundtrip` |
| `src/population.rs` `test_herd_immunity_r0_2_5` | `tests/population.tcyr` `test_herd_immunity_r0_2_5` |
| `src/population.rs` `test_herd_immunity_r0_3` | `tests/population.tcyr` `test_herd_immunity_r0_3` |
| `src/population.rs` `test_herd_immunity_r0_below_1` | `tests/population.tcyr` `test_herd_immunity_r0_below_1` |
| `src/population.rs` `test_logistic_growth_at_capacity` | `tests/population.tcyr` `test_logistic_growth_at_capacity` |
| `src/population.rs` `test_logistic_growth_at_zero` | `tests/population.tcyr` `test_logistic_growth_at_zero` |
| `src/population.rs` `test_logistic_growth_max_at_half_k` | `tests/population.tcyr` `test_logistic_growth_max_at_half_k` |
| `src/population.rs` `test_logistic_growth_step` | `tests/population.tcyr` `test_logistic_growth_step` |
| `src/population.rs` `test_logistic_growth_step_error` | `tests/population.tcyr` `test_logistic_growth_step_error` |
| `src/population.rs` `test_overflow_is_error_not_infinity` | `tests/population.tcyr` `test_overflow_is_error_not_infinity` |
| `src/population.rs` `test_r_naught` | `tests/population.tcyr` `test_r_naught` |
| `src/population.rs` `test_r_naught_error` | `tests/population.tcyr` `test_r_naught_error` |
| `src/population.rs` `test_sir_declining_epidemic` | `tests/population.tcyr` `test_sir_declining_epidemic` |
| `src/population.rs` `test_sir_state_new` | `tests/population.tcyr` `test_sir_state_new` |
| `src/population.rs` `test_sir_state_serde_exact` | `tests/population.tcyr` `test_sir_state_serde_exact` |
| `src/population.rs` `test_sir_state_serde_roundtrip` | `tests/population.tcyr` `test_sir_state_serde_roundtrip` |
| `src/population.rs` `test_sir_step_conservation` | `tests/population.tcyr` `test_sir_step_conservation` |
| `src/population.rs` `test_sir_step_reference_value` | `tests/population.tcyr` `test_sir_step_reference_value` |
| `src/population.rs` `test_sir_trajectory_conservation` | `tests/population.tcyr` `test_sir_trajectory_conservation` |
| `src/population.rs` `test_sir_trajectory_huge_steps_is_error_not_panic` | `tests/population.tcyr` `test_sir_trajectory_huge_steps_is_error_not_panic` |
| `src/population.rs` `test_sir_trajectory_length` | `tests/population.tcyr` `test_sir_trajectory_length` |
| `src/population.rs` `test_sir_trajectory_validates_initial_state` | `tests/population.tcyr` `test_sir_trajectory_validates_initial_state` |
| `tests/integration.rs` `test_barabasi_albert_small_world_property` | `tests/network.tcyr` `test_barabasi_albert_small_world_property` |
| `tests/integration.rs` `test_borda_elects_broadly_preferred` | `tests/collective.tcyr` `test_borda_elects_broadly_preferred` |
| `tests/integration.rs` `test_gini_equal` | `tests/inequality.tcyr` `test_gini_equal` |
| `tests/integration.rs` `test_herd_immunity_r0_3` | `tests/population.tcyr` `test_herd_immunity_r0_3` |
| `tests/integration.rs` `test_jury_theorem_increases_with_size` | `tests/collective.tcyr` `test_jury_theorem_increases_with_size` |
| `tests/integration.rs` `test_logistic_growth_max_at_half_k` | `tests/population.tcyr` `test_integration_logistic_max_at_half_k` |
| `tests/integration.rs` `test_prisoners_dilemma_nash` | `tests/game_theory.tcyr` `test_prisoners_dilemma_nash` |
| `tests/integration.rs` `test_public_goods_social_dilemma` | `tests/coordination.tcyr` `test_public_goods_social_dilemma` |
| `tests/integration.rs` `test_sir_r0_below_1_declines` | `tests/population.tcyr` `test_sir_declining_epidemic` |
| `tests/integration.rs` `test_watts_strogatz_regular_lattice_clustering` | `tests/network.tcyr` `test_watts_strogatz_regular_lattice_clustering` |
