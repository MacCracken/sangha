#!/usr/bin/env python3
"""The Rust-test ledger (port plan §6): every test of sangha 1.1.0 is carried by a Cyrius test, nothing deferred.

    python3 -I -B scripts/rust_test_ledger.py .           # write docs/development/rust-test-ledger.md
    python3 -I -B scripts/rust_test_ledger.py . --check   # exit 1 if the ledger is stale or a due test is unported

rasayan 2.0.1's scripts/rust_test_ledger.py (ushma's originally) with sangha's modules and one addition. It lists
each `#[test]` in rust-old/src/*.rs and rust-old/tests/integration.rs (read as text). A Cyrius test function names the
Rust tests it carries in its doc comment, one or more lines of

    # rust <file under rust-old/>: <test>, <test>, ...

A test is due when its module's milestone has come (PORTED); a test of rust-old/tests/ when every module it calls is
PORTED (a `sangha::module::` or `module::` path in its body). The addition: WAITING names the tests of a PORTED module
that land in a later part of its milestone, with that part, so they are counted as such rather than as due. A due
test with no port is an error, as is a marker naming no Rust test, or a WAITING entry naming none. The doc test
(src/lib.rs) and the example (examples/basic.rs), outside this ledger, port at M7.
"""
import re
import sys
from pathlib import Path

root = Path(sys.argv[1]).resolve()
check = "--check" in sys.argv[2:]
out_path = root / "docs/development/rust-test-ledger.md"

# The modules whose milestone has come.
PORTED = ["error", "math", "population", "influence", "group", "opinion", "inequality", "game_theory",
          "network", "collective", "coordination"]
MILESTONE = {
    "error": "M1", "math": "M1",
    "population": "M2a", "influence": "M2a", "group": "M2a",
    "opinion": "M2b", "inequality": "M2b", "game_theory": "M2b",
    "network": "M3", "collective": "M4a", "coordination": "M4b", "coalition": "M5a", "trust": "M5b",
    "contagion": "M6",
}
# Tests of a PORTED module that land in a later part of its milestone.
WAITING = {
    # coordination (M4b part 1 ported the public goods game and the auctions): the commons', the discount's and the
    # folk theorem's tests in part 2, and the two that also need TragedyOfCommons.
    ("src/coordination.rs", "test_huge_player_count_is_error_not_panic"): "M4b part 2",
    ("src/coordination.rs", "test_edited_game_is_rejected"): "M4b part 2",
    ("src/coordination.rs", "test_tragedy_new_valid"): "M4b part 2",
    ("src/coordination.rs", "test_tragedy_new_invalid"): "M4b part 2",
    ("src/coordination.rs", "test_tragedy_round_basic"): "M4b part 2",
    ("src/coordination.rs", "test_commons_nash_is_a_best_response"): "M4b part 2",
    ("src/coordination.rs", "test_commons_social_optimum_maximizes_welfare"): "M4b part 2",
    ("src/coordination.rs", "test_tragedy_round_zero_extraction"): "M4b part 2",
    ("src/coordination.rs", "test_tragedy_round_overextraction"): "M4b part 2",
    ("src/coordination.rs", "test_tragedy_round_wrong_length"): "M4b part 2",
    ("src/coordination.rs", "test_commons_nash_formula"): "M4b part 2",
    ("src/coordination.rs", "test_commons_social_optimum_formula"): "M4b part 2",
    ("src/coordination.rs", "test_commons_nash_exceeds_optimum"): "M4b part 2",
    ("src/coordination.rs", "test_commons_nash_vs_optimum_payoffs"): "M4b part 2",
    ("src/coordination.rs", "test_repeated_discount_single_round"): "M4b part 2",
    ("src/coordination.rs", "test_repeated_discount_geometric"): "M4b part 2",
    ("src/coordination.rs", "test_repeated_discount_delta_one"): "M4b part 2",
    ("src/coordination.rs", "test_repeated_discount_delta_zero"): "M4b part 2",
    ("src/coordination.rs", "test_repeated_discount_near_one_is_accurate"): "M4b part 2",
    ("src/coordination.rs", "test_repeated_discount_huge_rounds"): "M4b part 2",
    ("src/coordination.rs", "test_repeated_discount_overflow_error"): "M4b part 2",
    ("src/coordination.rs", "test_repeated_discount_invalid"): "M4b part 2",
    ("src/coordination.rs", "test_folk_theorem_cooperate"): "M4b part 2",
    ("src/coordination.rs", "test_folk_theorem_defect"): "M4b part 2",
    ("src/coordination.rs", "test_folk_theorem_boundary"): "M4b part 2",
    ("src/coordination.rs", "test_folk_theorem_invalid_ordering"): "M4b part 2",
    ("src/coordination.rs", "test_folk_theorem_pd_payoffs"): "M4b part 2",
    ("src/coordination.rs", "test_tragedy_serde_roundtrip"): "M4b part 2",
    ("src/coordination.rs", "test_tragedy_deserialize_rejects_invalid"): "M4b part 2",
    ("tests/integration.rs", "test_tragedy_of_commons_demonstrates_tragedy"): "M4b part 2",
}
TEST_FILES = ["tests/integration.rs"]
MODULE_RE = re.compile(r"\b(" + "|".join(MILESTONE) + r")::")


def rust_tests(rel):
    """(name, body) of each #[test] in rust-old/<rel>."""
    src = (root / "rust-old" / rel).read_text()
    out = []
    for m in re.finditer(r"#\[test\]\s*\n\s*fn (\w+)\(\)[^{]*\{", src):
        depth, i = 1, m.end()
        while depth and i < len(src):
            depth += {"{": 1, "}": -1}.get(src[i], 0)
            i += 1
        out.append((m.group(1), src[m.end():i]))
    return out


def markers():
    """(rust file, test) -> [(cyrius file, fn)], and the markers' own problems."""
    found, problems = {}, []
    for path in sorted((root / "tests").glob("*.tcyr")):
        pending = []
        for n, line in enumerate(path.read_text().splitlines(), 1):
            m = re.match(r"# rust (\S+): (.+)$", line)
            if m:
                pending += [(m.group(1), t.strip(), n) for t in m.group(2).split(",") if t.strip()]
                continue
            fm = re.match(r"fn (\w+)\(", line)
            if fm and pending:
                for rel, t, at in pending:
                    found.setdefault((rel, t), []).append((path.name, fm.group(1)))
                pending = []
            elif not line.startswith("#") and pending:
                problems.append(f"tests/{path.name}:{pending[0][2]}: a `# rust` marker not followed by its fn")
                pending = []
    return found, problems


ported, errors = markers()
files = sorted(str(p.relative_to(root / "rust-old")) for p in (root / "rust-old/src").glob("*.rs"))
files += TEST_FILES
rows, all_tests = [], set()
for rel in files:
    tests = rust_tests(rel)
    if not tests:
        continue
    mod = rel[len("src/"):-3] if rel.startswith("src/") else None
    counts = {"ported": 0, "due": 0, "later": {}}
    for name, body in tests:
        all_tests.add((rel, name))
        if mod is not None:
            due, ms = mod in PORTED, MILESTONE[mod]
        else:
            used = set(MODULE_RE.findall(body))
            due = used <= set(PORTED)
            ms = max((MILESTONE[u] for u in used), default="M1")
        if (rel, name) in WAITING and (rel, name) not in ported:
            due, ms = False, WAITING[(rel, name)]
        if (rel, name) in ported:
            counts["ported"] += 1
        elif due:
            counts["due"] += 1
            errors.append(f"rust-old/{rel}: {name} is due ({ms}) and has no `# rust` marker")
        else:
            counts["later"][ms] = counts["later"].get(ms, 0) + 1
    rows.append((rel, len(tests), counts))
for (rel, name), where in sorted(ported.items()):
    if (rel, name) not in all_tests:
        errors.append(f"tests/{where[0][0]} {where[0][1]}: names rust-old/{rel} {name}, which is no Rust test")
for key in WAITING:
    if key not in all_tests:
        errors.append(f"WAITING names rust-old/{key[0]} {key[1]}, which is no Rust test")

total = sum(r[1] for r in rows)
n_ported = sum(r[2]["ported"] for r in rows)
later = {}
for _, _, c in rows:
    for ms, k in c["later"].items():
        later[ms] = later.get(ms, 0) + k
md = [
    "# Rust-test ledger",
    "",
    "> **Generated** by `python3 -I -B scripts/rust_test_ledger.py .`; `--check` gates it (port plan §6). Every test",
    "> of the frozen Rust spec (`rust-old/`, sangha 1.1.0) ports to a Cyrius test whose doc comment names it",
    "> (`# rust <file>: <test>`), at its module's milestone. Nothing is deferred: a test not ported yet is one whose",
    "> milestone (or part) hasn't come. The golden corpus (`tests/golden/`) checks every ported function on its grid",
    "> besides. The doc test (`src/lib.rs`) and the example (`examples/basic.rs`) port at M7.",
    "",
    f"**{total} Rust tests:** {n_ported} ported; "
    + (", ".join(f"{k} at {ms}" for ms, k in sorted(later.items())) or "none left") + ".",
    "",
    "| Rust file | Tests | Ported | Due, unported | Later (milestone) |",
    "|---|---:|---:|---:|---|",
]
for rel, n, c in rows:
    lt = ", ".join(f"{k} ({ms})" for ms, k in sorted(c["later"].items())) or "—"
    md.append(f"| `{rel}` | {n} | {c['ported']} | {c['due']} | {lt} |")
n_due = sum(r[2]["due"] for r in rows)
md += [f"| **Total** | **{total}** | **{n_ported}** | **{n_due}** | |", "", "## Where each is ported", ""]
md += ["| Rust test | Cyrius test |", "|---|---|"]
for (rel, name), where in sorted(ported.items()):
    if (rel, name) in all_tests:
        md.append(f"| `{rel}` `{name}` | " + ", ".join(f"`tests/{f}` `{fn}`" for f, fn in where) + " |")
md.append("")
text = "\n".join(md)

for e in errors:
    print("LEDGER  ", e)
if check:
    old = out_path.read_text() if out_path.exists() else ""
    if old != text:
        print(f"STALE    {out_path.relative_to(root)} (regenerate: python3 -I -B scripts/rust_test_ledger.py .)")
        errors.append("stale")
else:
    out_path.write_text(text)
print(f"rust-test ledger: {total} Rust tests, {n_ported} ported, {sum(later.values())} later; {len(errors)} problem(s)")
sys.exit(1 if errors else 0)
