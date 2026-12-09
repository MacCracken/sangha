#!/usr/bin/env python3
"""Check the upstream ledger against the code (port plan §8; pramana's ADR 008 method).

    python3 -I -B scripts/upstream_ledger.py           # print the ledger's state
    python3 -I -B scripts/upstream_ledger.py --check   # the gate: exit 1 on any failure

After pramana 2.0.1's scripts/upstream_ledger.py, for sangha's table. The ledger is the table in
docs/development/sangha-port-plan.md §8: one row per local stand-in for a gap in the Cyrius stdlib, ganita or bayan.
Its status column is `open`, `conditional` or `closed`; a stand-in file is a backticked `src/….cyr` path in the
Stand-in column; the Upstream request column names `<repo>: addendum to `<issue>`` or `<repo>: new, `<issue>``. This
checks:

1. every `UPSTREAM(Ln)` note in src/ names a ledger row that is not closed, and the note's line names one of that
   row's issues, so a note always leads to its request;
2. every open row whose stand-in file exists carries at least one `UPSTREAM(Ln)` note in that file, so temporary code
   is always marked;
3. every request has its draft in docs/development/issues/ (`<issue>.addendum.md` for an addendum, `<issue>.md` for a
   new issue), and an addendum's original exists upstream, at `../<repo>/docs/development/issues/<issue>.md`. Where
   that sibling isn't checked out, as on CI, the original is reported as unverified, not failed. An original the
   repo has moved to its `archived/` or `archive/` folder is resolved upstream: it is reported as such, not failed,
   and its row stays open until the toolchain pin carries the fix (2.0.2: ganita 1.3.0 and bayan 1.11.2 resolved
   L1's and L7's requests, while cyrius 6.7.18's stdlib carries ganita 1.2.15 and bayan 1.11.1);
4. no row is listed twice, and a closed row has no notes left in src/.
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPOS = ROOT.parent
PLAN = ROOT / "docs" / "development" / "sangha-port-plan.md"
ISSUES = ROOT / "docs" / "development" / "issues"
NOTE = re.compile(r"UPSTREAM\((L\d+)\)")
REQUEST = re.compile(r"\b([a-z][a-z0-9_-]*): (addendum to|new,) `([^`]+)`")


def ledger():
    """({id: {status, standins, requests}}, [failures]) from §8's table; a request is (repo, kind, issue)."""
    rows, fails = {}, []
    text = PLAN.read_text(encoding="utf-8")
    at = text.find("## 8. Upstream")
    if at < 0:
        return rows, ["the plan has no '## 8. Upstream' section"]
    for line in text[at:].splitlines()[1:]:
        if line.startswith("## "):
            break
        m = re.match(r"^\| (L\d+) \| (open|conditional|closed) \| (.*)$", line)
        if not m:
            continue
        rid, status, rest = m.groups()
        if rid in rows:
            fails.append(f"{rid} is listed twice")
        cells = [c.strip() for c in rest.split(" | ")]
        standins = sorted(set(re.findall(r"`(src/[\w/]+\.cyr)`", cells[0])))
        requests = REQUEST.findall(cells[2]) if len(cells) > 2 else []
        rows[rid] = {"status": status, "standins": standins, "requests": requests}
    if not rows:
        fails.append("§8 has no ledger rows")
    return rows, fails


def notes():
    """[(file, line number, row id, line text)] for every UPSTREAM(Ln) note in src/."""
    out = []
    for path in sorted((ROOT / "src").glob("*.cyr")):
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            for rid in NOTE.findall(line):
                out.append((path.relative_to(ROOT).as_posix(), n, rid, line))
    return out


def main():
    check = "--check" in sys.argv[1:]
    rows, fails = ledger()
    found = notes()
    unverified = []
    resolved = []
    for path, n, rid, line in found:
        row = rows.get(rid)
        if row is None:
            fails.append(f"{path}:{n}: UPSTREAM({rid}) names no ledger row")
        elif row["status"] == "closed":
            fails.append(f"{path}:{n}: UPSTREAM({rid}) is left in src/, but {rid} is closed")
        elif not any(issue in line for _, _, issue in row["requests"]):
            fails.append(f"{path}:{n}: UPSTREAM({rid})'s line names none of {rid}'s issues")
    for rid, row in rows.items():
        if row["status"] == "open":
            for f in row["standins"]:
                if (ROOT / f).exists() and not any(p == f and r == rid for p, _, r, _ in found):
                    fails.append(f"{rid}: its stand-in {f} exists but carries no UPSTREAM({rid}) note")
        for repo, kind, issue in row["requests"]:
            draft = ISSUES / (f"{issue}.addendum.md" if kind == "addendum to" else f"{issue}.md")
            if not draft.exists():
                fails.append(f"{rid}: no draft {draft.relative_to(ROOT)}")
            if kind == "addendum to":
                sibling = REPOS / repo
                if not (sibling / ".git").exists():
                    unverified.append(f"{rid}: {repo}:{issue} (../{repo} not checked out)")
                else:
                    where = sibling / "docs" / "development" / "issues"
                    moved = [d for d in ("archived", "archive") if (where / d / f"{issue}.md").exists()]
                    if (where / f"{issue}.md").exists():
                        pass
                    elif moved:
                        resolved.append(f"{rid}: {repo}:{moved[0]}/{issue}.md (the row stays open until the "
                                        "toolchain pin carries the fix)")
                    else:
                        fails.append(f"{rid}: {repo} has no issue {issue}.md to add to")
    states = {}
    for row in rows.values():
        states[row["status"]] = states.get(row["status"], 0) + 1
    for u in unverified:
        print(f"UNVERIFIED  {u}")
    for r in resolved:
        print(f"RESOLVED UPSTREAM  {r}")
    for f in fails:
        print(f"LEDGER  {f}")
    summary = ", ".join(f"{k} {v}" for k, v in sorted(states.items()))
    print(f"upstream ledger: {len(rows)} rows ({summary}); {len(found)} UPSTREAM note(s) in src/; "
          f"{len(unverified)} unverified; {len(resolved)} resolved upstream; {len(fails)} problem(s)")
    return 1 if (fails and check) else 0


if __name__ == "__main__":
    sys.exit(main())
