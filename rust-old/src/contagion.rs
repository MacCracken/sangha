//! Emotional and behavioral contagion — Hatfield model, SIS dynamics, mood propagation.

use alloc::format;
use alloc::vec;
use alloc::vec::Vec;
use serde::{Deserialize, Serialize};

use crate::error::{
    Result, SanghaError, finite_result, validate_finite, validate_finite_at, validate_non_negative,
    validate_non_negative_at, validate_positive,
};
use crate::math::sqrt;

/// Error for a neighbor index outside the agent list (cold path).
#[cold]
#[inline(never)]
fn neighbor_out_of_bounds(j: usize, n: usize) -> SanghaError {
    SanghaError::InvalidNetwork(format!("neighbor index {j} out of bounds for {n} agents"))
}

/// Emotional state of an agent.
///
/// Deserialization validates invariants automatically.
#[derive(Debug, Clone, Copy, PartialEq, Serialize)]
#[non_exhaustive]
pub struct EmotionalState {
    /// Valence: 0.0 (very negative) to 1.0 (very positive).
    pub valence: f64,
    /// Susceptibility to contagion: 0.0 (immune) to 1.0 (fully susceptible).
    pub susceptibility: f64,
}

impl<'de> Deserialize<'de> for EmotionalState {
    fn deserialize<D: serde::Deserializer<'de>>(
        deserializer: D,
    ) -> core::result::Result<Self, D::Error> {
        #[derive(Deserialize)]
        struct Raw {
            valence: f64,
            susceptibility: f64,
        }
        let raw = Raw::deserialize(deserializer)?;
        EmotionalState::new(raw.valence, raw.susceptibility).map_err(serde::de::Error::custom)
    }
}

impl EmotionalState {
    /// Create a new emotional state.
    ///
    /// # Errors
    ///
    /// Returns error if values are non-finite or outside `[0, 1]`.
    pub fn new(valence: f64, susceptibility: f64) -> Result<Self> {
        validate_finite(valence, "valence")?;
        validate_finite(susceptibility, "susceptibility")?;
        if !(0.0..=1.0).contains(&valence) {
            return Err(SanghaError::ComputationError(format!(
                "valence must be in [0, 1], got {valence}"
            )));
        }
        if !(0.0..=1.0).contains(&susceptibility) {
            return Err(SanghaError::ComputationError(format!(
                "susceptibility must be in [0, 1], got {susceptibility}"
            )));
        }
        Ok(Self {
            valence,
            susceptibility,
        })
    }

    /// Validate that this state is well-formed.
    ///
    /// Call this after deserialization to ensure invariants hold.
    ///
    /// # Errors
    ///
    /// Returns error if values are non-finite or outside `[0, 1]`.
    pub fn validate(&self) -> Result<()> {
        validate_finite(self.valence, "valence")?;
        validate_finite(self.susceptibility, "susceptibility")?;
        if !(0.0..=1.0).contains(&self.valence) {
            return Err(SanghaError::ComputationError(format!(
                "valence must be in [0, 1], got {}",
                self.valence
            )));
        }
        if !(0.0..=1.0).contains(&self.susceptibility) {
            return Err(SanghaError::ComputationError(format!(
                "susceptibility must be in [0, 1], got {}",
                self.susceptibility
            )));
        }
        Ok(())
    }
}

/// SIS (Susceptible-Infected-Susceptible) compartmental state.
///
/// Unlike SIR, infected individuals return to susceptible (behavioral relapse).
///
/// Deserialization validates invariants automatically.
#[derive(Debug, Clone, Copy, PartialEq, Serialize)]
#[non_exhaustive]
pub struct SisState {
    /// Fraction susceptible.
    pub s: f64,
    /// Fraction infected (exhibiting behavior).
    pub i: f64,
}

impl<'de> Deserialize<'de> for SisState {
    fn deserialize<D: serde::Deserializer<'de>>(
        deserializer: D,
    ) -> core::result::Result<Self, D::Error> {
        #[derive(Deserialize)]
        struct Raw {
            s: f64,
            i: f64,
        }
        let raw = Raw::deserialize(deserializer)?;
        SisState::new(raw.s, raw.i).map_err(serde::de::Error::custom)
    }
}

impl SisState {
    /// Create a new SIS state.
    ///
    /// # Errors
    ///
    /// Returns error if `s` or `i` are negative, non-finite, or `s + i` deviates
    /// from 1.0 by more than 1e-6.
    pub fn new(s: f64, i: f64) -> Result<Self> {
        validate_non_negative(s, "s")?;
        validate_non_negative(i, "i")?;
        let total = s + i;
        if (total - 1.0).abs() > 1e-6 {
            return Err(SanghaError::ComputationError(format!(
                "s + i must equal 1.0, got {total}"
            )));
        }
        Ok(Self { s, i })
    }
}

/// Configuration for the Hatfield emotional contagion model.
///
/// Deserialization validates invariants automatically.
#[derive(Debug, Clone, PartialEq, Serialize)]
#[non_exhaustive]
pub struct HatfieldConfig {
    /// Rate of emotional mimicry (non-negative; typically 0.0 to 1.0).
    pub mimicry_rate: f64,
    /// Feedback strength: how much the neighbor-weighted average emotion feeds
    /// back to the agent's felt emotion (non-negative; 0.0 = no feedback,
    /// 1.0 = strong).
    pub feedback_strength: f64,
}

impl<'de> Deserialize<'de> for HatfieldConfig {
    fn deserialize<D: serde::Deserializer<'de>>(
        deserializer: D,
    ) -> core::result::Result<Self, D::Error> {
        #[derive(Deserialize)]
        struct Raw {
            mimicry_rate: f64,
            feedback_strength: f64,
        }
        let raw = Raw::deserialize(deserializer)?;
        HatfieldConfig::new(raw.mimicry_rate, raw.feedback_strength)
            .map_err(serde::de::Error::custom)
    }
}

impl HatfieldConfig {
    /// Create a new Hatfield contagion configuration.
    ///
    /// # Errors
    ///
    /// Returns error if values are non-finite or negative.
    pub fn new(mimicry_rate: f64, feedback_strength: f64) -> Result<Self> {
        validate_non_negative(mimicry_rate, "mimicry_rate")?;
        validate_non_negative(feedback_strength, "feedback_strength")?;
        Ok(Self {
            mimicry_rate,
            feedback_strength,
        })
    }

    /// Validate that this config is well-formed.
    ///
    /// Call this after deserialization to ensure invariants hold.
    ///
    /// # Errors
    ///
    /// Returns error if values are non-finite or negative.
    pub fn validate(&self) -> Result<()> {
        validate_non_negative(self.mimicry_rate, "mimicry_rate")?;
        validate_non_negative(self.feedback_strength, "feedback_strength")
    }
}

/// One step of the Hatfield emotional contagion model on a weighted network.
///
/// For each agent `i`:
/// ```text
/// mimicry  = susceptibility_i * mimicry_rate * Σ_j w_ij * (valence_j - valence_i)
/// feedback = feedback_strength * (expressed_i - valence_i)
/// valence_i' = clamp(valence_i + dt * (mimicry + feedback), 0, 1)
/// ```
///
/// where `expressed_i` is the weight-averaged neighbor valence (the agent's own
/// valence if it has no neighbors or the weights sum to `<= 0`).
///
/// The adjacency list is `&[Vec<(usize, f64)>]` where `adjacency[i]` contains
/// `(neighbor_index, weight)` pairs. This avoids importing `network::SocialNetwork`.
///
/// # Errors
///
/// Returns error if `dt` is non-positive, `states` and `adjacency` lengths
/// differ, a neighbor index is out of bounds, a weight is non-finite, a state
/// is invalid (see [`EmotionalState::validate`]), or the config is invalid.
///
/// Reference: Hatfield, Cacioppo & Rapson (1993), *Current Directions in
/// Psychological Science* 2(3).
#[must_use = "returns the updated emotional states without side effects"]
pub fn hatfield_contagion_step(
    states: &[EmotionalState],
    adjacency: &[Vec<(usize, f64)>],
    config: &HatfieldConfig,
    dt: f64,
) -> Result<Vec<EmotionalState>> {
    validate_positive(dt, "dt")?;
    config.validate()?;
    if states.len() != adjacency.len() {
        return Err(SanghaError::ComputationError(format!(
            "states length {} != adjacency length {}",
            states.len(),
            adjacency.len()
        )));
    }
    for state in states {
        state.validate()?;
    }

    let n = states.len();
    let mut new_states = Vec::with_capacity(n);

    for (i, (state, neighbors)) in states.iter().zip(adjacency).enumerate() {
        // One pass: Σ w and Σ w·v_j give both the mimicry pull
        // (Σ w·(v_j − v_i) = Σ w·v_j − v_i·Σ w) and the expressed average.
        let mut weight_sum = 0.0;
        let mut weighted_valence = 0.0;
        for &(j, w) in neighbors {
            let neighbor = states.get(j).ok_or_else(|| neighbor_out_of_bounds(j, n))?;
            validate_finite_at(w, "adjacency weight of agent", i)?;
            weight_sum += w;
            weighted_valence += w * neighbor.valence;
        }
        let influence_sum = weighted_valence - state.valence * weight_sum;

        // Mimicry: agent moves toward the weighted average of neighbors.
        let mimicry = state.susceptibility * config.mimicry_rate * influence_sum;
        // Feedback: expressed emotion (influenced by neighbors) feeds back to felt emotion.
        let expressed = if weight_sum > 0.0 {
            weighted_valence / weight_sum
        } else {
            state.valence
        };
        let feedback = config.feedback_strength * (expressed - state.valence);

        let dv = mimicry + feedback;
        let new_valence = finite_result(state.valence + dt * dv, "valence")?.clamp(0.0, 1.0);

        new_states.push(EmotionalState {
            valence: new_valence,
            susceptibility: state.susceptibility,
        });
    }

    Ok(new_states)
}

/// One step of the SIS epidemiological model.
///
/// - `dS/dt = -beta * S * I + gamma * I`
/// - `dI/dt = beta * S * I - gamma * I`
///
/// Unlike SIR, recovered individuals return to susceptible. After the Euler
/// step the compartments are clamped at zero and renormalized so `S + I = 1`.
///
/// # Errors
///
/// Returns error if `s` or `i` is negative, `beta`, `gamma` or `dt` is
/// non-positive, any value is non-finite, or the step overflows.
#[inline]
#[must_use = "returns the new SIS state without side effects"]
pub fn sis_step(s: f64, i: f64, beta: f64, gamma: f64, dt: f64) -> Result<SisState> {
    validate_non_negative(s, "s")?;
    validate_non_negative(i, "i")?;
    validate_positive(beta, "beta")?;
    validate_positive(gamma, "gamma")?;
    validate_positive(dt, "dt")?;

    let ds = -beta * s * i + gamma * i;
    let di = beta * s * i - gamma * i;

    let new_s = finite_result(s + ds * dt, "s")?.max(0.0);
    let new_i = finite_result(i + di * dt, "i")?.max(0.0);

    // Renormalize to preserve S + I = 1 invariant
    let total = new_s + new_i;
    if total > 0.0 {
        Ok(SisState {
            s: new_s / total,
            i: new_i / total,
        })
    } else {
        Ok(SisState { s: 1.0, i: 0.0 })
    }
}

/// SIS endemic equilibrium: steady-state infection fraction.
///
/// When `beta > gamma`: `I* = 1 - gamma/beta`
/// When `beta <= gamma`: `I* = 0` (disease dies out)
///
/// # Errors
///
/// Returns error if parameters are non-positive.
#[inline]
#[must_use = "returns the endemic equilibrium without side effects"]
pub fn sis_endemic_equilibrium(beta: f64, gamma: f64) -> Result<f64> {
    validate_positive(beta, "beta")?;
    validate_positive(gamma, "gamma")?;
    if beta > gamma {
        Ok(1.0 - gamma / beta)
    } else {
        Ok(0.0)
    }
}

/// Simplified mood propagation via linear diffusion with decay toward neutral.
///
/// For each agent `i`:
/// ```text
/// mood_i' = mood_i + dt * Σ_j w_ij * (mood_j - mood_i) - dt * decay * (mood_i - 0.5)
/// ```
///
/// The decay term pulls moods toward neutral (0.5).
///
/// Results are clamped to `[0, 1]`.
///
/// # Errors
///
/// Returns error if `moods` and `adjacency` lengths differ, a mood or weight
/// is non-finite, a neighbor index is out of bounds, `decay` is negative, or
/// `dt` is non-positive.
#[must_use = "returns the updated moods without side effects"]
pub fn mood_propagation(
    moods: &[f64],
    adjacency: &[Vec<(usize, f64)>],
    decay: f64,
    dt: f64,
) -> Result<Vec<f64>> {
    validate_non_negative(decay, "decay")?;
    validate_positive(dt, "dt")?;
    if moods.len() != adjacency.len() {
        return Err(SanghaError::ComputationError(format!(
            "moods length {} != adjacency length {}",
            moods.len(),
            adjacency.len()
        )));
    }

    let n = moods.len();
    for (i, &mood) in moods.iter().enumerate() {
        validate_finite_at(mood, "moods", i)?;
    }
    let mut new_moods = Vec::with_capacity(n);

    for (i, (&mood, neighbors)) in moods.iter().zip(adjacency).enumerate() {
        let mut diffusion = 0.0;
        for &(j, w) in neighbors {
            let other = *moods.get(j).ok_or_else(|| neighbor_out_of_bounds(j, n))?;
            validate_finite_at(w, "adjacency weight of agent", i)?;
            diffusion += w * (other - mood);
        }

        let decay_term = decay * (mood - 0.5);
        let new_mood = finite_result(mood + dt * diffusion - dt * decay_term, "mood")?;
        new_moods.push(new_mood.clamp(0.0, 1.0));
    }

    Ok(new_moods)
}

/// Epidemic threshold via power iteration on the adjacency matrix.
///
/// Returns `1 / lambda_max` where `lambda_max` is the spectral radius of the
/// non-negative adjacency matrix. For SIS dynamics on the network this is
/// the critical effective spreading rate `beta / gamma`: below it, epidemics
/// die out.
///
/// Uses power iteration (relative tolerance 1e-10, up to 1000 iterations).
/// On a symmetric (undirected) adjacency the estimate always settles. A
/// directed matrix can be periodic, so the estimate oscillates; it is then
/// recomputed on `A + sI`, with `s` the largest row sum, whose dominant
/// eigenvalue `lambda_max + s` is strictly dominant (Perron-Frobenius).
///
/// # Errors
///
/// Returns error if the network is empty, a neighbor index is out of bounds,
/// a weight is negative or non-finite, the matrix has zero spectral radius,
/// or power iteration fails to converge.
///
/// Reference: Wang, Chakrabarti, Wang & Faloutsos (2003), *SRDS*.
#[must_use = "returns the epidemic threshold without side effects"]
pub fn contagion_threshold(adjacency: &[Vec<(usize, f64)>]) -> Result<f64> {
    let n = adjacency.len();
    if n == 0 {
        return Err(SanghaError::ComputationError("empty network".into()));
    }
    let mut max_row_sum = 0.0_f64;
    for (i, neighbors) in adjacency.iter().enumerate() {
        let mut row_sum = 0.0;
        for &(j, w) in neighbors {
            if j >= n {
                return Err(neighbor_out_of_bounds(j, n));
            }
            validate_non_negative_at(w, "adjacency weight of agent", i)?;
            row_sum += w;
        }
        max_row_sum = max_row_sum.max(row_sum);
    }
    if max_row_sum == 0.0 {
        return Err(zero_spectral_radius());
    }
    if !max_row_sum.is_finite() {
        return Err(SanghaError::SimulationFailed(
            "adjacency row sums overflow".into(),
        ));
    }

    let mut v = vec![1.0 / sqrt(n as f64); n];
    let mut w = vec![0.0; n];
    let lambda = match power_iteration(adjacency, 0.0, &mut v, &mut w)? {
        Some(lambda) => lambda,
        None => {
            // Periodic matrix: shift so the Perron root strictly dominates.
            v.fill(1.0 / sqrt(n as f64));
            let shifted =
                power_iteration(adjacency, max_row_sum, &mut v, &mut w)?.ok_or_else(|| {
                    SanghaError::SimulationFailed(
                        "power iteration did not converge after 1000 iterations".into(),
                    )
                })?;
            shifted - max_row_sum
        }
    };
    if lambda <= 0.0 {
        return Err(zero_spectral_radius());
    }
    Ok(1.0 / lambda)
}

/// Error for a matrix whose spectral radius is zero (cold path).
#[cold]
#[inline(never)]
fn zero_spectral_radius() -> SanghaError {
    SanghaError::SimulationFailed("adjacency matrix has zero spectral radius".into())
}

/// Power iteration on `A + shift·I` from the unit vector in `v`.
///
/// Returns the converged dominant eigenvalue, or `None` if the estimate has
/// not settled after 1000 iterations. `w` is scratch space of the same length.
fn power_iteration(
    adjacency: &[Vec<(usize, f64)>],
    shift: f64,
    v: &mut Vec<f64>,
    w: &mut Vec<f64>,
) -> Result<Option<f64>> {
    const MAX_ITER: usize = 1000;
    const TOL: f64 = 1e-10;
    let mut lambda = 0.0;

    for _ in 0..MAX_ITER {
        // w = (A + shift·I) v
        for ((wi, neighbors), &vi) in w.iter_mut().zip(adjacency).zip(v.iter()) {
            *wi = shift * vi
                + neighbors
                    .iter()
                    .map(|&(j, weight)| weight * v[j])
                    .sum::<f64>();
        }

        let norm = sqrt(w.iter().map(|&x| x * x).sum::<f64>());
        if norm == 0.0 {
            // Nilpotent matrix (e.g. a directed acyclic graph)
            return Err(zero_spectral_radius());
        }
        if !norm.is_finite() {
            return Err(SanghaError::SimulationFailed(
                "power iteration overflowed".into(),
            ));
        }

        for x in w.iter_mut() {
            *x /= norm;
        }

        if (norm - lambda).abs() <= TOL * norm {
            return Ok(Some(norm));
        }

        lambda = norm;
        core::mem::swap(v, w);
    }

    Ok(None)
}

/// Check if all emotional states have converged (all valences within `epsilon`).
///
/// "Converged" means every valence is within `epsilon` of the mean valence.
///
/// # Errors
///
/// Returns error if `epsilon` is non-positive.
#[inline]
#[must_use = "returns convergence status without side effects"]
pub fn emotional_convergence(states: &[EmotionalState], epsilon: f64) -> Result<bool> {
    validate_positive(epsilon, "epsilon")?;
    if states.len() <= 1 {
        return Ok(true);
    }
    let mean: f64 = states.iter().map(|s| s.valence).sum::<f64>() / states.len() as f64;
    Ok(states.iter().all(|s| (s.valence - mean).abs() < epsilon))
}

#[cfg(test)]
mod tests {
    use super::*;

    // --- EmotionalState ---

    #[test]
    fn test_emotional_state_valid() {
        let s = EmotionalState::new(0.5, 0.8).unwrap();
        assert!((s.valence - 0.5).abs() < 1e-10);
        assert!((s.susceptibility - 0.8).abs() < 1e-10);
    }

    #[test]
    fn test_emotional_state_out_of_range() {
        assert!(EmotionalState::new(1.5, 0.5).is_err());
        assert!(EmotionalState::new(0.5, -0.1).is_err());
    }

    #[test]
    fn test_emotional_state_nan() {
        assert!(EmotionalState::new(f64::NAN, 0.5).is_err());
    }

    // --- hatfield_contagion_step ---

    #[test]
    fn test_hatfield_convergence() {
        // Two connected agents: one happy (0.8), one sad (0.2)
        let states = vec![
            EmotionalState::new(0.8, 1.0).unwrap(),
            EmotionalState::new(0.2, 1.0).unwrap(),
        ];
        let adj = vec![vec![(1, 1.0)], vec![(0, 1.0)]];
        let config = HatfieldConfig::new(0.5, 0.0).unwrap();

        let new = hatfield_contagion_step(&states, &adj, &config, 0.1).unwrap();
        // Should converge toward each other
        assert!(new[0].valence < 0.8);
        assert!(new[1].valence > 0.2);
    }

    #[test]
    fn test_hatfield_isolated_no_change() {
        let states = vec![EmotionalState::new(0.5, 1.0).unwrap()];
        let adj: Vec<Vec<(usize, f64)>> = vec![vec![]];
        let config = HatfieldConfig::new(0.5, 0.0).unwrap();

        let new = hatfield_contagion_step(&states, &adj, &config, 0.1).unwrap();
        assert!((new[0].valence - 0.5).abs() < 1e-10);
    }

    #[test]
    fn test_hatfield_zero_susceptibility() {
        let states = vec![
            EmotionalState::new(0.8, 0.0).unwrap(), // immune
            EmotionalState::new(0.2, 1.0).unwrap(),
        ];
        let adj = vec![vec![(1, 1.0)], vec![(0, 1.0)]];
        let config = HatfieldConfig::new(1.0, 0.0).unwrap();

        let new = hatfield_contagion_step(&states, &adj, &config, 0.1).unwrap();
        // Agent 0 is immune: no change
        assert!((new[0].valence - 0.8).abs() < 1e-10);
        // Agent 1 should move toward 0.8
        assert!(new[1].valence > 0.2);
    }

    #[test]
    fn test_hatfield_uniform_no_change() {
        let states = vec![
            EmotionalState::new(0.5, 1.0).unwrap(),
            EmotionalState::new(0.5, 1.0).unwrap(),
            EmotionalState::new(0.5, 1.0).unwrap(),
        ];
        let adj = vec![vec![(1, 1.0), (2, 1.0)], vec![(0, 1.0)], vec![(0, 1.0)]];
        let config = HatfieldConfig::new(0.5, 0.0).unwrap();

        let new = hatfield_contagion_step(&states, &adj, &config, 0.1).unwrap();
        for s in &new {
            assert!((s.valence - 0.5).abs() < 1e-10);
        }
    }

    #[test]
    fn test_hatfield_length_mismatch() {
        let states = vec![EmotionalState::new(0.5, 1.0).unwrap()];
        let adj: Vec<Vec<(usize, f64)>> = vec![vec![], vec![]];
        let config = HatfieldConfig::new(0.5, 0.0).unwrap();
        assert!(hatfield_contagion_step(&states, &adj, &config, 0.1).is_err());
    }

    #[test]
    fn test_hatfield_out_of_bounds_neighbor() {
        let states = vec![EmotionalState::new(0.5, 1.0).unwrap()];
        let adj = vec![vec![(5, 1.0)]]; // index 5 doesn't exist
        let config = HatfieldConfig::new(0.5, 0.0).unwrap();
        assert!(hatfield_contagion_step(&states, &adj, &config, 0.1).is_err());
    }

    // --- SIS ---

    #[test]
    fn test_sis_conservation() {
        // S + I should stay approximately constant
        let state = sis_step(0.9, 0.1, 0.5, 0.2, 0.01).unwrap();
        let total = state.s + state.i;
        assert!((total - 1.0).abs() < 0.01);
    }

    #[test]
    fn test_sis_declining_epidemic() {
        // beta < gamma → infection declines
        let state = sis_step(0.9, 0.1, 0.1, 0.5, 0.1).unwrap();
        assert!(state.i < 0.1);
    }

    #[test]
    fn test_sis_endemic_above_threshold() {
        // beta > gamma → endemic equilibrium is positive
        let eq = sis_endemic_equilibrium(0.5, 0.2).unwrap();
        assert!((eq - 0.6).abs() < 1e-10); // 1 - 0.2/0.5 = 0.6
    }

    #[test]
    fn test_sis_endemic_below_threshold() {
        let eq = sis_endemic_equilibrium(0.2, 0.5).unwrap();
        assert!((eq - 0.0).abs() < 1e-10);
    }

    // --- mood_propagation ---

    #[test]
    fn test_mood_propagation_converges() {
        let moods = vec![0.8, 0.2];
        let adj = vec![vec![(1, 1.0)], vec![(0, 1.0)]];

        let new = mood_propagation(&moods, &adj, 0.0, 0.1).unwrap();
        assert!(new[0] < 0.8);
        assert!(new[1] > 0.2);
    }

    #[test]
    fn test_mood_propagation_decay_to_neutral() {
        // Single agent, no neighbors, with decay → should move toward 0.5
        let moods = vec![0.9];
        let adj: Vec<Vec<(usize, f64)>> = vec![vec![]];

        let new = mood_propagation(&moods, &adj, 1.0, 0.1).unwrap();
        assert!(new[0] < 0.9); // decayed toward 0.5
    }

    #[test]
    fn test_mood_propagation_uniform() {
        let moods = vec![0.5, 0.5, 0.5];
        let adj = vec![vec![(1, 1.0)], vec![(0, 1.0), (2, 1.0)], vec![(1, 1.0)]];

        let new = mood_propagation(&moods, &adj, 0.0, 0.1).unwrap();
        for &m in &new {
            assert!((m - 0.5).abs() < 1e-10);
        }
    }

    // --- contagion_threshold ---

    #[test]
    fn test_contagion_threshold_complete_graph() {
        // Complete graph of 4 nodes, weight 1: lambda_max = 3 (n-1)
        // beta_c = 1/3
        let adj = vec![
            vec![(1, 1.0), (2, 1.0), (3, 1.0)],
            vec![(0, 1.0), (2, 1.0), (3, 1.0)],
            vec![(0, 1.0), (1, 1.0), (3, 1.0)],
            vec![(0, 1.0), (1, 1.0), (2, 1.0)],
        ];
        let threshold = contagion_threshold(&adj).unwrap();
        assert!((threshold - 1.0 / 3.0).abs() < 1e-6);
    }

    #[test]
    fn test_contagion_threshold_empty_error() {
        let adj: Vec<Vec<(usize, f64)>> = vec![];
        assert!(contagion_threshold(&adj).is_err());
    }

    // --- emotional_convergence ---

    #[test]
    fn test_emotional_convergence_true() {
        let states = vec![
            EmotionalState::new(0.5, 1.0).unwrap(),
            EmotionalState::new(0.5, 0.5).unwrap(),
        ];
        assert!(emotional_convergence(&states, 0.01).unwrap());
    }

    #[test]
    fn test_emotional_convergence_false() {
        let states = vec![
            EmotionalState::new(0.1, 1.0).unwrap(),
            EmotionalState::new(0.9, 1.0).unwrap(),
        ];
        assert!(!emotional_convergence(&states, 0.01).unwrap());
    }

    #[test]
    fn test_emotional_convergence_single() {
        let states = vec![EmotionalState::new(0.5, 1.0).unwrap()];
        assert!(emotional_convergence(&states, 0.01).unwrap());
    }

    #[test]
    fn test_emotional_convergence_invalid_epsilon() {
        let states = vec![EmotionalState::new(0.5, 1.0).unwrap()];
        assert!(emotional_convergence(&states, 0.0).is_err());
    }

    // --- serde roundtrips ---

    #[test]
    fn test_emotional_state_serde_roundtrip() {
        let s = EmotionalState::new(0.7, 0.3).unwrap();
        let json = serde_json::to_string(&s).unwrap();
        let back: EmotionalState = serde_json::from_str(&json).unwrap();
        assert_eq!(s, back);
    }

    #[test]
    fn test_sis_state_serde_roundtrip() {
        let s = SisState::new(0.9, 0.1).unwrap();
        let json = serde_json::to_string(&s).unwrap();
        let back: SisState = serde_json::from_str(&json).unwrap();
        assert_eq!(s, back);
    }

    #[test]
    fn test_hatfield_config_serde_roundtrip() {
        let c = HatfieldConfig::new(0.5, 0.3).unwrap();
        let json = serde_json::to_string(&c).unwrap();
        let back: HatfieldConfig = serde_json::from_str(&json).unwrap();
        assert_eq!(c, back);
    }

    // --- audit tests ---

    #[test]
    fn test_sis_step_clamp_negative() {
        // Large dt forces negative intermediate → clamped to 0, renormalized
        let state = sis_step(0.01, 0.99, 0.5, 10.0, 1.0).unwrap();
        assert!(state.s >= 0.0);
        assert!(state.i >= 0.0);
        assert!((state.s + state.i - 1.0).abs() < 1e-10);
    }

    #[test]
    fn test_sis_state_invalid() {
        assert!(SisState::new(0.5, 0.6).is_err()); // sum > 1
        assert!(SisState::new(-0.1, 1.1).is_err()); // negative
        assert!(SisState::new(f64::NAN, 0.5).is_err());
    }

    #[test]
    fn test_contagion_threshold_disconnected() {
        // Node 0 connected to 1, node 2 isolated
        let adj = vec![vec![(1, 1.0)], vec![(0, 1.0)], vec![]];
        // Should still converge (largest eigenvalue from connected component)
        let threshold = contagion_threshold(&adj).unwrap();
        assert!(threshold > 0.0);
    }

    #[test]
    fn test_mood_propagation_oob_error() {
        let moods = vec![0.5];
        let adj = vec![vec![(5, 1.0)]]; // OOB
        assert!(mood_propagation(&moods, &adj, 0.0, 0.1).is_err());
    }

    #[test]
    fn test_hatfield_dt_zero_error() {
        let states = vec![EmotionalState::new(0.5, 1.0).unwrap()];
        let adj: Vec<Vec<(usize, f64)>> = vec![vec![]];
        let config = HatfieldConfig::new(0.5, 0.0).unwrap();
        assert!(hatfield_contagion_step(&states, &adj, &config, 0.0).is_err());
    }

    #[test]
    fn test_mood_propagation_single_no_decay() {
        let moods = vec![0.7];
        let adj: Vec<Vec<(usize, f64)>> = vec![vec![]];
        let new = mood_propagation(&moods, &adj, 0.0, 0.1).unwrap();
        assert!((new[0] - 0.7).abs() < 1e-10);
    }

    #[test]
    fn test_contagion_threshold_oob_error() {
        let adj = vec![vec![(5, 1.0)]]; // OOB neighbor
        assert!(contagion_threshold(&adj).is_err());
    }

    #[test]
    fn test_hatfield_feedback_strength() {
        // With high feedback_strength, agent should move more toward neighbor average
        let states = vec![
            EmotionalState::new(0.2, 1.0).unwrap(),
            EmotionalState::new(0.8, 1.0).unwrap(),
        ];
        let adj = vec![vec![(1, 1.0)], vec![(0, 1.0)]];
        let no_feedback = HatfieldConfig::new(0.5, 0.0).unwrap();
        let with_feedback = HatfieldConfig::new(0.5, 0.5).unwrap();

        let new_no = hatfield_contagion_step(&states, &adj, &no_feedback, 0.1).unwrap();
        let new_yes = hatfield_contagion_step(&states, &adj, &with_feedback, 0.1).unwrap();

        // With feedback, agent 0 should move more toward agent 1
        assert!(new_yes[0].valence > new_no[0].valence);
    }

    #[test]
    fn test_emotional_state_deserialize_rejects_invalid() {
        // valence > 1.0 is invalid
        let json = r#"{"valence":1.5,"susceptibility":0.5}"#;
        let result: core::result::Result<EmotionalState, _> = serde_json::from_str(json);
        assert!(result.is_err());
    }

    #[test]
    fn test_sis_state_deserialize_rejects_invalid() {
        // s + i != 1
        let json = r#"{"s":0.5,"i":0.8}"#;
        let result: core::result::Result<SisState, _> = serde_json::from_str(json);
        assert!(result.is_err());
    }

    #[test]
    fn test_hatfield_config_deserialize_rejects_invalid() {
        // negative mimicry_rate
        let json = r#"{"mimicry_rate":-0.5,"feedback_strength":0.1}"#;
        let result: core::result::Result<HatfieldConfig, _> = serde_json::from_str(json);
        assert!(result.is_err());
    }

    // --- audit (1.1) ---

    #[test]
    fn test_hatfield_matches_reference_formula() {
        // Agent 0 with neighbors 1 (w = 2) and 2 (w = 0.5).
        let states = vec![
            EmotionalState::new(0.2, 0.8).unwrap(),
            EmotionalState::new(0.9, 0.5).unwrap(),
            EmotionalState::new(0.4, 0.5).unwrap(),
        ];
        let adj = vec![vec![(1, 2.0), (2, 0.5)], vec![], vec![]];
        let config = HatfieldConfig::new(0.3, 0.6).unwrap();
        let dt = 0.1;
        let new = hatfield_contagion_step(&states, &adj, &config, dt).unwrap();

        let influence = 2.0 * (0.9 - 0.2) + 0.5 * (0.4 - 0.2);
        let expressed = (2.0 * 0.9 + 0.5 * 0.4) / 2.5;
        let dv = 0.8 * 0.3 * influence + 0.6 * (expressed - 0.2);
        assert!((new[0].valence - (0.2 + dt * dv)).abs() < 1e-15);
        // Isolated agents are unchanged.
        assert_eq!(new[1], states[1]);
        assert_eq!(new[2], states[2]);
    }

    #[test]
    fn test_hatfield_non_finite_weight_error() {
        // Regression: a NaN weight produced NaN valences (clamp keeps NaN).
        let states = vec![
            EmotionalState::new(0.2, 0.8).unwrap(),
            EmotionalState::new(0.9, 0.5).unwrap(),
        ];
        let config = HatfieldConfig::new(0.3, 0.6).unwrap();
        let adj = vec![vec![(1, f64::NAN)], vec![]];
        assert!(hatfield_contagion_step(&states, &adj, &config, 0.1).is_err());
    }

    #[test]
    fn test_hatfield_rejects_edited_state_and_config() {
        let mut states = vec![EmotionalState::new(0.2, 0.8).unwrap()];
        let adj = vec![vec![]];
        let mut config = HatfieldConfig::new(0.3, 0.6).unwrap();
        config.mimicry_rate = -1.0;
        assert!(hatfield_contagion_step(&states, &adj, &config, 0.1).is_err());
        config.mimicry_rate = 0.3;
        states[0].valence = f64::NAN;
        assert!(hatfield_contagion_step(&states, &adj, &config, 0.1).is_err());
    }

    #[test]
    fn test_mood_propagation_non_finite_weight_error() {
        let adj = vec![vec![(1, f64::INFINITY)], vec![]];
        assert!(mood_propagation(&[0.2, 0.8], &adj, 0.0, 0.1).is_err());
    }

    #[test]
    fn test_contagion_threshold_known_spectra() {
        // Star with 4 leaves: lambda_max = sqrt(4) = 2 (bipartite: ±2).
        let mut star = vec![vec![]; 5];
        for leaf in 1..5 {
            star[0].push((leaf, 1.0));
            star[leaf].push((0, 1.0));
        }
        assert!((contagion_threshold(&star).unwrap() - 0.5).abs() < 1e-8);

        // Ring of 6: 2-regular, lambda_max = 2.
        let ring: Vec<Vec<(usize, f64)>> = (0..6)
            .map(|i| vec![((i + 1) % 6, 1.0), ((i + 5) % 6, 1.0)])
            .collect();
        assert!((contagion_threshold(&ring).unwrap() - 0.5).abs() < 1e-10);
    }

    #[test]
    fn test_contagion_threshold_scale_invariant_tolerance() {
        // Regression: an absolute 1e-10 tolerance could never be met for large
        // weights, and tiny weights were mistaken for a zero matrix.
        for scale in [1e-12, 1.0, 1e9] {
            let adj: Vec<Vec<(usize, f64)>> = (0..4)
                .map(|i| (0..4).filter(|&j| j != i).map(|j| (j, scale)).collect())
                .collect();
            let t = contagion_threshold(&adj).unwrap();
            assert!((t * 3.0 * scale - 1.0).abs() < 1e-8, "scale {scale}: {t}");
        }
    }

    #[test]
    fn test_contagion_threshold_directed_periodic() {
        // 1.1 review: A = [[0, 1], [0.25, 0]] makes plain power iteration
        // alternate between two norms forever. lambda_max = sqrt(0.25 · 1) = 0.5.
        let adj = vec![vec![(1, 1.0)], vec![(0, 0.25)]];
        let t = contagion_threshold(&adj).unwrap();
        assert!((t - 2.0).abs() < 1e-6, "{t}");

        // Directed 3-cycle with unequal weights: lambda = (2 · 3 · 0.5)^(1/3).
        let cyc = vec![vec![(1, 2.0)], vec![(2, 3.0)], vec![(0, 0.5)]];
        let t = contagion_threshold(&cyc).unwrap();
        assert!((t - 1.0 / 3f64.cbrt()).abs() < 1e-6, "{t}");
    }

    #[test]
    fn test_contagion_threshold_negative_weight_error() {
        let adj = vec![vec![(1, -1.0)], vec![(0, 1.0)]];
        assert!(contagion_threshold(&adj).is_err());
    }

    #[test]
    fn test_contagion_threshold_zero_matrix_error() {
        let adj = vec![vec![(1, 0.0)], vec![(0, 0.0)]];
        assert!(contagion_threshold(&adj).is_err());
        // Nilpotent (directed acyclic) matrix also has zero spectral radius.
        let dag = vec![vec![(1, 1.0)], vec![]];
        assert!(contagion_threshold(&dag).is_err());
    }

    #[test]
    fn test_sis_step_overflow_error() {
        assert!(sis_step(1e300, 1e300, 1e10, 0.1, 1.0).is_err());
    }
}
