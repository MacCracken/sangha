#!/usr/bin/env python3
"""Probe 11, names (port plan §4 step 9, P6): sangha's globals against everything a consumer may link beside them.

    python3 -I -B scripts/probes/p11_names.py

Cyrius has one global namespace, and the last duplicate definition wins, even for a file's own calls (cyrius issue
duplicate-fn-across-bundles-last-wins). This collects every top-level name sangha's library defines (src/*.cyr but
the scaffold's src/main.cyr: fns, vars, consts, structs, enums and their members) and checks that:
- each carries the written prefix (`sng_`, `SNG_`, `_sng_`, `_SNG_`, or a `Sng` type name);
- none is defined anywhere else that a consumer may link: the installed stdlib (~/.cyrius/lib), sangha's
  vendored lib/, and every sibling bundle (~/Repos/*/dist/*.cyr);
- no file outside sangha defines a name with sangha's prefix at all, so the prefix stays sangha's.
Exit 0 when all three hold, 1 otherwise. Reads only; writes nothing.
"""
import os
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
REPOS = ROOT.parent
DEF = re.compile(r"^(?:fn|var|const|struct|enum)\s+([A-Za-z_]\w*)", re.M)
ENUM = re.compile(r"^enum\s+\w+[^{]*\{(.*?)\}", re.M | re.S)
MEMBER = re.compile(r"(?:^|[;{\s])([A-Za-z_]\w*)\s*(?:=[^;]*)?(?:\([^)]*\))?\s*;")
PREFIX = re.compile(r"^(?:sng_|SNG_|_sng_|_SNG_|Sng[A-Z])")


def names(path):
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return set()
    code = "\n".join(line.split("#")[0] if not line.lstrip().startswith("#") else "" for line in text.split("\n"))
    found = set(DEF.findall(code))
    for body in ENUM.findall(code):
        found.update(m for m in MEMBER.findall(body))
    return found


def main():
    ours = set()
    for p in sorted((ROOT / "src").glob("*.cyr")):
        if p.name == "main.cyr":
            continue
        ours |= names(p)
    bad_prefix = sorted(n for n in ours if not PREFIX.match(n))
    others = {}
    files = 0
    # The pinned toolchain's stdlib: ~/.cyrius/lib links to versions/<pin>/lib (~/.cyrius/current is a file).
    home = pathlib.Path(os.path.expanduser("~/.cyrius/lib"))
    sources = sorted(home.glob("*.cyr")) + sorted((ROOT / "lib").glob("*.cyr"))
    sources += sorted(p for p in REPOS.glob("*/dist/*.cyr") if p.parts[-3] != ROOT.name)
    for p in sources:
        files += 1
        for n in names(p):
            others.setdefault(n, []).append(str(p.relative_to(REPOS) if REPOS in p.parents else p))
    clashes = sorted(n for n in ours if n in others)
    squatted = sorted(n for n in others if PREFIX.match(n))
    print(f"p11_names: {len(ours)} sangha names, {len(others)} names in {files} other files")
    for n in bad_prefix:
        print(f"p11_names: FAILED: {n} carries no sangha prefix")
    for n in clashes:
        print(f"p11_names: FAILED: {n} is also defined in {', '.join(others[n][:3])}")
    for n in squatted:
        print(f"p11_names: FAILED: {n} (sangha's prefix) is defined in {', '.join(others[n][:3])}")
    ok = not (bad_prefix or clashes or squatted)
    print("p11_names: " + ("every name prefixed, no collision, the prefix unused elsewhere" if ok else "FAILED"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
