#!/usr/bin/env python3
"""The documentation's code (M7): every ```cyrius block in README.md and docs/guides/*.md is a whole program.

    python3 -I -B scripts/doc_snippets.py .

Each block is written to build/snippets/<doc>_<k>.cyr, built from the root (so `include "dist/sangha.cyr"` reads the
bundle as a consumer's would), and run. Each must build with no warning of its own (the stdlib's `warning:lib/` lines
aside, as the gates' build step allows) and exit 0. Every ```toml block that declares [deps.sangha] must pin this
version's tag, `VERSION`: readers copy the block, and an old tag gives them an old release. Exits 1 on any failure, so
a guide whose code or tag drifts from the library fails the gates.
"""
import re
import subprocess
import sys
from pathlib import Path

root = Path(sys.argv[1]).resolve()
out = root / "build/snippets"
out.mkdir(parents=True, exist_ok=True)
docs = [root / "README.md"] + sorted((root / "docs/guides").glob("*.md"))
version = (root / "VERSION").read_text().strip()
count = tags = bad = 0
for doc in docs:
    for block in re.findall(r"```toml\n(.*?)```", doc.read_text(), re.S):
        dep = re.search(r"^\[deps\.sangha\]\n((?:(?!\[).*\n)*)", block, re.M)
        if dep is None:
            continue
        tags += 1
        found = re.findall(r'^tag = "(.*)"$', dep.group(1), re.M)
        if found != [version]:
            bad += 1
            print(f"FAIL  {doc.relative_to(root)}: [deps.sangha] pins {found or 'no tag'}, and VERSION is {version}")
    for k, block in enumerate(re.findall(r"```cyrius\n(.*?)```", doc.read_text(), re.S)):
        count += 1
        stem = f"{doc.stem.replace('-', '_').replace('.', '_')}_{k}"
        src, binary = out / f"{stem}.cyr", out / stem
        src.write_text(block)
        where = f"{doc.relative_to(root)} block {k + 1}"
        built = subprocess.run(["cyrius", "build", str(src.relative_to(root)), str(binary.relative_to(root))],
                               cwd=root, capture_output=True, text=True)
        text = built.stdout + built.stderr
        warns = [line for line in text.splitlines() if "warn" in line.lower() and not line.startswith("warning:lib/")
                 and not line.startswith("note")]
        if built.returncode != 0 or warns:
            bad += 1
            print(f"FAIL  {where}: the build " + ("failed" if built.returncode else f"warned: {warns[0]}"))
            continue
        try:
            ran = subprocess.run([str(binary)], cwd=root, capture_output=True, timeout=120)
        except subprocess.TimeoutExpired:
            bad += 1
            print(f"FAIL  {where}: still running after 120 s")
            continue
        if ran.returncode != 0:
            bad += 1
            print(f"FAIL  {where}: exit {ran.returncode}")
if tags == 0:
    bad += 1
    print("FAIL  no [deps.sangha] block found in README.md or docs/guides")
print(f"doc snippets: {count} built and run from README.md and docs/guides, {tags} dependency tag(s) read; "
      f"{bad} problem(s)")
sys.exit(1 if bad else 0)
