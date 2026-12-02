//! Opinion dynamics — bounded confidence, polarization, consensus.

use alloc::format;
use serde::{Deserialize, Serialize};

use crate::error::{
    Result, SanghaError, finite_result, validate_finite, validate_finite_at, validate_non_negative,
    validate_positive, validate_unit, validate_unit_at,
};
use crate::math::{clamp01, mean};

/// Opinion state: continuous value between 0.0 and 1.0.
///
/// Deserialization rejects values outside `[0, 1]` (including NaN).
#[derive(Debug, Clone, Copy, PartialEq, Serialize)]
#[non_exhaustive]
pub struct Opinion(pub f64);

impl<'de> Deserialize<'de> for Opinion {
    fn deserialize<D: serde::Deserializer<'de>>(
        deserializer: D,
    ) -> core::result::Result<Self, D::Error> {
        // Mirror the derived `Serialize` (a newtype struct named "Opinion"),
        // so formats that encode newtypes explicitly (e.g. RON) round-trip.
        #[derive(Deserialize)]
        #[serde(rename = "Opinion")]
        struct Raw(f64);
        let Raw(value) = Raw::deserialize(deserializer)?;
        validate_unit(value, "opinion").map_err(serde::de::Error::custom)?;
        Ok(Self(value))
    }
}

impl Opinion {
    /// Create a new opinion value, clamped to [0, 1] (NaN becomes 0.0).
    #[inline]
    #[must_use]
    pub fn new(value: f64) -> Self {
        Self(clamp01(value))
    }
}

/// Deffuant bounded confidence model step.
///
/// Two agents interact and move toward each other's opinion only if
/// their opinions differ by less than `threshold`. The convergence
/// parameter `mu` controls the step size (0.0 = no change, 0.5 = meet
/// in the middle).
///
/// Returns `(new_opinion1, new_opinion2)`.
///
/// # Errors
///
/// Returns error if any value is non-finite, `threshold` is negative, or `mu`
/// is outside `[0, 0.5]`.
///
/// Reference: Deffuant et al. (2000), *Advances in Complex Systems* 3.
#[inline]
#[must_use = "returns the updated opinions without side effects"]
pub fn deffuant_interaction(
    opinion1: f64,
    opinion2: f64,
    threshold: f64,
    mu: f64,
) -> Result<(f64, f64)> {
    validate_finite(opinion1, "opinion1")?;
    validate_finite(opinion2, "opinion2")?;
    validate_non_negative(threshold, "threshold")?;
    validate_finite(mu, "mu")?;
    if !(0.0..=0.5).contains(&mu) {
        return Err(SanghaError::ComputationError(format!(
            "mu must be in [0, 0.5], got {mu}"
        )));
    }

    let delta = finite_result(opinion2 - opinion1, "opinion difference")?;
    if delta.abs() < threshold {
        Ok((opinion1 + mu * delta, opinion2 - mu * delta))
    } else {
        Ok((opinion1, opinion2))
    }
}

/// Echo chamber (polarization) index of a set of opinions in `[0, 1]`.
///
/// Returns a value between 0 (no echo chambers) and 1 (complete polarization).
///
/// Computed as the population variance of opinions normalized by the maximum
/// possible variance for `[0, 1]` opinions (0.25, an even split at 0 and 1).
///
/// # Errors
///
/// Returns error if `opinions` is empty or any opinion is non-finite or
/// outside `[0, 1]`.
#[must_use = "returns the echo chamber index without side effects"]
pub fn echo_chamber_index(opinions: &[f64]) -> Result<f64> {
    if opinions.is_empty() {
        return Err(SanghaError::ComputationError(
            "need at least one opinion".into(),
        ));
    }
    // Validate and sum in one pass; values in [0, 1] cannot overflow.
    let mut sum = 0.0;
    for (i, &o) in opinions.iter().enumerate() {
        validate_unit_at(o, "opinions", i)?;
        sum += o;
    }

    let n = opinions.len() as f64;
    let mean = sum / n;
    let variance = opinions
        .iter()
        .map(|&o| (o - mean) * (o - mean))
        .sum::<f64>()
        / n;

    Ok((variance / 0.25).min(1.0))
}

/// Check if opinions have reached consensus (all within `epsilon` of mean).
///
/// # Errors
///
/// Returns error if `epsilon` is non-positive or non-finite, or any opinion
/// is non-finite.
#[must_use = "returns whether consensus has been reached without side effects"]
pub fn has_consensus(opinions: &[f64], epsilon: f64) -> Result<bool> {
    validate_positive(epsilon, "epsilon")?;
    if opinions.is_empty() {
        return Ok(true);
    }
    for (i, &o) in opinions.iter().enumerate() {
        validate_finite_at(o, "opinions", i)?;
    }
    let mean = mean(opinions);
    Ok(opinions.iter().all(|&o| (o - mean).abs() < epsilon))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_deffuant_within_threshold() {
        let (o1, o2) = deffuant_interaction(0.3, 0.5, 0.5, 0.5).unwrap();
        // Should converge toward each other
        assert!((o1 - 0.4).abs() < 1e-10);
        assert!((o2 - 0.4).abs() < 1e-10);
    }

    #[test]
    fn test_deffuant_outside_threshold() {
        let (o1, o2) = deffuant_interaction(0.1, 0.9, 0.3, 0.5).unwrap();
        // No change when beyond threshold
        assert!((o1 - 0.1).abs() < 1e-10);
        assert!((o2 - 0.9).abs() < 1e-10);
    }

    #[test]
    fn test_echo_chamber_consensus() {
        let opinions = vec![0.5, 0.5, 0.5, 0.5];
        let idx = echo_chamber_index(&opinions).unwrap();
        assert!(idx.abs() < 1e-10);
    }

    #[test]
    fn test_echo_chamber_polarized() {
        let opinions = vec![0.0, 0.0, 1.0, 1.0];
        let idx = echo_chamber_index(&opinions).unwrap();
        assert!(idx > 0.9);
    }

    #[test]
    fn test_has_consensus_true() {
        assert!(has_consensus(&[0.5, 0.5, 0.5], 0.01).unwrap());
    }

    #[test]
    fn test_has_consensus_false() {
        assert!(!has_consensus(&[0.1, 0.9], 0.01).unwrap());
    }

    #[test]
    fn test_has_consensus_invalid_epsilon() {
        assert!(has_consensus(&[0.5], -1.0).is_err());
        assert!(has_consensus(&[0.5], 0.0).is_err());
        assert!(has_consensus(&[0.5], f64::NAN).is_err());
    }

    #[test]
    fn test_opinion_serde_roundtrip() {
        let o = Opinion::new(0.7);
        let json = serde_json::to_string(&o).unwrap();
        assert_eq!(json, "0.7");
        let back: Opinion = serde_json::from_str(&json).unwrap();
        assert_eq!(o, back);
    }

    #[test]
    fn test_opinion_deserialize_rejects_out_of_range() {
        assert!(serde_json::from_str::<Opinion>("1.5").is_err());
        assert!(serde_json::from_str::<Opinion>("-0.1").is_err());
        assert!(serde_json::from_str::<Opinion>("1.0").is_ok());
    }

    #[test]
    fn test_opinion_deserializes_as_newtype_struct() {
        // A deserializer that only answers `deserialize_newtype_struct` (as
        // RON-style formats do for `Opinion(0.7)`) must work.
        use serde::de::value::{Error, F64Deserializer};
        use serde::de::{Deserializer, IntoDeserializer, Visitor};

        struct NewtypeOnly(f64);
        impl<'de> Deserializer<'de> for NewtypeOnly {
            type Error = Error;
            fn deserialize_any<V: Visitor<'de>>(
                self,
                _: V,
            ) -> core::result::Result<V::Value, Error> {
                Err(serde::de::Error::custom("expected newtype struct"))
            }
            fn deserialize_newtype_struct<V: Visitor<'de>>(
                self,
                name: &'static str,
                visitor: V,
            ) -> core::result::Result<V::Value, Error> {
                assert_eq!(name, "Opinion");
                let inner: F64Deserializer<Error> = self.0.into_deserializer();
                visitor.visit_newtype_struct(inner)
            }
            serde::forward_to_deserialize_any! {
                bool i8 i16 i32 i64 i128 u8 u16 u32 u64 u128 f32 f64 char str string
                bytes byte_buf option unit unit_struct seq tuple tuple_struct map
                struct enum identifier ignored_any
            }
        }
        assert_eq!(
            Opinion::deserialize(NewtypeOnly(0.7)).unwrap(),
            Opinion(0.7)
        );
        assert!(Opinion::deserialize(NewtypeOnly(1.7)).is_err());
    }

    #[test]
    fn test_opinion_new_maps_nan_into_range() {
        assert_eq!(Opinion::new(f64::NAN).0, 0.0);
    }

    #[test]
    fn test_deffuant_at_exact_threshold() {
        // diff == threshold: strict < means no convergence
        let (o1, o2) = deffuant_interaction(0.3, 0.6, 0.3, 0.5).unwrap();
        assert!((o1 - 0.3).abs() < 1e-10);
        assert!((o2 - 0.6).abs() < 1e-10);
    }

    #[test]
    fn test_echo_chamber_single_opinion() {
        let idx = echo_chamber_index(&[0.5]).unwrap();
        assert!(idx.abs() < 1e-10);
    }

    #[test]
    fn test_echo_chamber_empty() {
        assert!(echo_chamber_index(&[]).is_err());
    }

    #[test]
    fn test_opinion_clamping() {
        assert!((Opinion::new(1.5).0 - 1.0).abs() < 1e-10);
        assert!((Opinion::new(-0.5).0 - 0.0).abs() < 1e-10);
    }

    #[test]
    fn test_has_consensus_empty() {
        assert!(has_consensus(&[], 0.01).unwrap());
    }

    #[test]
    fn test_deffuant_nan_error() {
        assert!(deffuant_interaction(f64::NAN, 0.5, 0.5, 0.5).is_err());
    }

    #[test]
    fn test_deffuant_mu_range() {
        // mu > 0.5 overshoots past the partner's opinion; mu < 0 repels.
        assert!(deffuant_interaction(0.3, 0.5, 0.5, 0.6).is_err());
        assert!(deffuant_interaction(0.3, 0.5, 0.5, -0.1).is_err());
        assert!(deffuant_interaction(0.3, 0.5, -0.1, 0.5).is_err());
        let (a, b) = deffuant_interaction(0.3, 0.5, 0.5, 0.0).unwrap();
        assert_eq!((a, b), (0.3, 0.5));
    }

    #[test]
    fn test_deffuant_conserves_mean() {
        let (a, b) = deffuant_interaction(0.2, 0.45, 0.3, 0.3).unwrap();
        assert!((a + b - 0.65).abs() < 1e-15);
        assert!((a - 0.275).abs() < 1e-15);
    }

    #[test]
    fn test_deffuant_overflowing_difference_is_error() {
        assert!(deffuant_interaction(-1e308, 1e308, f64::MAX, 0.5).is_err());
    }

    #[test]
    fn test_echo_chamber_rejects_invalid_opinions() {
        // Regression: NaN used to return Ok(1.0) because f64::min drops NaN.
        assert!(echo_chamber_index(&[0.5, f64::NAN]).is_err());
        assert!(echo_chamber_index(&[0.5, 1.5]).is_err());
    }

    #[test]
    fn test_echo_chamber_reference_value() {
        // Opinions {0, 0.5, 1}: variance = 1/6, index = (1/6) / 0.25 = 2/3.
        let idx = echo_chamber_index(&[0.0, 0.5, 1.0]).unwrap();
        assert!((idx - 2.0 / 3.0).abs() < 1e-15);
        // Even split at the poles is maximal.
        assert!((echo_chamber_index(&[0.0, 1.0]).unwrap() - 1.0).abs() < 1e-15);
    }

    #[test]
    fn test_has_consensus_rejects_nan() {
        assert!(has_consensus(&[0.5, f64::NAN], 0.1).is_err());
    }
}
