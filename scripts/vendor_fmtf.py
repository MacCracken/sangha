"""Vendor impetus's shortest-digit f64 printer as sangha's src/fmtf.cyr (ADR-007, port plan P7 and P13; M0 probes 7, 8).

The source is impetus's src/fmtf.cyr at a pinned content hash (a sibling checkout at ../impetus), the file ushma and
rasayan vendor the same way. This script is rasayan 2.0.1's scripts/vendor_fmtf.py with sangha's names. The copy is
mechanical: impetus's header is replaced by sangha's, `_im_` / `_IM_` become `_sng_` / `_SNG_`, the two public
printers `im_fmt_f64_display` / `im_fmt_f64_json` become sangha-private `_sng_fmt_f64_display` /
`_sng_fmt_f64_json`, and the one helper it took from impetus's mathx.cyr (`_im_bits`, a bit cast) is defined in the
file. Nothing else changes. With `--check-rasayan` it also proves the result is rasayan's src/fmtf.cyr with `_ry_`
read as `_sng_`, below the header (needs ../rasayan).

    python3 -I -B scripts/vendor_fmtf.py                   # write src/fmtf.cyr
    python3 -I -B scripts/vendor_fmtf.py --check           # src/fmtf.cyr is what this script writes (needs ../impetus)
    python3 -I -B scripts/vendor_fmtf.py --check-rasayan   # and it is rasayan's copy, renamed (needs ../rasayan too)
"""
import hashlib
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = os.path.join(os.path.dirname(ROOT), "impetus", "src", "fmtf.cyr")
SOURCE_SHA256 = "1d925be3b48c274e52f22b20360a929ed1237278e40307f7649031356ba19d57"
SOURCE_COMMIT = "809ea0f"
RASAYAN = os.path.join(os.path.dirname(ROOT), "rasayan", "src", "fmtf.cyr")
TARGET = os.path.join(ROOT, "src", "fmtf.cyr")

HEADER = """\
# fmtf.cyr — f64 to text: the shortest round-trip digits, in Rust's Display and serde_json's forms (ADR-007, P7, P13).
#
# VENDORED mechanically from impetus's src/fmtf.cyr (impetus commit {commit}, sha256 {sha}…) by
# scripts/vendor_fmtf.py; regenerate it there, never edit it here. ushma and rasayan vendor the same file the same way,
# and `vendor_fmtf.py --check-rasayan` proves this copy is rasayan's with `_ry_` read as `_sng_`.
# The only changes from impetus: this header, the `_sng_` names, and `_sng_bits` (impetus takes it from its mathx.cyr).
#
# Both printers give the SHORTEST digits that parse back to the same double, choosing the closest to the exact value
# among them: Rust's `Display` (core's Grisu with a Dragon fallback) and serde_json 1.0.154's zmij (Schubfach). They
# differ only on an exact tie between two closest candidates: core rounds it up, zmij to the even digit. The digits
# come from Burger & Dybvig's free-format algorithm ("Printing Floating-Point Numbers Quickly and Accurately", 1996)
# on a small bignum: exact, with no tables. sangha's M0 probes 7 (JSON) and 8 (Display, in the error messages) check
# both forms against Python models of Rust 1.100.0 and serde_json 1.0.154 (docs/development/port-parity.md).
#
# Forms:
# - `_sng_fmt_f64_display`: Rust's `{{}}` — always positional, no ".0" (`100`, `0.1`, `-0`), `NaN`, `inf`, `-inf`.
# - `_sng_fmt_f64_json`: serde_json — positional while the decimal exponent is in −5..=15, with ".0" on an integer
#   (`100.0`, `0.00001`); otherwise `d.ddde±x` (`1e+16`, `1.5e-7`); `null` for NaN and ±∞.

# The bits of an f64 as an integer word: an untyped parameter, an i64 return.
#must_use
fn _sng_bits(x): i64 {{
    return x;
}}
"""


def vendor(src):
    """sangha's fmtf.cyr from impetus's text."""
    lines = src.split("\n")
    # impetus's header is the leading comment block; the code starts at its first non-comment line.
    i = 0
    while i < len(lines) and (lines[i].startswith("#") or lines[i].strip() == ""):
        i += 1
    body = "\n".join(lines[i:])
    body = re.sub(r"\bim_fmt_f64_(display|json)\b", r"_sng_fmt_f64_\1", body)
    body = re.sub(r"\b_im_", "_sng_", body)
    body = re.sub(r"\b_IM_", "_SNG_", body)
    body = body.replace("the snapshot's JSON form, ADR 0013", "a JSON writer")
    if re.search(r"\b_?[iI][mM]_", body) or "impetus" in body:
        raise SystemExit("vendor_fmtf: an impetus name survived the rename")
    head = HEADER.format(commit=SOURCE_COMMIT, sha=SOURCE_SHA256[:16])
    return head + "\n" + body


def body_of(text, prefix):
    """The code below the header, with the private prefix read as `_sng_`."""
    start = text.index("include ")
    body = text[start:]
    return re.sub(r"\b_" + prefix + "_", "_sng_", re.sub(r"\b_" + prefix.upper() + "_", "_SNG_", body))


def main():
    args = sys.argv[1:]
    check = "--check" in args or "--check-rasayan" in args
    if not os.path.exists(SOURCE):
        if check:
            print(f"vendor_fmtf: SKIP (no impetus checkout at {SOURCE})")
            return 0
        raise SystemExit(f"vendor_fmtf: no impetus checkout at {SOURCE}")
    src = open(SOURCE, encoding="utf-8").read()
    sha = hashlib.sha256(src.encode("utf-8")).hexdigest()
    if sha != SOURCE_SHA256:
        msg = f"vendor_fmtf: impetus's fmtf.cyr is {sha[:16]}…, not the pinned {SOURCE_SHA256[:16]}…"
        if check:
            print(msg + " (re-vendor deliberately: update the pin and re-run probes 7, 8)")
            return 1
        raise SystemExit(msg)
    out = vendor(src)
    if not check:
        open(TARGET, "w", encoding="utf-8").write(out)
        print(f"vendor_fmtf: wrote src/fmtf.cyr ({out.count(chr(10))} lines)")
        return 0
    cur = open(TARGET, encoding="utf-8").read() if os.path.exists(TARGET) else ""
    if cur != out:
        print("vendor_fmtf: src/fmtf.cyr is stale; run scripts/vendor_fmtf.py")
        return 1
    print("vendor_fmtf: src/fmtf.cyr current (impetus " + SOURCE_COMMIT + ")")
    if "--check-rasayan" in args:
        if not os.path.exists(RASAYAN):
            print(f"vendor_fmtf: rasayan SKIP (no checkout at {RASAYAN})")
            return 0
        if body_of(open(RASAYAN, encoding="utf-8").read(), "ry") != body_of(out, "sng"):
            print("vendor_fmtf: src/fmtf.cyr DIFFERS from rasayan's below the header")
            return 1
        print("vendor_fmtf: identical to rasayan's src/fmtf.cyr below the header, _ry_ read as _sng_")
    return 0


if __name__ == "__main__":
    sys.exit(main())
