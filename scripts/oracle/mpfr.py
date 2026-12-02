"""Correctly rounded binary64 primitives from the system MPFR library (ctypes; no Python package needed).

    python3 -I -B scripts/oracle/mpfr.py      # the self-checks

Each primitive returns the IEEE-754 binary64 round-to-nearest-even value of the exact mathematical result: MPFR at 53
bits of precision with binary64's exponent range (emin = -1073, emax = 1024) and `mpfr_subnormalize`, so subnormal
results, overflow to infinity and exact ties round as IEEE round-to-nearest does. Special values follow ISO C99 Annex F
(MPFR's), as Rust std's do.

These are the primitives sangha 1.1.0 calls through Rust std (port plan §7.1): `exp`, `ln` (MPFR `log`), `exp_m1`
(`expm1`), `ln_1p` (`log1p`) and, per ADR-006, `powi` as the correctly rounded `pow`. `sqrt` is here only for the
self-checks: IEEE `sqrt` is correctly rounded already (`math.sqrt`). The binding follows the one rasayan's
`mpfr_ref.py` uses (kimiya's originally), extended with `log1p`. validate.py has its own binding, written separately.
"""
import ctypes
import ctypes.util
import math
import struct

_lib = ctypes.util.find_library("mpfr") or "libmpfr.so.6"
_m = ctypes.CDLL(_lib)

# mpfr_t on LP64: _mpfr_prec (long), _mpfr_sign (int, padded), _mpfr_exp (long), _mpfr_d (limb *): 32 bytes.
_MPFR_T = ctypes.c_byte * 32
_RNDN = 0
_P = ctypes.c_void_p

_m.mpfr_get_version.restype = ctypes.c_char_p
_m.mpfr_set_emin.argtypes = [ctypes.c_long]
_m.mpfr_set_emax.argtypes = [ctypes.c_long]
_m.mpfr_init2.argtypes = [_P, ctypes.c_long]
_m.mpfr_set_d.argtypes = [_P, ctypes.c_double, ctypes.c_int]
_m.mpfr_get_d.argtypes = [_P, ctypes.c_int]
_m.mpfr_get_d.restype = ctypes.c_double
_m.mpfr_subnormalize.argtypes = [_P, ctypes.c_int, ctypes.c_int]

UNARY = ("exp", "expm1", "log", "log1p", "sqrt")
BINARY = ("pow",)
for _name in UNARY:
    getattr(_m, "mpfr_" + _name).argtypes = [_P, _P, ctypes.c_int]
for _name in BINARY:
    getattr(_m, "mpfr_" + _name).argtypes = [_P, _P, _P, ctypes.c_int]

_m.mpfr_set_emin(-1073)
_m.mpfr_set_emax(1024)
_a = _MPFR_T()
_b = _MPFR_T()
_r = _MPFR_T()
for _v in (_a, _b, _r):
    _m.mpfr_init2(ctypes.byref(_v), 53)

VERSION = _m.mpfr_get_version().decode()


def bits(x):
    return struct.unpack("<Q", struct.pack("<d", x))[0]


def from_bits(w):
    return struct.unpack("<d", struct.pack("<Q", w))[0]


def _finish(t):
    t = _m.mpfr_subnormalize(ctypes.byref(_r), t, _RNDN)
    return _m.mpfr_get_d(ctypes.byref(_r), _RNDN)


def cr(name, x):
    """The correctly rounded binary64 value of the unary MPFR function `name` at x."""
    if name not in UNARY:
        raise ValueError(name)
    _m.mpfr_set_d(ctypes.byref(_a), float(x), _RNDN)
    t = getattr(_m, "mpfr_" + name)(ctypes.byref(_r), ctypes.byref(_a), _RNDN)
    return _finish(t)


def cr2(name, x, y):
    """The correctly rounded binary64 value of the binary MPFR function `name` at (x, y)."""
    if name not in BINARY:
        raise ValueError(name)
    _m.mpfr_set_d(ctypes.byref(_a), float(x), _RNDN)
    _m.mpfr_set_d(ctypes.byref(_b), float(y), _RNDN)
    t = getattr(_m, "mpfr_" + name)(ctypes.byref(_r), ctypes.byref(_a), ctypes.byref(_b), _RNDN)
    return _finish(t)


def exp(x):
    return cr("exp", x)


def expm1(x):
    return cr("expm1", x)


def ln(x):
    return cr("log", x)


def ln_1p(x):
    return cr("log1p", x)


def pow(x, y):
    return cr2("pow", x, y)


def powi(x, n):
    """ADR-006: `x.powi(n)` is the correctly rounded `pow(x, n)` (n an i32)."""
    return cr2("pow", x, float(n))


def self_checks():
    # Exact ties round to even; subnormal and overflow ends.
    assert bits(pow(3 * 2.0 ** -215, 5)) == 122
    assert pow(0.5, 1075) == 0.0 and bits(pow(0.5, 1074)) == 1
    assert bits(exp(-745.1332191019411)) == 1 and exp(-745.2) == 0.0
    assert exp(709.78) < math.inf and exp(709.8) == math.inf
    # Signed zeros and C99 Annex F specials.
    assert bits(expm1(-0.0)) == bits(-0.0) and bits(ln_1p(-0.0)) == bits(-0.0) and bits(ln(1.0)) == 0
    assert ln(0.0) == -math.inf and ln_1p(-1.0) == -math.inf and math.isnan(ln_1p(-1.5))
    assert math.isnan(ln(-1.0)) and exp(-math.inf) == 0.0 and expm1(-math.inf) == -1.0
    assert pow(1.0, math.nan) == 1.0 and pow(math.nan, 0.0) == 1.0 and bits(pow(-0.0, 3.0)) == bits(-0.0)
    # Tiny arguments: expm1(x) and log1p(x) are x within half an ulp, down to the subnormals.
    for x in (5e-324, -5e-324, 2.0 ** -60, -(2.0 ** -60)):
        assert bits(expm1(x)) == bits(x) and bits(ln_1p(x)) == bits(x), x
    # Agreement with exactly representable results and with IEEE sqrt.
    for x in (3.0, 10.0, 1e-300, 5e-324, 1.7976931348623157e308):
        assert pow(x, 0.5) == math.sqrt(x) == cr("sqrt", x), x
    assert powi(0.5, 3) == 0.125 and powi(2.0, -2) == 0.25 and powi(10.0, 22) == 1e22
    assert exp(1.0) == math.e and ln(2.0) == math.log(2.0)


if __name__ == "__main__":
    self_checks()
    print(f"mpfr.py: MPFR {VERSION}, self-checks pass")
