"""Vendor the correctly rounded exp, expm1, ln, pow and log1p into src/crmath.cyr and src/crmath_data.cyr (ADR-006,
port plan P4; ledger L1).

    python3 -I -B scripts/vendor_crmath.py           # write src/crmath.cyr and src/crmath_data.cyr from ../pramana
    python3 -I -B scripts/vendor_crmath.py --check   # exit 1 when either differs from what ../pramana's tag gives

The source is pramana's git tag VERSION (never its working tree): src/crmath.cyr and src/crmath_data.cyr (kimiya
2.0.2's two-phase Ziv routines, which pramana vendors with its own scripts/vendor_crmath.py) and src/crmath_ext.cyr
(pramana's log1p, written with kimiya's method; the only sibling log1p). After pramana's script: this copies the
dependency closure of ROOTS (functions with their doc comments, the compile-time constants and the tables they read),
in pramana's source order, crmath.cyr's functions before crmath_ext.cyr's. A `# ──` section preamble directly above an
item's doc comment (pramana's log1p analysis) travels with that item. The copy is mechanical; only names change:

    _pmn_km_cr_  → _sng_cr_      (so the five roots are `_sng_cr_exp`, `_sng_cr_expm1`, `_sng_cr_ln`, `_sng_cr_pow`
    _pmn_km_     → _sng_km_       and `_sng_cr_log1p`, with their `_fast` and `_acc` entry points)
    _PMN_KM_     → _SNG_KM_
    _pmn_        → _sng_
    _PMN_        → _SNG_

None of these lengthens a line. Since pramana 2.0.2 (kimiya 2.0.2) the tables are `const` string literals, one line
each (`const NAME = "\\xHH…";   #skip-lint`, word i at `load64(NAME + 8·i)`, read without `&`), and the scalars stay
`var`s, so the data file's consts are gathered with its vars. Each line is copied byte for byte with only its name
renamed (`_PMN_KM_` → `_SNG_KM_` keeps its length): the compiler stores identical literals once, so this copy shares
its bytes with pramana's, kimiya's and every other vendor's in a program, and none of it is static data. A line that
holds `#skip-lint` is exempt from the 120-column check, as lint exempts it. The script refuses a rename that would give two items one name, or an item a name
another file of src/ already defines. scripts/oracle/crmath_tables.py checks every vendored table against MPFR, and
scripts/oracle/cr_verify.py every function on every target.

Without ../pramana (CI checks out sangha alone), `--check` reports SKIP and exits 0. Stdlib only.
"""

import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHECK = "--check" in sys.argv[1:]
PRAMANA = os.path.join(os.path.dirname(ROOT), "pramana")
VERSION = "2.0.2"
SOURCES = ("src/crmath.cyr", "src/crmath_ext.cyr")
DATA = "src/crmath_data.cyr"
ROOTS = [f"{base}{suffix}" for base in ("_pmn_km_cr_exp", "_pmn_km_cr_expm1", "_pmn_km_cr_ln", "_pmn_km_cr_pow",
                                        "_pmn_cr_log1p") for suffix in ("", "_fast", "_acc")]
RENAMES = [(r"\b_pmn_km_cr_", "_sng_cr_"), (r"\b_pmn_km_", "_sng_km_"), (r"\b_PMN_KM_", "_SNG_KM_"),
           (r"\b_pmn_", "_sng_"), (r"\b_PMN_", "_SNG_")]
OUT_FNS = os.path.join(ROOT, "src", "crmath.cyr")
OUT_DATA = os.path.join(ROOT, "src", "crmath_data.cyr")
REF = re.compile(r"\b(_[pP][mM][nN]_\w+)\b")
L1 = ("# UPSTREAM(L1): ganita: addendum to 2026-11-09-correctly-rounded-exp-sin-cos-hypot (drafted in\n"
      "#   docs/development/issues/). Replace with ganita's correctly rounded tier once it has exp, expm1, ln, pow\n"
      "#   and log1p, and re-run every class-C row (0 ulp).")


def items(text, kind):
    """{name: (start, end)} of the top-level `fn`, `var` or `const` items of text, each from its doc comment (and a
    `# ──` section preamble one blank line above it) to its last line."""
    out = {}
    lines = text.split("\n")
    offs = [0]
    for ln in lines:
        offs.append(offs[-1] + len(ln) + 1)
    pat = re.compile({"fn": r"^fn (\w+)\(", "var": r"^var (\w+)", "const": r"^const (\w+)"}[kind])
    for i, ln in enumerate(lines):
        m = pat.match(ln)
        if not m:
            continue
        j = i
        while j > 0 and lines[j - 1].startswith("#"):
            j -= 1
        if j > 1 and lines[j - 1] == "" and lines[j - 2].startswith("#"):
            p = j - 2
            while p > 0 and lines[p - 1].startswith("#"):
                p -= 1
            if lines[p].startswith("# ──"):
                j = p
        k = i
        if kind == "fn":
            while lines[k] != "}":
                k += 1
        elif "{" in ln and "}" not in ln:
            while not lines[k].startswith("}"):
                k += 1
        out[m.group(1)] = (offs[j], offs[k + 1])
    return out


def rename(text):
    for pat, rep in RENAMES:
        text = re.sub(pat, rep, text)
    return text


def git_show(path):
    return subprocess.run(["git", "-C", PRAMANA, "show", f"{VERSION}:{path}"], capture_output=True, text=True,
                          check=True).stdout


def defined_elsewhere():
    """{name: file} of the items the rest of src/ defines (the vendored files excluded)."""
    out = {}
    for name in sorted(os.listdir(os.path.join(ROOT, "src"))):
        path = os.path.join(ROOT, "src", name)
        if not name.endswith(".cyr") or path in (OUT_FNS, OUT_DATA):
            continue
        with open(path, encoding="utf-8") as f:
            for m in re.finditer(r"^(?:fn|var|const|struct|enum) (\w+)", f.read(), re.M):
                out[m.group(1)] = name
    return out


def build():
    """(crmath.cyr text, crmath_data.cyr text, summary), or raises SystemExit with a message."""
    texts = {p: git_show(p) for p in SOURCES + (DATA,)}
    commit = subprocess.run(["git", "-C", PRAMANA, "rev-parse", "--short", VERSION], capture_output=True, text=True,
                            check=True).stdout.strip()
    fns, consts, dvars = {}, {}, {}
    for order, p in enumerate(SOURCES):
        for name, span in items(texts[p], "fn").items():
            fns[name] = (order, p, span)
        for name, span in items(texts[p], "const").items():
            consts[name] = (order, p, span)
    dtabs = items(texts[DATA], "const")     # the tables are consts since pramana 2.0.2, the scalars still vars
    for name, span in {**items(texts[DATA], "var"), **dtabs}.items():
        dvars[name] = (0, DATA, span)
    missing = [r for r in ROOTS if r not in fns]
    if missing:
        raise SystemExit(f"vendor_crmath: pramana {VERSION} has no {', '.join(missing)}")
    seen, need, cneed, stack = set(), set(), set(), list(ROOTS)
    while stack:
        name = stack.pop()
        if name in seen:
            continue
        seen.add(name)
        _, p, (a, b) = fns[name]
        body = texts[p][texts[p].index("fn " + name + "(", a):b]
        for ref in REF.findall(body):
            if ref in fns and ref not in seen:
                stack.append(ref)
            elif ref in dvars:
                need.add(ref)
            elif ref in consts:
                cneed.add(ref)
            elif ref not in fns:
                raise SystemExit(f"vendor_crmath: {name} reads {ref}, which pramana {VERSION} doesn't define")
    every = sorted(seen) + sorted(need) + sorted(cneed)
    new = {}
    for name in every:
        r = rename(name)
        if r in new:
            raise SystemExit(f"vendor_crmath: {name} and {new[r]} would both be {r}")
        new[r] = name
    clash = {r: f for r, f in defined_elsewhere().items() if r in new}
    if clash:
        raise SystemExit(f"vendor_crmath: already defined in src/: {clash}")

    def key(table, name):
        order, _, (a, _) = table[name]
        return (order, a)

    def text_of(table, names):
        return "".join(texts[table[n][1]][table[n][2][0]:table[n][2][1]] + "\n" for n in names)

    order_fns = sorted(seen, key=lambda n: key(fns, n))
    order_consts = sorted(cneed, key=lambda n: key(consts, n))
    order_vars = sorted(need, key=lambda n: key(dvars, n))
    ntabs = sum(1 for n in order_vars if n in dtabs)
    origin = f"pramana {VERSION} (tag {VERSION}, {commit})"
    fns_head = [
        "# crmath.cyr — the correctly rounded exp, expm1, ln, pow and log1p (ADR-006, port plan P4), vendored from",
        f"# {origin} src/crmath.cyr and src/crmath_ext.cyr.",
        "# GENERATED by scripts/vendor_crmath.py: do not edit. Regenerate: python3 -I -B scripts/vendor_crmath.py",
        "# (--check verifies both files against pramana's tag).",
        "#",
        "# exp, expm1, ln and pow are kimiya 2.0.2's, as pramana vendors them (from kimiya's src/mathx.cyr);",
        "# log1p is pramana's own, on kimiya's ln core and with kimiya's method. Each is two-phase (Ziv): a fast",
        "# path with a proven error bound and a rounding test, then a triple-double accurate path rounded once.",
        "# Each has three entry points: `_sng_cr_<f>(x)`; `_sng_cr_<f>_fast(x)` → (result, 1), or (0, 0) when its",
        "# rounding test fails; and `_sng_cr_<f>_acc(x)`, the accurate path alone. Renamed `_pmn_km_cr_` →",
        "# `_sng_cr_`, `_pmn_km_` → `_sng_km_`, `_PMN_KM_` → `_SNG_KM_`, `_pmn_` → `_sng_` and `_PMN_` → `_SNG_`;",
        "# nothing else changes, so the ADR, section and milestone numbers in the comments below are kimiya's and",
        f"# pramana's. {len(order_fns)} functions and {len(order_consts)} constant in all, the dependency closure of",
        "# the 15 entry points; their tables are src/crmath_data.cyr. src/math.cyr's `_sng_exp`, `_sng_exp_m1`,",
        "# `_sng_ln`, `_sng_ln_1p` and `_sng_powi` are 1.1.0's math.rs over them. scripts/oracle/cr_verify.py",
        "# checks every entry point against MPFR on every target. kimiya and pramana are GPL-3.0-only, as sangha is.",
        L1,
        "",
        "",
    ]
    data_head = [
        "# crmath_data.cyr — the tables of src/crmath.cyr's correctly rounded primitives (ADR-006), vendored from",
        f"# {origin} src/crmath_data.cyr (kimiya 2.0.2's src/mathx_data.cyr, generated from MPFR 4.2.2).",
        "# GENERATED by scripts/vendor_crmath.py: do not edit. Regenerate: python3 -I -B scripts/vendor_crmath.py",
        "#",
        f"# The {ntabs} tables and {len(order_vars) - ntabs} scalars src/crmath.cyr reads, renamed `_PMN_KM_` → "
        "`_SNG_KM_`; the comments",
        "# are kimiya's. Every value is an IEEE-754 binary64 bit pattern. Each table is a `const` string literal: its",
        "# little-endian 64-bit words, word i at `load64(T + 8·i)`, read without `&` (a const has no storage). Each",
        "# line is pramana's byte for byte, renamed only, so every copy of a table in a program shares one stored",
        "# copy of its bytes, and none is static data. scripts/oracle/crmath_tables.py recomputes each value from",
        "# MPFR and exact rationals and checks it bit for bit, with the properties the error analysis relies on.",
        L1,
        "",
        "",
    ]
    fns_text = "\n".join(fns_head) + rename(text_of(consts, order_consts) + text_of(fns, order_fns))
    data_text = "\n".join(data_head) + rename(text_of(dvars, order_vars))
    fns_text = fns_text.rstrip("\n") + "\n"
    data_text = data_text.rstrip("\n") + "\n"
    long = [n for t in (fns_text, data_text) for n, ln in enumerate(t.split("\n"), 1)
            if len(ln) > 120 and "#skip-lint" not in ln]
    if long:
        raise SystemExit(f"vendor_crmath: lines over 120 characters: {long[:5]}")
    summary = (f"{origin}: {len(order_fns)} functions, {len(order_consts)} constant, {ntabs} tables, "
               f"{len(order_vars) - ntabs} scalars")
    return fns_text, data_text, summary


def main():
    if not os.path.isdir(os.path.join(PRAMANA, ".git")):
        if CHECK:
            print(f"vendor_crmath: SKIP (no pramana checkout at {PRAMANA})")
            return 0
        print(f"vendor_crmath: no pramana checkout at {PRAMANA}", file=sys.stderr)
        return 1
    try:
        fns_text, data_text, summary = build()
    except (OSError, subprocess.CalledProcessError) as e:
        print(f"vendor_crmath: can't read pramana's tag {VERSION}: {e}", file=sys.stderr)
        return 1
    except SystemExit as e:
        print(e, file=sys.stderr)
        return 1
    outs = ((OUT_FNS, fns_text), (OUT_DATA, data_text))
    if CHECK:
        stale = []
        for path, text in outs:
            try:
                with open(path, encoding="utf-8") as f:
                    if f.read() != text:
                        stale.append(os.path.relpath(path, ROOT))
            except FileNotFoundError:
                stale.append(os.path.relpath(path, ROOT))
        if stale:
            print(f"vendor_crmath: {', '.join(stale)} stale (regenerate: python3 -I -B scripts/vendor_crmath.py)")
            return 1
        print(f"vendor_crmath: current ({summary})")
        return 0
    for path, text in outs:
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        print(f"wrote {os.path.relpath(path, ROOT)}: {text.count(chr(10))} lines")
    print(summary)
    return 0


if __name__ == "__main__":
    sys.exit(main())
