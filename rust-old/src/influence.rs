//! Social influence — conformity, diffusion, social proof.

use alloc::format;

use crate::error::{Result, SanghaError, finite_result, validate_finite, validate_non_negative};
use crate::math::exp;

/// Check `0 < population` and `adopters <= population`.
#[inline]
fn validate_adopters(adopters: usize, population: usize) -> Result<()> {
    if population == 0 {
        return Err(SanghaError::InvalidPopulation(
            "population must be > 0".into(),
        ));
    }
    if adopters > population {
        return Err(SanghaError::InvalidPopulation(format!(
            "adopters ({adopters}) cannot exceed population ({population})"
        )));
    }
    Ok(())
}

/// Asch-inspired conformity model.
///
/// Returns `true` if the individual conforms to group pressure:
/// `group_pressure * (1 - exp(-0.5 * group_size)) > individual_conviction`.
///
/// Conformity increases with group size and pressure, decreases with
/// conviction. The size effect saturates: Asch found conformity plateaus at
/// about 3–4 unanimous opponents (`1 - e^-1.5 ≈ 0.78`, `1 - e^-2 ≈ 0.86`).
///
/// # Errors
///
/// Returns error if parameters are non-finite.
///
/// Reference: Asch (1956), *Psychological Monographs* 70(9).
#[inline]
#[must_use = "returns the conformity decision without side effects"]
pub fn conformity_threshold(
    individual_conviction: f64,
    group_pressure: f64,
    group_size: usize,
) -> Result<bool> {
    validate_finite(individual_conviction, "individual_conviction")?;
    validate_finite(group_pressure, "group_pressure")?;
    let size_effect = 1.0 - exp(-0.5 * group_size as f64);
    let total_pressure = group_pressure * size_effect;
    Ok(total_pressure > individual_conviction)
}

/// Social proof weight: fraction of population that has adopted.
///
/// As more people adopt, social proof increases, making adoption more likely.
///
/// # Errors
///
/// Returns [`SanghaError::InvalidPopulation`] if `population` is zero or
/// `adopters > population`.
#[inline]
#[must_use = "returns the social proof weight without side effects"]
pub fn social_proof_weight(adopters: usize, population: usize) -> Result<f64> {
    validate_adopters(adopters, population)?;
    Ok(adopters as f64 / population as f64)
}

/// Bass diffusion model: rate of new adoption.
///
/// `f(t) = (p + q * F(t)) * (1 - F(t))`
///
/// where `p` is the coefficient of innovation (external influence),
/// `q` is the coefficient of imitation (internal influence), and
/// `F(t)` is the current adoption fraction. Bass's empirical averages are
/// roughly `p ≈ 0.03`, `q ≈ 0.38`.
///
/// # Errors
///
/// Returns [`SanghaError::InvalidPopulation`] if `population` is zero or
/// `adopters > population`, and [`SanghaError::ComputationError`] if `p` or
/// `q` is negative or non-finite, or the rate overflows.
///
/// Reference: Bass (1969), *Management Science* 15(5).
#[inline]
#[must_use = "returns the adoption rate without side effects"]
pub fn bass_diffusion(adopters: usize, population: usize, p: f64, q: f64) -> Result<f64> {
    validate_non_negative(p, "p")?;
    validate_non_negative(q, "q")?;
    validate_adopters(adopters, population)?;
    let f_t = adopters as f64 / population as f64;
    finite_result((p + q * f_t) * (1.0 - f_t), "adoption rate")
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_conformity_low_pressure() {
        let conforms = conformity_threshold(0.9, 0.2, 3).unwrap();
        assert!(!conforms);
    }

    #[test]
    fn test_conformity_high_pressure() {
        let conforms = conformity_threshold(0.3, 0.8, 5).unwrap();
        assert!(conforms);
    }

    #[test]
    fn test_social_proof_weight() {
        let w = social_proof_weight(25, 100).unwrap();
        assert!((w - 0.25).abs() < 1e-10);
    }

    #[test]
    fn test_social_proof_zero_pop() {
        assert!(social_proof_weight(0, 0).is_err());
    }

    #[test]
    fn test_bass_diffusion_early() {
        // Early adoption driven by innovation coefficient
        let rate = bass_diffusion(0, 1000, 0.03, 0.38).unwrap();
        assert!((rate - 0.03).abs() < 1e-10); // just p at start
    }

    #[test]
    fn test_bass_diffusion_saturated() {
        // Fully adopted: rate should be 0
        let rate = bass_diffusion(1000, 1000, 0.03, 0.38).unwrap();
        assert!((rate - 0.0).abs() < 1e-10);
    }

    #[test]
    fn test_bass_diffusion_midpoint() {
        // At 50% adoption: rate = (0.03 + 0.38*0.5) * (1-0.5) = 0.22*0.5 = 0.11
        let rate = bass_diffusion(500, 1000, 0.03, 0.38).unwrap();
        assert!((rate - 0.11).abs() < 1e-10);
    }

    #[test]
    fn test_conformity_group_size_zero() {
        // No group: size_effect = 1 - exp(0) = 0, so no pressure
        let conforms = conformity_threshold(0.1, 0.9, 0).unwrap();
        assert!(!conforms);
    }

    #[test]
    fn test_social_proof_full_adoption() {
        let w = social_proof_weight(100, 100).unwrap();
        assert!((w - 1.0).abs() < 1e-10);
    }

    #[test]
    fn test_bass_diffusion_zero_pop() {
        assert!(bass_diffusion(0, 0, 0.03, 0.38).is_err());
    }

    #[test]
    fn test_conformity_nan_error() {
        assert!(conformity_threshold(f64::NAN, 0.5, 3).is_err());
    }

    #[test]
    fn test_conformity_size_effect_plateaus() {
        // Pressure 1.0 vs conviction 0.85: size 3 (0.777) resists, size 4 (0.865) conforms,
        // and adding opponents beyond that barely changes the effect.
        assert!(!conformity_threshold(0.85, 1.0, 3).unwrap());
        assert!(conformity_threshold(0.85, 1.0, 4).unwrap());
        assert!(!conformity_threshold(0.999, 1.0, 12).unwrap());
    }

    #[test]
    fn test_adopters_exceeding_population_error() {
        assert!(social_proof_weight(101, 100).is_err());
        assert!(bass_diffusion(101, 100, 0.03, 0.38).is_err());
    }

    #[test]
    fn test_bass_negative_coefficients_error() {
        assert!(bass_diffusion(10, 100, -0.01, 0.38).is_err());
        assert!(bass_diffusion(10, 100, 0.03, -0.1).is_err());
    }

    #[test]
    fn test_bass_diffusion_peak_reference() {
        // Peak adoption rate occurs at F* = (q - p) / (2q).
        let (p, q): (f64, f64) = (0.03, 0.38);
        let peak = ((q - p) / (2.0 * q) * 1_000_000.0_f64).round() as usize;
        let at_peak = bass_diffusion(peak, 1_000_000, p, q).unwrap();
        for off in [-50_000_i64, 50_000] {
            let other = bass_diffusion((peak as i64 + off) as usize, 1_000_000, p, q).unwrap();
            assert!(at_peak > other);
        }
        // f(F*) = (p + q)^2 / (4q)
        assert!((at_peak - (p + q) * (p + q) / (4.0 * q)).abs() < 1e-9);
    }
}
