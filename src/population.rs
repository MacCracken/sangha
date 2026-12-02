//! Population dynamics — growth models, epidemiology (SIR).

use alloc::format;
use alloc::vec::Vec;
use serde::{Deserialize, Serialize};

use crate::error::{
    Result, SanghaError, finite_result, validate_finite, validate_non_negative, validate_positive,
};

/// Logistic growth: population change rate with carrying capacity.
///
/// `dN/dt = r * N * (1 - N/K)`
///
/// Returns the instantaneous rate of population change.
/// Use [`logistic_growth_step`] to advance the population by a time step.
///
/// # Errors
///
/// Returns error if `n` is negative, `k` is non-positive, any parameter is
/// non-finite, or the rate overflows.
#[inline]
#[must_use = "returns the population change without side effects"]
pub fn logistic_growth(n: f64, r: f64, k: f64) -> Result<f64> {
    validate_non_negative(n, "n")?;
    validate_finite(r, "r")?;
    validate_positive(k, "k")?;
    finite_result(r * n * (1.0 - n / k), "logistic growth rate")
}

/// Logistic growth step: advance population by `dt` (explicit Euler).
///
/// # Errors
///
/// Returns error if parameters are invalid (see [`logistic_growth`]), `dt`
/// is non-positive, or the result overflows.
#[inline]
#[must_use = "returns the new population without side effects"]
pub fn logistic_growth_step(n: f64, r: f64, k: f64, dt: f64) -> Result<f64> {
    let dn = logistic_growth(n, r, k)?;
    validate_positive(dt, "dt")?;
    finite_result(n + dn * dt, "population")
}

/// SIR compartmental model state.
#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
#[non_exhaustive]
pub struct SirState {
    /// Susceptible fraction (0-1).
    pub s: f64,
    /// Infected fraction (0-1).
    pub i: f64,
    /// Recovered fraction (0-1).
    pub r: f64,
}

impl SirState {
    /// Create a new SIR state.
    #[inline]
    #[must_use]
    pub fn new(s: f64, i: f64, r: f64) -> Self {
        Self { s, i, r }
    }
}

/// One step of the SIR epidemiological model (explicit Euler).
///
/// - `dS/dt = -beta * S * I`
/// - `dI/dt = beta * S * I - gamma * I`
/// - `dR/dt = gamma * I`
///
/// Compartments are clamped at zero after the step.
///
/// # Errors
///
/// Returns error if a compartment is negative, `beta`, `gamma` or `dt` is
/// non-positive, any value is non-finite, or the step overflows.
///
/// Reference: Kermack & McKendrick (1927), *Proc. R. Soc. A* 115.
#[inline]
#[must_use = "returns the new SIR state without side effects"]
pub fn sir_step(s: f64, i: f64, r: f64, beta: f64, gamma: f64, dt: f64) -> Result<SirState> {
    validate_non_negative(s, "s")?;
    validate_non_negative(i, "i")?;
    validate_non_negative(r, "r")?;
    validate_positive(beta, "beta")?;
    validate_positive(gamma, "gamma")?;
    validate_positive(dt, "dt")?;

    let ds = -beta * s * i;
    let di = beta * s * i - gamma * i;
    let dr = gamma * i;

    Ok(SirState {
        s: finite_result(s + ds * dt, "s")?.max(0.0),
        i: finite_result(i + di * dt, "i")?.max(0.0),
        r: finite_result(r + dr * dt, "r")?.max(0.0),
    })
}

/// Basic reproduction number R0.
///
/// `R0 = beta / gamma`
///
/// R0 > 1: epidemic grows. R0 < 1: epidemic dies out.
///
/// # Errors
///
/// Returns error if `beta` or `gamma` is non-positive or non-finite, or the
/// ratio overflows.
#[inline]
#[must_use = "returns R0 without side effects"]
pub fn r_naught(beta: f64, gamma: f64) -> Result<f64> {
    validate_positive(beta, "beta")?;
    validate_positive(gamma, "gamma")?;
    finite_result(beta / gamma, "R0")
}

/// Herd immunity threshold.
///
/// `H = 1 - 1/R0`
///
/// The fraction of the population that must be immune to prevent epidemic spread.
/// For `R0 <= 1` the result is `<= 0`: no immunity is needed.
///
/// # Errors
///
/// Returns error if R0 is non-positive or non-finite, or so small that
/// `1/R0` overflows.
#[inline]
#[must_use = "returns the herd immunity threshold without side effects"]
pub fn herd_immunity_threshold(r0: f64) -> Result<f64> {
    validate_positive(r0, "r0")?;
    finite_result(1.0 - 1.0 / r0, "herd immunity threshold")
}

/// Run a full SIR trajectory over a given duration.
///
/// Returns `steps + 1` states, starting with the initial one.
///
/// # Errors
///
/// Returns error if the initial state or parameters are invalid (see
/// [`sir_step`]), even when `steps` is 0, or if `steps + 1` states cannot be
/// allocated.
#[must_use = "returns the SIR trajectory without side effects"]
pub fn sir_trajectory(
    s0: f64,
    i0: f64,
    r0: f64,
    beta: f64,
    gamma: f64,
    dt: f64,
    steps: usize,
) -> Result<Vec<SirState>> {
    // Validate everything up front so `steps == 0` cannot return an
    // unchecked initial state.
    sir_step(s0, i0, r0, beta, gamma, dt)?;
    let mut trajectory = Vec::new();
    trajectory
        .try_reserve_exact(steps.saturating_add(1))
        .map_err(|_| SanghaError::ComputationError(format!("cannot allocate {steps} steps")))?;
    trajectory.push(SirState {
        s: s0,
        i: i0,
        r: r0,
    });

    let mut state = SirState {
        s: s0,
        i: i0,
        r: r0,
    };
    for _ in 0..steps {
        state = sir_step(state.s, state.i, state.r, beta, gamma, dt)?;
        trajectory.push(state);
    }

    Ok(trajectory)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_logistic_growth_at_zero() {
        let dn = logistic_growth(0.0, 0.5, 100.0).unwrap();
        assert!((dn - 0.0).abs() < 1e-10);
    }

    #[test]
    fn test_logistic_growth_at_capacity() {
        let dn = logistic_growth(100.0, 0.5, 100.0).unwrap();
        assert!((dn - 0.0).abs() < 1e-10);
    }

    #[test]
    fn test_logistic_growth_max_at_half_k() {
        // Maximum growth rate occurs at N = K/2
        let dn_half = logistic_growth(50.0, 1.0, 100.0).unwrap();
        let dn_quarter = logistic_growth(25.0, 1.0, 100.0).unwrap();
        let dn_three_quarter = logistic_growth(75.0, 1.0, 100.0).unwrap();
        assert!(dn_half > dn_quarter);
        assert!(dn_half > dn_three_quarter);
    }

    #[test]
    fn test_r_naught() {
        let r0 = r_naught(0.5, 0.2).unwrap();
        assert!((r0 - 2.5).abs() < 1e-10);
    }

    #[test]
    fn test_herd_immunity_r0_3() {
        // R0 = 3: herd immunity = 1 - 1/3 = 0.667
        let h = herd_immunity_threshold(3.0).unwrap();
        assert!((h - 2.0 / 3.0).abs() < 1e-10);
    }

    #[test]
    fn test_herd_immunity_r0_2_5() {
        let h = herd_immunity_threshold(2.5).unwrap();
        assert!((h - 0.6).abs() < 1e-10);
    }

    #[test]
    fn test_sir_step_conservation() {
        // S + I + R should be approximately conserved
        let state = sir_step(0.99, 0.01, 0.0, 0.5, 0.1, 0.01).unwrap();
        let total = state.s + state.i + state.r;
        assert!((total - 1.0).abs() < 0.01);
    }

    #[test]
    fn test_sir_declining_epidemic() {
        // With R0 < 1 (beta=0.1, gamma=0.5, R0=0.2), infection should decline
        let state = sir_step(0.99, 0.01, 0.0, 0.1, 0.5, 0.1).unwrap();
        assert!(state.i < 0.01);
    }

    #[test]
    fn test_sir_state_serde_roundtrip() {
        let state = SirState {
            s: 0.9,
            i: 0.05,
            r: 0.05,
        };
        let json = serde_json::to_string(&state).unwrap();
        let back: SirState = serde_json::from_str(&json).unwrap();
        assert!((state.s - back.s).abs() < 1e-10);
    }

    #[test]
    fn test_logistic_growth_step() {
        // At half capacity with r=1, dt=0.1: N' = 50 + 25*0.1 = 52.5
        let n = logistic_growth_step(50.0, 1.0, 100.0, 0.1).unwrap();
        assert!((n - 52.5).abs() < 1e-10);
    }

    #[test]
    fn test_logistic_growth_step_error() {
        assert!(logistic_growth_step(50.0, 1.0, 100.0, 0.0).is_err()); // dt=0
        assert!(logistic_growth_step(50.0, 1.0, 100.0, -1.0).is_err()); // dt<0
    }

    #[test]
    fn test_sir_trajectory_length() {
        let traj = sir_trajectory(0.99, 0.01, 0.0, 0.5, 0.1, 0.01, 100).unwrap();
        assert_eq!(traj.len(), 101); // initial + 100 steps
    }

    #[test]
    fn test_sir_trajectory_conservation() {
        let traj = sir_trajectory(0.99, 0.01, 0.0, 0.5, 0.1, 0.01, 50).unwrap();
        for state in &traj {
            let total = state.s + state.i + state.r;
            assert!((total - 1.0).abs() < 0.05);
        }
    }

    #[test]
    fn test_herd_immunity_r0_below_1() {
        // R0 < 1: threshold is negative (no herd immunity needed)
        let h = herd_immunity_threshold(0.5).unwrap();
        assert!(h < 0.0);
    }

    #[test]
    fn test_sir_state_new() {
        let s = SirState::new(0.9, 0.05, 0.05);
        assert!((s.s - 0.9).abs() < 1e-10);
        assert!((s.i - 0.05).abs() < 1e-10);
        assert!((s.r - 0.05).abs() < 1e-10);
    }

    #[test]
    fn test_r_naught_error() {
        assert!(r_naught(0.0, 0.5).is_err()); // beta=0
        assert!(r_naught(0.5, 0.0).is_err()); // gamma=0
    }

    #[test]
    fn test_overflow_is_error_not_infinity() {
        assert!(r_naught(1e300, 1e-300).is_err());
        assert!(herd_immunity_threshold(1e-320).is_err());
        assert!(logistic_growth(1e300, 1e10, 1.0).is_err());
        assert!(sir_step(1e200, 1e200, 0.0, 1e10, 0.1, 1.0).is_err());
    }

    #[test]
    fn test_sir_trajectory_validates_initial_state() {
        assert!(sir_trajectory(f64::NAN, 0.01, 0.0, 0.5, 0.1, 0.01, 0).is_err());
        assert!(sir_trajectory(0.99, -0.01, 0.0, 0.5, 0.1, 0.01, 0).is_err());
        let traj = sir_trajectory(0.99, 0.01, 0.0, 0.5, 0.1, 0.01, 0).unwrap();
        assert_eq!(traj, vec![SirState::new(0.99, 0.01, 0.0)]);
    }

    #[test]
    fn test_sir_trajectory_huge_steps_is_error_not_panic() {
        assert!(sir_trajectory(0.99, 0.01, 0.0, 0.5, 0.1, 0.01, usize::MAX).is_err());
    }

    #[test]
    fn test_sir_step_reference_value() {
        // S=0.9, I=0.1, beta=0.5, gamma=0.2, dt=0.1:
        // dS = -0.045, dI = 0.045 - 0.02 = 0.025, dR = 0.02.
        let st = sir_step(0.9, 0.1, 0.0, 0.5, 0.2, 0.1).unwrap();
        assert!((st.s - 0.8955).abs() < 1e-15);
        assert!((st.i - 0.1025).abs() < 1e-15);
        assert!((st.r - 0.002).abs() < 1e-15);
    }

    #[test]
    fn test_sir_state_serde_exact() {
        let state = SirState::new(0.9, 0.05, 0.05);
        let back: SirState = serde_json::from_str(&serde_json::to_string(&state).unwrap()).unwrap();
        assert_eq!(state, back);
    }
}
