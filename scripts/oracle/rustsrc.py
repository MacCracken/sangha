"""sangha 1.1.0's source (rust-old/src), read as text: the generator's reader.

The functional spec is read, never compiled or run (ADR-004). This module gives gen.py the library part of each
source file (everything before its `#[cfg(test)]` module), with comments removed, and every `const` item with its
value evaluated in binary64 as rustc's constant evaluation would. validate.py has its own reader, written separately.

The constant evaluator covers exactly the forms sangha 1.1.0 uses (integer and float literals, `usize::MAX`, the
f64 infinities, `as f64`, `<<`, `/`, arrays and tuples) by recursive descent with Rust's precedence (`as` above
`* /`, above `+ -`, above `<<`). Anything else stops the generator, so a new form is reviewed, not guessed.
"""
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC = ROOT / "rust-old" / "src"
M64 = (1 << 64) - 1


def set_root(root):
    """Read the spec under `root` (gen.py's argument) rather than beside this file."""
    global ROOT, SRC
    ROOT = pathlib.Path(root).resolve()
    SRC = ROOT / "rust-old" / "src"


def modules():
    """The library's source files, by module name, in name order."""
    return sorted(p.stem for p in SRC.glob("*.rs"))


def text(module):
    return (SRC / f"{module}.rs").read_text()


def library_part(src):
    """Everything before the first column-0 `#[cfg(test)]`."""
    m = re.search(r"^#\[cfg\(test\)\]", src, re.M)
    return src[:m.start()] if m else src


def strip_comments(src):
    """Remove `//` and `/* */` comments, leaving string and char literals intact (line structure kept)."""
    out = []
    k = 0
    n = len(src)
    while k < n:
        c = src[k]
        if src.startswith("//", k):
            while k < n and src[k] != "\n":
                k += 1
        elif src.startswith("/*", k):
            depth = 0
            while k < n:
                if src.startswith("/*", k):
                    depth += 1
                    k += 2
                elif src.startswith("*/", k):
                    depth -= 1
                    k += 2
                    if depth == 0:
                        break
                else:
                    if src[k] == "\n":
                        out.append("\n")
                    k += 1
        elif c == '"':
            j = k + 1
            while j < n and src[j] != '"':
                j += 2 if src[j] == "\\" else 1
            out.append(src[k:j + 1])
            k = j + 1
        elif c == "'" and k + 2 < n and (src[k + 2] == "'" or (src[k + 1] == "\\" and k + 3 < n and src[k + 3] == "'")):
            j = src.index("'", k + 2 if src[k + 1] != "\\" else k + 3)
            out.append(src[k:j + 1])
            k = j + 1
        else:
            out.append(c)
            k += 1
    return "".join(out)


def library(module):
    return strip_comments(library_part(text(module)))


CONST_RE = re.compile(r"^(?P<indent>[ \t]*)(?:pub(?:\([a-z]+\))? )?const (?P<name>[A-Z][A-Z0-9_]*): (?P<ty>[^=]+?) = "
                      r"(?P<expr>[^;]+);", re.M)
FN_RE = re.compile(r"^(?P<indent>[ \t]*)(?:pub(?:\([a-z]+\))? )?(?:const )?fn (?P<name>\w+)", re.M)


def const_items(module):
    """Every `const NAME: T = EXPR;` in the library part: (path, type, expression text). A const inside a fn body
    is named `<module>::<fn>::<NAME>`; a top-level one `<module>::<NAME>`."""
    src = library(module)
    fns = [(m.start(), len(m.group("indent")), m.group("name")) for m in FN_RE.finditer(src)]
    items = []
    for m in CONST_RE.finditer(src):
        indent = len(m.group("indent"))
        path = f"{module}::{m.group('name')}"
        if indent:
            outer = [f for f in fns if f[0] < m.start() and f[1] < indent]
            if not outer:
                raise SystemExit(f"rustsrc: {module}: indented const {m.group('name')} outside a fn")
            path = f"{module}::{outer[-1][2]}::{m.group('name')}"
        items.append((path, m.group("ty").strip(), " ".join(m.group("expr").split())))
    return items


def const_count(module):
    """How many `const <UPPER>:` items the text has, counted independently of CONST_RE (the completeness proof)."""
    return len(re.findall(r"\bconst [A-Z][A-Z0-9_]*:", library(module)))


# ── the constant evaluator ──

TOKEN_RE = re.compile(r"\s*(?:(?P<num>\d[\d_]*(?:\.\d[\d_]*)?(?:[eE][+-]?\d+)?"
                      r"(?:_?(?:u8|u16|u32|u64|usize|i32|i64|f64))?)"
                      r"|(?P<path>[A-Za-z_]\w*(?:::\w+)*)|(?P<op><<|[-+*/(),\[\];]))")
PATHS = {
    "usize::MAX": M64,
    "u64::MAX": M64,
    "f64::INFINITY": float("inf"),
    "f64::NEG_INFINITY": float("-inf"),
    "f64::MAX": 1.7976931348623157e308,
    "f64::MIN_POSITIVE": 2.2250738585072014e-308,
    "f64::EPSILON": 2.220446049250313e-16,
}


def _tokens(expr):
    toks = []
    k = 0
    while k < len(expr):
        m = TOKEN_RE.match(expr, k)
        if not m or m.end() == k:
            if expr[k:].strip() == "":
                break
            raise SystemExit(f"rustsrc: cannot read constant expression {expr!r} at {expr[k:]!r}")
        toks.append(m.group(m.lastgroup))
        k = m.end()
    return toks


def _number(t):
    t = t.replace("_", "")
    suffix = re.search(r"(u8|u16|u32|u64|usize|i32|i64|f64)$", t)
    if suffix:
        t = t[:suffix.start()]
        if suffix.group(1) == "f64":
            return float(t)
    if "." in t or "e" in t or "E" in t:
        return float(t)
    return int(t)


class _Parser:
    def __init__(self, toks):
        self.toks = toks
        self.k = 0

    def peek(self):
        return self.toks[self.k] if self.k < len(self.toks) else None

    def take(self, want=None):
        t = self.peek()
        if want is not None and t != want:
            raise SystemExit(f"rustsrc: expected {want!r}, got {t!r} in {' '.join(self.toks)}")
        self.k += 1
        return t

    def expr(self):  # `<<` binds loosest of the operators used
        v = self.sum()
        while self.peek() == "<<":
            self.take()
            r = self.sum()
            v = (v << r) & M64
        return v

    def sum(self):
        v = self.prod()
        while self.peek() in ("+", "-"):
            op = self.take()
            r = self.prod()
            v = v + r if op == "+" else v - r
        return v

    def prod(self):
        v = self.cast()
        while self.peek() in ("*", "/"):
            op = self.take()
            r = self.cast()
            if op == "*":
                v = v * r
            elif isinstance(v, int) and isinstance(r, int):
                v = v // r
            else:
                v = v / r
        return v

    def cast(self):
        v = self.unary()
        while self.peek() == "as":
            self.take()
            ty = self.take()
            v = float(v) if ty == "f64" else int(v)
        return v

    def unary(self):
        if self.peek() == "-":
            self.take()
            return -self.unary()
        return self.primary()

    def primary(self):
        t = self.take()
        if t == "(":
            vals = [self.expr()]
            while self.peek() == ",":
                self.take()
                vals.append(self.expr())
            self.take(")")
            return vals[0] if len(vals) == 1 else tuple(vals)
        if t == "[":
            vals = [self.expr()]
            while self.peek() == ",":
                self.take()
                vals.append(self.expr())
            self.take("]")
            return list(vals)
        if t and t[0].isdigit():
            return _number(t)
        if t in PATHS:
            return PATHS[t]
        raise SystemExit(f"rustsrc: unknown constant term {t!r} in {' '.join(self.toks)}")


def eval_const(ty, expr):
    """The value of a constant of type `ty`: an int, a float, or a list/tuple of them, typed by `ty`."""
    p = _Parser(_tokens(expr))
    v = p.expr()
    if p.peek() is not None:
        raise SystemExit(f"rustsrc: trailing tokens in {expr!r}")
    return _typed(ty.replace(" ", ""), v)


def _typed(ty, v):
    if ty == "f64":
        return float(v)
    if ty in ("usize", "u64", "u32", "i32", "i64"):
        if not isinstance(v, int):
            raise SystemExit(f"rustsrc: {v!r} is not an integer {ty}")
        return v
    m = re.fullmatch(r"\[(\w+);(\d+)\]", ty)
    if m:
        if not isinstance(v, list) or len(v) != int(m.group(2)):
            raise SystemExit(f"rustsrc: {v!r} does not fit {ty}")
        return [_typed(m.group(1), x) for x in v]
    m = re.fullmatch(r"\((.*)\)", ty)
    if m:
        parts = m.group(1).split(",")
        if not isinstance(v, tuple) or len(v) != len(parts):
            raise SystemExit(f"rustsrc: {v!r} does not fit {ty}")
        return tuple(_typed(t, x) for t, x in zip(parts, v))
    raise SystemExit(f"rustsrc: no constant type {ty}")


# ── pinned literals ──

STRING_RE = re.compile(r'"(?:\\.|[^"\\])*"')
EXP_FLOAT_RE = re.compile(r"(?<![\w.])\d[\d_]*(?:\.\d[\d_]*)?[eE][+-]?\d+(?:_?f64)?\b")


def require(module, snippet):
    """Stop unless `snippet` occurs exactly once in the module's library text (comments removed, whitespace runs
    collapsed). Returns the snippet as compared."""
    flat = " ".join(library(module).split())
    want = " ".join(snippet.split())
    if flat.count(want) != 1:
        raise SystemExit(f"rustsrc: {module}.rs: the pinned snippet {snippet!r} occurs {flat.count(want)} times")
    return want


def pinned(module, snippet, literal):
    """The value of `literal` inside `snippet`, which must occur exactly once in the module's library text, with
    `literal` exactly once inside it."""
    want = require(module, snippet)
    if want.count(literal) != 1:
        raise SystemExit(f"rustsrc: {literal!r} is not exactly once in {snippet!r}")
    return _number(literal)


def exponent_literals(module):
    """Every float literal written with an exponent in the module's library code (outside strings and `const`
    items): the forms the Cyrius lexer can't read, each of which must be pinned (the completeness proof)."""
    code = STRING_RE.sub('""', library(module))
    code = CONST_RE.sub("", code)
    return EXP_FLOAT_RE.findall(code)


def doc_paragraph(module, item_re):
    """The first paragraph of the `///` doc comment above the first line matching `item_re`, or []."""
    lines = text(module).split("\n")
    at = next((k for k, line in enumerate(lines) if re.search(item_re, line)), None)
    if at is None:
        raise SystemExit(f"rustsrc: {module}.rs: no line matches {item_re!r}")
    docs = []
    k = at
    while k > 0:
        k -= 1
        s = lines[k].strip()
        if s.startswith("#["):
            continue
        if not s.startswith("///"):
            break
        docs.append(s[3:].strip())
    docs.reverse()
    para = []
    for d in docs:
        if not d:
            break
        para.append(d)
    return para
