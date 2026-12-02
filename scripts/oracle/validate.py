#!/usr/bin/env python3
"""An independent model of every golden row (ADR-004: two readings of the spec must agree).

    python3 -I -B scripts/oracle/validate.py .

For each module in tests/golden/modules.txt this re-reads the file, checks its header and row count, and recomputes
every row's outputs from its inputs with models written separately from gen.py: its own token reader, its own reader
of rust-old/src (brace-depth scoping and Python's `ast` for constant expressions, where gen.py's rustsrc.py uses
indentation and recursive descent), its own MPFR binding (fresh variables per call, `mpfr_check_range` before
`mpfr_subnormalize`), and its own statements of Rust 1.100's f64 semantics and of the Lcg. The golden outputs must be
exactly the recomputed ones (a NaN matches any NaN, as in class A); every function must have a model; the constants
must cover every `const` item of the source. Exit 0 when every row agrees, 1 otherwise.
"""
import ast
import ctypes
import ctypes.util
import math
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
        want = model(fn, ins, consts)
        if want is None:
            errs.append(f"{name}:{k}: no model for {fn}")
            bad += 1
        elif len(want) != len(outs) or not all(same_token(a, b) for a, b in zip(want, outs)):
            bad += 1
            if bad <= 5:
                errs.append(f"{name}:{k}: {fn} {cols[2]}: golden {cols[3][:120]} model {' '.join(want)[:120]}")
    if name == "constants" and const_seen != set(consts):
        errs.append(f"constants: rows cover {sorted(const_seen)}, the source has {sorted(consts)}")
    return bad + (len(errs) if bad == 0 else 0), len(rows), errs


def main():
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
    print(f"validate: {len(names)} modules, {total_rows} rows, {'all agree' if not total_bad else 'FAILED'}"
          f" (MPFR {MP.version})")
    return 1 if total_bad else 0


if __name__ == "__main__":
    sys.exit(main())
