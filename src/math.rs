//! Float math shims.
//!
//! `core` provides no transcendental `f64` functions. With the `std` feature,
//! sangha uses the platform's float intrinsics (fastest). Without it, it falls
//! back to [`libm`], which keeps the crate genuinely `no_std` and gives
//! bit-identical results on every platform.
//!
//! Dispatch is on the `std` *feature*, not on whether `std` happens to be
//! linked, so `cargo test --no-default-features` exercises the `libm` path.
//!
//! `sqrt` always goes through `libm`: IEEE 754 square root is correctly
//! rounded, so both paths agree bit-for-bit, and `libm` lowers it to the
//! hardware instruction on targets that have one.

/// Pick the `std` intrinsic when available, otherwise the `libm` routine.
macro_rules! std_or_libm {
    ($(#[$m:meta])* $name:ident($($arg:ident),+) => $method:ident / $libm:ident) => {
        $(#[$m])*
        #[inline(always)]
        #[must_use]
        pub(crate) fn $name($($arg: f64),+) -> f64 {
            #[cfg(feature = "std")]
            {
                std_or_libm!(@std $method $($arg),+)
            }
            #[cfg(not(feature = "std"))]
            {
                libm::$libm($($arg),+)
            }
        }
    };
    (@std $method:ident $x:ident) => { $x.$method() };
    (@std $method:ident $x:ident, $y:ident) => { $x.$method($y) };
}

std_or_libm!(
    /// `e^x`.
    exp(x) => exp / exp
);
std_or_libm!(
    /// `e^x - 1`, accurate for small `x`.
    exp_m1(x) => exp_m1 / expm1
);
std_or_libm!(
    /// Natural logarithm.
    ln(x) => ln / log
);
std_or_libm!(
    /// `ln(1 + x)`, accurate for small `x`.
    ln_1p(x) => ln_1p / log1p
);

/// `x^n` for an integer exponent.
///
/// `std` uses the `powi` intrinsic; the `libm` path uses `pow`, which is at
/// least as accurate (`powi` is not correctly rounded).
#[inline(always)]
#[must_use]
pub(crate) fn powi(x: f64, n: i32) -> f64 {
    #[cfg(feature = "std")]
    {
        x.powi(n)
    }
    #[cfg(not(feature = "std"))]
    {
        libm::pow(x, f64::from(n))
    }
}

/// Square root (correctly rounded on every path).
#[inline(always)]
#[must_use]
pub(crate) fn sqrt(x: f64) -> f64 {
    libm::sqrt(x)
}

/// Clamp to `[0, 1]`, mapping NaN to `0.0`.
///
/// `f64::clamp` propagates NaN; `f64::max` returns the non-NaN operand, so
/// this form sanitizes NaN at no extra cost.
#[inline(always)]
#[must_use]
#[expect(
    clippy::manual_clamp,
    reason = "f64::clamp propagates NaN; max/min deliberately map NaN to 0.0"
)]
pub(crate) fn clamp01(x: f64) -> f64 {
    x.max(0.0).min(1.0)
}

/// Arithmetic mean of a non-empty slice of finite values, without overflow.
///
/// The plain sum is used when it is finite (the common case, one pass). If it
/// overflows, the mean is recomputed as `Σ (x / n)`, which cannot overflow
/// because every term is at most `max |x|`.
#[inline]
#[must_use]
pub(crate) fn mean(values: &[f64]) -> f64 {
    let n = values.len() as f64;
    let sum: f64 = values.iter().sum();
    if sum.is_finite() {
        sum / n
    } else {
        values.iter().map(|&x| x / n).sum()
    }
}

/// Seeded 64-bit linear congruential generator (Knuth's MMIX constants).
///
/// Deterministic across platforms and versions, which is what seeded network
/// generation needs; it is not a general-purpose or cryptographic RNG. Only
/// the high bits are used, since an LCG's low bits have short periods.
#[derive(Debug, Clone)]
pub(crate) struct Lcg(u64);

impl Lcg {
    #[inline]
    pub(crate) const fn new(seed: u64) -> Self {
        Self(seed)
    }

    /// Advance and return the raw 64-bit state.
    #[inline]
    pub(crate) fn next_u64(&mut self) -> u64 {
        self.0 = self
            .0
            .wrapping_mul(6_364_136_223_846_793_005)
            .wrapping_add(1_442_695_040_888_963_407);
        self.0
    }

    /// Uniform `f64` in `[0, 1)` from the top 53 bits.
    #[inline]
    pub(crate) fn next_f64(&mut self) -> f64 {
        const SCALE: f64 = 1.0 / (1u64 << 53) as f64;
        (self.next_u64() >> 11) as f64 * SCALE
    }

    /// Index in `[0, n)` from the top 31 bits (`n > 0`).
    ///
    /// Kept as `(state >> 33) % n` so seeded Barabási-Albert networks are
    /// identical to those of sangha 1.0.
    #[inline]
    pub(crate) fn next_index(&mut self, n: usize) -> usize {
        ((self.next_u64() >> 33) as usize) % n
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn clamp01_sanitizes() {
        assert_eq!(clamp01(f64::NAN), 0.0);
        assert_eq!(clamp01(-1.0), 0.0);
        assert_eq!(clamp01(2.0), 1.0);
        assert_eq!(clamp01(f64::INFINITY), 1.0);
        assert_eq!(clamp01(f64::NEG_INFINITY), 0.0);
        assert_eq!(clamp01(0.25), 0.25);
    }

    #[test]
    fn matches_reference_values() {
        assert!((exp(1.0) - core::f64::consts::E).abs() < 1e-15);
        assert!((ln(core::f64::consts::E) - 1.0).abs() < 1e-15);
        assert!((exp_m1(1e-10) - 1.000_000_000_05e-10).abs() < 1e-24);
        assert!((ln_1p(1e-10) - 9.999_999_999_5e-11).abs() < 1e-24);
        assert!((powi(3.0, 4) - 81.0).abs() < 1e-12);
        assert!((powi(2.0, -2) - 0.25).abs() < 1e-15);
        assert!((sqrt(16.0) - 4.0).abs() < 1e-15);
    }

    #[test]
    fn std_and_libm_paths_agree() {
        // Whichever path this build uses must match libm to within a few ULP.
        let close = |a: f64, b: f64| (a - b).abs() <= 8.0 * f64::EPSILON * a.abs().max(1.0);
        for i in -40..=40 {
            let x = f64::from(i) * 0.37;
            assert!(close(exp(x * 0.25), libm::exp(x * 0.25)), "exp({x})");
            assert!(
                close(exp_m1(x * 0.25), libm::expm1(x * 0.25)),
                "exp_m1({x})"
            );
            assert!(close(powi(x, 3), libm::pow(x, 3.0)), "powi({x})");
            if x > 0.0 {
                assert!(close(ln(x), libm::log(x)), "ln({x})");
                assert!(close(ln_1p(x), libm::log1p(x)), "ln_1p({x})");
            }
        }
    }

    #[test]
    fn special_values_propagate() {
        assert!(ln(0.0).is_infinite() && ln(0.0) < 0.0);
        assert!(ln(-1.0).is_nan());
        assert!(sqrt(-1.0).is_nan());
        assert_eq!(exp(f64::NEG_INFINITY), 0.0);
        assert_eq!(exp_m1(f64::NEG_INFINITY), -1.0);
        assert!(ln_1p(-1.0).is_infinite());
        assert!(exp(1000.0).is_infinite());
    }

    #[test]
    fn mean_avoids_overflow() {
        assert_eq!(mean(&[1.0, 2.0, 3.0]), 2.0);
        assert_eq!(mean(&[1e308, 1e308]), 1e308);
        assert_eq!(mean(&[f64::MAX, -f64::MAX, f64::MAX]), f64::MAX / 3.0);
    }

    #[test]
    fn lcg_is_deterministic_and_in_range() {
        let mut a = Lcg::new(7);
        let mut b = Lcg::new(7);
        for _ in 0..1000 {
            let x = a.next_f64();
            assert_eq!(x, b.next_f64());
            assert!((0.0..1.0).contains(&x));
            assert!(a.next_index(13) < 13);
            b.next_index(13);
        }
    }

    #[test]
    fn lcg_uniform_spans_unit_interval() {
        // Regression: sangha 1.0 divided a 31-bit value by u32::MAX, so its
        // "uniform" never exceeded 0.5.
        let mut rng = Lcg::new(42);
        let n = 10_000;
        let above_half = (0..n).filter(|_| rng.next_f64() >= 0.5).count();
        assert!((4_500..=5_500).contains(&above_half), "{above_half}");
    }
}
