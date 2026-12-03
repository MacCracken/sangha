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
          "network"]
MILESTONE = {
    "error": "M1", "math": "M1",
    "population": "M2a", "influence": "M2a", "group": "M2a",
    "opinion": "M2b", "inequality": "M2b", "game_theory": "M2b",
    "network": "M3", "collective": "M4a", "coordination": "M4b", "coalition": "M5a", "trust": "M5b",
    "contagion": "M6",
}
# Tests of a PORTED module that land in a later part of its milestone.
WAITING = {
    # network (M3a ported the type, its methods, density and the distribution): the generators' tests in M3b;
    # clustering's, the paths' and betweenness's in M3c, with the generator tests that call them.
    ("src/network.rs", "test_watts_strogatz_regular"): "M3b",
    ("src/network.rs", "test_watts_strogatz_rewiring_rate_matches_beta"): "M3b",
    ("src/network.rs", "test_watts_strogatz_full_rewiring"): "M3b",
    ("src/network.rs", "test_watts_strogatz_invalid_beta"): "M3b",
    ("src/network.rs", "test_watts_strogatz_saturated_node_terminates"): "M3b",
    ("src/network.rs", "test_watts_strogatz_with_seed_deterministic"): "M3b",
    ("src/network.rs", "test_watts_strogatz_different_seeds_differ"): "M3b",
    ("src/network.rs", "test_watts_strogatz_error_too_few_nodes"): "M3b",
    ("src/network.rs", "test_watts_strogatz_error_odd_k"): "M3b",
    ("src/network.rs", "test_watts_strogatz_error_k_ge_n"): "M3b",
    ("src/network.rs", "test_watts_strogatz_no_multi_edges"): "M3b",
    ("src/network.rs", "test_huge_generators_are_error_not_panic"): "M3b",
    ("src/network.rs", "test_barabasi_albert_node_count"): "M3b",
    ("src/network.rs", "test_barabasi_albert_edge_count"): "M3b",
    ("src/network.rs", "test_barabasi_albert_seeded_output_unchanged_from_1_0"): "M3b",
    ("src/network.rs", "test_barabasi_albert_deterministic"): "M3b",
    ("src/network.rs", "test_barabasi_albert_different_seeds"): "M3b",
    ("src/network.rs", "test_barabasi_albert_power_law"): "M3b",
    ("src/network.rs", "test_barabasi_albert_invalid_params"): "M3b",
    ("src/network.rs", "test_watts_strogatz_clustering"): "M3c",
    ("src/network.rs", "test_barabasi_albert_m1_is_a_tree"): "M3c",
    ("src/network.rs", "test_clustering_coefficient_complete"): "M3c",
    ("src/network.rs", "test_clustering_ignores_self_loops_and_parallel_edges"): "M3c",
    ("src/network.rs", "test_clustering_large_neighborhood_with_parallel_edges"): "M3c",
    ("src/network.rs", "test_clustering_star_hub_is_zero"): "M3c",
    ("src/network.rs", "test_malformed_network_errors_instead_of_panicking"): "M3c",
    ("src/network.rs", "test_clustering_coefficient_isolated"): "M3c",
    ("src/network.rs", "test_clustering_coefficient_out_of_bounds"): "M3c",
    ("src/network.rs", "test_average_clustering_empty"): "M3c",
    ("src/network.rs", "test_average_clustering_matches_per_node"): "M3c",
    ("src/network.rs", "test_shortest_path_direct"): "M3c", ("src/network.rs", "test_shortest_path_indirect"): "M3c",
    ("src/network.rs", "test_shortest_path_takes_shortcut"): "M3c",
    ("src/network.rs", "test_shortest_path_no_path"): "M3c", ("src/network.rs", "test_shortest_path_self"): "M3c",
    ("src/network.rs", "test_shortest_path_out_of_bounds"): "M3c",
    ("src/network.rs", "test_average_path_length_complete"): "M3c",
    ("src/network.rs", "test_average_path_length_line"): "M3c",
    ("src/network.rs", "test_average_path_length_disconnected"): "M3c",
    ("src/network.rs", "test_betweenness_centrality_star_center"): "M3c",
    ("src/network.rs", "test_betweenness_centrality_leaf"): "M3c",
    ("src/network.rs", "test_betweenness_centrality_line_middle"): "M3c",
    ("src/network.rs", "test_betweenness_centrality_path_of_five"): "M3c",
    ("src/network.rs", "test_betweenness_centrality_split_paths"): "M3c",
    ("src/network.rs", "test_betweenness_ignores_parallel_edges_and_self_loops"): "M3c",
    ("src/network.rs", "test_clustering_small_and_large_paths_agree"): "M3c",
    ("src/network.rs", "test_betweenness_centrality_out_of_bounds"): "M3c",
    ("tests/integration.rs", "test_watts_strogatz_regular_lattice_clustering"): "M3c",
    ("tests/integration.rs", "test_barabasi_albert_small_world_property"): "M3c",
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
