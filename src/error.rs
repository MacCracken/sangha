//! Error types for the sangha sociology engine.

use alloc::{format, string::String, vec::Vec};
use serde::{Deserialize, Serialize};

/// Errors that can occur in sangha operations.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize, thiserror::Error)]
#[non_exhaustive]
pub enum SanghaError {
    /// A network structure was invalid.
    #[error("invalid network: {0}")]
    InvalidNetwork(String),

    /// A population parameter was invalid.
    #[error("invalid population: {0}")]
    InvalidPopulation(String),

    /// A simulation failed to converge or complete.
    #[error("simulation failed: {0}")]
    SimulationFailed(String),

    /// A general computation error.
    #[error("computation error: {0}")]
    ComputationError(String),
}

/// Result type alias for sangha operations.
pub type Result<T> = core::result::Result<T, SanghaError>;

/// Build the [`SanghaError::ComputationError`] for a failed parameter check.
///
/// Kept out of line and marked cold so the `format!` machinery does not
/// bloat (or block inlining of) the hot validation paths.
#[cold]
#[inline(never)]
fn invalid(name: &str, requirement: &str, value: f64) -> SanghaError {
    SanghaError::ComputationError(format!("{name} must be {requirement}, got {value}"))
}

/// As [`invalid`], for element `index` of a slice named `name`.
#[cold]
#[inline(never)]
fn invalid_at(name: &str, index: usize, requirement: &str, value: f64) -> SanghaError {
    SanghaError::ComputationError(format!(
        "{name}[{index}] must be {requirement}, got {value}"
    ))
}

/// Build the [`SanghaError::InvalidNetwork`] for an out-of-range node index.
#[cold]
#[inline(never)]
pub(crate) fn node_out_of_bounds(index: usize, node_count: usize) -> SanghaError {
    SanghaError::InvalidNetwork(format!(
        "node index {index} out of bounds for {node_count} nodes"
    ))
}

/// Validate that a value is finite and non-NaN.
#[inline]
pub(crate) fn validate_finite(value: f64, name: &str) -> Result<()> {
    if value.is_finite() {
        Ok(())
    } else {
        Err(invalid(name, "finite", value))
    }
}

/// Error for a value that failed a range check (cold path).
///
/// The hot paths below test the range with a single comparison that NaN and
/// infinities also fail; this picks the message afterwards, reporting
/// non-finite values as "must be finite" like [`validate_finite`].
#[cold]
#[inline(never)]
fn range_error(name: &str, index: Option<usize>, requirement: &str, value: f64) -> SanghaError {
    let requirement = if value.is_finite() {
        requirement
    } else {
        "finite"
    };
    match index {
        Some(i) => invalid_at(name, i, requirement, value),
        None => invalid(name, requirement, value),
    }
}

/// Validate that a value is finite and positive (> 0).
#[inline]
pub(crate) fn validate_positive(value: f64, name: &str) -> Result<()> {
    if value > 0.0 && value < f64::INFINITY {
        Ok(())
    } else {
        Err(range_error(name, None, "positive", value))
    }
}

/// Validate that a value is finite and non-negative (>= 0).
#[inline]
pub(crate) fn validate_non_negative(value: f64, name: &str) -> Result<()> {
    if (0.0..f64::INFINITY).contains(&value) {
        Ok(())
    } else {
        Err(range_error(name, None, "non-negative", value))
    }
}

/// Validate that a value lies in the closed unit interval `[0, 1]`.
#[inline]
pub(crate) fn validate_unit(value: f64, name: &str) -> Result<()> {
    if (0.0..=1.0).contains(&value) {
        Ok(())
    } else {
        Err(range_error(name, None, "in [0, 1]", value))
    }
}

/// Validate that `values[index]` is finite; the message names `name[index]`.
///
/// Unlike `validate_finite(v, &format!("{name}[{i}]"))`, this allocates only
/// on failure, so it is cheap inside per-element loops.
#[inline]
pub(crate) fn validate_finite_at(value: f64, name: &str, index: usize) -> Result<()> {
    if value.is_finite() {
        Ok(())
    } else {
        Err(invalid_at(name, index, "finite", value))
    }
}

/// Validate that `values[index]` is finite and non-negative (allocates only on failure).
#[inline]
pub(crate) fn validate_non_negative_at(value: f64, name: &str, index: usize) -> Result<()> {
    if (0.0..f64::INFINITY).contains(&value) {
        Ok(())
    } else {
        Err(range_error(name, Some(index), "non-negative", value))
    }
}

/// Validate that `values[index]` lies in `[0, 1]` (allocates only on failure).
#[inline]
pub(crate) fn validate_unit_at(value: f64, name: &str, index: usize) -> Result<()> {
    if (0.0..=1.0).contains(&value) {
        Ok(())
    } else {
        Err(range_error(name, Some(index), "in [0, 1]", value))
    }
}

/// A `Vec` of `len` copies of `value`, or an error if it cannot be allocated.
///
/// `vec![value; len]` panics on capacity overflow and aborts when out of
/// memory; sizes that come from callers go through this instead.
pub(crate) fn try_filled_vec<T: Clone>(value: T, len: usize) -> Result<Vec<T>> {
    let mut v = Vec::new();
    v.try_reserve_exact(len)
        .map_err(|_| allocation_failed(len))?;
    v.resize(len, value);
    Ok(v)
}

/// Error for an allocation that cannot be satisfied (cold path).
#[cold]
#[inline(never)]
pub(crate) fn allocation_failed(len: usize) -> SanghaError {
    SanghaError::ComputationError(format!("cannot allocate {len} elements"))
}

/// Build the [`SanghaError::ComputationError`] for a non-finite result (cold path).
#[cold]
#[inline(never)]
fn not_finite(name: &str, value: f64) -> SanghaError {
    SanghaError::ComputationError(format!("{name} is not finite (overflow), got {value}"))
}

/// Check that a computed result is finite.
///
/// Finite inputs can still overflow (e.g. `1e308 * 10.0`); that is reported as
/// [`SanghaError::ComputationError`] rather than returned as `Ok(±inf)` or
/// `Ok(NaN)`.
#[inline]
pub(crate) fn finite_result(value: f64, name: &str) -> Result<f64> {
    if value.is_finite() {
        Ok(value)
    } else {
        Err(not_finite(name, value))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn message(r: Result<()>) -> String {
        match r {
            Err(SanghaError::ComputationError(m)) => m,
            other => panic!("expected ComputationError, got {other:?}"),
        }
    }

    #[test]
    fn test_error_display() {
        let err = SanghaError::InvalidNetwork("test".into());
        assert_eq!(err.to_string(), "invalid network: test");
    }

    #[test]
    fn test_error_serde_roundtrip() {
        for err in [
            SanghaError::InvalidNetwork("bad edge".into()),
            SanghaError::InvalidPopulation("empty".into()),
            SanghaError::SimulationFailed("diverged".into()),
            SanghaError::ComputationError("overflow".into()),
        ] {
            let json = serde_json::to_string(&err).unwrap();
            let back: SanghaError = serde_json::from_str(&json).unwrap();
            assert_eq!(err, back);
        }
    }

    #[test]
    fn test_validate_finite() {
        assert!(validate_finite(1.0, "x").is_ok());
        assert_eq!(
            message(validate_finite(f64::NAN, "x")),
            "x must be finite, got NaN"
        );
    }

    #[test]
    fn test_validate_positive() {
        assert!(validate_positive(1.0, "x").is_ok());
        assert_eq!(
            message(validate_positive(0.0, "x")),
            "x must be positive, got 0"
        );
        assert!(validate_positive(-1.0, "x").is_err());
    }

    #[test]
    fn test_validate_non_negative() {
        assert!(validate_non_negative(0.0, "x").is_ok());
        assert!(validate_non_negative(1.0, "x").is_ok());
        assert_eq!(
            message(validate_non_negative(-0.1, "x")),
            "x must be non-negative, got -0.1"
        );
        assert!(validate_non_negative(f64::INFINITY, "x").is_err());
    }

    #[test]
    fn test_validate_unit() {
        assert!(validate_unit(0.0, "p").is_ok());
        assert!(validate_unit(1.0, "p").is_ok());
        assert_eq!(
            message(validate_unit(1.5, "p")),
            "p must be in [0, 1], got 1.5"
        );
        assert!(validate_unit(f64::NAN, "p").is_err());
    }

    #[test]
    fn test_indexed_validators_name_the_element() {
        assert!(validate_finite_at(1.0, "bids", 3).is_ok());
        assert_eq!(
            message(validate_finite_at(f64::INFINITY, "bids", 3)),
            "bids[3] must be finite, got inf"
        );
        assert_eq!(
            message(validate_non_negative_at(-2.0, "bids", 0)),
            "bids[0] must be non-negative, got -2"
        );
        assert_eq!(
            message(validate_unit_at(2.0, "opinions", 7)),
            "opinions[7] must be in [0, 1], got 2"
        );
    }

    #[test]
    fn test_non_finite_reported_as_finite_by_range_validators() {
        assert_eq!(
            message(validate_positive(f64::INFINITY, "x")),
            "x must be finite, got inf"
        );
        assert_eq!(
            message(validate_non_negative(f64::NEG_INFINITY, "x")),
            "x must be finite, got -inf"
        );
        assert_eq!(
            message(validate_unit(f64::NAN, "p")),
            "p must be finite, got NaN"
        );
        assert_eq!(
            message(validate_unit_at(f64::NAN, "p", 2)),
            "p[2] must be finite, got NaN"
        );
        assert!(validate_non_negative(-0.0, "x").is_ok());
        assert!(validate_positive(f64::MIN_POSITIVE, "x").is_ok());
    }

    #[test]
    fn test_finite_result() {
        assert_eq!(finite_result(2.0, "x").unwrap(), 2.0);
        assert!(finite_result(f64::INFINITY, "x").is_err());
        assert!(finite_result(f64::NAN, "x").is_err());
    }

    #[test]
    fn test_try_filled_vec() {
        assert_eq!(try_filled_vec(1.5, 3).unwrap(), vec![1.5, 1.5, 1.5]);
        assert!(try_filled_vec(0.0_f64, usize::MAX).is_err());
        assert!(try_filled_vec(0u8, usize::MAX / 2).is_err());
    }

    #[test]
    fn test_node_out_of_bounds_variant() {
        assert_eq!(
            node_out_of_bounds(9, 3),
            SanghaError::InvalidNetwork("node index 9 out of bounds for 3 nodes".into())
        );
    }
}
