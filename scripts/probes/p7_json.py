#!/usr/bin/env python3
"""The reference for probe 7 (port plan §4 step 9, P7, ADR-007): sangha's serde shapes as serde_json 1.0.154 writes
them, and numbers read back.

    python3 -I -B scripts/probes/p7_json.py > build/probes/p7_json.ref

Writes two data files for scripts/probes/p7_json.cyr, under build/probes/ (gitignored):
- `p7_docs.tsv`, `type <TAB> case <TAB> leaves <TAB> json`. `leaves` is the value as serde's derive walks it, space
  separated: `{` `}` a struct or map, `[` `]` a sequence, tuple or array, `k:<name>` a field's key, `f:<16 hex>` an
  f64's bits, `u:<n>` an unsigned integer, `n` None, `e:<Variant>` a unit enum variant, `s:<hex>` a string's UTF-8
  bytes. `json` is the document serde_json writes for it.
- `p7_floats.tsv`, `case <TAB> text <TAB> bits`: number texts and their correctly rounded doubles (Python's `float`).
Prints the "= " lines the probe must reproduce: each type's documents written identically and read back exactly,
and each number text's bits.

Every type is read from rust-old/src (the functional spec, as text): each `pub struct`'s fields in order, each unit
`pub enum`'s variants, and `SanghaError`'s newtype variants. serde's rules: a struct is an object in field order; a
newtype struct (`Opinion`) is its inner value; a unit variant is its name as a string; an externally tagged newtype
variant (`SanghaError::InvalidNetwork(msg)`) is `{"InvalidNetwork":"msg"}`; tuples and fixed arrays are arrays;
`None` is `null`. serde_json's f64 is zmij's shortest digits (ties to even, as Python's `repr`): positional while the
decimal exponent of the first digit is in -5..=15, with `.0` on an integer; else `d.ddde±k`; `null` for NaN and ±inf.
Its strings escape `"`, `\\`, `\\b \\f \\n \\r \\t` and other controls as `\\u00xx`, as Python's json.dumps does with
ensure_ascii off. The f64 model is rasayan's (its scripts/oracle/validate.py, checked there on 20,120 rows).
"""
import json
import math
import pathlib
import re
import struct

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "build" / "probes"
M64 = (1 << 64) - 1


def bits(x):
    return struct.unpack("<Q", struct.pack("<d", x))[0]


def from_bits(w):
    return struct.unpack("<d", struct.pack("<Q", w & M64))[0]


# ── serde_json's f64 text (rasayan's validate.json_f64) ──

def shortest(x):
    r = repr(abs(x))
    m, _, e = r.partition("e")
    e = int(e) if e else 0
    ip, _, fp = m.partition(".")
    if fp == "0":
        fp = ""
    digits = (ip + fp).lstrip("0")
    k = e + len(ip.lstrip("0") or "") - 1 if ip.lstrip("0") else e - (len(fp) - len(fp.lstrip("0"))) - 1
    return digits.rstrip("0") or "0", k


def positional(d, k):
    if k >= len(d) - 1:
        return d + "0" * (k - len(d) + 1) + ".0"
    if k >= 0:
        return d[: k + 1] + "." + d[k + 1:]
    return "0." + "0" * (-k - 1) + d


def json_f64(x):
    if math.isnan(x) or math.isinf(x):
        return "null"
    sign = "-" if math.copysign(1.0, x) < 0 else ""
    if x == 0:
        return sign + "0.0"
    d, k = shortest(x)
    if -5 <= k <= 15:
        return sign + positional(d, k)
    mant = d[0] + ("." + d[1:] if len(d) > 1 else "")
    return f"{sign}{mant}e{'+' if k > 0 else '-'}{abs(k)}"


# ── the spec's types, read as text ──

def library(module):
    src = (ROOT / "rust-old" / "src" / f"{module}.rs").read_text()
    cut = src.find("\n#[cfg(test)]")
    src = src[:cut] if cut >= 0 else src
    return re.sub(r"//[^\n]*", "", src)


def split_top(text):
    """Split at commas outside <>, (), []."""
    out, depth, cur = [], 0, ""
    for c in text:
        if c in "<([":
            depth += 1
        elif c in ">)]":
            depth -= 1
        if c == "," and depth == 0:
            out.append(cur.strip())
            cur = ""
        else:
            cur += c
    if cur.strip():
        out.append(cur.strip())
    return out


def spec_types():
    """{name: ('struct', [(field, type)]) | ('newtype', type) | ('enum', [variant]) | ('error', [variant])}."""
    types = {}
    for path in sorted((ROOT / "rust-old" / "src").glob("*.rs")):
        src = library(path.stem)
        for m in re.finditer(r"pub struct (\w+)\s*\{(.*?)\n\}", src, re.S):
            body = re.sub(r"#\[[^\]]*\]", "", m.group(2))
            fields = []
            for item in split_top(body):
                fm = re.fullmatch(r"pub (\w+)\s*:\s*(.+)", item.strip(), re.S)
                if fm:
                    fields.append((fm.group(1), " ".join(fm.group(2).split())))
            types[m.group(1)] = ("struct", fields)
        for m in re.finditer(r"pub struct (\w+)\(pub ([^)]+)\);", src):
            types[m.group(1)] = ("newtype", m.group(2).strip())
        for m in re.finditer(r"pub enum (\w+)\s*\{(.*?)\n\}", src, re.S):
            body = re.sub(r"#\[[^\]]*\]", "", m.group(2))
            variants = [v.strip() for v in split_top(body) if v.strip()]
            if all(re.fullmatch(r"\w+", v) for v in variants):
                types[m.group(1)] = ("enum", variants)
            elif all(re.fullmatch(r"\w+\(String\)", v) for v in variants):
                types[m.group(1)] = ("error", [v.split("(")[0] for v in variants])
            else:
                raise SystemExit(f"p7_json: enum {m.group(1)} has a shape this probe doesn't model: {variants}")
    return types


def parse_type(t):
    t = t.strip()
    if t in ("f64", "usize", "String"):
        return (t,)
    m = re.fullmatch(r"Option<(.+)>", t)
    if m:
        return ("opt", parse_type(m.group(1)))
    m = re.fullmatch(r"Vec<(.+)>", t)
    if m:
        return ("vec", parse_type(m.group(1)))
    m = re.fullmatch(r"\[(.+);\s*(\d+)\]", t)
    if m:
        return ("arr", parse_type(m.group(1)), int(m.group(2)))
    m = re.fullmatch(r"\((.+)\)", t)
    if m:
        return ("tup", [parse_type(x) for x in split_top(m.group(1))])
    if re.fullmatch(r"[A-Z]\w*", t):
        return ("named", t)
    raise SystemExit(f"p7_json: type {t!r} unmodelled")


# ── values ──

class Lcg:
    def __init__(self, seed):
        self.s = seed & M64

    def next(self):
        self.s = (self.s * 6364136223846793005 + 1442695040888963407) & M64
        return self.s

    def below(self, n):
        return (self.next() >> 33) % n


SPECIAL_F64 = [0.0, -0.0, 1.0, -1.0, 0.5, 0.1, 0.2, 0.3, 1e-5, 9.999999999999999e-6, 1e15, 1e16, 9007199254740993.0,
               1.5e-7, 2.0 ** -25, 5e-324, -5e-324, 2.2250738585072014e-308, 2.225073858507201e-308,
               1.7976931348623157e308, -1.7976931348623157e308, 123456.789, 0.000123, 100.0, 1e21, 1e22, 1e23,
               math.inf, -math.inf, math.nan, 1e-7, 3.0, 5.0]
STRINGS = ["", "node index 9 out of bounds for 3 nodes", "x must be finite, got NaN", 'quote " and backslash \\',
           "tab\tnewline\ncr\rback\bform\f", "nul \x00 bell \x07 esc \x1b unit \x1f", "del \x7f", "ünïcödé — ✓ 中文 😀",
           "/ slash", "bids[3] must be finite, got inf"]
USIZE = [0, 1, 2, 3, 5, 15, 50, 150, 1000, 1 << 32, (1 << 53) + 1, (1 << 63) - 1]


def gen(t, types, r):
    """(leaves, json) of a value of parsed type t."""
    kind = t[0]
    if kind == "f64":
        pick = r.below(4)
        if pick == 0:
            x = from_bits(r.next())
        elif pick == 1:
            x = (r.below(2000000) - 1000000) / 1000.0
        else:
            x = SPECIAL_F64[r.below(len(SPECIAL_F64))]
        return [f"f:{bits(x):016x}"], json_f64(x)
    if kind == "usize":
        v = USIZE[r.below(len(USIZE))] if r.below(2) else r.next() >> 1
        return [f"u:{v}"], str(v)
    if kind == "String":
        s = STRINGS[r.below(len(STRINGS))]
        return [f"s:{s.encode('utf-8').hex()}"], json.dumps(s, ensure_ascii=False)
    if kind == "opt":
        if r.below(3) == 0:
            return ["n"], "null"
        return gen(t[1], types, r)
    if kind in ("vec", "arr", "tup"):
        if kind == "vec":
            items = [t[1]] * r.below(6)
        elif kind == "arr":
            items = [t[1]] * t[2]
        else:
            items = t[1]
        leaves, parts = ["["], []
        for it in items:
            lv, js = gen(it, types, r)
            leaves += lv
            parts.append(js)
        return leaves + ["]"], "[" + ",".join(parts) + "]"
    if kind == "named":
        return gen_named(t[1], types, r)
    raise SystemExit(f"p7_json: no generator for {t}")


def gen_named(name, types, r):
    shape = types[name]
    if shape[0] == "struct":
        leaves, parts = ["{"], []
        for field, ty in shape[1]:
            lv, js = gen(parse_type(ty), types, r)
            leaves += [f"k:{field}"] + lv
            parts.append(f'"{field}":{js}')
        return leaves + ["}"], "{" + ",".join(parts) + "}"
    if shape[0] == "newtype":
        return gen(parse_type(shape[1]), types, r)
    if shape[0] == "enum":
        v = shape[1][r.below(len(shape[1]))]
        return [f"e:{v}"], f'"{v}"'
    v = shape[1][r.below(len(shape[1]))]
    s = STRINGS[r.below(len(STRINGS))]
    return ["{", f"k:{v}", f"s:{s.encode('utf-8').hex()}", "}"], "{" + f'"{v}":' + json.dumps(s, ensure_ascii=False) + "}"


FLOAT_TEXTS = ["0", "-0", "0.0", "-0.0", "1", "1.0", "0.1", "1e-7", "1E-7", "1.5e-7", "1e+16", "1E16", "1e16",
               "100.0", "0.00001", "1e-5", "9007199254740993", "9007199254740993.0", "5e-324", "4.9406564584124654e-324",
               "2.4703282292062327e-324", "2.4703282292062328e-324", "2.2250738585072011e-308",
               "2.2250738585072012e-308", "2.2250738585072014e-308", "1.7976931348623157e308",
               "1.7976931348623158e308", "1.7976931348623159e308", "1e308", "123456789012345678901234567890",
               "0.30000000000000004", "0.3000000000000000444089209850062616169452667236328125",
               "3.141592653589793238462643383279502884197169399375105820974944", "1e0", "1.0e0", "12e-1",
               "0.000000000000000000000000000000000000000000001", "1234567.8901234567e-3", "1e-300", "1e-320",
               "-1.5e-7", "2.5", "1e1000000", "1e-1000000"]


def float_lines():
    out, rows = [], []
    for k, text in enumerate(FLOAT_TEXTS):
        w = bits(float(text))
        rows.append(f"{k}\t{text}\t{w:016x}")
        out.append(f"= float {k} {w:016x}")
    return out, rows


def main():
    types = spec_types()
    order = sorted(types)
    lines, docs = [], []
    for name in order:
        r = Lcg(sum(map(ord, name)) * 7919)
        count = 40
        for case in range(count):
            leaves, js = gen_named(name, types, r)
            docs.append(f"{name}\t{case}\t{' '.join(leaves)}\t{js}")
        lines.append(f"= write {name} {count} identical")
        lines.append(f"= read {name} {count} exact")
    flines, frows = float_lines()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "p7_docs.tsv").write_text("\n".join(docs) + "\n", encoding="utf-8")
    (OUT / "p7_floats.tsv").write_text("\n".join(frows) + "\n", encoding="utf-8")
    print("\n".join(lines + flines))


if __name__ == "__main__":
    assert json_f64(1e16) == "1e+16" and json_f64(1e15) == "1000000000000000.0" and json_f64(1e-5) == "0.00001"
    assert json_f64(1.5e-7) == "1.5e-7" and json_f64(-0.0) == "-0.0" and json_f64(100.0) == "100.0"
    main()
