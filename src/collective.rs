//! Group decision-making — voting methods, wisdom of crowds, jury theorem.

use alloc::format;
use alloc::vec;
use alloc::vec::Vec;
use serde::{Deserialize, Serialize};

use crate::error::{
    Result, SanghaError, allocation_failed, try_filled_vec, validate_finite, validate_finite_at,
};
use crate::math::{exp, ln, mean};

/// Validate that a ballot is a valid permutation of `0..candidate_count`.
fn validate_ballot(ballot: &RankedBallot, candidate_count: usize) -> Result<()> {
    if ballot.ranking.len() != candidate_count {
        return Err(SanghaError::ComputationError(format!(
            "ballot length {} != candidate_count {candidate_count}",
            ballot.ranking.len()
        )));
    }
    let mut seen = vec![false; candidate_count];
    for &c in &ballot.ranking {
        if c >= candidate_count {
            return Err(SanghaError::ComputationError(format!(
                "candidate index {c} out of bounds for {candidate_count} candidates"
            )));
        }
        if seen[c] {
            return Err(SanghaError::ComputationError(format!(
                "duplicate candidate index {c} in ballot"
            )));
        }
        seen[c] = true;
    }
    Ok(())
}

/// A ranked ballot: candidate indices ordered from most to least preferred.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[non_exhaustive]
pub struct RankedBallot {
    /// Candidate indices from most to least preferred.
    pub ranking: Vec<usize>,
}

impl RankedBallot {
    /// Create a new ranked ballot.
    #[inline]
    #[must_use]
    pub fn new(ranking: Vec<usize>) -> Self {
        Self { ranking }
    }
}

/// Result of a voting procedure.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[non_exhaustive]
pub struct VoteResult {
    /// Winning candidate index (`None` if tied).
    pub winner: Option<usize>,
    /// Score for each candidate (index = candidate).
    pub scores: Vec<f64>,
}

impl VoteResult {
    /// Create a new vote result.
    #[inline]
    #[must_use]
    pub fn new(winner: Option<usize>, scores: Vec<f64>) -> Self {
        Self { winner, scores }
    }
}

/// Aggregation method for wisdom-of-crowds estimation.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[non_exhaustive]
pub enum AggregationMethod {
    /// Arithmetic mean.
    Mean,
    /// Median.
    Median,
    /// Trimmed mean (remove top and bottom 10%; falls back to plain mean for < 10 estimates).
    TrimmedMean,
}

/// Plurality vote (first-past-the-post).
///
/// Each element of `votes` is the index of the voter's preferred candidate.
/// The candidate with the most votes wins.
///
/// # Errors
///
/// Returns error if `votes` is empty or any vote index >= `candidate_count`.
#[must_use = "returns the vote result without side effects"]
pub fn plurality_vote(votes: &[usize], candidate_count: usize) -> Result<VoteResult> {
    if votes.is_empty() {
        return Err(SanghaError::ComputationError("no votes cast".into()));
    }
    if candidate_count == 0 {
        return Err(SanghaError::ComputationError(
            "candidate_count must be > 0".into(),
        ));
    }

    let mut scores = try_filled_vec(0.0, candidate_count)?;
    for &v in votes {
        if v >= candidate_count {
            return Err(SanghaError::ComputationError(format!(
                "vote index {v} out of bounds for {candidate_count} candidates"
            )));
        }
        scores[v] += 1.0;
    }

    let max_score = scores.iter().cloned().fold(f64::NEG_INFINITY, f64::max);
    let winners: Vec<usize> = scores
        .iter()
        .enumerate()
        .filter(|&(_, &s)| (s - max_score).abs() < f64::EPSILON)
        .map(|(i, _)| i)
        .collect();

    let winner = if winners.len() == 1 {
        Some(winners[0])
    } else {
        None // tie
    };

    Ok(VoteResult { winner, scores })
}

/// Borda count: positional voting method.
///
/// Each ballot awards `n-1` points to the first-ranked candidate,
/// `n-2` to the second, and so on down to 0 for the last-ranked.
///
/// # Errors
///
/// Returns error if `ballots` is empty, any ballot is not a valid permutation
/// of `0..candidate_count`, or `candidate_count` is 0.
#[must_use = "returns the vote result without side effects"]
pub fn borda_count(ballots: &[RankedBallot], candidate_count: usize) -> Result<VoteResult> {
    if ballots.is_empty() {
        return Err(SanghaError::ComputationError("no ballots cast".into()));
    }
    if candidate_count == 0 {
        return Err(SanghaError::ComputationError(
            "candidate_count must be > 0".into(),
        ));
    }

    // Validate first: a valid ballot has candidate_count entries, which
    // bounds the allocation below by memory the caller already holds.
    for ballot in ballots {
        validate_ballot(ballot, candidate_count)?;
    }
    let mut scores = try_filled_vec(0.0, candidate_count)?;
    let n = candidate_count as f64;

    for ballot in ballots {
        for (rank, &candidate) in ballot.ranking.iter().enumerate() {
            scores[candidate] += n - 1.0 - rank as f64;
        }
    }

    let max_score = scores.iter().cloned().fold(f64::NEG_INFINITY, f64::max);
    let winners: Vec<usize> = scores
        .iter()
        .enumerate()
        .filter(|&(_, &s)| (s - max_score).abs() < f64::EPSILON)
        .map(|(i, _)| i)
        .collect();

    let winner = if winners.len() == 1 {
        Some(winners[0])
    } else {
        None
    };

    Ok(VoteResult { winner, scores })
}

/// Find the Condorcet winner: the candidate who beats every other
/// candidate in pairwise majority comparison.
///
/// Returns `None` if no Condorcet winner exists (e.g., a Condorcet cycle or a
/// pairwise tie).
///
/// # Errors
///
/// Returns error if `ballots` is empty, `candidate_count` is 0, or any ballot
/// is not a permutation of `0..candidate_count`.
#[must_use = "returns the Condorcet winner without side effects"]
pub fn condorcet_winner(ballots: &[RankedBallot], candidate_count: usize) -> Result<Option<usize>> {
    if ballots.is_empty() {
        return Err(SanghaError::ComputationError("no ballots cast".into()));
    }
    if candidate_count == 0 {
        return Err(SanghaError::ComputationError(
            "candidate_count must be > 0".into(),
        ));
    }
    let n = candidate_count;
    for ballot in ballots {
        validate_ballot(ballot, n)?;
    }
    if n == 1 {
        return Ok(Some(0));
    }

    // Flat pairwise matrix: pairwise[a * n + b] = number of voters who
    // prefer candidate a over candidate b.
    let cells = n
        .checked_mul(n)
        .ok_or_else(|| allocation_failed(usize::MAX))?;
    let mut pairwise = try_filled_vec(0usize, cells)?;
    for ballot in ballots {
        for (pos_a, &a) in ballot.ranking.iter().enumerate() {
            let row = &mut pairwise[a * n..(a + 1) * n];
            for &b in &ballot.ranking[pos_a + 1..] {
                row[b] += 1;
            }
        }
    }

    // Complete rankings give pairwise[w][j] + pairwise[j][w] = voters, so a
    // strict majority over every rival means winning every head-to-head.
    let total_voters = ballots.len();
    let winner = pairwise.chunks_exact(n).enumerate().find_map(|(w, row)| {
        row.iter()
            .enumerate()
            .all(|(j, &wins)| j == w || wins * 2 > total_voters)
            .then_some(w)
    });
    Ok(winner)
}

/// Simple majority rule: returns `true` if more than half of votes are `true`.
///
/// # Errors
///
/// Returns error if `votes` is empty.
#[inline]
#[must_use = "returns the majority decision without side effects"]
pub fn majority_rule(votes: &[bool]) -> Result<bool> {
    if votes.is_empty() {
        return Err(SanghaError::ComputationError("no votes cast".into()));
    }
    let yes_count = votes.iter().filter(|&&v| v).count();
    Ok(yes_count * 2 > votes.len())
}

/// Wisdom of crowds: aggregate independent estimates using a chosen method.
///
/// - `Mean`: arithmetic mean
/// - `Median`: middle value (or the midpoint of the two middle values)
/// - `TrimmedMean`: remove the lowest and highest `⌊n/10⌋` estimates, then
///   take the mean
///
/// Median and trimmed mean use selection (`O(n)` expected) rather than a
/// full sort. Means cannot overflow for finite estimates.
///
/// # Errors
///
/// Returns error if `estimates` is empty or contains non-finite values.
///
/// Reference: Galton (1907), *Nature* 75; Surowiecki (2004).
#[must_use = "returns the aggregate estimate without side effects"]
pub fn wisdom_of_crowds(estimates: &[f64], method: AggregationMethod) -> Result<f64> {
    if estimates.is_empty() {
        return Err(SanghaError::ComputationError(
            "no estimates provided".into(),
        ));
    }
    for (i, &e) in estimates.iter().enumerate() {
        validate_finite_at(e, "estimates", i)?;
    }

    let n = estimates.len();
    match method {
        AggregationMethod::Mean => Ok(mean(estimates)),
        AggregationMethod::Median => {
            let mut values = estimates.to_vec();
            let (lower, &mut upper, _) = values.select_nth_unstable_by(n / 2, f64::total_cmp);
            if n % 2 == 1 {
                Ok(upper)
            } else {
                // The other middle value is the largest of the lower half.
                let below = lower.iter().copied().fold(f64::NEG_INFINITY, f64::max);
                Ok(below.midpoint(upper))
            }
        }
        AggregationMethod::TrimmedMean => {
            // When n < 10, trim is 0 and this is the plain mean.
            let trim = n / 10;
            if trim == 0 {
                return Ok(mean(estimates));
            }
            let mut values = estimates.to_vec();
            // Move the `trim` smallest to the front, then the `trim` largest
            // of the rest to the back; what lies between is kept.
            values.select_nth_unstable_by(trim, f64::total_cmp);
            let rest = &mut values[trim..];
            let keep = rest.len() - trim;
            rest.select_nth_unstable_by(keep, f64::total_cmp);
            Ok(mean(&rest[..keep]))
        }
    }
}

/// Condorcet jury theorem: probability that a majority vote is correct.
///
/// Given `jury_size` independent jurors each with probability `p` of being
/// correct (where `p > 0.5`), returns the probability that a strict majority
/// reaches the correct decision.
///
/// `P = Σ_{k=⌊n/2⌋+1}^{n} C(n,k) · p^k · (1-p)^{n-k}`
///
/// For an even jury a tie (`k = n/2`) counts as not reaching the correct
/// decision.
///
/// # Errors
///
/// Returns error if `p` is not in `(0.5, 1.0)` or `jury_size` is 0.
#[must_use = "returns the majority-correct probability without side effects"]
pub fn jury_theorem(p: f64, jury_size: usize) -> Result<f64> {
    validate_finite(p, "p")?;
    if p <= 0.5 || p >= 1.0 {
        return Err(SanghaError::ComputationError(
            "p must be in (0.5, 1.0) for the jury theorem to hold".into(),
        ));
    }
    if jury_size == 0 {
        return Err(SanghaError::ComputationError(
            "jury_size must be > 0".into(),
        ));
    }

    let n = jury_size;
    let threshold = n / 2 + 1; // majority threshold

    // Use log-space to avoid overflow for large juries
    // ln(C(n,k)) = ln(n!) - ln(k!) - ln((n-k)!)
    // Pre-compute ln factorials
    let mut ln_fact = Vec::new();
    ln_fact
        .try_reserve_exact(n.saturating_add(1))
        .map_err(|_| SanghaError::ComputationError(format!("jury_size {n} is too large")))?;
    ln_fact.push(0.0_f64);
    let mut acc = 0.0;
    for i in 1..=n {
        acc += ln(i as f64);
        ln_fact.push(acc);
    }

    let ln_p = ln(p);
    let ln_q = ln(1.0 - p);

    let mut prob = 0.0;
    for k in threshold..=n {
        let ln_binom = ln_fact[n] - ln_fact[k] - ln_fact[n - k];
        let ln_term = ln_binom + k as f64 * ln_p + (n - k) as f64 * ln_q;
        prob += exp(ln_term);
    }

    Ok(prob.min(1.0))
}

#[cfg(test)]
mod tests {
    use super::*;

    // --- plurality_vote ---

    #[test]
    fn test_plurality_clear_winner() {
        let result = plurality_vote(&[0, 0, 1, 0, 2], 3).unwrap();
        assert_eq!(result.winner, Some(0));
        assert!((result.scores[0] - 3.0).abs() < 1e-10);
        assert!((result.scores[1] - 1.0).abs() < 1e-10);
        assert!((result.scores[2] - 1.0).abs() < 1e-10);
    }

    #[test]
    fn test_plurality_tie() {
        let result = plurality_vote(&[0, 1, 0, 1], 2).unwrap();
        assert_eq!(result.winner, None);
    }

    #[test]
    fn test_plurality_single_voter() {
        let result = plurality_vote(&[2], 3).unwrap();
        assert_eq!(result.winner, Some(2));
    }

    #[test]
    fn test_plurality_empty_error() {
        assert!(plurality_vote(&[], 3).is_err());
    }

    #[test]
    fn test_plurality_out_of_bounds_error() {
        assert!(plurality_vote(&[5], 3).is_err());
    }

    #[test]
    fn test_plurality_zero_candidates_error() {
        assert!(plurality_vote(&[0], 0).is_err());
    }

    // --- borda_count ---

    #[test]
    fn test_borda_known_result() {
        // 3 candidates: A=0, B=1, C=2
        // Voter 1: A > B > C → A gets 2, B gets 1, C gets 0
        // Voter 2: B > A > C → B gets 2, A gets 1, C gets 0
        // Voter 3: A > C > B → A gets 2, C gets 1, B gets 0
        // Totals: A=5, B=3, C=1
        let ballots = vec![
            RankedBallot::new(vec![0, 1, 2]),
            RankedBallot::new(vec![1, 0, 2]),
            RankedBallot::new(vec![0, 2, 1]),
        ];
        let result = borda_count(&ballots, 3).unwrap();
        assert_eq!(result.winner, Some(0));
        assert!((result.scores[0] - 5.0).abs() < 1e-10);
        assert!((result.scores[1] - 3.0).abs() < 1e-10);
        assert!((result.scores[2] - 1.0).abs() < 1e-10);
    }

    #[test]
    fn test_borda_empty_error() {
        assert!(borda_count(&[], 3).is_err());
    }

    #[test]
    fn test_borda_wrong_ballot_length_error() {
        let ballots = vec![RankedBallot::new(vec![0, 1])]; // 2 candidates but expect 3
        assert!(borda_count(&ballots, 3).is_err());
    }

    // --- condorcet_winner ---

    #[test]
    fn test_condorcet_clear_winner() {
        // A beats B (2-1), A beats C (2-1) → A is Condorcet winner
        let ballots = vec![
            RankedBallot::new(vec![0, 1, 2]),
            RankedBallot::new(vec![0, 2, 1]),
            RankedBallot::new(vec![1, 2, 0]),
        ];
        let winner = condorcet_winner(&ballots, 3).unwrap();
        assert_eq!(winner, Some(0));
    }

    #[test]
    fn test_condorcet_cycle_no_winner() {
        // A>B, B>C, C>A → Condorcet cycle
        let ballots = vec![
            RankedBallot::new(vec![0, 1, 2]),
            RankedBallot::new(vec![1, 2, 0]),
            RankedBallot::new(vec![2, 0, 1]),
        ];
        let winner = condorcet_winner(&ballots, 3).unwrap();
        assert_eq!(winner, None);
    }

    #[test]
    fn test_condorcet_single_candidate() {
        let winner = condorcet_winner(&[RankedBallot::new(vec![0])], 1).unwrap();
        assert_eq!(winner, Some(0));
    }

    // --- majority_rule ---

    #[test]
    fn test_majority_true() {
        assert!(majority_rule(&[true, true, false]).unwrap());
    }

    #[test]
    fn test_majority_false() {
        assert!(!majority_rule(&[true, false, false]).unwrap());
    }

    #[test]
    fn test_majority_even_split_false() {
        // 50-50 is not a majority (need >50%)
        assert!(!majority_rule(&[true, false]).unwrap());
    }

    #[test]
    fn test_majority_empty_error() {
        assert!(majority_rule(&[]).is_err());
    }

    // --- wisdom_of_crowds ---

    #[test]
    fn test_wisdom_mean() {
        let result = wisdom_of_crowds(&[10.0, 20.0, 30.0], AggregationMethod::Mean).unwrap();
        assert!((result - 20.0).abs() < 1e-10);
    }

    #[test]
    fn test_wisdom_median_odd() {
        let result = wisdom_of_crowds(&[10.0, 30.0, 20.0], AggregationMethod::Median).unwrap();
        assert!((result - 20.0).abs() < 1e-10);
    }

    #[test]
    fn test_wisdom_median_even() {
        let result =
            wisdom_of_crowds(&[10.0, 20.0, 30.0, 40.0], AggregationMethod::Median).unwrap();
        assert!((result - 25.0).abs() < 1e-10);
    }

    #[test]
    fn test_wisdom_trimmed_mean() {
        // 20 values: trim 2 from each end
        let mut estimates: Vec<f64> = (1..=20).map(|x| x as f64).collect();
        estimates[0] = 1000.0; // outlier
        estimates[19] = -1000.0; // outlier
        let trimmed = wisdom_of_crowds(&estimates, AggregationMethod::TrimmedMean).unwrap();
        // After trimming outliers, should be close to mean of 2..=19
        let expected: f64 = (3..=18).map(|x| x as f64).sum::<f64>() / 16.0;
        assert!((trimmed - expected).abs() < 1e-10);
    }

    #[test]
    fn test_wisdom_empty_error() {
        assert!(wisdom_of_crowds(&[], AggregationMethod::Mean).is_err());
    }

    #[test]
    fn test_wisdom_nan_error() {
        assert!(wisdom_of_crowds(&[1.0, f64::NAN], AggregationMethod::Mean).is_err());
    }

    // --- jury_theorem ---

    #[test]
    fn test_jury_theorem_high_accuracy() {
        // With p=0.9 and 101 jurors, probability should be very close to 1
        let prob = jury_theorem(0.9, 101).unwrap();
        assert!(prob > 0.999);
    }

    #[test]
    fn test_jury_theorem_single_juror() {
        // With 1 juror, probability = p
        let prob = jury_theorem(0.7, 1).unwrap();
        assert!((prob - 0.7).abs() < 1e-10);
    }

    #[test]
    fn test_jury_theorem_three_jurors() {
        // P(majority correct) = C(3,2)*p^2*(1-p) + C(3,3)*p^3
        // = 3*0.6^2*0.4 + 0.6^3 = 0.432 + 0.216 = 0.648
        let prob = jury_theorem(0.6, 3).unwrap();
        assert!((prob - 0.648).abs() < 1e-10);
    }

    #[test]
    fn test_jury_theorem_p_too_low_error() {
        assert!(jury_theorem(0.5, 10).is_err());
        assert!(jury_theorem(0.3, 10).is_err());
    }

    #[test]
    fn test_jury_theorem_p_one_error() {
        assert!(jury_theorem(1.0, 10).is_err());
    }

    #[test]
    fn test_jury_theorem_zero_jurors_error() {
        assert!(jury_theorem(0.7, 0).is_err());
    }

    // --- serde roundtrips ---

    #[test]
    fn test_ranked_ballot_serde_roundtrip() {
        let ballot = RankedBallot::new(vec![2, 0, 1]);
        let json = serde_json::to_string(&ballot).unwrap();
        let back: RankedBallot = serde_json::from_str(&json).unwrap();
        assert_eq!(ballot, back);
    }

    #[test]
    fn test_vote_result_serde_roundtrip() {
        for result in [
            VoteResult::new(Some(1), vec![3.0, 5.0, 2.0]),
            VoteResult::new(None, vec![2.0, 2.0]),
        ] {
            let json = serde_json::to_string(&result).unwrap();
            let back: VoteResult = serde_json::from_str(&json).unwrap();
            assert_eq!(result, back);
        }
    }

    #[test]
    fn test_aggregation_method_serde_roundtrip() {
        for method in [
            AggregationMethod::Mean,
            AggregationMethod::Median,
            AggregationMethod::TrimmedMean,
        ] {
            let json = serde_json::to_string(&method).unwrap();
            let back: AggregationMethod = serde_json::from_str(&json).unwrap();
            assert_eq!(method, back);
        }
    }

    // --- audit tests ---

    #[test]
    fn test_borda_duplicate_candidate_error() {
        let ballots = vec![RankedBallot::new(vec![0, 0, 1])];
        assert!(borda_count(&ballots, 3).is_err());
    }

    #[test]
    fn test_condorcet_duplicate_candidate_error() {
        let ballots = vec![RankedBallot::new(vec![0, 0, 1])];
        assert!(condorcet_winner(&ballots, 3).is_err());
    }

    #[test]
    fn test_borda_tie() {
        // Two candidates, two voters, opposite preferences → tie
        let ballots = vec![RankedBallot::new(vec![0, 1]), RankedBallot::new(vec![1, 0])];
        let result = borda_count(&ballots, 2).unwrap();
        assert_eq!(result.winner, None);
    }

    #[test]
    fn test_condorcet_zero_candidates_error() {
        assert!(condorcet_winner(&[RankedBallot::new(vec![])], 0).is_err());
    }

    #[test]
    fn test_jury_theorem_even_jury() {
        // 4 jurors, p=0.7: threshold = 3 (majority of 4)
        // P = C(4,3)*0.7^3*0.3 + C(4,4)*0.7^4
        //   = 4*0.343*0.3 + 0.2401 = 0.4116 + 0.2401 = 0.6517
        let prob = jury_theorem(0.7, 4).unwrap();
        assert!((prob - 0.6517).abs() < 1e-4);
    }

    #[test]
    fn test_wisdom_trimmed_mean_small_input() {
        // 3 estimates: trim = floor(0.3) = 0, should be plain mean
        let result = wisdom_of_crowds(&[10.0, 20.0, 30.0], AggregationMethod::TrimmedMean).unwrap();
        assert!((result - 20.0).abs() < 1e-10);
    }

    #[test]
    fn test_huge_candidate_count_is_error_not_panic() {
        assert!(plurality_vote(&[0], usize::MAX).is_err());
        assert!(borda_count(&[RankedBallot::new(vec![0])], usize::MAX).is_err());
        assert!(condorcet_winner(&[RankedBallot::new(vec![0])], usize::MAX).is_err());
    }

    #[test]
    fn test_condorcet_single_candidate_still_validates() {
        // Regression: the n == 1 shortcut skipped ballot validation.
        assert!(condorcet_winner(&[RankedBallot::new(vec![3])], 1).is_err());
    }

    #[test]
    fn test_condorcet_pairwise_tie_no_winner() {
        // Two voters with opposite rankings: 1–1 head-to-head, no strict majority.
        let ballots = vec![RankedBallot::new(vec![0, 1]), RankedBallot::new(vec![1, 0])];
        assert_eq!(condorcet_winner(&ballots, 2).unwrap(), None);
    }

    #[test]
    fn test_wisdom_median_unsorted_even_and_odd() {
        let even = [7.0, -3.0, 12.0, 1.0, 5.0, 9.0];
        assert_eq!(
            wisdom_of_crowds(&even, AggregationMethod::Median).unwrap(),
            6.0
        );
        let odd = [7.0, -3.0, 12.0, 1.0, 5.0];
        assert_eq!(
            wisdom_of_crowds(&odd, AggregationMethod::Median).unwrap(),
            5.0
        );
    }

    #[test]
    fn test_wisdom_matches_sorted_reference() {
        // Selection-based median and trimmed mean against a full sort.
        let mut x: u64 = 0x9e37_79b9_7f4a_7c15;
        for n in [1usize, 2, 9, 10, 11, 19, 20, 21, 100, 101] {
            let est: Vec<f64> = (0..n)
                .map(|_| {
                    x ^= x << 13;
                    x ^= x >> 7;
                    x ^= x << 17;
                    (x % 10_000) as f64 / 7.0 - 500.0
                })
                .collect();
            let mut sorted = est.clone();
            sorted.sort_by(f64::total_cmp);
            let median = if n % 2 == 1 {
                sorted[n / 2]
            } else {
                (sorted[n / 2 - 1] + sorted[n / 2]) / 2.0
            };
            let trim = n / 10;
            let kept = &sorted[trim..n - trim];
            let trimmed: f64 = kept.iter().sum::<f64>() / kept.len() as f64;

            let got_median = wisdom_of_crowds(&est, AggregationMethod::Median).unwrap();
            let got_trimmed = wisdom_of_crowds(&est, AggregationMethod::TrimmedMean).unwrap();
            assert!((got_median - median).abs() < 1e-12, "median n={n}");
            assert!((got_trimmed - trimmed).abs() < 1e-9, "trimmed n={n}");
        }
    }

    #[test]
    fn test_wisdom_extreme_values_do_not_overflow() {
        let big = [f64::MAX, f64::MAX];
        assert_eq!(
            wisdom_of_crowds(&big, AggregationMethod::Mean).unwrap(),
            f64::MAX
        );
        assert_eq!(
            wisdom_of_crowds(&big, AggregationMethod::Median).unwrap(),
            f64::MAX
        );
    }

    #[test]
    fn test_jury_theorem_reference_values() {
        // n = 5, p = 0.6: Σ_{k=3}^{5} C(5,k) 0.6^k 0.4^(5-k) = 0.68256
        assert!((jury_theorem(0.6, 5).unwrap() - 0.68256).abs() < 1e-12);
        // Probability rises with jury size for odd n (Condorcet 1785).
        let mut prev = 0.0;
        for n in (1..60).step_by(2) {
            let p = jury_theorem(0.55, n).unwrap();
            assert!(p > prev, "n = {n}");
            prev = p;
        }
    }

    #[test]
    fn test_wisdom_single_estimate() {
        let result = wisdom_of_crowds(&[42.0], AggregationMethod::Mean).unwrap();
        assert!((result - 42.0).abs() < 1e-10);
        let result = wisdom_of_crowds(&[42.0], AggregationMethod::Median).unwrap();
        assert!((result - 42.0).abs() < 1e-10);
    }
}
