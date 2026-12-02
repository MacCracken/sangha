//! Inequality — Gini coefficient, Lorenz curve, distribution metrics.

use alloc::vec::Vec;

use crate::error::{Result, SanghaError, validate_non_negative_at};

/// Validate incomes and return them sorted ascending.
fn sorted_incomes(incomes: &[f64]) -> Result<Vec<f64>> {
    if incomes.is_empty() {
        return Err(SanghaError::ComputationError(
            "need at least one income value".into(),
        ));
    }
    for (i, &v) in incomes.iter().enumerate() {
        validate_non_negative_at(v, "incomes", i)?;
    }
    let mut sorted = incomes.to_vec();
    sorted.sort_unstable_by(f64::total_cmp);
    Ok(sorted)
}

/// Gini coefficient: measure of income/wealth inequality.
///
/// `G = (2 * sum(i * y_i)) / (n * sum(y_i)) - (n + 1) / n`
///
/// with `y` sorted ascending and `i` starting at 1 (population Gini, no
/// small-sample correction). G = 0: perfect equality. The maximum is
/// `(n - 1) / n`, when one member holds everything.
///
/// Incomes are rescaled by the largest one before summing (G is
/// scale-invariant), so values near `f64::MAX` do not overflow and tiny
/// values are not mistaken for zero.
///
/// # Errors
///
/// Returns [`SanghaError::ComputationError`] if the slice is empty or any
/// value is negative or non-finite. All-zero incomes give 0.0.
#[must_use = "returns the Gini coefficient without side effects"]
pub fn gini_coefficient(incomes: &[f64]) -> Result<f64> {
    let sorted = sorted_incomes(incomes)?;
    let n = sorted.len();
    let max = sorted[n - 1];
    if n == 1 || max == 0.0 {
        return Ok(0.0);
    }

    let mut total = 0.0;
    let mut sum_weighted = 0.0;
    for (i, &val) in sorted.iter().enumerate() {
        let y = val / max;
        total += y;
        sum_weighted += (i as f64 + 1.0) * y;
    }

    let n_f = n as f64;
    let gini = (2.0 * sum_weighted) / (n_f * total) - (n_f + 1.0) / n_f;
    // Equal incomes can land a rounding error below zero.
    Ok(gini.max(0.0))
}

/// Lorenz curve: cumulative share of income by cumulative share of population.
///
/// Returns a vector of (population_fraction, income_fraction) points from (0,0) to (1,1).
/// All-zero incomes give the line of equality.
///
/// # Errors
///
/// Returns error if incomes is empty, or any value is negative or non-finite.
#[must_use = "returns the Lorenz curve points without side effects"]
pub fn lorenz_curve(incomes: &[f64]) -> Result<Vec<(f64, f64)>> {
    let sorted = sorted_incomes(incomes)?;
    let n = sorted.len() as f64;
    // Rescale by the maximum so the running total cannot overflow.
    let max = sorted[sorted.len() - 1];
    let scale = if max > 0.0 { max } else { 1.0 };
    let total: f64 = sorted.iter().map(|&v| v / scale).sum();

    let mut points = Vec::with_capacity(sorted.len() + 1);
    points.push((0.0, 0.0));

    let mut cumulative = 0.0;
    for (i, &val) in sorted.iter().enumerate() {
        cumulative += val / scale;
        let pop_frac = (i as f64 + 1.0) / n;
        let income_frac = if total > 0.0 {
            cumulative / total
        } else {
            pop_frac
        };
        points.push((pop_frac, income_frac));
    }

    Ok(points)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_gini_perfect_equality() {
        let incomes = vec![100.0, 100.0, 100.0, 100.0, 100.0];
        let g = gini_coefficient(&incomes).unwrap();
        assert!(g.abs() < 1e-10);
    }

    #[test]
    fn test_gini_high_inequality() {
        // One person has everything
        let incomes = vec![0.0, 0.0, 0.0, 0.0, 1000.0];
        let g = gini_coefficient(&incomes).unwrap();
        assert!(g > 0.7); // very unequal
    }

    #[test]
    fn test_gini_moderate() {
        let incomes = vec![10.0, 20.0, 30.0, 40.0, 50.0];
        let g = gini_coefficient(&incomes).unwrap();
        assert!(g > 0.0);
        assert!(g < 0.5);
    }

    #[test]
    fn test_gini_empty() {
        assert!(gini_coefficient(&[]).is_err());
    }

    #[test]
    fn test_gini_single() {
        let g = gini_coefficient(&[100.0]).unwrap();
        assert!((g - 0.0).abs() < 1e-10);
    }

    #[test]
    fn test_lorenz_curve_shape() {
        let incomes = vec![10.0, 20.0, 30.0, 40.0];
        let curve = lorenz_curve(&incomes).unwrap();
        assert_eq!(curve.len(), 5); // 4 points + origin
        assert_eq!(curve[0], (0.0, 0.0));
        let last = curve.last().unwrap();
        assert!((last.0 - 1.0).abs() < 1e-10);
        assert!((last.1 - 1.0).abs() < 1e-10);
    }

    #[test]
    fn test_lorenz_curve_equality() {
        let incomes = vec![25.0, 25.0, 25.0, 25.0];
        let curve = lorenz_curve(&incomes).unwrap();
        // With perfect equality, Lorenz curve = 45-degree line
        for &(pop, income) in &curve {
            assert!((pop - income).abs() < 1e-10);
        }
    }

    #[test]
    fn test_gini_negative_income_error() {
        assert!(gini_coefficient(&[10.0, -5.0, 20.0]).is_err());
    }

    #[test]
    fn test_gini_nan_error() {
        assert!(gini_coefficient(&[10.0, f64::NAN]).is_err());
    }

    #[test]
    fn test_gini_all_zeros() {
        let g = gini_coefficient(&[0.0, 0.0, 0.0]).unwrap();
        assert!((g - 0.0).abs() < 1e-10);
    }

    #[test]
    fn test_lorenz_curve_empty_error() {
        assert!(lorenz_curve(&[]).is_err());
    }

    #[test]
    fn test_lorenz_curve_negative_error() {
        assert!(lorenz_curve(&[10.0, -5.0]).is_err());
    }

    #[test]
    fn test_gini_reference_values() {
        // {1, 2, 3, 4, 5}: G = 2·55 / (5·15) − 6/5 = 4/15.
        let g = gini_coefficient(&[3.0, 1.0, 5.0, 2.0, 4.0]).unwrap();
        assert!((g - 4.0 / 15.0).abs() < 1e-15, "{g}");
        // One holder of everything among n: G = (n − 1) / n.
        let g = gini_coefficient(&[0.0, 0.0, 0.0, 0.0, 1000.0]).unwrap();
        assert!((g - 0.8).abs() < 1e-15, "{g}");
    }

    #[test]
    fn test_gini_scale_invariant_at_extremes() {
        // Regression: 1.0 summed raw values (overflow → NaN) and treated any
        // total below f64::EPSILON as all-zero (returned 0.0 here).
        let base = [1.0, 2.0, 3.0, 4.0, 5.0];
        let expected = gini_coefficient(&base).unwrap();
        for scale in [1e-300, 1e-20, 1e300] {
            let scaled: Vec<f64> = base.iter().map(|v| v * scale).collect();
            let g = gini_coefficient(&scaled).unwrap();
            assert!((g - expected).abs() < 1e-14, "scale {scale}: {g}");
        }
        let huge = gini_coefficient(&[f64::MAX, f64::MAX, 0.0]).unwrap();
        assert!((huge - 1.0 / 3.0).abs() < 1e-15, "{huge}");
    }

    #[test]
    fn test_gini_equal_incomes_never_negative() {
        for n in 2..50 {
            let g = gini_coefficient(&vec![0.1; n]).unwrap();
            assert!((0.0..1e-14).contains(&g), "n={n}: {g}");
        }
    }

    #[test]
    fn test_lorenz_curve_huge_values() {
        let curve = lorenz_curve(&[f64::MAX, f64::MAX]).unwrap();
        assert_eq!(curve, vec![(0.0, 0.0), (0.5, 0.5), (1.0, 1.0)]);
    }

    #[test]
    fn test_lorenz_curve_all_zero_is_equality_line() {
        let curve = lorenz_curve(&[0.0, 0.0]).unwrap();
        assert_eq!(curve, vec![(0.0, 0.0), (0.5, 0.5), (1.0, 1.0)]);
    }

    #[test]
    fn test_lorenz_curve_single() {
        let curve = lorenz_curve(&[100.0]).unwrap();
        assert_eq!(curve.len(), 2);
        assert_eq!(curve[0], (0.0, 0.0));
        assert!((curve[1].0 - 1.0).abs() < 1e-10);
        assert!((curve[1].1 - 1.0).abs() < 1e-10);
    }
}
