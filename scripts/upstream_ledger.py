#!/usr/bin/env python3
"""Check the upstream ledger against the code (port plan §8; pramana's ADR 008 method).

    python3 -I -B scripts/upstream_ledger.py           # print the ledger's state
    python3 -I -B scripts/upstream_ledger.py --check   # the gate: exit 1 on any failure

After pramana 2.0.1's scripts/upstream_ledger.py, for sangha's table. The ledger is the table in
docs/development/sangha-port-plan.md §8: one row per local stand-in for a gap in the Cyrius stdlib, ganita or bayan.
Its status column is `open`, `conditional` or `closed`; a stand-in file is a backticked `src/….cyr` path in the
Stand-in column; the Upstream request column names `<repo>: addendum to `<issue>`` or `<repo>: new, `<issue>``, and in
a closed row, or one whose request its repo has closed, `fixed in <repo> <version>` too. This checks:

1. every `UPSTREAM(Ln)` note in src/ names a ledger row that is not closed, and the note's line names one of that
   row's issues, so a note always leads to its request;
2. every open row whose stand-in file exists carries at least one `UPSTREAM(Ln)` note in that file, so temporary code
   is always marked;
3. every request has its draft (`<issue>.addendum.md` for an addendum, `<issue>.md` for a new issue): in
   docs/development/issues/ while its row is open, in its archived/ once the row is closed;
4. an addendum's original exists upstream, at `../<repo>/docs/development/issues/<issue>.md`, or in the repo's own
   `archived/` or `archive/` folder. An open row whose original is archived must name the release that fixed it too, and
   is reported as resolved upstream. A closed row's original must be archived, so a gap that comes back is noticed.
   Where the sibling isn't checked out, as on CI, the original is reported as unverified, not failed;
5. the pin carries every closed row's fix, and no open row's, whose stand-in is then due to go: `fixed in cyrius X` is
   held against cyrius.cyml's pin, and another repo's against the `# Version:` of the pin's copy, lib/<repo>.cyr;
6. no row is listed twice, and a closed row has no notes left in src/;
7. every draft in docs/development/issues/ and its archived/ is linked from that folder's README.md, at its own path,
   and every link there leads to a file.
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
FIXED = re.compile(r"\bfixed in ([a-z][a-z0-9_-]*) (\d+\.\d+\.\d+)\b")
LINK = re.compile(r"\]\(((?:archived/)?[^)/#:]+\.md)\)")


def ledger():
    """({id: {status, standins, requests, fixed}}, [failures]) from §8's table; a request is (repo, kind, issue), a
    fix (repo, version)."""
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
        fixed = FIXED.findall(cells[2]) if len(cells) > 2 else []
        rows[rid] = {"status": status, "standins": standins, "requests": requests, "fixed": fixed}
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


def pinned_version(repo):
    """The version of repo that the pin carries: cyrius.cyml's own for cyrius, else the `# Version:` of the pin's copy,
    lib/<repo>.cyr; None when there is none."""
    path, pat = (ROOT / "cyrius.cyml", r'^cyrius = "(\d+\.\d+\.\d+)"') if repo == "cyrius" else \
        (ROOT / "lib" / f"{repo}.cyr", r"^# Version: (\d+\.\d+\.\d+)")
    m = re.search(pat, path.read_text(encoding="utf-8"), re.M) if path.is_file() else None
    return m.group(1) if m else None


def older(a, b):
    return tuple(map(int, a.split("."))) < tuple(map(int, b.split(".")))


def check_fixes(rid, row, fails):
    """A closed row names the release that fixed each request, and the pin carries it; the pin carries no fix that an
    open row names."""
    closed = row["status"] == "closed"
    for repo in sorted({r for r, _, _ in row["requests"]} - {r for r, _ in row["fixed"]}) if closed else ():
        fails.append(f"{rid} is closed, but its row names no `fixed in {repo} <version>`")
    for repo, version in row["fixed"]:
        pin = pinned_version(repo)
        if pin is None:
            fails.append(f"{rid}: no version of {repo} in the pin to hold against {repo} {version}")
        elif closed and older(pin, version):
            fails.append(f"{rid} is closed, but the pin carries {repo} {pin}, older than {repo} {version}'s fix")
        elif not closed and not older(pin, version):
            fails.append(f"{rid} is open, but the pin carries {repo} {pin}, which has {repo} {version}'s fix: retire "
                         "the stand-in and close the row")


def check_drafts(fails):
    """Every draft is linked from the issues folder's README at its own path, and every link leads to a file."""
    text = (ISSUES / "README.md").read_text(encoding="utf-8")
    links = set(LINK.findall(text))
    there = {p.relative_to(ISSUES).as_posix() for d in (ISSUES, ISSUES / "archived") for p in d.glob("*.md")}
    for name in sorted(there - links - {"README.md"}):
        fails.append(f"docs/development/issues/{name} is not linked from the README there")
    for name in sorted(links - there):
        fails.append(f"docs/development/issues/README.md links {name}, which is not there")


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
        closed = row["status"] == "closed"
        if row["status"] == "open":
            for f in row["standins"]:
                if (ROOT / f).exists() and not any(p == f and r == rid for p, _, r, _ in found):
                    fails.append(f"{rid}: its stand-in {f} exists but carries no UPSTREAM({rid}) note")
        check_fixes(rid, row, fails)
        for repo, kind, issue in row["requests"]:
            draft = (ISSUES / "archived" if closed else ISSUES) / \
                (f"{issue}.addendum.md" if kind == "addendum to" else f"{issue}.md")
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
                        if closed:
                            fails.append(f"{rid} is closed, but {repo}:{issue}.md is open there")
                    elif not moved:
                        fails.append(f"{rid}: {repo} has no issue {issue}.md to add to")
                    elif not closed and repo not in {r for r, _ in row["fixed"]}:
                        fails.append(f"{rid}: {repo}:{moved[0]}/{issue}.md is closed upstream: name the release in the "
                                     f"row (`fixed in {repo} <version>`), or retire the stand-in")
                    elif not closed:
                        resolved.append(f"{rid}: {repo}:{moved[0]}/{issue}.md (the row stays open until the "
                                        "toolchain pin carries the fix)")
    check_drafts(fails)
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
