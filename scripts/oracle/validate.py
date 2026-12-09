#!/usr/bin/env python3
"""An independent model of every golden row (ADR-004: two readings of the spec must agree).

    python3 -I -B scripts/oracle/validate.py .

For each module in tests/golden/modules.txt this re-reads the file, checks its header and row count, and recomputes
every row's outputs from its inputs with models written separately from gen.py: its own token reader, its own reader
of rust-old/src (brace-depth scoping and Python's `ast` for constant expressions, where gen.py's rustsrc.py uses
indentation and recursive descent), its own MPFR binding (fresh variables per call, `mpfr_check_range` before
`mpfr_subnormalize`), and its own statements of Rust 1.100's f64 semantics and of the Lcg. The golden outputs must be
exactly the recomputed ones (a NaN matches any NaN, as in class A); every function must have a model; the constants
must cover every `const` item of the source, the `literal` rows every exponent-notation literal, and
src/constants.cyr must hold every one of those values under its Cyrius name (a name table stated here); no
`*.cr.tsv` correction file may exist. Exit 0 when every row agrees, 1 otherwise.
"""
import ast
import ctypes
import ctypes.util
import decimal
import itertools
import json
import math
from fractions import Fraction
import pathlib
import re
import struct
import sys

ROOT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
GOLDEN = ROOT / "tests" / "golden"
SRC = ROOT / "rust-old" / "src"
TWO64 = 2 ** 64


# ── an MPFR binding of its own ──

class Mpfr:
    """binary64 round-to-nearest results of MPFR functions, each call on fresh variables."""

    def __init__(self):
        self.lib = ctypes.CDLL(ctypes.util.find_library("mpfr") or "libmpfr.so.6")
        L = self.lib
        vp = ctypes.c_void_p
        L.mpfr_init2.argtypes = [vp, ctypes.c_long]
        L.mpfr_clear.argtypes = [vp]
        L.mpfr_set_d.argtypes = [vp, ctypes.c_double, ctypes.c_int]
        L.mpfr_get_d.argtypes = [vp, ctypes.c_int]
        L.mpfr_get_d.restype = ctypes.c_double
        L.mpfr_check_range.argtypes = [vp, ctypes.c_int, ctypes.c_int]
        L.mpfr_subnormalize.argtypes = [vp, ctypes.c_int, ctypes.c_int]
        L.mpfr_set_emin.argtypes = [ctypes.c_long]
        L.mpfr_set_emax.argtypes = [ctypes.c_long]
        for f in ("exp", "expm1", "log", "log1p"):
            getattr(L, "mpfr_" + f).argtypes = [vp, vp, ctypes.c_int]
        L.mpfr_pow.argtypes = [vp, vp, vp, ctypes.c_int]
        L.mpfr_get_version.restype = ctypes.c_char_p
        self.version = L.mpfr_get_version().decode()

    def _call(self, fname, args):
        L = self.lib
        # Default exponent range while computing; the binary64 range is imposed after (check_range, subnormalize).
        L.mpfr_set_emin(-(1 << 30) + 1)
        L.mpfr_set_emax((1 << 30) - 1)
        buf = [ctypes.create_string_buffer(64) for _ in range(len(args) + 1)]
        for b in buf:
            L.mpfr_init2(b, 53)
        for b, x in zip(buf[1:], args):
            L.mpfr_set_d(b, x, 0)
        t = getattr(L, "mpfr_" + fname)(buf[0], *buf[1:], 0)
        L.mpfr_set_emin(-1073)
        L.mpfr_set_emax(1024)
        t = L.mpfr_check_range(buf[0], t, 0)
        L.mpfr_subnormalize(buf[0], t, 0)
        r = L.mpfr_get_d(buf[0], 0)
        for b in buf:
            L.mpfr_clear(b)
        return r

    def exp(self, x):
        return self._call("exp", [x])

    def expm1(self, x):
        return self._call("expm1", [x])

    def log(self, x):
        return self._call("log", [x])

    def log1p(self, x):
        return self._call("log1p", [x])

    def pow(self, x, y):
        return self._call("pow", [x, y])


MP = Mpfr()


# ── binary64 helpers, stated independently ──

def to_bits(x):
    return int.from_bytes(struct.pack(">d", x), "big")


def from_hex(h):
    return struct.unpack(">d", bytes.fromhex(h))[0]


def signed_bits(x):
    return struct.unpack(">q", struct.pack(">d", x))[0]


def as_i64(u):
    u %= TWO64
    return u - TWO64 if u >= 2 ** 63 else u


def is_nan(x):
    return math.isnan(x)


def r_max(a, b):
    # maximumNumber: a NaN operand yields the other; equal operands: +0 wins over -0 (port plan P12b).
    if is_nan(a) or is_nan(b):
        return b if is_nan(a) else a
    if a == b:
        return b if math.copysign(1.0, a) < 0 else a
    return max(a, b)


def r_min(a, b):
    if is_nan(a) or is_nan(b):
        return b if is_nan(a) else a
    if a == b:
        return a if math.copysign(1.0, a) < 0 else b
    return min(a, b)


def r_clamp(x, lo, hi):
    return hi if x > hi else (lo if x < lo else x)


def r_total_cmp(a, b):
    def key(x):
        # IEEE totalOrder on the bits read as i64: a negative's magnitude bits are flipped, the sign kept.
        s = signed_bits(x)
        return s ^ ((1 << 63) - 1) if s < 0 else s
    ka, kb = key(a), key(b)
    return (ka > kb) - (ka < kb)


def r_midpoint(a, b):
    half_max = sys.float_info.max / 2.0
    if max(abs(a), abs(b)) <= half_max:
        return (a + b) / 2.0
    return a / 2.0 + b / 2.0


def r_sum(xs):
    acc = -0.0
    for x in xs:
        acc += x
    return acc


def r_sqrt(x):
    return math.sqrt(x) if x >= 0.0 else math.nan


# ── the Lcg, stated independently ──

A_MUL, C_INC = 6364136223846793005, 1442695040888963407


def lcg_words(seed, n):
    s = seed % TWO64
    out = []
    for _ in range(n):
        s = (A_MUL * s + C_INC) % TWO64
        out.append(s)
    return out


def fnv1a(seed, n):
    h = 14695981039346656037
    for w in lcg_words(seed, n):
        for byte in w.to_bytes(8, "little"):
            h = ((h ^ byte) * 1099511628211) % TWO64
    return h


# ── the spec's constants, read independently ──

def source_consts():
    """{path: (type, expr)} for every const item, scoped by brace depth to its enclosing fn."""
    found = {}
    count = 0
    for path in sorted(SRC.glob("*.rs")):
        module = path.stem
        lines = path.read_text().split("\n")
        cut = next((k for k, line in enumerate(lines) if line.startswith("#[cfg(test)]")), len(lines))
        depth = 0
        fn_stack = []
        pending = None   # a fn whose signature has started but whose body's `{` hasn't appeared yet
        for line in lines[:cut]:
            code = line.split("//")[0]
            m_fn = re.search(r"\bfn (\w+)", code)
            m_c = re.search(r"\bconst ([A-Z][A-Z0-9_]*)\s*:\s*(.+?)\s*=\s*(.+?);", code)
            if m_c:
                count += 1
                scope = [module] + ([fn_stack[-1][0]] if fn_stack else [])
                found["::".join(scope + [m_c.group(1)])] = (m_c.group(2), m_c.group(3))
            if m_fn:
                pending = m_fn.group(1)
            if pending and "{" in code:
                fn_stack.append((pending, depth))
                pending = None
            elif pending and code.rstrip().endswith(";"):
                pending = None   # a declaration without a body (a trait item)
            depth += code.count("{") - code.count("}")
            while fn_stack and depth <= fn_stack[-1][1]:
                fn_stack.pop()
    return found, count


NAMES = {"usize_MAX": TWO64 - 1, "f64_INFINITY": math.inf, "f64_NEG_INFINITY": -math.inf}


def eval_rust_expr(expr):
    py = re.sub(r"(\d)(u64|usize|f64)\b", r"\1", expr)
    py = re.sub(r"\(([^()]*)\) as f64", r"float(\1)", py)
    py = py.replace("::", "_")
    tree = ast.parse(py, mode="eval")

    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant):
            return n.value
        if isinstance(n, ast.Name):
            return NAMES[n.id]
        if isinstance(n, (ast.List, ast.Tuple)):
            return [ev(e) for e in n.elts]
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            return -ev(n.operand)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "float":
            return float(ev(n.args[0]))
        if isinstance(n, ast.BinOp):
            a, b = ev(n.left), ev(n.right)
            ops = {ast.Add: lambda: a + b, ast.Sub: lambda: a - b, ast.Mult: lambda: a * b,
                   ast.Div: lambda: a / b if isinstance(a, float) or isinstance(b, float) else a // b,
                   ast.LShift: lambda: a << b}
            return ops[type(n.op)]()
        raise ValueError(f"validate: unsupported constant expression {expr!r}")
    return ev(tree)


def const_tokens(ty, value):
    ty = ty.replace(" ", "")
    if ty == "f64":
        return [f"f:{to_bits(float(value)):016x}"]
    if ty in ("usize", "u64", "i64", "i32", "u32"):
        return [f"i:{as_i64(value)}"]
    arr = re.fullmatch(r"\[(\w+);(\d+)\]", ty)
    if arr:
        return [f"v:{len(value)}"] + [t for x in value for t in const_tokens(arr.group(1), x)]
    tup = re.fullmatch(r"\((.*)\)", ty)
    if tup:
        parts = tup.group(1).split(",")
        return [f"v:{len(parts)}"] + [t for p, x in zip(parts, value) for t in const_tokens(p, x)]
    raise ValueError(f"validate: unsupported constant type {ty}")


# ── the inline literals, read independently ──

def lib_text(module):
    """The library part of a source file (before its `#[cfg(test)]`), `//` comments dropped, whitespace collapsed."""
    text = (SRC / f"{module}.rs").read_text()
    text = text[:text.find("\n#[cfg(test)]")] if "\n#[cfg(test)]" in text else text
    return " ".join(re.sub(r"//[^\n]*", "", text).split())


def one(module, pattern):
    """The single match of `pattern` in a module's library text (a second or missing match is an error)."""
    hits = re.findall(pattern, lib_text(module))
    if len(hits) != 1:
        raise ValueError(f"validate: {module}.rs: {pattern!r} matches {len(hits)} times")
    return hits[0]


def rust_float(t):
    return float(t.replace("_", "").removesuffix("f64"))


def rust_int(t):
    return int(t.replace("_", ""))


def literal_value(site):
    if site == "coalition::is_core_stable::tolerance_scale":
        return rust_float(one("coalition", r"let tolerance = ([\d.eE+-]+) \* grand_value"))
    if site == "coordination::public_goods_round::endowment_rel":
        return rust_float(one("coordination", r"game\.endowment \* \(1\.0 \+ ([\d.eE+-]+)\)"))
    if site == "coordination::public_goods_round::endowment_abs":
        return rust_float(one("coordination", r"\(1\.0 \+ [\d.eE+-]+\) \+ ([\d.eE+-]+) \{"))
    if site == "contagion::SisState::new::sum_tolerance":
        return rust_float(one("contagion", r"\(total - 1\.0\)\.abs\(\) > ([\d.eE+-]+) \{"))
    if site == "math::Lcg::next_u64::multiplier":
        return rust_int(one("math", r"\.wrapping_mul\(([\d_]+)\)"))
    if site == "math::Lcg::next_u64::increment":
        return rust_int(one("math", r"\.wrapping_add\(([\d_]+)\)"))
    if site == "network::default_seed":
        a = rust_int(one("network", r"watts_strogatz_with_seed\(n, k, beta, (\d+)\)"))
        b = rust_int(one("network", r"barabasi_albert_with_seed\(n, m, (\d+)\)"))
        if a != b:
            raise ValueError(f"validate: the two default seeds differ: {a}, {b}")
        return a
    if site == "network::local_clustering::mask_limit":
        return rust_int(one("network", r"if k <= (\d+) \{ let mut seen = 0u64;"))
    if site == "game_theory::prisoners_dilemma::payoffs":
        body = one("game_theory", r"pub fn prisoners_dilemma\(\) -> PayoffMatrix \{(.*?)\} \}")
        cells = re.findall(r"\(([\d.]+), ([\d.]+)\)", body)
        return [float(x) for pair in cells for x in pair]
    if site == "std::f64::EPSILON":
        return 2.0 ** -52
    raise KeyError(site)


def exponent_literals_in_source():
    """{module: [literal]} for every exponent-notation float literal in library code, outside strings and consts."""
    out = {}
    for path in sorted(SRC.glob("*.rs")):
        code = re.sub(r'"(?:\\.|[^"\\])*"', '""', lib_text(path.stem))
        code = re.sub(r"\bconst [A-Z][A-Z0-9_]*\s*:[^;]*;", "", code)
        found = re.findall(r"(?<![\w.])[0-9][0-9_]*(?:\.[0-9_]+)?[eE][+-]?[0-9]+", code)
        if found:
            out[path.stem] = sorted(found)
    return out


# The Cyrius name of every constants.tsv row (stated here, not derived from gen.py's rule).
CYRIUS_NAMES = {
    "coalition::MAX_PLAYERS": ["_SNG_MAX_PLAYERS"],
    "contagion::power_iteration::MAX_ITER": ["_SNG_POWER_ITERATION_MAX_ITER"],
    "contagion::power_iteration::TOL": ["_SNG_POWER_ITERATION_TOL"],
    "math::next_f64::SCALE": ["_SNG_NEXT_F64_SCALE"],
    "network::UNREACHED": ["_SNG_UNREACHED"],
    "network::SMALL_NEIGHBORHOOD": ["_SNG_SMALL_NEIGHBORHOOD"],
    "network::DUNBAR_LAYERS": ["SNG_DUNBAR_LAYERS"],
    "trust::trust_propagation::UNSEEN": ["_SNG_TRUST_PROPAGATION_UNSEEN_0", "_SNG_TRUST_PROPAGATION_UNSEEN_1"],
    "coalition::is_core_stable::tolerance_scale": ["_SNG_CORE_TOLERANCE_SCALE"],
    "coordination::public_goods_round::endowment_rel": ["_SNG_ENDOWMENT_REL_TOLERANCE"],
    "coordination::public_goods_round::endowment_abs": ["_SNG_ENDOWMENT_ABS_TOLERANCE"],
    "contagion::SisState::new::sum_tolerance": ["_SNG_SIS_SUM_TOLERANCE"],
    "math::Lcg::next_u64::multiplier": ["_SNG_LCG_MULTIPLIER"],
    "math::Lcg::next_u64::increment": ["_SNG_LCG_INCREMENT"],
    "network::default_seed": ["_SNG_DEFAULT_SEED"],
    "network::local_clustering::mask_limit": ["_SNG_CLUSTERING_MASK_LIMIT"],
    "game_theory::prisoners_dilemma::payoffs": ["_SNG_PRISONERS_DILEMMA"],
    "std::f64::EPSILON": ["_SNG_F64_EPSILON"],
}


def cyrius_constants():
    """{name: value} from src/constants.cyr: `const N = <int | decimal | ±1.0 / 0.0>;` and
    `var N: T[k] = {…};` (decimals read with Python's correctly rounded float())."""
    vals = {}
    for line in (ROOT / "src" / "constants.cyr").read_text().split("\n"):
        m = re.fullmatch(r"const (\w+) = (.+);", line)
        a = re.fullmatch(r"var (\w+): (i64|f64)\[(\d+)\] = \{(.*)\};", line)
        if m:
            text = m.group(2)
            if text in ("1.0 / 0.0", "-1.0 / 0.0"):
                vals[m.group(1)] = math.inf if text[0] != "-" else -math.inf
            elif re.fullmatch(r"-?\d+", text):
                vals[m.group(1)] = int(text)
            elif re.fullmatch(r"-?\d+\.\d+", text):
                vals[m.group(1)] = float(text)
            else:
                raise ValueError(f"validate: src/constants.cyr: unreadable value {text!r}")
        elif a:
            items = [x.strip() for x in a.group(4).split(",")]
            if len(items) != int(a.group(3)):
                raise ValueError(f"validate: src/constants.cyr: {a.group(1)} has {len(items)} items")
            vals[a.group(1)] = [float(x) if a.group(2) == "f64" else int(x) for x in items]
            if vals.get(a.group(1) + "_LEN", len(items)) != len(items):
                raise ValueError(f"validate: src/constants.cyr: {a.group(1)}_LEN disagrees")
        elif line.startswith(("const ", "var ")):
            raise ValueError(f"validate: src/constants.cyr: unreadable line {line!r}")
    return vals


def flat_tokens(value):
    if isinstance(value, float):
        return [f"f:{to_bits(value):016x}"]
    if isinstance(value, int):
        return [f"i:{as_i64(value)}"]
    return [f"v:{len(value)}"] + [t for x in value for t in flat_tokens(x)]


def check_constants_file(rows):
    """Every constants.tsv row's value, read back from src/constants.cyr under its Cyrius name(s)."""
    errs = []
    vals = cyrius_constants()
    used = set()
    for key, outs in rows:
        names = CYRIUS_NAMES.get(key)
        if names is None:
            errs.append(f"src/constants.cyr: no Cyrius name for {key}")
            continue
        if len(names) == 1:
            got = flat_tokens(vals.get(names[0], []))
        else:
            got = [f"v:{len(names)}"] + [t for n in names for t in flat_tokens(vals.get(n, []))]
        used.update(names)
        if got != outs:
            errs.append(f"src/constants.cyr: {names} = {got}, golden {outs}")
    extra = {n for n in vals if not n.endswith("_LEN")} - used
    if extra:
        errs.append(f"src/constants.cyr: names no golden row pins: {sorted(extra)}")
    return errs


# ── error.rs: Rust's Display of an f64, and the message templates, stated independently ──

def reads_back(c, x):
    """1 when the decimal c reads as the double x (a decimal past f64's range reads as inf, never as x)."""
    try:
        return float(c) == x
    except OverflowError:
        return False


def display_f64(x):
    """Rust's `{}` of an f64 from the exact value: at each precision p, of the two p-digit decimals around |x| keep
    those that read back to x; the closer wins, an exact tie the larger (core's rule); written positionally."""
    if math.isnan(x):
        return "NaN"
    if math.isinf(x):
        return "inf" if x > 0 else "-inf"
    neg = math.copysign(1.0, x) < 0
    if x == 0:
        return "-0" if neg else "0"
    X = Fraction(abs(x))
    k = 0                                   # 10^k <= X < 10^(k+1)
    while Fraction(10) ** (k + 1) <= X:
        k += 1
    while Fraction(10) ** k > X:
        k -= 1
    for p in range(1, 18):
        unit = Fraction(10) ** (k - p + 1)
        lo = (X / unit).numerator // (X / unit).denominator * unit
        cands = [c for c in (lo, lo + unit) if c > 0 and reads_back(c, abs(x))]
        if cands:
            best = min(cands, key=lambda c: (abs(c - X), -c))
            break
    # Positional text of the decimal `best`.
    q = 0
    v = best
    while v.denominator != 1:
        v *= 10
        q += 1
    digits = str(v.numerator)
    if q:
        digits = digits.rjust(q + 1, "0")
        text = digits[:-q] + "." + digits[-q:]
        text = text.rstrip("0").rstrip(".")
    else:
        text = digits
    return ("-" if neg else "") + text


def error_forms():
    """error.rs's message templates by what they say, and its Display prefixes by variant, read with regexes."""
    text = lib_text("error")
    forms = {}
    for t in re.findall(r'format!\(\s*"([^"]*)"', text):
        if "{index}]" in t:
            forms["at"] = t
        elif "must be" in t:
            forms["must"] = t
        elif "node index" in t:
            forms["node"] = t
        elif "cannot allocate" in t:
            forms["alloc"] = t
        elif "not finite" in t:
            forms["overflow"] = t
    prefixes = dict((v, t) for t, v in re.findall(r'#\[error\("([^"]*)"\)\]\s*(\w+)\(String\)', text))
    if len(forms) != 5 or len(prefixes) != 4:
        raise ValueError(f"validate: error.rs's templates read as {forms}, {prefixes}")
    return forms, prefixes


ERR_FORMS, ERR_PREFIXES = error_forms()


def fill(t, **kw):
    for k, v in kw.items():
        t = t.replace("{" + k + "}", v)
    return t


def tok_s(t):
    out = bytearray()
    body = t[2:]
    k = 0
    while k < len(body):
        if body[k] == "%":
            out.append(int(body[k + 1:k + 3], 16))
            k += 3
        else:
            out.append(ord(body[k]))
            k += 1
    return out.decode("utf-8")


def s_tok(text):
    return "s:" + "".join(chr(c) if 0x21 <= c <= 0x7E and c != 0x25 else f"%{c:02X}" for c in text.encode("utf-8"))


RANGES = {"validate_finite": (lambda v: math.isfinite(v), "finite"),
          "validate_positive": (lambda v: v > 0 and v != math.inf, "positive"),
          "validate_non_negative": (lambda v: v >= 0 and v != math.inf, "non-negative"),
          "validate_unit": (lambda v: 0 <= v <= 1, "in [0, 1]")}


def error_model(fn, ins):
    if fn in RANGES or (fn.endswith("_at") and fn[:-3] in RANGES):
        base = fn[:-3] if fn.endswith("_at") else fn
        ok, req = RANGES[base]
        x, name = tok_f(ins[0]), tok_s(ins[1])
        if ok(x) and not math.isnan(x):
            return []
        req = req if math.isfinite(x) else "finite"
        if fn.endswith("_at"):
            msg = fill(ERR_FORMS["at"], name=name, index=str(tok_i(ins[2])), requirement=req, value=display_f64(x))
        else:
            msg = fill(ERR_FORMS["must"], name=name, requirement=req, value=display_f64(x))
        return ["E:ComputationError", s_tok(msg)]
    if fn == "finite_result":
        x, name = tok_f(ins[0]), tok_s(ins[1])
        if math.isfinite(x):
            return [ins[0]]
        return ["E:ComputationError", s_tok(fill(ERR_FORMS["overflow"], name=name, value=display_f64(x)))]
    if fn == "node_out_of_bounds":                      # a usize: the i64 token's bits, unsigned
        return ["E:InvalidNetwork", s_tok(fill(ERR_FORMS["node"], index=str(tok_i(ins[0]) % TWO64),
                                                node_count=str(tok_i(ins[1]) % TWO64)))]
    if fn == "allocation_failed":
        return ["E:ComputationError", s_tok(fill(ERR_FORMS["alloc"], len=str(tok_i(ins[0]) % TWO64)))]
    if fn == "SanghaError::fmt":
        variant = ins[0].split(".", 1)[1]
        return [s_tok(ERR_PREFIXES[variant].replace("{0}", tok_s(ins[1])))]
    return None


# ── json (M1 part 3a), modelled separately from gen.py ──

def v_shortest(x):
    """The shortest decimal that reads back as x > 0, the closer one when two of that length do (ties to the even
    last digit): at each length p, the two p-digit decimals around x's exact value, from exact decimal arithmetic."""
    with decimal.localcontext() as ctx:
        ctx.prec = 2000
        exact = decimal.Decimal(x)
        lead = exact.adjusted()
        for p in range(1, 18):
            unit = decimal.Decimal(1).scaleb(lead - p + 1)
            lo = (exact / unit).to_integral_value(rounding=decimal.ROUND_FLOOR) * unit
            fits = [c for c in (lo, lo + unit) if c > 0 and float(c) == x]
            if fits:
                fits.sort(key=lambda c: (abs(c - exact), int((c / unit).to_integral_value()) % 2))
                sign, digits, exp = fits[0].normalize().as_tuple()
                return "".join(map(str, digits)), exp + len(digits) - 1
    raise ValueError(f"validate: no shortest form for {x!r}")


def v_json_f64(x):
    """serde_json 1.0.154's f64 text (zmij): `null` unless finite; the shortest digits written positionally when the
    first digit's decimal exponent is from -5 to 15 (an integer gets `.0`), else as `d.ddd` `e` sign exponent."""
    if is_nan(x) or math.isinf(x):
        return "null"
    neg = "-" if to_bits(x) >> 63 else ""
    if x == 0:
        return neg + "0.0"
    digits, k = v_shortest(abs(x))
    if k < -5 or k > 15:
        frac = "." + digits[1:] if len(digits) > 1 else ""
        return f"{neg}{digits[0]}{frac}e{'-' if k < 0 else '+'}{abs(k)}"
    if k < 0:
        return neg + "0." + "0" * (-1 - k) + digits
    whole = digits[:k + 1].ljust(k + 1, "0")
    rest = digits[k + 1:]
    return neg + whole + "." + (rest if rest else "0")


class VRefuse(Exception):
    """serde_json refuses the document."""


class VDoc:
    """A strict reader of serde_json 1.0.154's grammar over bytes, written from its rules: whitespace is space, tab,
    LF and CR; numbers are -?(0|[1-9][0-9]*)(.[0-9]+)?([eE][+-]?[0-9]+)?; strings refuse a raw byte below 0x20 and
    take the escapes \\" \\\\ \\/ \\b \\f \\n \\r \\t and \\uXXXX (four hex digits); nothing may follow the value but
    whitespace. Objects are lists of (key, value) pairs, a repeated key kept. A string is ("str", text) when it is
    UTF-8 with every surrogate escape paired, else ("str", None): serde_json judges that only for a string it reads,
    and it skips an unknown member's value without it, at any depth (its `ignore_value`), so no depth is enforced
    here either; the type rules decide."""

    ESC = {34: 34, 92: 92, 47: 47, 98: 8, 102: 12, 110: 10, 114: 13, 116: 9}

    def __init__(self, raw):
        self.b = bytes(raw)
        self.i = 0

    def at(self):
        return self.b[self.i] if self.i < len(self.b) else -1

    def skip_ws(self):
        while self.at() in (32, 9, 10, 13):
            self.i += 1

    def document(self):
        v = self.value(0)
        self.skip_ws()
        if self.i != len(self.b):
            raise VRefuse()
        return v

    def value(self, depth):
        self.skip_ws()
        c = self.at()
        if c == 123 or c == 91:
            return self.obj(depth + 1) if c == 123 else self.arr(depth + 1)
        if c == 34:
            return ("str", self.string())
        if c == 45 or 48 <= c <= 57:
            return ("num", self.number())
        for lit, val in ((b"true", ("bool", True)), (b"false", ("bool", False)), (b"null", ("null", None))):
            if self.b.startswith(lit, self.i):
                self.i += len(lit)
                return val
        raise VRefuse()

    def digits(self):
        st = self.i
        while 48 <= self.at() <= 57:
            self.i += 1
        if self.i == st:
            raise VRefuse()

    def number(self):
        st = self.i
        if self.at() == 45:
            self.i += 1
        if self.at() == 48:
            self.i += 1
            if 48 <= self.at() <= 57:
                raise VRefuse()
        else:
            self.digits()
        if self.at() == 46:
            self.i += 1
            self.digits()
        if self.at() in (101, 69):
            self.i += 1
            if self.at() in (43, 45):
                self.i += 1
            self.digits()
        return self.b[st:self.i].decode("ascii")

    def hex4(self):
        h = self.b[self.i:self.i + 4]
        if len(h) != 4 or any(chr(c) not in "0123456789abcdefABCDEF" for c in h):
            raise VRefuse()
        self.i += 4
        return int(h, 16)

    def string(self):
        self.i += 1
        out = bytearray()
        ok = True
        while True:
            c = self.at()
            if c < 0:
                raise VRefuse()
            self.i += 1
            if c == 34:
                break
            if c < 32:
                raise VRefuse()
            if c != 92:
                out.append(c)
                continue
            e = self.at()
            self.i += 1
            if e in self.ESC:
                out.append(self.ESC[e])
                continue
            if e != 117:
                raise VRefuse()
            cp = self.hex4()
            if 0xDC00 <= cp <= 0xDFFF:
                ok = False                       # a lone low surrogate
                continue
            if 0xD800 <= cp <= 0xDBFF:
                if self.b[self.i:self.i + 2] != b"\\u":
                    ok = False                   # a lone high surrogate
                    continue
                save = self.i
                self.i += 2
                lo = self.hex4()
                if not 0xDC00 <= lo <= 0xDFFF:
                    ok = False
                    self.i = save                # the next escape is read on its own
                    continue
                cp = 0x10000 + ((cp - 0xD800) << 10) + (lo - 0xDC00)
            out += chr(cp).encode("utf-8")
        try:
            return out.decode("utf-8") if ok else None
        except UnicodeDecodeError:
            return None

    def obj(self, depth):
        self.i += 1
        pairs = []
        self.skip_ws()
        if self.at() == 125:
            self.i += 1
            return ("obj", pairs)
        while True:
            self.skip_ws()
            if self.at() != 34:
                raise VRefuse()
            key = ("str", self.string())
            self.skip_ws()
            if self.at() != 58:
                raise VRefuse()
            self.i += 1
            pairs.append((key, self.value(depth)))
            self.skip_ws()
            if self.at() == 44:
                self.i += 1
                continue
            if self.at() == 125:
                self.i += 1
                return ("obj", pairs)
            raise VRefuse()

    def arr(self, depth):
        self.i += 1
        items = []
        self.skip_ws()
        if self.at() == 93:
            self.i += 1
            return ("arr", items)
        while True:
            items.append(self.value(depth))
            self.skip_ws()
            if self.at() == 44:
                self.i += 1
                continue
            if self.at() == 93:
                self.i += 1
                return ("arr", items)
            raise VRefuse()


def v_read_str(node):
    """A string serde reads: valid, or VRefuse."""
    if node[0] != "str" or node[1] is None:
        raise VRefuse()
    return node[1]


def v_struct(node, fields, optional=()):
    """serde derive's struct: {field: node} from an object (keys read, unknown members skipped, a field twice refuses,
    a missing one too unless it is an `Option` named in `optional`, which reads as a null node: serde's
    `missing_field`) or from an array of exactly len(fields) values."""
    if node[0] == "obj":
        seen = {}
        for key, val in node[1]:
            k = v_read_str(key)
            if k in fields:
                if k in seen:
                    raise VRefuse()
                seen[k] = val
        for k in fields:
            if k not in seen and k in optional:
                seen[k] = ("null", None)
        if len(seen) != len(fields):
            raise VRefuse()
        return seen
    if node[0] == "arr" and len(node[1]) == len(fields):
        return dict(zip(fields, node[1]))
    raise VRefuse()


def v_f64_field(node):
    if node[0] != "num":
        raise VRefuse()
    x = float(v_num(node[1])[1])
    if math.isinf(x):
        raise VRefuse()
    return x


def v_num(text):
    """serde_json's number: ("u64" | "i64" | "f64", value). A token with a fraction or exponent is an f64, as are
    `-0`, an integer below -2^63 and one past 2^64 - 1; every f64 correctly rounded (inf past the range)."""
    if any(ch in text for ch in ".eE"):
        return "f64", float(decimal.Decimal(text))
    n = int(text)
    if text[0] == "-" and n == 0:
        return "f64", -0.0
    if -(1 << 63) <= n < 0:
        return "i64", n
    if 0 <= n <= (1 << 64) - 1:
        return "u64", n
    try:
        return "f64", float(Fraction(n))
    except OverflowError:
        return "f64", math.inf if n > 0 else -math.inf


def tok_raw(t):
    body = t[2:]
    out = bytearray()
    k = 0
    while k < len(body):
        if body[k] == "%":
            out.append(int(body[k + 1:k + 3], 16))
            k += 3
        else:
            out.append(ord(body[k]))
            k += 1
    return bytes(out)


def json_read_model(fn, raw):
    try:
        v = VDoc(raw).document()
        if fn in ("json::read_f64", "json::read_usize"):
            if v[0] != "num":
                raise VRefuse()
            kind, x = v_num(v[1])
            if fn == "json::read_f64":
                x = float(x)
                if math.isinf(x):
                    raise VRefuse()
                return [f_tok(x)]
            if kind != "u64":
                raise VRefuse()
            return [f"i:{as_i64(x)}"]
        if v[0] != "obj" or len(v[1]) != 1:
            raise VRefuse()
        key, payload = v[1][0]
        variant = v_read_str(key)
        if variant not in ERR_PREFIXES:
            raise VRefuse()
        return [f"e:SanghaError.{variant}", s_tok(v_read_str(payload))]
    except VRefuse:
        return ["E:Deserialize"]


def sort_model(fn, ins):
    """Rust's slice sorts by total order, from validate's own `r_total_cmp`: the elements in ascending order, or the
    k-th of that order; integers in ascending order."""
    import functools
    if fn not in ("slice::sort_unstable_by(f64::total_cmp)", "slice::select_nth_unstable_by(f64::total_cmp)",
                  "slice::sort_unstable"):
        return None
    n = int(ins[0][2:])
    elems = ins[1:1 + n]
    if fn == "slice::sort_unstable":
        return [f"v:{n}"] + [f"i:{v}" for v in sorted(tok_i(t) for t in elems)]
    order = sorted((tok_f(t) for t in elems), key=functools.cmp_to_key(r_total_cmp))
    if fn == "slice::select_nth_unstable_by(f64::total_cmp)":
        return [f_tok(order[tok_i(ins[1 + n])])]
    return [f"v:{n}"] + [f_tok(x) for x in order]


# ── population (M2a part 1), modelled separately ──

class VFail(Exception):
    def __init__(self, toks):
        super().__init__()
        self.toks = toks


def vp_check(x, name, rule):
    """error.rs's validators by name: Ok, or VFail with 1.1.0's code and message."""
    ok, req = RANGES[rule]
    if ok(x) and not math.isnan(x):
        return
    req = req if math.isfinite(x) else "finite"
    raise VFail(["E:ComputationError", s_tok(fill(ERR_FORMS["must"], name=name, requirement=req,
                                                   value=display_f64(x)))])


def vp_finite_result(x, name):
    if not math.isfinite(x):
        raise VFail(["E:ComputationError", s_tok(fill(ERR_FORMS["overflow"], name=name, value=display_f64(x)))])
    return x


def vp_logistic(n, r, k):
    vp_check(n, "n", "validate_non_negative")
    vp_check(r, "r", "validate_finite")
    vp_check(k, "k", "validate_positive")
    rate = (r * n) * (1.0 - (n / k))
    return vp_finite_result(rate, "logistic growth rate")


def vp_sir(s, i, r, beta, gamma, dt):
    for x, name, rule in ((s, "s", "validate_non_negative"), (i, "i", "validate_non_negative"),
                          (r, "r", "validate_non_negative"), (beta, "beta", "validate_positive"),
                          (gamma, "gamma", "validate_positive"), (dt, "dt", "validate_positive")):
        vp_check(x, name, rule)
    flow = (beta * s) * i                        # β·S·I, the same product in dS and dI
    d_s = ((-beta) * s) * i
    d_i = flow - gamma * i
    d_r = gamma * i
    out = []
    for x, d, name in ((s, d_s, "s"), (i, d_i, "i"), (r, d_r, "r")):
        out.append(r_max(vp_finite_result(x + d * dt, name), 0.0))
    return out


def population_model(fn, ins):
    try:
        if fn == "logistic_growth":
            return [f_tok(vp_logistic(*[tok_f(t) for t in ins]))]
        if fn == "logistic_growth_step":
            n, r, k, dt = [tok_f(t) for t in ins]
            dn = vp_logistic(n, r, k)
            vp_check(dt, "dt", "validate_positive")
            return [f_tok(vp_finite_result(n + dn * dt, "population"))]
        if fn == "sir_step":
            return [f_tok(x) for x in vp_sir(*[tok_f(t) for t in ins])]
        if fn == "r_naught":
            beta, gamma = [tok_f(t) for t in ins]
            vp_check(beta, "beta", "validate_positive")
            vp_check(gamma, "gamma", "validate_positive")
            return [f_tok(vp_finite_result(beta / gamma, "R0"))]
        if fn == "herd_immunity_threshold":
            r0 = tok_f(ins[0])
            vp_check(r0, "r0", "validate_positive")
            return [f_tok(vp_finite_result(1.0 - 1.0 / r0, "herd immunity threshold"))]
        if fn == "sir_trajectory":
            args = [tok_f(t) for t in ins[:6]]
            steps = tok_i(ins[6])
            vp_sir(*args)
            frames = [args[:3]]
            for _ in range(steps):
                frames.append(vp_sir(*frames[-1], *args[3:]))
            return [f"v:{len(frames)}"] + [f_tok(x) for st in frames for x in st]
        if fn == "SirState::new":
            return list(ins)
        if fn == "SirState::to_json":
            s, i, r = [tok_f(t) for t in ins]
            return [s_tok("{" + ",".join(f'"{k}":{v_json_f64(x)}' for k, x in (("s", s), ("i", i), ("r", r))) + "}")]
        if fn == "SirState::from_json":
            try:
                fields = v_struct(VDoc(tok_raw(ins[0])).document(), ("s", "i", "r"))
                return [f_tok(v_f64_field(fields[k])) for k in ("s", "i", "r")]
            except VRefuse:
                return ["E:Deserialize"]
    except VFail as f:
        return f.toks
    return None


# ── influence and group (M2a part 2), modelled separately ──

def vi_population(adopters, population):
    if population == 0:
        raise VFail(["E:InvalidPopulation", s_tok("population must be > 0")])
    if adopters > population:
        raise VFail(["E:InvalidPopulation",
                     s_tok("adopters (" + str(adopters) + ") cannot exceed population (" + str(population) + ")")])


def v_clamp01(x):
    return r_clamp(x, 0.0, 1.0)


def vi_tuckman_names():
    body = one("group", r"pub enum TuckmanStage \{([^}]*)\}")
    return [w.strip() for w in body.split(",") if w.strip()]


def influence_group_model(fn, ins):
    try:
        if fn == "conformity_threshold":
            conviction, pressure, size = tok_f(ins[0]), tok_f(ins[1]), tok_i(ins[2])
            vp_check(conviction, "individual_conviction", "validate_finite")
            vp_check(pressure, "group_pressure", "validate_finite")
            effect = 1.0 - MP.exp(float(size) * -0.5)
            return [f"i:{1 if effect * pressure > conviction else 0}"]
        if fn == "social_proof_weight":
            a, n = tok_i(ins[0]), tok_i(ins[1])
            vi_population(a, n)
            return [f_tok(float(a) / float(n))]
        if fn == "bass_diffusion":
            a, n, p, q = tok_i(ins[0]), tok_i(ins[1]), tok_f(ins[2]), tok_f(ins[3])
            vp_check(p, "p", "validate_non_negative")
            vp_check(q, "q", "validate_non_negative")
            vi_population(a, n)
            share = float(a) / float(n)
            return [f_tok(vp_finite_result((p + share * q) * (1.0 - share), "adoption rate"))]
        if fn == "social_loafing":
            size, effort, loss = tok_i(ins[0]), tok_f(ins[1]), tok_f(ins[2])
            vp_check(effort, "individual_effort", "validate_finite")
            vp_check(loss, "loss_factor", "validate_non_negative")
            if size == 0:
                return [f_tok(0.0)]
            return [f_tok(effort * r_max(1.0 - loss * MP.log(float(size)), 0.1))]
        if fn in ("groupthink_risk", "collective_intelligence"):
            xs = [tok_f(t) for t in ins]
            names = ("cohesion", "insulation", "leader_bias") if fn == "groupthink_risk" else \
                ("diversity", "independence", "decentralization")
            for x, name in zip(xs, names):
                vp_check(x, name, "validate_finite")
            a, b, c = (v_clamp01(x) for x in xs)
            if fn == "groupthink_risk":
                return [f_tok(v_clamp01((0.4 * a + 0.3 * b) + 0.3 * c))]
            return [f_tok(v_clamp01(((a + b) + c) / 3.0))]
        if fn == "TuckmanStage::to_json":
            name = ins[0].split(".", 1)[1]
            if name not in vi_tuckman_names():
                return None
            return [s_tok(json.dumps(name))]
        if fn == "TuckmanStage::from_json":
            try:
                node = VDoc(tok_raw(ins[0])).document()
                if node[0] == "str":
                    name = v_read_str(node)
                elif node[0] == "obj" and len(node[1]) == 1 and node[1][0][1][0] == "null":
                    name = v_read_str(node[1][0][0])
                else:
                    raise VRefuse()
                if name not in vi_tuckman_names():
                    raise VRefuse()
                return [f"e:TuckmanStage.{name}"]
            except VRefuse:
                return ["E:Deserialize"]
    except VFail as f:
        return f.toks
    return None


# ── opinion and inequality (M2b part 1), modelled separately ──

def vo_at(x, name, index, rule):
    """error.rs's `_at` validators by name: Ok, or VFail naming the element."""
    ok, req = RANGES[rule]
    if ok(x) and not math.isnan(x):
        return
    req = req if math.isfinite(x) else "finite"
    raise VFail(["E:ComputationError", s_tok(fill(ERR_FORMS["at"], name=name, index=str(index), requirement=req,
                                                   value=display_f64(x)))])


def vo_text(module, literal):
    """A message literal from the module's source, or a stop."""
    one(module, "(" + re.escape(literal) + ")")
    return literal


def vo_slice(ins):
    n = int(ins[0][2:])
    return [tok_f(t) for t in ins[1:1 + n]], ins[1 + n:]


V_NUMBER = re.compile(rb"[ \t\n\r]*(-?(0|[1-9][0-9]*)(\.[0-9]+)?([eE][+-]?[0-9]+)?)")


def vo_opinion(raw):
    """Opinion read as serde_json reads it, from a regex and the byte after the match: where the number could have
    gone on but didn't (a digit after a lone 0, `.` with no fraction, `e` with no exponent), serde_json was still
    reading it and refused. Then VDoc's own number, `validate_unit`, and only whitespace after."""
    m = V_NUMBER.match(raw)
    if m is None:
        raise VRefuse()
    after = raw[m.end():m.end() + 1]
    whole, frac, expo = m.group(2), m.group(3), m.group(4)
    if whole == b"0" and frac is None and expo is None and after.isdigit():
        raise VRefuse()
    if frac is None and expo is None and after == b".":
        raise VRefuse()
    if expo is None and after in (b"e", b"E"):
        raise VRefuse()
    x = v_f64_field(VDoc(raw[:m.end()]).document())
    if not 0.0 <= x <= 1.0:
        raise VFail(["E:ComputationError", s_tok(fill(ERR_FORMS["must"], name="opinion", requirement="in [0, 1]",
                                                       value=display_f64(x)))])
    if any(b not in (32, 9, 10, 13) for b in raw[m.end():]):
        raise VRefuse()
    return x


def vo_mean(xs):
    count = float(len(xs))
    plain = r_sum(xs)
    if math.isfinite(plain):
        return plain / count
    return r_sum([x / count for x in xs])


def vo_ascending(xs):
    """Validated incomes (finite, >= 0, -0 allowed) in total order: by value, -0 before +0."""
    return sorted(xs, key=lambda x: (x, math.copysign(1.0, x)))


def vo_incomes(xs):
    if len(xs) == 0:
        raise VFail(["E:ComputationError", s_tok(vo_text("inequality", "need at least one income value"))])
    for k, x in enumerate(xs):
        vo_at(x, "incomes", k, "validate_non_negative")
    return vo_ascending(xs)


def opinion_inequality_model(fn, ins):
    try:
        if fn == "Opinion::new":
            x = tok_f(ins[0])
            return [f_tok(r_min(r_max(x, 0.0), 1.0))]            # clamp01, row 10's zero: max(-0, +0) = +0
        if fn == "Opinion::to_json":
            return [s_tok(v_json_f64(tok_f(ins[0])))]
        if fn == "Opinion::from_json":
            try:
                return [f_tok(vo_opinion(tok_raw(ins[0])))]
            except VRefuse:
                return ["E:Deserialize"]
        if fn == "deffuant_interaction":
            o1, o2, th, mu = [tok_f(t) for t in ins]
            vp_check(o1, "opinion1", "validate_finite")
            vp_check(o2, "opinion2", "validate_finite")
            vp_check(th, "threshold", "validate_non_negative")
            vp_check(mu, "mu", "validate_finite")
            if mu < 0.0 or mu > 0.5:
                head = vo_text("opinion", "mu must be in [0, 0.5], got ")
                raise VFail(["E:ComputationError", s_tok(head + display_f64(mu))])
            diff = vp_finite_result(o2 - o1, "opinion difference")
            if not math.fabs(diff) < th:
                return [f_tok(o1), f_tok(o2)]
            step = mu * diff
            return [f_tok(o1 + step), f_tok(o2 - step)]
        if fn == "echo_chamber_index":
            xs, _ = vo_slice(ins)
            if not xs:
                raise VFail(["E:ComputationError", s_tok(vo_text("opinion", "need at least one opinion"))])
            run = 0.0
            for k, x in enumerate(xs):
                vo_at(x, "opinions", k, "validate_unit")
                run = run + x
            count = float(len(xs))
            centre = run / count
            spread = r_sum([(x - centre) * (x - centre) for x in xs]) / count
            return [f_tok(r_min(spread / 0.25, 1.0))]
        if fn == "has_consensus":
            xs, rest = vo_slice(ins)
            eps = tok_f(rest[0])
            vp_check(eps, "epsilon", "validate_positive")
            for k, x in enumerate(xs):
                vo_at(x, "opinions", k, "validate_finite")
            if xs:
                centre = vo_mean(xs)
                return [f"i:{int(all(math.fabs(x - centre) < eps for x in xs))}"]
            return ["i:1"]
        if fn == "gini_coefficient":
            ys = vo_incomes(vo_slice(ins)[0])
            top = ys[-1]
            if len(ys) == 1 or top == 0.0:
                return [f_tok(0.0)]
            shares = [y / top for y in ys]
            total, weighted = 0.0, 0.0
            for rank, y in enumerate(shares, start=1):
                total = total + y
                weighted = weighted + float(rank) * y
            count = float(len(ys))
            return [f_tok(r_max((2.0 * weighted) / (count * total) - (count + 1.0) / count, 0.0))]
        if fn == "lorenz_curve":
            ys = vo_incomes(vo_slice(ins)[0])
            count = float(len(ys))
            scale = ys[-1] if ys[-1] > 0.0 else 1.0
            total = r_sum([y / scale for y in ys])
            out = [f"v:{len(ys) + 1}", f_tok(0.0), f_tok(0.0)]
            running = 0.0
            for rank, y in enumerate(ys, start=1):
                running = running + y / scale
                pop = float(rank) / count
                out += [f_tok(pop), f_tok(running / total if total > 0.0 else pop)]
            return out
    except VFail as f:
        return f.toks
    return None


# ── game_theory (M2b part 2), modelled separately ──

def vg_variants():
    body = one("game_theory", r"pub enum Strategy \{([^}]*)\}")
    return [w.strip() for w in body.split(",") if w.strip()]


def vg_pd():
    """prisoners_dilemma()'s eight payoffs, row-major, read from the function's literal."""
    body = one("game_theory",
               r"pub fn prisoners_dilemma\(\) -> PayoffMatrix \{ PayoffMatrix \{ payoffs: \[ (.*?) \], \}")
    return [rust_float(t) for t in re.findall(r"-?\d+\.\d+", body)]


class VgPlayer:
    """A strategy of the IPD rows with its own memory: what the opponent has played so far, and its own moves."""

    def __init__(self, spec):
        self.spec = spec
        self.seen = []
        self.mine = []

    def move(self, last):
        if last is not None:
            self.seen.append(last)
        s = self.spec
        if s == "tit_for_tat":
            m = self.seen[-1] if last is not None else 0
        elif s == "always_cooperate":
            m = 0
        elif s == "always_defect":
            m = 1
        elif s == "grim":
            m = 1 if 1 in self.seen else 0
        elif s == "pavlov":                       # win-stay, lose-shift: keep the move after a payoff of 3 or 5
            if not self.mine:
                m = 0
            else:
                won = (self.mine[-1], self.seen[-1]) in ((0, 0), (1, 0))
                m = self.mine[-1] if won else 1 - self.mine[-1]
        elif s.startswith("pattern:"):
            pat = s.split(":", 1)[1]
            m = "CD".index(pat[len(self.mine) % len(pat)])
        else:
            raise ValueError(s)
        self.mine.append(m)
        return m


def vg_unit(node, names):
    if node[0] == "str":
        name = v_read_str(node)
    elif node[0] == "obj" and len(node[1]) == 1 and node[1][0][1][0] == "null":
        name = v_read_str(node[1][0][0])
    else:
        raise VRefuse()
    if name not in names:
        raise VRefuse()
    return name


def vg_seq(node, n):
    if node[0] != "arr" or len(node[1]) != n:
        raise VRefuse()
    return node[1]


def vg_num(x):
    return "null" if not math.isfinite(x) else v_json_f64(x)


def game_theory_model(fn, ins):
    names = vg_variants()
    tok = lambda k: f"e:Strategy.{names[k]}"            # noqa: E731
    if fn == "Strategy::to_json":
        return [s_tok(json.dumps(ins[0].split(".", 1)[1]))]
    if fn == "Strategy::from_json":
        try:
            return ["e:Strategy." + vg_unit(VDoc(tok_raw(ins[0])).document(), names)]
        except VRefuse:
            return ["E:Deserialize"]
    if fn in ("PayoffMatrix::new", "NashEquilibrium::new"):
        return list(ins)
    if fn == "prisoners_dilemma":
        return [f_tok(x) for x in vg_pd()]
    if fn == "PayoffMatrix::to_json":
        w = [tok_f(t) for t in ins]
        cells = ["[" + vg_num(w[k]) + "," + vg_num(w[k + 1]) + "]" for k in range(0, 8, 2)]
        return [s_tok('{"payoffs":[[' + cells[0] + "," + cells[1] + "],[" + cells[2] + "," + cells[3] + "]]}")]
    if fn == "PayoffMatrix::from_json":
        try:
            fields = v_struct(VDoc(tok_raw(ins[0])).document(), ("payoffs",))
            out = []
            for row in vg_seq(fields["payoffs"], 2):
                for cell in vg_seq(row, 2):
                    out += [f_tok(v_f64_field(x)) for x in vg_seq(cell, 2)]
            return out
        except VRefuse:
            return ["E:Deserialize"]
    if fn == "NashEquilibrium::to_json":
        p1, p2 = ins[0].split(".", 1)[1], ins[1].split(".", 1)[1]
        return [s_tok('{"player1":' + json.dumps(p1) + ',"player2":' + json.dumps(p2) + ',"payoffs":[' +
                      vg_num(tok_f(ins[2])) + "," + vg_num(tok_f(ins[3])) + "]}")]
    if fn == "NashEquilibrium::from_json":
        try:
            fields = v_struct(VDoc(tok_raw(ins[0])).document(), ("player1", "player2", "payoffs"))
            a = vg_unit(fields["player1"], names)
            b = vg_unit(fields["player2"], names)
            x, y = (v_f64_field(n) for n in vg_seq(fields["payoffs"], 2))
            return ["e:Strategy." + a, "e:Strategy." + b, f_tok(x), f_tok(y)]
        except VRefuse:
            return ["E:Deserialize"]
    if fn == "find_nash_equilibria":
        w = [tok_f(t) for t in ins]
        pay = {(i, j): (w[4 * i + 2 * j], w[4 * i + 2 * j + 1]) for i in (0, 1) for j in (0, 1)}
        found = []
        for cell in sorted(pay):
            i, j = cell
            best_row = pay[cell][0] >= pay[(1 - i, j)][0]
            best_col = pay[cell][1] >= pay[(i, 1 - j)][1]
            if best_row and best_col:
                found += [tok(i), tok(j), f_tok(pay[cell][0]), f_tok(pay[cell][1])]
        return [f"v:{len(found) // 4}"] + found
    if fn == "iterated_prisoners_dilemma":
        pd = vg_pd()
        one_, two_ = VgPlayer(tok_s(ins[0])), VgPlayer(tok_s(ins[1]))
        total = [0.0, 0.0]
        moves = []
        for _ in range(tok_i(ins[2])):
            a = one_.move(two_.mine[-1] if two_.mine else None)
            b = two_.move(one_.mine[-2] if len(one_.mine) > 1 else None)
            total[0] = total[0] + pd[4 * a + 2 * b]
            total[1] = total[1] + pd[4 * a + 2 * b + 1]
            moves.append(f"i:{2 * a + b}")
        return [f_tok(total[0]), f_tok(total[1]), f"v:{len(moves)}"] + moves
    return None


# ── network (M3a), modelled separately from gen.py ──

def vn_shape_form():
    """network.rs's own message for a shape mismatch, read with a regex from its `shape_mismatch`."""
    return one("network", r'fn shape_mismatch\(len: usize, node_count: usize\) -> SanghaError \{ '
                          r'SanghaError::InvalidNetwork\(format!\("([^"]*)"\)\) \}')


def vn_read(ins, k):
    """The network written at token k: (node_count, lists, the index after it); a usize from its i64 bits."""
    nc = tok_i(ins[k]) % TWO64
    count = int(ins[k + 1][2:])
    at = k + 2
    lists = []
    while len(lists) < count:
        size = int(ins[at][2:])
        flat = ins[at + 1:at + 1 + 2 * size]
        lists.append([(tok_i(flat[2 * e]) % TWO64, tok_f(flat[2 * e + 1])) for e in range(size)])
        at += 1 + 2 * size
    return nc, lists, at


def vn_write(nc, lists):
    out = [f"i:{as_i64(nc)}", f"v:{len(lists)}"]
    for lst in lists:
        out.append(f"v:{len(lst)}")
        for j, w in lst:
            out += [f"i:{as_i64(j)}", f_tok(w)]
    return out


def vn_bound(index, nc):
    raise VFail(["E:InvalidNetwork", s_tok(fill(ERR_FORMS["node"], index=str(index), node_count=str(nc)))])


def vn_shape(nc, lists):
    if len(lists) != nc:
        raise VFail(["E:InvalidNetwork", s_tok(fill(vn_shape_form(), len=str(len(lists)), node_count=str(nc)))])


def vn_validate(nc, lists):
    vn_shape(nc, lists)
    for i in range(len(lists)):
        for j, w in lists[i]:
            if not j < nc:
                vn_bound(j, nc)
            vo_at(w, "edge weight of node", i, "validate_finite")


def vn_add(nc, lists, a, b, w):
    """add_edge on a copy: the lists after, or VFail."""
    if a >= nc or b >= nc:
        vn_bound(a if a > b else b, nc)
    vn_shape(nc, lists)
    vp_check(w, "weight", "validate_finite")
    out = [list(lst) for lst in lists]
    out[a] = out[a] + [(b, w)]
    if b != a:
        out[b] = out[b] + [(a, w)]
    return out


def vn_degree(nc, lists, node):
    if node >= nc:
        vn_bound(node, nc)
    vn_shape(nc, lists)
    return len(lists[node])


def vn_edges(lists):
    entries = 0
    loops = 0
    for i, lst in enumerate(lists):
        entries += len(lst)
        loops += [j for j, _ in lst].count(i)
    return (entries + loops) >> 1


def vn_same(a, b):
    na, la = a
    nb, lb = b
    if na != nb or len(la) != len(lb):
        return 0
    for x, y in zip(la, lb):
        if len(x) != len(y):
            return 0
        for (j1, w1), (j2, w2) in zip(x, y):
            if j1 != j2 or is_nan(w1) or is_nan(w2) or w1 != w2:
                return 0
    return 1


def vn_doc(nc, lists):
    parts = []
    for lst in lists:
        parts.append("[" + ",".join("[" + str(j) + "," + vg_num(w) + "]" for j, w in lst) + "]")
    return '{"node_count":' + str(nc) + ',"edges":[' + ",".join(parts) + "]}"


def vn_from_json(raw):
    """SocialNetwork's Deserialize under serde_json's `from_str`: VDoc reads one value from the start and stops where
    it ends; serde's derive reads `Raw` from it; `validate()`; then nothing but whitespace may follow."""
    d = VDoc(raw)
    node = d.value(0)
    fields = v_struct(node, ("node_count", "edges"))

    def usize(n):
        if n[0] != "num":
            raise VRefuse()
        kind, x = v_num(n[1])
        if kind != "u64":
            raise VRefuse()
        return x
    nc = usize(fields["node_count"])
    lists = []
    for lst in vg_seq(fields["edges"], len(fields["edges"][1]) if fields["edges"][0] == "arr" else -1):
        lists.append([(usize(e[0]), v_f64_field(e[1])) for e in
                      (vg_seq(x, 2) for x in vg_seq(lst, len(lst[1]) if lst[0] == "arr" else -1))])
    vn_validate(nc, lists)
    d.skip_ws()
    if d.i != len(d.b):
        raise VRefuse()
    return vn_write(nc, lists)


# ── network's generators (M3b), modelled separately from gen.py ──

class VnLcg:
    """The Lcg as a stream: each draw advances the state; a uniform from its top 53 bits, an index from its top 31."""

    def __init__(self, seed):
        self.state = seed % TWO64

    def step(self):
        self.state = (A_MUL * self.state + C_INC) % TWO64
        return self.state

    def unit(self):
        return (self.step() >> 11) * 2.0 ** -53

    def below(self, n):
        return (self.step() >> 33) % n


def vn_msg(text):
    """An InvalidNetwork literal of network.rs, which must be in the source."""
    vo_text("network", text)
    raise VFail(["E:InvalidNetwork", s_tok(text)])


def vn_alloc(count):
    raise VFail(["E:ComputationError", s_tok(fill(ERR_FORMS["alloc"], len=str(count)))])


def vn_lists(n):
    """try_new(n): n · 24 bytes; the rows' sizes either fit easily or overflow isize (or come within 2^62 of it)."""
    if 24 * n >= 2 ** 62:
        vn_alloc(n)
    return [[] for _ in range(n)]


def vn_link(lists, a, b):
    lists[a].append((b, 1.0))
    if a != b:
        lists[b].append((a, 1.0))


def vn_ws(n, k, beta, seed):
    if n < 4:
        vn_msg("need at least 4 nodes")
    if k & 1 or not k:
        vn_msg("k must be even and > 0")
    if not k < n:
        vn_msg("k must be less than n")
    vp_check(beta, "beta", "validate_unit")
    lists = vn_lists(n)
    for i in range(n):
        for step in range(1, k // 2 + 1):
            vn_link(lists, i, (i + step) % n)
    if beta > 0:
        rng = VnLcg(seed)
        for step in range(1, k // 2 + 1):
            for i in range(n):
                u = rng.unit()
                if not u < beta or len(lists[i]) + 1 >= n:
                    continue
                gone = (i + step) % n
                mine = {nb for nb, _ in lists[i]}
                pick = rng.below(n)
                while pick == i or pick in mine:
                    pick = rng.below(n)
                lists[i] = [(nb, w) for nb, w in lists[i] if nb != gone]
                lists[gone] = [(nb, w) for nb, w in lists[gone] if nb != i]
                vn_link(lists, i, pick)
    return lists


def vn_ba(n, m, seed):
    if n < 2:
        vn_msg("need at least 2 nodes")
    if m == 0:
        vn_msg("m must be >= 1")
    if m >= n:
        vn_msg("m must be less than n")
    lists = vn_lists(n)
    rng = VnLcg(seed)
    for a in range(m):
        for b in range(a + 1, m):
            vn_link(lists, a, b)
    if 2 * m * n >= TWO64:
        vn_alloc(TWO64 - 1)
    if 16 * m * n >= 2 ** 63:
        vn_alloc(2 * m * n)
    ends = []
    for a in range(m):
        ends += [a] * len(lists[a])
    for node in range(m, n):
        chosen = [0] if not ends else []
        while len(chosen) < m:
            pick = ends[rng.below(len(ends))]
            if pick not in chosen:
                chosen.append(pick)
        for pick in chosen:
            vn_link(lists, node, pick)
            ends.append(node)
            ends.append(pick)
    return lists


def vn_print(lists):
    h = 0x14650FB0739D0383                           # 1469598103934665603: a digit short of FNV's offset basis
    for i, lst in enumerate(lists):
        for j, _ in lst:
            h = ((h ^ ((i << 32) % TWO64 | j)) * 0x100000001B3) % TWO64
    return h


def generator_model(fn, ins):
    """The generators' rows: the network, or its edge count and fingerprint, or the refusal."""
    base = fn[len("fingerprint("):-1] if fn.startswith("fingerprint(") else fn
    if base not in ("watts_strogatz", "watts_strogatz_with_seed", "barabasi_albert", "barabasi_albert_with_seed"):
        return None
    one("network", r"pub fn watts_strogatz\(n: usize, k: usize, beta: f64\) -> Result<SocialNetwork> \{ "
                   r"watts_strogatz_with_seed\(n, k, beta, (42)\) \}")
    try:
        if base.startswith("watts"):
            seed = tok_i(ins[3]) % TWO64 if base.endswith("_seed") else 42
            lists = vn_ws(tok_i(ins[0]) % TWO64, tok_i(ins[1]) % TWO64, tok_f(ins[2]), seed)
        else:
            seed = tok_i(ins[2]) % TWO64 if base.endswith("_seed") else 42
            lists = vn_ba(tok_i(ins[0]) % TWO64, tok_i(ins[1]) % TWO64, seed)
    except VFail as f:
        return f.toks
    if fn.startswith("fingerprint("):
        return [f"i:{vn_edges(lists)}", f"i:{as_i64(vn_print(lists))}"]
    return vn_write(len(lists), lists)


# ── network's clustering and paths (M3c part 1), modelled separately from gen.py ──

def vn_cluster(nc, lists, node, owns):
    """1.1.0's local clustering, stated as a definition. The neighbours are node's distinct in-bound entries other than
    itself (the first out-of-bounds entry refuses). A pair is linked when one endpoint lists the other: for a list of
    at most 16 entries the endpoint with the shorter list asks (the first collected on a tie); past 16, the smaller
    index asks. The coefficient is links / (k(k − 1)/2) in 1.1.0's f64 operations."""
    entries = [j for j, _ in lists[node]]
    for j in entries:
        if not j < nc:
            vn_bound(j, nc)
    seen = []
    for j in entries:
        if j != node and j not in seen:
            seen.append(j)
    k = len(seen)
    if k < 2:
        return 0.0
    if len(entries) <= 16:
        links = 0
        for p in range(k):
            for q in range(p + 1, k):
                a, b = seen[p], seen[q]
                asker, other = (a, b) if len(lists[a]) <= len(lists[b]) else (b, a)
                links += other in owns[asker]
    else:
        order = sorted(seen)
        links = sum(1 for p in range(k) for q in range(p + 1, k) if order[q] in owns[order[p]])
    return links / (float(k) * (float(k) - 1.0) / 2.0)


def vn_reach(nc, lists, source):
    """Hop distances from source, breadth first with each list in order; the first out-of-bounds neighbour the search
    meets refuses. Returns (distances, parents)."""
    hops, parent, frontier = {source: 0}, {source: source}, [source]
    while frontier:
        nxt = []
        for cur in frontier:
            for nb, _ in lists[cur]:
                if not nb < nc:
                    vn_bound(nb, nc)
                if nb not in hops:
                    hops[nb] = hops[cur] + 1
                    parent[nb] = cur
                    nxt.append(nb)
        frontier = nxt
    return hops, parent


def vn_path(nc, lists, s, tgt):
    """The path to the target's first discovery: the search stops when the target is reached, so a neighbour out of
    bounds later in the scan never refuses (a level-by-level search with an early exit)."""
    if s >= nc or tgt >= nc:
        vn_bound(max(s, tgt), nc)
    vn_shape(nc, lists)
    if s == tgt:
        return [s]
    parent, frontier = {s: s}, [s]
    while frontier:
        nxt = []
        for cur in frontier:
            for nb, _ in lists[cur]:
                if not nb < nc:
                    vn_bound(nb, nc)
                if nb in parent:
                    continue
                parent[nb] = cur
                if nb == tgt:
                    way = [tgt]
                    while way[-1] != s:
                        way.append(parent[way[-1]])
                    way.reverse()
                    return way
                nxt.append(nb)
        frontier = nxt
    return None


def vn_between(nc, lists, node):
    """Betweenness from its definition's accumulation: for each source but the node, the shortest-path DAG level by
    level (each node's predecessors the distinct nodes, in visiting order, that reach it a level down), path counts
    summed down the levels, dependencies pushed back from a stack of the visit order; the node's dependencies summed
    and divided by (n − 1)(n − 2). Every f64 operation is 1.1.0's, in its order, so the bits agree."""
    if not node < nc:
        vn_bound(node, nc)
    vn_shape(nc, lists)
    if nc < 3:
        return 0.0
    total = 0.0
    for s in range(nc):
        if s == node:
            continue
        level = {s: 0}
        paths = {s: 1.0}
        before = {s: []}
        stack = []
        frontier = [s]
        while frontier:
            nxt = []
            for v in frontier:
                stack.append(v)
                for w, _ in lists[v]:
                    if not w < nc:
                        vn_bound(w, nc)
                    if w not in level:
                        level[w] = level[v] + 1
                        paths[w] = 0.0
                        before[w] = []
                        nxt.append(w)
                    if level[w] == level[v] + 1 and (not before[w] or before[w][-1] != v):
                        paths[w] = paths[w] + paths[v]
                        before[w].append(v)
            frontier = nxt
        owed = dict.fromkeys(stack, 0.0)
        while stack:
            w = stack.pop()
            part = (1.0 + owed[w]) / paths[w]
            for v in before[w]:
                owed[v] = owed[v] + paths[v] * part
        total = total + owed.get(node, 0.0)
    ratio = total / (float(nc - 1) * float(nc - 2))
    return vp_finite_result(ratio, "betweenness centrality")


def vn_queries(nc, lists, kind, ins, at):
    out = []
    if kind in ("average_clustering_coefficient", "average_path_length"):
        try:
            if kind == "average_clustering_coefficient":
                if nc == 0:
                    return [f_tok(0.0)]
                vn_shape(nc, lists)
                acc = 0.0
                owns = [set(x for x, _ in lst) for lst in lists]
                for v in range(nc):
                    acc = acc + vn_cluster(nc, lists, v, owns)
                return [f_tok(acc / float(nc))]
            if nc < 2:
                return [f_tok(0.0)]
            vn_shape(nc, lists)
            total = count = 0
            for s in range(nc):
                hops, _ = vn_reach(nc, lists, s)
                later = [h for v, h in hops.items() if v > s]
                total += sum(later)
                count += len(later)
            return [f_tok(0.0 if count == 0 else float(total) / float(count))]
        except VFail as f:
            return f.toks
    m = int(ins[at][2:])
    owns = [set(x for x, _ in lst) for lst in lists] if kind == "clustering_coefficient" else None
    for q in range(m):
        try:
            if kind == "clustering_coefficient":
                node = tok_i(ins[at + 1 + q]) % TWO64
                if not node < nc:
                    vn_bound(node, nc)
                vn_shape(nc, lists)
                out.append(f_tok(vn_cluster(nc, lists, node, owns)))
            elif kind == "betweenness_centrality":
                out.append(f_tok(vn_between(nc, lists, tok_i(ins[at + 1 + q]) % TWO64)))
            else:
                s, tgt = tok_i(ins[at + 1 + 2 * q]) % TWO64, tok_i(ins[at + 2 + 2 * q]) % TWO64
                way = vn_path(nc, lists, s, tgt)
                out += ["n:"] if way is None else [f"v:{len(way)}"] + [f"i:{x}" for x in way]
        except VFail as f:
            out += f.toks
    return out


def paths_model(fn, ins):
    kinds = ("clustering_coefficient", "average_clustering_coefficient", "shortest_path", "average_path_length",
             "betweenness_centrality")
    kind, _, gen_fn = fn.partition("(")
    if kind not in kinds:
        return None
    if not gen_fn:
        nc, lists, at = vn_read(ins, 0)
        return vn_queries(nc, lists, kind, ins, at)
    if gen_fn == "watts_strogatz_with_seed)":
        lists = vn_ws(tok_i(ins[0]), tok_i(ins[1]), tok_f(ins[2]), tok_i(ins[3]) % TWO64)
        return vn_queries(len(lists), lists, kind, ins, 4)
    if gen_fn == "barabasi_albert_with_seed)":
        lists = vn_ba(tok_i(ins[0]), tok_i(ins[1]), tok_i(ins[2]) % TWO64)
        return vn_queries(len(lists), lists, kind, ins, 3)
    return None


def network_model(fn, ins):
    gens = generator_model(fn, ins)
    if gens is not None:
        return gens
    paths = paths_model(fn, ins)
    if paths is not None:
        return paths
    try:
        if fn == "SocialNetwork::new":
            n = tok_i(ins[0])
            return vn_write(n, [[] for _ in range(n)])
        if fn == "SocialNetwork::from_json":
            try:
                return vn_from_json(tok_raw(ins[0]))
            except VRefuse:
                return ["E:Deserialize"]
        if fn == "SocialNetwork::add_edge*":
            n, count = tok_i(ins[0]), int(ins[1][2:])
            lists = [[] for _ in range(n)]
            out = []
            for k in range(count):
                a, b, w = tok_i(ins[2 + 3 * k]) % TWO64, tok_i(ins[3 + 3 * k]) % TWO64, tok_f(ins[4 + 3 * k])
                try:
                    lists = vn_add(n, lists, a, b, w)
                    out.append("i:0")
                except VFail as f:
                    out += f.toks
            return out + vn_write(n, lists)
        if not fn.startswith("SocialNetwork::") and fn not in ("density", "degree_distribution"):
            return None
        nc, lists, at = vn_read(ins, 0)
        if fn == "SocialNetwork::validate":
            vn_validate(nc, lists)
            return []
        if fn == "SocialNetwork::edge_count":
            return [f"i:{vn_edges(lists)}"]
        if fn == "SocialNetwork::average_degree":
            if nc == 0:
                return [f_tok(0.0)]
            return [f_tok(float(sum(map(len, lists))) / float(nc))]
        if fn == "density":
            if nc in (0, 1):
                return [f_tok(0.0)]
            nf = float(nc)
            return [f_tok(2.0 * float(vn_edges(lists)) / (nf * (nf - 1.0)))]
        if fn == "degree_distribution":
            sizes = [len(lst) for lst in lists]
            top = max(sizes) + 1 if sizes else 0
            return [f"v:{top}"] + [f"i:{sizes.count(d)}" for d in range(top)]
        if fn == "SocialNetwork::degree":
            out = []
            for t in ins[at + 1:at + 1 + int(ins[at][2:])]:
                try:
                    out.append(f"i:{vn_degree(nc, lists, tok_i(t) % TWO64)}")
                except VFail as f:
                    out += f.toks
            return out
        if fn == "SocialNetwork::add_edge":
            a, b, w = tok_i(ins[at]) % TWO64, tok_i(ins[at + 1]) % TWO64, tok_f(ins[at + 2])
            try:
                return vn_write(nc, vn_add(nc, lists, a, b, w))
            except VFail as f:
                return f.toks + vn_write(nc, lists)
        if fn == "SocialNetwork::to_json":
            return [s_tok(vn_doc(nc, lists))]
        if fn == "SocialNetwork::eq":
            nc2, lists2, _ = vn_read(ins, at)
            return [f"i:{vn_same((nc, lists), (nc2, lists2))}"]
        return None
    except VFail as f:
        return f.toks


# ── collective (M4a), modelled separately from gen.py ──

def vc_text(literal):
    """A message literal of collective.rs (a template quoted as 1.1.0 writes it), which must be in the source, once or
    more (`no votes cast` is in two functions)."""
    if literal not in lib_text("collective"):
        raise ValueError(f"validate: collective.rs has no {literal!r}")
    return literal


def vc_fail(text):
    raise VFail(["E:ComputationError", s_tok(text)])


def vc_permutation(ranking, cc):
    """validate_ballot: the length, then each index in order, in range and not seen before."""
    if len(ranking) != cc:
        vc_text('"ballot length {} != candidate_count {candidate_count}"')
        vc_fail(f"ballot length {len(ranking)} != candidate_count {cc}")
    seen = []
    for c in ranking:
        if not c < cc:
            vc_text('"candidate index {c} out of bounds for {candidate_count} candidates"')
            vc_fail(f"candidate index {c} out of bounds for {cc} candidates")
        if c in seen:
            vc_text('"duplicate candidate index {c} in ballot"')
            vc_fail(f"duplicate candidate index {c} in ballot")
        seen.append(c)


def vc_lone_top(scores):
    """The candidate alone at the top: every score within 2^-52 of the largest counts as a top one."""
    best = -math.inf
    for s in scores:
        best = r_max(best, s)
    tops = [k for k in range(len(scores)) if abs(scores[k] - best) < 2.0 ** -52]
    return tops[0] if len(tops) == 1 else None


def vc_result(winner, scores):
    return ["n:" if winner is None else f"i:{winner}", f"v:{len(scores)}"] + [f_tok(x) for x in scores]


def vc_vec(nc, elem):
    if nc * elem >= 2 ** 63:
        vc_fail(fill(ERR_FORMS["alloc"], len=str(nc)))


def vc_ballot_list(ins):
    count = int(ins[0][2:])
    at, out = 1, []
    for _ in range(count):
        size = int(ins[at][2:])
        out.append([tok_i(x) % TWO64 for x in ins[at + 1:at + 1 + size]])
        at += 1 + size
    return out, tok_i(ins[at]) % TWO64


def vc_methods():
    body = one("collective", r"pub enum AggregationMethod \{([^}]*)\}")
    return [w.strip() for w in body.split(",") if w.strip()]


def vc_wisdom(xs, method):
    """wisdom_of_crowds: the checks, then Mean over the estimates as given; Median and TrimmedMean over them in total
    order (the even median's other middle value is the order's, which for finite estimates is f64::max's), the trimmed
    mean summed ascending (P12a)."""
    import functools
    if len(xs) == 0:
        vc_fail(vc_text("no estimates provided"))
    for k, x in enumerate(xs):
        vo_at(x, "estimates", k, "validate_finite")
    if method == "Mean":
        return vo_mean(xs)
    order = sorted(xs, key=functools.cmp_to_key(r_total_cmp))
    n = len(order)
    if method == "Median":
        return order[n // 2] if n % 2 else r_midpoint(order[n // 2 - 1], order[n // 2])
    cut = n // 10
    return vo_mean(order[cut:n - cut]) if cut else vo_mean(xs)


def vc_jury(p, size):
    """jury_theorem: the checks, the n + 1 log-factorials' capacity, then 1.1.0's sum in its order."""
    vp_check(p, "p", "validate_finite")
    if not 0.5 < p < 1.0:
        vc_fail(vc_text("p must be in (0.5, 1.0) for the jury theorem to hold"))
    if size == 0:
        vc_fail(vc_text("jury_size must be > 0"))
    if min(size + 1, TWO64 - 1) * 8 >= 2 ** 63:
        vc_text('"jury_size {n} is too large"')
        vc_fail(f"jury_size {size} is too large")
    lf = list(itertools.accumulate((MP.log(float(i)) for i in range(1, size + 1)), initial=0.0))
    lp, lq = MP.log(p), MP.log(1.0 - p)
    total = 0.0
    for k in range(size // 2 + 1, size + 1):
        total += MP.exp(((lf[size] - lf[k]) - lf[size - k]) + float(k) * lp + float(size - k) * lq)
    return r_min(total, 1.0)


def collective_model(fn, ins):
    try:
        if fn == "AggregationMethod::to_json":
            name = ins[0].split(".", 1)[1]
            if name not in vc_methods():
                return None
            return [s_tok(json.dumps(name))]
        if fn == "AggregationMethod::from_json":
            try:
                return ["e:AggregationMethod." + vg_unit(VDoc(tok_raw(ins[0])).document(), vc_methods())]
            except VRefuse:
                return ["E:Deserialize"]
        if fn == "wisdom_of_crowds":
            xs, rest = vo_slice(ins)
            method = rest[0].split(".", 1)[1]
            if method not in vc_methods():
                return None
            return [f_tok(vc_wisdom(xs, method))]
        if fn == "jury_theorem":
            return [f_tok(vc_jury(tok_f(ins[0]), tok_i(ins[1]) % TWO64))]
        if fn == "plurality_vote":
            count = int(ins[0][2:])
            votes = [tok_i(x) % TWO64 for x in ins[1:1 + count]]
            nc = tok_i(ins[1 + count]) % TWO64
            if not votes:
                vc_fail(vc_text("no votes cast"))
            if nc == 0:
                vc_fail(vc_text("candidate_count must be > 0"))
            vc_vec(nc, 8)
            tally = {}
            for v in votes:
                if not v < nc:
                    vc_text('"vote index {v} out of bounds for {candidate_count} candidates"')
                    vc_fail(f"vote index {v} out of bounds for {nc} candidates")
                tally[v] = tally.get(v, 0) + 1
            scores = [float(tally.get(c, 0)) for c in range(nc)]
            return vc_result(vc_lone_top(scores), scores)
        if fn in ("borda_count", "condorcet_winner"):
            ballots, nc = vc_ballot_list(ins)
            if not ballots:
                vc_fail(vc_text("no ballots cast"))
            if nc == 0:
                vc_fail(vc_text("candidate_count must be > 0"))
            for b in ballots:
                vc_permutation(b, nc)
            if fn == "borda_count":
                vc_vec(nc, 8)
                points = [0.0] * nc
                for b in ballots:
                    for rank in range(len(b)):
                        points[b[rank]] = points[b[rank]] + (float(nc) - 1.0 - float(rank))
                return vc_result(vc_lone_top(points), points)
            if nc == 1:
                return ["i:0"]
            for w in range(nc):
                beats = 0
                for j in range(nc):
                    if j != w:
                        ahead = sum(1 for b in ballots if b.index(w) < b.index(j))
                        beats += 2 * ahead > len(ballots)
                if beats == nc - 1:
                    return [f"i:{w}"]
            return ["n:"]
        if fn == "majority_rule":
            votes = [tok_i(x) for x in ins[1:1 + int(ins[0][2:])]]
            if not votes:
                vc_fail(vc_text("no votes cast"))
            return [f"i:{int(2 * sum(1 for v in votes if v) > len(votes))}"]
        if fn == "RankedBallot::new":
            return list(ins)
        if fn == "RankedBallot::to_json":
            return [s_tok(json.dumps({"ranking": [tok_i(x) for x in ins[1:]]}, separators=(",", ":")))]
        if fn == "VoteResult::new":
            return list(ins)
        if fn == "VoteResult::to_json":
            winner = None if ins[0] == "n:" else tok_i(ins[0])
            scores = [vg_num(tok_f(x)) for x in ins[2:]]
            return [s_tok('{"winner":' + ("null" if winner is None else str(winner)) + ',"scores":[' +
                          ",".join(scores) + "]}")]
        if fn in ("RankedBallot::from_json", "VoteResult::from_json"):
            try:
                node = VDoc(tok_raw(ins[0])).document()

                def usize(n):
                    if n[0] != "num" or v_num(n[1])[0] != "u64":
                        raise VRefuse()
                    return v_num(n[1])[1]
                if fn == "RankedBallot::from_json":
                    got = v_struct(node, ("ranking",))
                    if got["ranking"][0] != "arr":
                        raise VRefuse()
                    idx = [usize(x) for x in got["ranking"][1]]
                    return [f"v:{len(idx)}"] + [f"i:{as_i64(x)}" for x in idx]
                got = v_struct(node, ("winner", "scores"), optional=("winner",))
                winner = None if got["winner"][0] == "null" else usize(got["winner"])
                if got["scores"][0] != "arr":
                    raise VRefuse()
                return vc_result(None if winner is None else as_i64(winner),
                                 [v_f64_field(x) for x in got["scores"][1]])
            except VRefuse:
                return ["E:Deserialize"]
        return None
    except VFail as f:
        return f.toks


# ── coordination (M4b part 1), modelled separately from gen.py ──

def vk_text(literal):
    """A message literal of coordination.rs, which must be in the source."""
    if literal not in lib_text("coordination"):
        raise ValueError(f"validate: coordination.rs has no {literal!r}")
    return literal


def vk_tolerance():
    """public_goods_round's excess test's two literals, read from the source: (relative, absolute)."""
    rel = one("coordination", r"c > game\.endowment \* \(1\.0 \+ ([0-9e.-]+)\) \+ [0-9e.-]+ \{")
    absolute = one("coordination", r"c > game\.endowment \* \(1\.0 \+ [0-9e.-]+\) \+ ([0-9e.-]+) \{")
    return float(rel), float(absolute)


def vk_kinds():
    body = one("coordination", r"pub enum AuctionType \{([^}]*)\}")
    return [w.strip() for w in body.split(",") if w.strip()]


def vk_game(pc, m, e):
    """PublicGoodsGame::new's checks, in 1.1.0's order."""
    if pc == 0:
        vc_fail(vk_text("player_count must be > 0"))
    vp_check(m, "multiplier", "validate_finite")
    if not m > 1.0:
        vc_fail(vk_text("multiplier must be > 1.0 for a social dilemma"))
    vp_check(e, "endowment", "validate_positive")


def vk_filled(n, x):
    """`try_filled_vec(x, n)`: its capacity check, then n copies."""
    vc_vec(n, 8)
    return [f"v:{n}"] + [f_tok(x)] * n


def vk_auction(bids, kind):
    """The first highest bid wins and pays itself (FirstPrice), or the greatest of the other bids, +0 when there are
    none above 0, except that 1.1.0's scan keeps a leading −0 it has passed over (SecondPrice)."""
    if not bids:
        vc_fail(vk_text("no bids provided"))
    for k, b in enumerate(bids):
        vo_at(b, "bids", k, "validate_non_negative")
    top = max(bids)
    winner = next(k for k, b in enumerate(bids) if b == top)
    if kind == "FirstPrice":
        return winner, bids[winner]
    rest = [b for k, b in enumerate(bids) if k != winner]
    second = max(rest, default=0.0)
    if second == 0.0:
        second = -0.0 if winner != 0 and math.copysign(1.0, bids[0]) < 0 else 0.0
    return winner, second


def vk_game_doc(raw):
    d = VDoc(raw)
    fields = v_struct(d.value(0), ("player_count", "multiplier", "endowment"))
    node = fields["player_count"]
    if node[0] != "num" or v_num(node[1])[0] != "u64":
        raise VRefuse()
    pc = v_num(node[1])[1]
    m, e = v_f64_field(fields["multiplier"]), v_f64_field(fields["endowment"])
    vk_game(pc, m, e)
    d.skip_ws()
    if d.i != len(d.b):
        raise VRefuse()
    return [f"i:{as_i64(pc)}", f_tok(m), f_tok(e)]


def vk_commons(pc, cap, cost):
    """TragedyOfCommons::new's checks, in 1.1.0's order."""
    if pc == 0:
        vc_fail(vk_text("player_count must be > 0"))
    vp_check(cap, "resource_capacity", "validate_positive")
    vp_check(cost, "extraction_cost", "validate_non_negative")
    if not cost < cap:
        vc_fail(vk_text("extraction_cost must be < resource_capacity"))


def vk_commons_doc(raw):
    d = VDoc(raw)
    fields = v_struct(d.value(0), ("player_count", "resource_capacity", "extraction_cost"))
    node = fields["player_count"]
    if node[0] != "num" or v_num(node[1])[0] != "u64":
        raise VRefuse()
    pc = v_num(node[1])[1]
    cap, cost = v_f64_field(fields["resource_capacity"]), v_f64_field(fields["extraction_cost"])
    vk_commons(pc, cap, cost)
    d.skip_ws()
    if d.i != len(d.b):
        raise VRefuse()
    return [f"i:{as_i64(pc)}", f_tok(cap), f_tok(cost)]


def vk_discount(payoff, rounds, delta):
    """repeated_game_discount: δ = 1 sums the rounds; otherwise 1 − δ^rounds is `1 − pow` when the i32 power is at
    most 1/2, else `−expm1(rounds · log1p(δ − 1))`."""
    vp_check(payoff, "payoff", "validate_finite")
    vp_check(delta, "discount_factor", "validate_finite")
    if delta < 0.0 or delta > 1.0:
        vk_text('"discount_factor must be in [0, 1], got {discount_factor}"')
        vc_fail(f"discount_factor must be in [0, 1], got {display_f64(delta)}")
    if rounds == 0:
        vc_fail(vk_text("rounds must be > 0"))
    if delta == 1.0:
        return vp_finite_result(payoff * float(rounds), "discounted sum")
    power = MP.pow(delta, float(rounds)) if rounds < 2 ** 31 else None
    if power is not None and power <= 0.5:
        tail = 1.0 - power
    else:
        tail = -MP.expm1(float(rounds) * MP.log1p(delta - 1.0))
    return vp_finite_result(payoff * tail / (1.0 - delta), "discounted sum")


def vk_folk(t, r, p, d):
    for x, name in zip((t, r, p, d), ("temptation", "reward", "punishment", "discount")):
        vp_check(x, name, "validate_finite")
    if not t > r:
        vc_fail(vk_text("temptation must be > reward"))
    if not r > p:
        vc_fail(vk_text("reward must be > punishment"))
    if d < 0.0 or d > 1.0:
        vk_text('"discount must be in [0, 1], got {discount}"')
        vc_fail(f"discount must be in [0, 1], got {display_f64(d)}")
    return d >= (t - r) / (t - p)


def vk_part2(fn, ins):
    """M4b part 2's functions, or None."""
    if fn in ("TragedyOfCommons::new", "TragedyOfCommons::validate"):
        vk_commons(tok_i(ins[0]) % TWO64, tok_f(ins[1]), tok_f(ins[2]))
        return list(ins) if fn.endswith("new") else []
    if fn == "TragedyOfCommons::to_json":
        return [s_tok('{"player_count":' + str(tok_i(ins[0]) % TWO64) + ',"resource_capacity":' +
                      vg_num(tok_f(ins[1])) + ',"extraction_cost":' + vg_num(tok_f(ins[2])) + "}")]
    if fn == "TragedyOfCommons::from_json":
        try:
            return vk_commons_doc(tok_raw(ins[0]))
        except VRefuse:
            return ["E:Deserialize"]
    if fn == "tragedy_of_commons_round":
        pc, cap, cost = tok_i(ins[0]) % TWO64, tok_f(ins[1]), tok_f(ins[2])
        es, _ = vo_slice(ins[3:])
        vk_commons(pc, cap, cost)
        if len(es) != pc:
            vk_text('"extractions length {} != player_count {}"')
            vc_fail(f"extractions length {len(es)} != player_count {pc}")
        for k, e in enumerate(es):
            vo_at(e, "extractions", k, "validate_non_negative")
        total = list(itertools.accumulate(es, initial=0.0))[-1]
        margin = vp_finite_result((cap - total) - cost, "unit margin")
        payoffs = [e * margin for e in es]
        for x in payoffs:
            vp_finite_result(x, "payoff")
        return [f"v:{len(es)}"] + [f_tok(x) for x in payoffs]
    if fn in ("commons_nash_equilibrium", "commons_social_optimum"):
        pc, cap, cost = tok_i(ins[0]) % TWO64, tok_f(ins[1]), tok_f(ins[2])
        vk_commons(pc, cap, cost)
        share = 1.0 + float(pc) if fn == "commons_nash_equilibrium" else 2.0 * float(pc)
        return vk_filled(pc, (cap - cost) / share)
    if fn == "repeated_game_discount":
        return [f_tok(vk_discount(tok_f(ins[0]), tok_i(ins[1]) % TWO64, tok_f(ins[2])))]
    if fn == "folk_theorem_threshold":
        return [f"i:{int(vk_folk(*(tok_f(x) for x in ins)))}"]
    return None


def coordination_model(fn, ins):
    try:
        part2 = vk_part2(fn, ins)
        if part2 is not None:
            return part2
        if fn in ("PublicGoodsGame::new", "PublicGoodsGame::validate"):
            pc, m, e = tok_i(ins[0]) % TWO64, tok_f(ins[1]), tok_f(ins[2])
            vk_game(pc, m, e)
            return list(ins) if fn.endswith("new") else []
        if fn == "PublicGoodsGame::to_json":
            doc = {"player_count": tok_i(ins[0]) % TWO64, "multiplier": "M", "endowment": "E"}
            text = json.dumps(doc, separators=(",", ":"))
            return [s_tok(text.replace('"M"', vg_num(tok_f(ins[1]))).replace('"E"', vg_num(tok_f(ins[2]))))]
        if fn == "PublicGoodsGame::from_json":
            try:
                return vk_game_doc(tok_raw(ins[0]))
            except VRefuse:
                return ["E:Deserialize"]
        if fn == "public_goods_round":
            pc, m, e = tok_i(ins[0]) % TWO64, tok_f(ins[1]), tok_f(ins[2])
            cs, _ = vo_slice(ins[3:])
            vk_game(pc, m, e)
            if len(cs) != pc:
                vk_text('"contributions length {} != player_count {}"')
                vc_fail(f"contributions length {len(cs)} != player_count {pc}")
            rel, absolute = vk_tolerance()
            ceiling = e * (1.0 + rel) + absolute
            sums = list(itertools.accumulate(cs, initial=0.0))
            for k, c in enumerate(cs):
                vo_at(c, "contributions", k, "validate_non_negative")
                if c > ceiling:
                    vk_text('"contributions[{i}] = {c} exceeds endowment {}"')
                    vc_fail(f"contributions[{k}] = {display_f64(c)} exceeds endowment {display_f64(e)}")
            total = sums[-1]
            share = vp_finite_result(m * total / float(pc), "public share")
            return [f"v:{pc}"] + [f_tok((e - c) + share) for c in cs] + [f_tok(total)]
        if fn in ("free_rider_equilibrium", "social_optimum"):
            pc, m, e = tok_i(ins[0]) % TWO64, tok_f(ins[1]), tok_f(ins[2])
            vk_game(pc, m, e)
            if fn == "social_optimum" or m / float(pc) >= 1.0:
                return vk_filled(pc, e)
            return vk_filled(pc, 0.0)
        if fn == "sealed_bid_auction":
            bids, rest = vo_slice(ins)
            kind = rest[0].split(".", 1)[1]
            if kind not in vk_kinds():
                return None
            w, price = vk_auction(bids, kind)
            return [f"i:{w}", f_tok(price)]
        if fn == "mechanism_efficiency":
            a, o = tok_f(ins[0]), tok_f(ins[1])
            vp_check(a, "actual_welfare", "validate_finite")
            vp_check(o, "optimal_welfare", "validate_positive")
            return [f_tok(r_clamp(a / o, 0.0, 1.0))]
        if fn in ("PublicGoodsOutcome::new", "AuctionResult::new"):
            return list(ins)
        if fn == "PublicGoodsOutcome::to_json":
            pay = [vg_num(tok_f(x)) for x in ins[1:-1]]
            return [s_tok('{"payoffs":[' + ",".join(pay) + '],"total_contribution":' + vg_num(tok_f(ins[-1])) + "}")]
        if fn == "AuctionResult::to_json":
            return [s_tok('{"winner":' + str(tok_i(ins[0]) % TWO64) + ',"price":' + vg_num(tok_f(ins[1])) + "}")]
        if fn == "AuctionType::to_json":
            name = ins[0].split(".", 1)[1]
            return [s_tok(json.dumps(name))] if name in vk_kinds() else None
        if fn in ("AuctionType::from_json", "PublicGoodsOutcome::from_json", "AuctionResult::from_json"):
            try:
                node = VDoc(tok_raw(ins[0])).document()
                if fn == "AuctionType::from_json":
                    return ["e:AuctionType." + vg_unit(node, vk_kinds())]
                if fn == "AuctionResult::from_json":
                    got = v_struct(node, ("winner", "price"))
                    w = got["winner"]
                    if w[0] != "num" or v_num(w[1])[0] != "u64":
                        raise VRefuse()
                    return [f"i:{as_i64(v_num(w[1])[1])}", f_tok(v_f64_field(got["price"]))]
                got = v_struct(node, ("payoffs", "total_contribution"))
                if got["payoffs"][0] != "arr":
                    raise VRefuse()
                pay = [v_f64_field(x) for x in got["payoffs"][1]]
                return [f"v:{len(pay)}"] + [f_tok(x) for x in pay] + [f_tok(v_f64_field(got["total_contribution"]))]
            except VRefuse:
                return ["E:Deserialize"]
        return None
    except VFail as f:
        return f.toks


# ── coalition (M5a part 1), modelled separately from gen.py ──

def vl_text(literal):
    if literal not in lib_text("coalition"):
        raise ValueError(f"validate: coalition.rs has no {literal!r}")
    return literal


def vl_max_players():
    return int(one("coalition", r"const MAX_PLAYERS: usize = (\d+);"))


def vl_game(ins):
    """A game's tokens: (player_count, values, the rest)."""
    pc = tok_i(ins[0]) % TWO64
    vals, rest = vo_slice(ins[1:])
    return pc, vals, rest


def vl_shape(pc, vals):
    cap = vl_max_players()
    if pc > cap:
        vl_text('"player_count must be <= {MAX_PLAYERS} (bitmask limit), got {}"')
        vc_fail(f"player_count must be <= {cap} (bitmask limit), got {pc}")
    if len(vals) != 2 ** pc:
        vl_text('"values length {} != 2^{} = {expected_len}"')
        vc_fail(f"values length {len(vals)} != 2^{pc} = {2 ** pc}")


def vl_shapley(pc, vals):
    """The weights by the recurrence (1.1.0's order), then every coalition s without i in increasing order."""
    vl_shape(pc, vals)
    if pc == 0:
        return []
    w = [1.0 / float(pc)]
    for k in range(1, pc):
        w.append(w[-1] * float(k) / float(pc - k))
    out = []
    for i in range(pc):
        acc = 0.0
        for s in range(2 ** pc):
            if s >> i & 1:
                continue
            acc += w[bin(s).count("1")] * (vals[s + 2 ** i] - vals[s])
        out.append(acc)
    return out


def vl_core(pc, vals, alloc):
    """Efficiency, then every coalition's allocation, folded from +0 over its members from the highest down (the order
    1.1.0's lowest-member recurrence adds them in)."""
    vl_shape(pc, vals)
    if len(alloc) != pc:
        vl_text('"allocation length {} != player_count {n}"')
        vc_fail(f"allocation length {len(alloc)} != player_count {pc}")
    for k, a in enumerate(alloc):
        vo_at(a, "allocation", k, "validate_finite")
    total_abs = r_sum([abs(a) for a in alloc])
    if not math.isfinite(total_abs):
        vc_fail(vl_text("allocation magnitudes overflow when summed"))
    grand = vals[2 ** pc - 1]
    tol = 1e-9 * r_max(r_max(abs(grand), total_abs), 1.0)
    if abs(r_sum(alloc) - grand) > tol:
        return "Unstable"
    for mask in range(1, 2 ** pc):
        acc = 0.0
        for i in reversed(range(pc)):
            if mask >> i & 1:
                acc += alloc[i]
        if acc < vals[mask] - tol:
            return "Unstable"
    return "Stable"


def vl_structure(ins):
    """A structure's tokens: (coalitions as unsigned words, the rest)."""
    count, at, out = int(ins[0][2:]), 1, []
    for _ in range(count):
        size = int(ins[at][2:])
        out.append([tok_i(x) % TWO64 for x in ins[at + 1:at + 1 + size]])
        at += 1 + size
    return out, ins[at:]


def vl_structure_toks(cs):
    return [f"v:{len(cs)}"] + [t for c in cs for t in [f"v:{len(c)}"] + [f"i:{as_i64(x)}" for x in c]]


def vl_structures(fn, ins):
    """M5a part 2's functions, or None: merge as the others in order with the lower one extended by the higher;
    split as the coalition's head in place and its tail appended."""
    if fn in ("CoalitionStructure::new",):
        return list(ins)
    if fn == "CoalitionStructure::to_json":
        cs, _ = vl_structure(ins)
        return [s_tok(json.dumps({"coalitions": cs}, separators=(",", ":")))]
    if fn == "CoalitionStructure::from_json":
        try:
            got = v_struct(VDoc(tok_raw(ins[0])).document(), ("coalitions",))
            if got["coalitions"][0] != "arr":
                raise VRefuse()
            cs = []
            for c in got["coalitions"][1]:
                if c[0] != "arr":
                    raise VRefuse()
                row = []
                for x in c[1]:
                    if x[0] != "num" or v_num(x[1])[0] != "u64":
                        raise VRefuse()
                    row.append(v_num(x[1])[1])
                cs.append(row)
            return vl_structure_toks(cs)
        except VRefuse:
            return ["E:Deserialize"]
    if fn == "merge_coalitions":
        cs, rest = vl_structure(ins)
        i, j = tok_i(rest[0]) % TWO64, tok_i(rest[1]) % TWO64
        if not (i < len(cs) and j < len(cs)):
            vc_fail(vl_text("coalition index out of bounds"))
        if i == j:
            vc_fail(vl_text("cannot merge a coalition with itself"))
        lo, hi = min(i, j), max(i, j)
        return vl_structure_toks([cs[k] + (cs[hi] if k == lo else []) for k in range(len(cs)) if k != hi])
    if fn == "split_coalition":
        cs, rest = vl_structure(ins)
        idx, point = tok_i(rest[0]) % TWO64, tok_i(rest[1]) % TWO64
        if not idx < len(cs):
            vc_fail(vl_text("coalition index out of bounds"))
        if not 0 < point < len(cs[idx]):
            vc_fail(vl_text("split_point must be in (0, coalition.len())"))
        return vl_structure_toks(cs[:idx] + [cs[idx][:point]] + cs[idx + 1:] + [cs[idx][point:]])
    return None


def coalition_model(fn, ins):
    try:
        part2 = vl_structures(fn, ins)
        if part2 is not None:
            return part2
        if fn in ("CoalitionGame::new", "CoalitionGame::validate"):
            pc, vals, _ = vl_game(ins)
            vl_shape(pc, vals)
            for k, v in enumerate(vals):
                vo_at(v, "values", k, "validate_finite")
            return list(ins) if fn.endswith("new") else []
        if fn == "CoalitionGame::to_json":
            pc, vals, _ = vl_game(ins)
            return [s_tok('{"player_count":' + str(pc) + ',"values":[' + ",".join(vg_num(x) for x in vals) + "]}")]
        if fn == "CoalitionGame::from_json":
            try:
                d = VDoc(tok_raw(ins[0]))
                got = v_struct(d.value(0), ("player_count", "values"))
                node = got["player_count"]
                if node[0] != "num" or v_num(node[1])[0] != "u64" or got["values"][0] != "arr":
                    raise VRefuse()
                pc = v_num(node[1])[1]
                vals = [v_f64_field(x) for x in got["values"][1]]
                vl_shape(pc, vals)
                for k, v in enumerate(vals):
                    vo_at(v, "values", k, "validate_finite")
                d.skip_ws()
                if d.i != len(d.b):
                    raise VRefuse()
                return [f"i:{as_i64(pc)}", f"v:{len(vals)}"] + [f_tok(x) for x in vals]
            except VRefuse:
                return ["E:Deserialize"]
        if fn == "shapley_value":
            pc, vals, _ = vl_game(ins)
            phi = vl_shapley(pc, vals)
            return [f"v:{len(phi)}"] + [f_tok(x) for x in phi]
        if fn == "coalition_value":
            pc, vals, rest = vl_game(ins)
            members = [tok_i(x) % TWO64 for x in rest[1:1 + int(rest[0][2:])]]
            vl_shape(pc, vals)
            for mm in members:
                if mm >= pc:
                    vl_text('"player index {m} out of bounds for {} players"')
                    vc_fail(f"player index {mm} out of bounds for {pc} players")
            return [f_tok(vals[sum(2 ** mm for mm in set(members))])]
        if fn == "is_core_stable":
            pc, vals, rest = vl_game(ins)
            alloc, _ = vo_slice(rest)
            return ["e:StabilityStatus." + vl_core(pc, vals, alloc)]
        if fn in ("ShapleyValues::new",):
            return list(ins)
        if fn == "ShapleyValues::to_json":
            return [s_tok('{"values":[' + ",".join(vg_num(tok_f(x)) for x in ins[1:]) + "]}")]
        if fn in ("ShapleyValues::from_json", "StabilityStatus::from_json"):
            try:
                node = VDoc(tok_raw(ins[0])).document()
                if fn == "StabilityStatus::from_json":
                    names = [w.strip() for w in one("coalition", r"pub enum StabilityStatus \{([^}]*)\}").split(",")
                             if w.strip()]
                    return ["e:StabilityStatus." + vg_unit(node, names)]
                got = v_struct(node, ("values",))
                if got["values"][0] != "arr":
                    raise VRefuse()
                vals = [v_f64_field(x) for x in got["values"][1]]
                return [f"v:{len(vals)}"] + [f_tok(x) for x in vals]
            except VRefuse:
                return ["E:Deserialize"]
        if fn == "StabilityStatus::to_json":
            return [s_tok(json.dumps(ins[0].split(".", 1)[1]))]
        return None
    except VFail as f:
        return f.toks


# ── trust (M5b part 1), modelled separately from gen.py ──

def vt_text(literal):
    if literal not in lib_text("trust"):
        raise ValueError(f"validate: trust.rs has no {literal!r}")
    return literal


def vt_level(x, name):
    """validate_trust_level: finite, then in [-1, 1], the message error.rs's `must` form fills."""
    vp_check(x, name, "validate_finite")
    if x < -1.0 or x > 1.0:
        vt_text('"{name} must be in [-1, 1], got {level}"')
        vc_fail(fill(ERR_FORMS["must"], name=name, requirement="in [-1, 1]", value=display_f64(x)))


def vt_pair(nc, lists, a, b):
    if a >= nc or b >= nc:
        vt_text('"agent index {index} out of bounds for {agent_count} agents"')
        vc_fail(f"agent index {a if a > b else b} out of bounds for {nc} agents")
    if len(lists) != nc:
        vt_text('"relations length {} != agent_count {}"')
        vc_fail(f"relations length {len(lists)} != agent_count {nc}")


def vt_validate(nc, lists):
    if len(lists) != nc:
        vc_fail(f"relations length {len(lists)} != agent_count {nc}")
    for i in range(len(lists)):
        for target, level in lists[i]:
            if not target < nc:
                vt_text('"relations[{i}] has target {target} out of bounds"')
                vc_fail(f"relations[{i}] has target {target} out of bounds")
            vt_level(level, "trust_level")


def vt_doc(nc, lists):
    inner = ",".join("[" + ",".join(f"[{j},{vg_num(w)}]" for j, w in lst) + "]" for lst in lists)
    return '{"agent_count":' + str(nc) + ',"relations":[' + inner + "]}"


def vt_walk_max(lists, source, target, hops, decay):
    """The greatest rounded walk product over every walk of 1 to hops relations (val · t · decay per step, in walk
    order), 0.0 when none ends at target: test_propagation_matches_brute_force_on_signed_graphs's reference, which the
    layered search must equal (the rounded product is monotone in its prefix, so pruning by max and min loses
    nothing)."""
    found = []

    def walk(v, left, val):
        if left == 0:
            return
        for nb, w in lists[v]:
            nv = val * w * decay
            if nb == target:
                found.append(nv)
            walk(nb, left - 1, nv)
    walk(source, hops, 1.0)
    return max(found) if found else 0.0


def vt_propagation(nc, lists, source, target, hops, decay):
    """trust_propagation, written apart from gen.py: each layer a dict from node to its [max, min] in first-visit
    order (so a node visited twice is listed once, as the port lists it), the committed pairs a dict too."""
    vt_pair(nc, lists, source, target)
    if hops == 0:
        vc_fail("max_hops must be > 0")
    vp_check(decay, "decay", "validate_finite")
    if not (decay > 0.0 and decay <= 1.0):
        vc_fail(fill(ERR_FORMS["must"], name="decay", requirement="in (0, 1]", value=display_f64(decay)))
    if source == target:
        return 1.0
    signed = False
    for lst in lists:
        signed = signed or any(w < 0.0 for _, w in lst)
    committed = {source: [1.0, 1.0]}
    frontier = [(source, 1.0)]
    done = 0
    while frontier and done != hops:
        done += 1
        reached = {}
        for node, value in frontier:
            for nb, w in lists[node]:
                if not nb < nc:
                    vc_fail(f"agent index {nb} out of bounds for {nc} agents")
                cand = value * w * decay
                pair = reached.setdefault(nb, [-math.inf, math.inf])
                pair[0] = r_max(pair[0], cand)
                if signed:
                    pair[1] = r_min(pair[1], cand)
        frontier = []
        for v, (hi, lo) in reached.items():
            old = committed.get(v, [-math.inf, math.inf])
            up = hi > old[0]
            down = signed and lo < old[1]
            if up:
                old[0] = hi
                frontier.append((v, hi))
            if down:
                old[1] = lo
                if not (up and lo == hi):
                    frontier.append((v, lo))
            committed[v] = old
    best = committed.get(target, [-math.inf])[0]
    out = 0.0 if best == -math.inf else best
    small = all(math.isfinite(w) and -1.0 <= w <= 1.0 for lst in lists for _, w in lst)
    width = max((len(lst) for lst in lists), default=0)
    if small and 0 < hops <= 12 and width ** hops <= 100000:
        slow = vt_walk_max(lists, source, target, hops, decay)
        if slow != out:
            raise SystemExit(f"validate: trust_propagation's layers give {out!r}, its walks {slow!r}")
    return out

def trust_model(fn, ins):
    try:
        if fn == "TrustRelation::new":
            vt_level(tok_f(ins[2]), "trust_level")
            return list(ins)
        if fn == "TrustRelation::to_json":
            return [s_tok('{"truster":' + str(tok_i(ins[0]) % TWO64) + ',"trustee":' + str(tok_i(ins[1]) % TWO64) +
                          ',"trust_level":' + vg_num(tok_f(ins[2])) + "}")]
        if fn in ("TrustRelation::from_json", "TrustNetwork::from_json", "ReputationScore::from_json"):
            try:
                d = VDoc(tok_raw(ins[0]))
                node = d.value(0)

                def usize(n):
                    if n[0] != "num" or v_num(n[1])[0] != "u64":
                        raise VRefuse()
                    return v_num(n[1])[1]
                if fn == "ReputationScore::from_json":
                    d.skip_ws()
                    if d.i != len(d.b):
                        raise VRefuse()
                    got = v_struct(node, ("agent", "score"))
                    return [f"i:{as_i64(usize(got['agent']))}", f_tok(v_f64_field(got["score"]))]
                if fn == "TrustRelation::from_json":
                    got = v_struct(node, ("truster", "trustee", "trust_level"))
                    a, b, level = usize(got["truster"]), usize(got["trustee"]), v_f64_field(got["trust_level"])
                    vt_level(level, "trust_level")
                    out = [f"i:{as_i64(a)}", f"i:{as_i64(b)}", f_tok(level)]
                else:
                    got = v_struct(node, ("agent_count", "relations"))
                    nc = usize(got["agent_count"])
                    lists = []

                    def items(node):
                        return vg_seq(node, len(node[1]) if node[0] == "arr" else -1)
                    for lst in items(got["relations"]):
                        lists.append([(usize(e[0]), v_f64_field(e[1])) for e in (vg_seq(x, 2) for x in items(lst))])
                    vt_validate(nc, lists)
                    out = vn_write(nc, lists)
                d.skip_ws()
                if d.i != len(d.b):
                    raise VRefuse()
                return out
            except VRefuse:
                return ["E:Deserialize"]
        if fn == "TrustNetwork::add_trust*":
            n, count = tok_i(ins[0]), int(ins[1][2:])
            lists = [[] for _ in range(n)]
            out = []
            for k in range(count):
                a, b, w = tok_i(ins[2 + 3 * k]) % TWO64, tok_i(ins[3 + 3 * k]) % TWO64, tok_f(ins[4 + 3 * k])
                try:
                    vt_pair(n, lists, a, b)
                    vt_level(w, "trust_level")
                    targets = [x for x, _ in lists[a]]
                    if b in targets:
                        lists[a][targets.index(b)] = (b, w)
                    else:
                        lists[a].append((b, w))
                    out.append("i:0")
                except VFail as f:
                    out += f.toks
            return out + vn_write(n, lists)
        if fn == "ReputationScore::new":
            return list(ins)
        if fn == "ReputationScore::to_json":
            return [s_tok('{"agent":' + str(tok_i(ins[0]) % TWO64) + ',"score":' + vg_num(tok_f(ins[1])) + "}")]
        if fn == "trust_decay":
            level, steps, rate = (tok_f(x) for x in ins)
            vt_level(level, "trust_level")
            vp_check(steps, "time_steps", "validate_non_negative")
            vp_check(rate, "decay_rate", "validate_non_negative")
            return [f_tok(level * MP.exp(-rate * steps))]
        if fn == "betrayal_impact":
            cur, sev = tok_f(ins[0]), tok_f(ins[1])
            vt_level(cur, "current_trust")
            vp_check(sev, "severity", "validate_finite")
            if sev < 0.0 or sev > 1.0:
                vt_text('"severity must be in [0, 1], got {severity}"')
                vc_fail(fill(ERR_FORMS["must"], name="severity", requirement="in [0, 1]", value=display_f64(sev)))
            return [f_tok(r_max(cur - sev * abs(cur), -1.0))]
        if not fn.startswith("TrustNetwork::") and fn not in ("reputation_aggregate", "trust_propagation"):
            return None
        nc, lists, at = vn_read(ins, 0)
        if fn == "TrustNetwork::validate":
            vt_validate(nc, lists)
            return []
        if fn == "TrustNetwork::to_json":
            return [s_tok(vt_doc(nc, lists))]
        if fn == "TrustNetwork::get_trust":
            a, b = tok_i(ins[at]) % TWO64, tok_i(ins[at + 1]) % TWO64
            vt_pair(nc, lists, a, b)
            found = [w for x, w in lists[a] if x == b]
            return ["n:"] if not found else [f_tok(found[0])]
        if fn == "trust_propagation":
            src, tg, hops = (tok_i(ins[at + k]) % TWO64 for k in range(3))
            return [f_tok(vt_propagation(nc, lists, src, tg, hops, tok_f(ins[at + 3])))]
        if fn == "reputation_aggregate":
            target = tok_i(ins[at]) % TWO64
            if not target < nc:
                vc_fail(vt_text("target agent index out of bounds"))
            ws, wt = 0.0, 0.0
            for lst in lists:
                for x, level in lst:
                    if x == target:
                        ws += level * abs(level)
                        wt += abs(level)
            return [f"i:{as_i64(target)}", f_tok(ws / wt if wt > 0.0 else 0.0)]
        return None
    except VFail as f:
        return f.toks


# ── contagion (M6 part 1), modelled separately from gen.py ──

def vq_text(literal):
    if literal not in lib_text("contagion"):
        raise ValueError(f"validate: contagion.rs has no {literal!r}")
    return literal


def vq_fail(text, variant="ComputationError"):
    raise VFail([f"E:{variant}", s_tok(text)])


def vq_range(x, name, lo, hi):
    """`!(lo..=hi).contains(&x)` refused with contagion.rs's own format string."""
    if not (lo <= x <= hi):
        vq_fail(vq_text(f"{name} must be in [0, 1], got {{{name}}}").replace("{" + name + "}", display_f64(x)))


def vq_state(v, su):
    vp_check(v, "valence", "validate_finite")
    vp_check(su, "susceptibility", "validate_finite")
    vq_range(v, "valence", 0.0, 1.0)
    vq_range(su, "susceptibility", 0.0, 1.0)


def vq_sis(s_, i_):
    vp_check(s_, "s", "validate_non_negative")
    vp_check(i_, "i", "validate_non_negative")
    total = s_ + i_
    if abs(total - 1.0) > 1e-6:
        vq_fail(vq_text("s + i must equal 1.0, got {total}").replace("{total}", display_f64(total)))


def vq_config(rate, strength):
    vp_check(rate, "mimicry_rate", "validate_non_negative")
    vp_check(strength, "feedback_strength", "validate_non_negative")


def vq_neighbour(j, n):
    if not j < n:
        text = vq_text("neighbor index {j} out of bounds for {n} agents")
        vq_fail(text.replace("{j}", str(j)).replace("{n}", str(n)), "InvalidNetwork")


class VqToks:
    """A cursor over a row's input tokens."""

    def __init__(self, ins):
        self.ins, self.at = ins, 0

    def take(self):
        self.at += 1
        return self.ins[self.at - 1]

    def f(self):
        return tok_f(self.take())

    def count(self):
        return int(self.take()[2:])

    def states(self):
        return [(self.f(), self.f()) for _ in range(self.count())]

    def adjacency(self):
        return [[(tok_i(self.take()) % TWO64, self.f()) for _ in range(self.count())] for _ in range(self.count())]


def vq_hatfield(states, adj, rate, strength, dt):
    vp_check(dt, "dt", "validate_positive")
    vq_config(rate, strength)
    if len(states) != len(adj):
        vq_fail(vq_text('"states length {} != adjacency length {}"').strip('"').format(len(states), len(adj)))
    for v, su in states:
        vq_state(v, su)
    valences = [v for v, _ in states]
    result = []
    for i, links in enumerate(adj):
        v, su = states[i]
        ws = wv = 0.0
        for j, w in links:
            vq_neighbour(j, len(states))
            vo_at(w, "adjacency weight of agent", i, "validate_finite")
            ws += w
            wv += w * valences[j]
        pull = wv - v * ws
        expressed = (wv / ws) if ws > 0.0 else v
        dv = (su * rate) * pull + strength * (expressed - v)
        result.append((r_clamp(vp_finite_result(v + dt * dv, "valence"), 0.0, 1.0), su))
    return result


def vq_sis_step(s_, i_, beta, gamma, dt):
    for x, name, rule in ((s_, "s", "validate_non_negative"), (i_, "i", "validate_non_negative"),
                          (beta, "beta", "validate_positive"), (gamma, "gamma", "validate_positive"),
                          (dt, "dt", "validate_positive")):
        vp_check(x, name, rule)
    recover = gamma * i_
    ds = ((-beta) * s_) * i_ + recover
    di = (beta * s_) * i_ - recover
    ns = r_max(vp_finite_result(s_ + ds * dt, "s"), 0.0)
    ni = r_max(vp_finite_result(i_ + di * dt, "i"), 0.0)
    total = ns + ni
    return (ns / total, ni / total) if total > 0.0 else (1.0, 0.0)


def vq_mood(moods, adj, decay, dt):
    vp_check(decay, "decay", "validate_non_negative")
    vp_check(dt, "dt", "validate_positive")
    if len(moods) != len(adj):
        vq_fail(vq_text('"moods length {} != adjacency length {}"').strip('"').format(len(moods), len(adj)))
    for i, m in enumerate(moods):
        vo_at(m, "moods", i, "validate_finite")
    result = []
    for i, links in enumerate(adj):
        m = moods[i]
        acc = 0.0
        for j, w in links:
            vq_neighbour(j, len(moods))
            vo_at(w, "adjacency weight of agent", i, "validate_finite")
            acc += w * (moods[j] - m)
        moved = (m + dt * acc) - dt * (decay * (m - 0.5))
        result.append(r_clamp(vp_finite_result(moved, "mood"), 0.0, 1.0))
    return result


def vq_converged(states, eps):
    vp_check(eps, "epsilon", "validate_positive")
    if len(states) < 2:
        return 1
    total = -0.0
    for v, _ in states:
        total += v
    mean = total / len(states)
    for v, _ in states:
        if not abs(v - mean) < eps:
            return 0
    return 1


def vq_doc(text, k0, k1, check):
    try:
        d = VDoc(text)
        got = v_struct(d.value(0), (k0, k1))
        a, b = v_f64_field(got[k0]), v_f64_field(got[k1])
        check(a, b)
        d.skip_ws()
        if d.i != len(d.b):
            raise VRefuse()
        return [f_tok(a), f_tok(b)]
    except VRefuse:
        return ["E:Deserialize"]


def vq_sim(text):
    raise VFail(["E:SimulationFailed", s_tok(vq_text(text))])


def vq_threshold(adj):
    """contagion_threshold, written apart from gen.py: the row checks, then one iteration routine whose state is a pair
    of lists swapped by index, the retry on A + sI."""
    n = len(adj)
    if not n:
        vq_fail(vq_text("empty network"))
    tops = []
    for i, links in enumerate(adj):
        acc = 0.0
        for j, w in links:
            vq_neighbour(j, n)
            vo_at(w, "adjacency weight of agent", i, "validate_non_negative")
            acc += w
        tops.append(acc)
    top = 0.0
    for x in tops:
        top = r_max(top, x)
    if top == 0.0:
        vq_sim("adjacency matrix has zero spectral radius")
    if top in (math.inf, -math.inf):
        vq_sim("adjacency row sums overflow")
    unit = 1.0 / math.sqrt(float(n))
    bufs = [[unit] * n, [0.0] * n]

    def iterate(shift):
        cur, prev = 0, 0.0
        for _ in range(1000):
            src, dst = bufs[cur], bufs[1 - cur]
            for i in range(n):
                part = -0.0
                for j, w in adj[i]:
                    part = part + w * src[j]
                dst[i] = shift * src[i] + part
            sq = -0.0
            for x in dst:
                sq = sq + x * x
            norm = math.sqrt(sq)
            if norm == 0.0:
                vq_sim("adjacency matrix has zero spectral radius")
            if not math.isfinite(norm):
                vq_sim("power iteration overflowed")
            for i in range(n):
                dst[i] = dst[i] / norm
            if abs(norm - prev) <= 1e-10 * norm:
                return norm, cur
            prev = norm
            cur = 1 - cur
        return None, cur
    lam, cur = iterate(0.0)
    if lam is None:
        bufs[cur][:] = [unit] * n
        bufs[0], bufs[1] = (bufs[cur], bufs[1 - cur]) if cur == 0 else (bufs[1], bufs[0])
        shifted, _ = iterate(top)
        if shifted is None:
            vq_sim("power iteration did not converge after 1000 iterations")
        lam = shifted - top
    if lam <= 0.0:
        vq_sim("adjacency matrix has zero spectral radius")
    return 1.0 / lam

def contagion_model(fn, ins):
    pairs = {"EmotionalState": (vq_state, "valence", "susceptibility"), "SisState": (vq_sis, "s", "i"),
             "HatfieldConfig": (vq_config, "mimicry_rate", "feedback_strength")}
    try:
        kind, _, method = fn.partition("::")
        if kind in pairs:
            check, k0, k1 = pairs[kind]
            if method == "from_json":
                return vq_doc(tok_raw(ins[0]), k0, k1, check)
            a, b = tok_f(ins[0]), tok_f(ins[1])
            if method == "to_json":
                return [s_tok('{"' + k0 + '":' + vg_num(a) + ',"' + k1 + '":' + vg_num(b) + "}")]
            check(a, b)
            return list(ins) if method == "new" else []
        c = VqToks(ins)
        if fn == "hatfield_contagion_step":
            states, adj = c.states(), c.adjacency()
            out = vq_hatfield(states, adj, c.f(), c.f(), c.f())
            return [f"v:{len(out)}"] + [f_tok(x) for st in out for x in st]
        if fn == "sis_step":
            return [f_tok(x) for x in vq_sis_step(*(tok_f(t) for t in ins))]
        if fn == "sis_endemic_equilibrium":
            beta, gamma = tok_f(ins[0]), tok_f(ins[1])
            vp_check(beta, "beta", "validate_positive")
            vp_check(gamma, "gamma", "validate_positive")
            return [f_tok(1.0 - gamma / beta if beta > gamma else 0.0)]
        if fn == "mood_propagation":
            moods = [c.f() for _ in range(c.count())]
            adj = c.adjacency()
            out = vq_mood(moods, adj, c.f(), c.f())
            return [f"v:{len(out)}"] + [f_tok(x) for x in out]
        if fn == "emotional_convergence":
            states = c.states()
            return [f"i:{vq_converged(states, c.f())}"]
        if fn == "contagion_threshold":
            return [f_tok(vq_threshold(c.adjacency()))]
        return None
    except VFail as f:
        return f.toks


def json_model(fn, ins):
    if fn in ("json::read_f64", "json::read_usize", "SanghaError::from_json"):
        return json_read_model(fn, tok_raw(ins[0]))
    if fn == "json::f64":
        return [s_tok(v_json_f64(tok_f(ins[0])))]
    if fn == "json::usize":
        return [s_tok(str(tok_i(ins[0])))]
    if fn == "json::str":
        return [s_tok(json.dumps(tok_s(ins[0]), ensure_ascii=False))]
    if fn == "SanghaError::to_json":
        one("error", r"(#\[derive\(Debug, Clone, PartialEq, Eq, Serialize, Deserialize, thiserror::Error\)\] "
                     r"#\[non_exhaustive\] pub enum SanghaError \{)")
        if "#[serde" in lib_text("error"):
            raise ValueError("validate: error.rs has a #[serde] attribute")
        variant = ins[0].split(".", 1)[1]
        one("error", r"\] (" + variant + r")\(String\),")
        doc = json.dumps({variant: tok_s(ins[1])}, ensure_ascii=False, separators=(",", ":"))
        return [s_tok(doc)]
    return None


# ── rows ──

def f_tok(x):
    return f"f:{to_bits(x):016x}"


def tok_f(t):
    assert t.startswith("f:"), t
    return from_hex(t[2:])


def tok_i(t):
    assert t.startswith("i:"), t
    return int(t[2:])


def model(fn, ins, consts):
    """The outputs (wire tokens) the row's function gives for its inputs."""
    if fn == "const":
        path = ins[0][2:]
        ty, expr = consts[path]
        return const_tokens(ty, eval_rust_expr(expr))
    if fn == "literal":
        return flat_tokens(literal_value(ins[0][2:]))
    err_rows = error_model(fn, ins)
    if err_rows is not None:
        return err_rows
    json_rows = json_model(fn, ins)
    if json_rows is not None:
        return json_rows
    sort_rows = sort_model(fn, ins)
    if sort_rows is not None:
        return sort_rows
    population_rows = population_model(fn, ins)
    if population_rows is not None:
        return population_rows
    ig_rows = influence_group_model(fn, ins)
    if ig_rows is not None:
        return ig_rows
    oi_rows = opinion_inequality_model(fn, ins)
    if oi_rows is not None:
        return oi_rows
    gt_rows = game_theory_model(fn, ins)
    if gt_rows is not None:
        return gt_rows
    net_rows = network_model(fn, ins)
    if net_rows is not None:
        return net_rows
    col_rows = collective_model(fn, ins)
    if col_rows is not None:
        return col_rows
    coord_rows = coordination_model(fn, ins)
    if coord_rows is not None:
        return coord_rows
    coal_rows = coalition_model(fn, ins)
    if coal_rows is not None:
        return coal_rows
    trust_rows = trust_model(fn, ins)
    if trust_rows is not None:
        return trust_rows
    cont_rows = contagion_model(fn, ins)
    if cont_rows is not None:
        return cont_rows
    if fn == "Lcg::next_u64":
        seed, n = tok_i(ins[0]), tok_i(ins[1])
        return [f"v:{n}"] + [f"i:{as_i64(w)}" for w in lcg_words(seed, n)]
    if fn == "Lcg::next_f64":
        seed, n = tok_i(ins[0]), tok_i(ins[1])
        return [f"v:{n}"] + [f_tok((w >> 11) * 2.0 ** -53) for w in lcg_words(seed, n)]
    if fn == "Lcg::next_index":
        seed, mod, n = tok_i(ins[0]), tok_i(ins[1]), tok_i(ins[2])
        return [f"v:{n}"] + [f"i:{(w >> 33) % mod}" for w in lcg_words(seed, n)]
    if fn == "lcg::fnv1a_digest":
        return [f"i:{as_i64(fnv1a(tok_i(ins[0]), tok_i(ins[1])))}"]
    unary = {"f64::exp": MP.exp, "f64::ln": MP.log, "f64::exp_m1": MP.expm1, "f64::ln_1p": MP.log1p,
             "f64::sqrt": r_sqrt, "f64::abs": abs}
    if fn in unary:
        return [f_tok(unary[fn](tok_f(ins[0])))]
    if fn == "f64::powi":
        return [f_tok(MP.pow(tok_f(ins[0]), float(tok_i(ins[1]))))]
    binary = {"f64::max": r_max, "f64::min": r_min, "f64::midpoint": r_midpoint}
    if fn in binary:
        return [f_tok(binary[fn](tok_f(ins[0]), tok_f(ins[1])))]
    if fn == "f64::total_cmp":
        return [f"i:{r_total_cmp(tok_f(ins[0]), tok_f(ins[1]))}"]
    if fn == "f64::clamp":
        return [f_tok(r_clamp(tok_f(ins[0]), tok_f(ins[1]), tok_f(ins[2])))]
    if fn == "iter::sum":
        n = int(ins[0][2:])
        return [f_tok(r_sum([tok_f(t) for t in ins[1:1 + n]]))]
    if fn == "math::clamp01":
        one("math", r"fn clamp01\(x: f64\) -> f64 \{ (x\.max\(0\.0\)\.min\(1\.0\)) \}")
        return [f_tok(r_min(r_max(tok_f(ins[0]), 0.0), 1.0))]
    if fn == "math::mean":
        one("math", r"(if sum\.is_finite\(\) \{ sum / n \} else \{ values\.iter\(\)\.map\(\|&x\| x / n\)\.sum\(\) \})")
        xs = [tok_f(t) for t in ins[1:1 + int(ins[0][2:])]]
        count = float(len(xs))
        plain = r_sum(xs)
        if plain - plain == 0.0:                     # finite: inf - inf and NaN - NaN are NaN
            return [f_tok(plain / count)]
        return [f_tok(r_sum([x / count for x in xs]))]
    return None


def same_token(a, b):
    if a == b:
        return True
    if a.startswith("f:") and b.startswith("f:"):
        return is_nan(from_hex(a[2:])) and is_nan(from_hex(b[2:]))
    return False


def check_module(name, consts):
    path = GOLDEN / f"{name}.tsv"
    lines = path.read_text().split("\n")
    if lines[-1] != "":
        return 1, 0, [f"{name}: no final newline"]
    lines = lines[:-1]
    head, rows = lines[:5], lines[5:]
    errs = []
    # The header records the MPFR that wrote the file; any 4.x rounds correctly, so only the form is checked.
    ref = re.fullmatch(r"# reference: binary64 with correctly rounded primitives \(MPFR 4\.\d+\.\d+\); "
                       r"functional spec: sangha 1\.1\.0 \(rust-old/\), read as text\. "
                       r"Generated by scripts/oracle; do not edit\.", head[1])
    if head[0] != f"# sangha golden corpus, format 1: {name}" or not ref or not head[2].startswith("# regenerate: ") \
            or not head[3].startswith("# columns: "):
        errs.append(f"{name}: unexpected header")
    if head[4] != f"# rows: {len(rows)}":
        errs.append(f"{name}: header says {head[4]!r}, file has {len(rows)} rows")
    bad = 0
    const_seen = set()
    const_rows = []
    for k, row in enumerate(rows, start=6):
        cols = row.split("\t")
        if len(cols) != 5 or cols[1] not in ("A", "B", "C", "D", "T"):
            errs.append(f"{name}:{k}: malformed row")
            bad += 1
            continue
        fn, cls, ins, outs = cols[0], cols[1], cols[2].split(), cols[3].split()
        ins = [] if ins == ["-"] else ins
        outs = [] if outs == ["-"] else outs
        if fn == "const":
            const_seen.add(ins[0][2:])
        if fn in ("const", "literal"):
            const_rows.append((ins[0][2:], outs))
        want = model(fn, ins, consts)
        if want is None:
            errs.append(f"{name}:{k}: no model for {fn}")
            bad += 1
        elif len(want) != len(outs) or not all(same_token(a, b) for a, b in zip(want, outs)):
            bad += 1
            if bad <= 5:
                errs.append(f"{name}:{k}: {fn} {cols[2]}: golden {cols[3][:120]} model {' '.join(want)[:120]}")
    if name == "constants":
        if const_seen != set(consts):
            errs.append(f"constants: rows cover {sorted(const_seen)}, the source has {sorted(consts)}")
        # Every exponent-notation literal of the source is a pinned literal row's value.
        pinned = sorted(to_bits(tok_f(o[0])) for k, o in const_rows if k not in consts and o[0].startswith("f:"))
        for module, lits in exponent_literals_in_source().items():
            for lit in lits:
                if to_bits(rust_float(lit)) not in pinned:
                    errs.append(f"constants: {module}.rs's literal {lit} has no literal row")
        errs.extend(check_constants_file(const_rows))
    return bad + (len(errs) if bad == 0 else 0), len(rows), errs


def table_literal_words(text, name):
    """(words, bytes held, bytes its comment declares) of `const name = "\\xHH…";   #skip-lint` (2.0.2, kimiya
    2.0.2's form): every byte an uppercase `\\xHH` escape, little-endian 64-bit words, under its `# N bytes: …`
    comment line; or None when the table is not in that form."""
    m = re.search(r"^# ([\d,]+) bytes: [\d,]+ little-endian 64-bit words, word n = load64\(" + name + r" \+ 8·n\)\.\n"
                  r"const " + name + r' = "((?:\\x[0-9A-F]{2})*)";   #skip-lint$', text, re.M)
    if m is None:
        return None
    data = bytes(int(h, 16) for h in re.findall(r"\\x([0-9A-F]{2})", m.group(2)))
    words = [int.from_bytes(data[k:k + 8], "little") for k in range(0, len(data) - 7, 8)]
    return words, len(data), int(m.group(1).replace(",", ""))


def check_collective_data():
    """src/collective_data.cyr's log-factorials, recomputed: word k must be the bits of 1.1.0's `ln_fact[k]`, the
    running sum of MPFR's ln i from +0 (itertools.accumulate), for every k the table holds."""
    text = (ROOT / "src" / "collective_data.cyr").read_text()
    m = table_literal_words(text, "_SNG_JURY_LN_FACT")
    n = re.search(r"const _SNG_JURY_LN_FACT_LEN = (\d+);", text)
    if m is None or n is None:
        return ["src/collective_data.cyr: no _SNG_JURY_LN_FACT table literal or length"]
    words, nbytes, said = m
    size = int(n.group(1))
    errs = []
    if nbytes != 8 * size or said != nbytes or size < 2:
        errs.append(f"src/collective_data.cyr: {nbytes} bytes ({said} declared) for a length of {size}")
    want = list(itertools.accumulate((MP.log(float(i)) for i in range(1, size)), initial=0.0))
    for k, (w, x) in enumerate(zip(words, want)):
        if w != to_bits(x) % TWO64:
            errs.append(f"src/collective_data.cyr: word {k} is {w:016X}, the running sum gives {to_bits(x):016X}")
    return errs


def check_table_file(path, name, f):
    """A generated table, recomputed: the `const name = "\\xHH…"` literal in src/<path> must hold f(n)'s bits for
    n = 0 … len − 1, with `const name_LEN = len`."""
    text = (ROOT / "src" / path).read_text()
    m = table_literal_words(text, name)
    n = re.search(r"const " + name + r"_LEN = (\d+);", text)
    if m is None or n is None:
        return [f"src/{path}: no {name} table literal or length"]
    words, nbytes, said = m
    size = int(n.group(1))
    errs = []
    if nbytes != 8 * size or said != nbytes or size < 2:
        errs.append(f"src/{path}: {nbytes} bytes ({said} declared) for a length of {size}")
    for k, w in enumerate(words):
        want = to_bits(f(k)) % TWO64
        if w != want:
            errs.append(f"src/{path}: word {k} is {w:016X}, MPFR gives {want:016X}")
    return errs


def main():
    corrections = sorted(p.name for p in GOLDEN.glob("*.cr.tsv"))
    if corrections:
        print(f"validate: correction files exist ({', '.join(corrections)}): ADR-004 has the accurate value as the"
              " reference, so no golden row is ever corrected after the fact")
        return 1
    consts, count = source_consts()
    if len(consts) != count:
        print(f"validate: {count} const items, {len(consts)} distinct paths")
        return 1
    names = [ln.strip() for ln in (GOLDEN / "modules.txt").read_text().split("\n")
             if ln.strip() and not ln.startswith("#")]
    total_bad = 0
    total_rows = 0
    for name in names:
        bad, n, errs = check_module(name, consts)
        total_bad += bad
        total_rows += n
        for e in errs:
            print("validate: " + e)
        print(f"validate: {name}: {n} rows, {'all agree' if not bad else f'{bad} disagree'}")
    data_errs = check_collective_data()
    for e in data_errs:
        print("validate: " + e)
    print(f"validate: src/collective_data.cyr: {'every word agrees' if not data_errs else 'FAILED'}")
    total_bad += len(data_errs)
    # 2.0.1: the small-n tables, each word the correctly rounded value of its exact argument (`float(n) * -0.5` is
    # exact); MP.log(0.0) is −inf.
    for path, name, f in (("influence_data.cyr", "_SNG_EXP_HALF_N", lambda k: MP.exp(float(k) * -0.5)),
                          ("group_data.cyr", "_SNG_LN_N", lambda k: MP.log(float(k)))):
        errs = check_table_file(path, name, f)
        for e in errs:
            print("validate: " + e)
        print(f"validate: src/{path}: {'every word agrees' if not errs else 'FAILED'}")
        total_bad += len(errs)
    print(f"validate: {len(names)} modules, {total_rows} rows, {'all agree' if not total_bad else 'FAILED'}"
          f" (MPFR {MP.version})")
    return 1 if total_bad else 0


if __name__ == "__main__":
    sys.exit(main())
