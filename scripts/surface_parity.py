#!/usr/bin/env python3
"""Surface parity (port plan §6, every milestone's gate): every public item of sangha 1.1.0 has its Cyrius name.

    python3 -I -B scripts/surface_parity.py .            # check, docs/guides/api-map.md among it
    python3 -I -B scripts/surface_parity.py . --write    # write docs/guides/api-map.md

rasayan 2.0.1's scripts/surface_parity.py (ushma's originally) with sangha's rules (ADR-004 P6, ADR-005). For each Rust
module whose milestone has come (PORTED), it lists rust-old/src/<module>.rs's public items before `#[cfg(test)]` and
checks that src/*.cyr defines the name the rules give:

- `pub fn f`                                -> `fn sng_f(`
- `impl T { pub fn m }`                     -> `fn sng_<t>_m(`, with <t> from TYPES
- `pub struct T` / `pub enum T`             -> `struct <TYPES[T]>` / `enum <TYPES[T]>`
- `#[derive(Serialize)]` / `Deserialize`    -> `fn sng_<t>_to_json(` / `fn sng_<t>_from_json(` (ADR-007)
- `pub const X`                             -> `const SNG_X =` or `var SNG_X:` (src/constants.cyr)
- `SanghaError::Variant`                    -> `SNG_ERR_<SNAKE>` in `enum SngErr`
- `T::Variant`, another public enum         -> `SNG_<t>_<SNAKE>` in `enum <TYPES[T]>`

Where the rules give no single name, MAPPED lists the Cyrius names that carry the item, and they are checked too.
STDLIB names the items the Cyrius stdlib provides (the value-form `Result`). WAITING names items of a PORTED module that
land in a later part of its milestone, with that part. Every file under rust-old/src is PORTED, SCHEDULED or WIRING
(src/lib.rs: module declarations, which the [lib] module list replaces). Exits 1 on a missing name, an unaccounted
file, or a MAPPED, STDLIB or WAITING entry that names no Rust item.

It also renders docs/guides/api-map.md (M7): every public item of 1.1.0 beside the Cyrius names that carry it, module
by module, the table the migration guide points to. Without `--write`, a map that differs from what it renders is
STALE.
"""
import re
import sys
from pathlib import Path

root = Path(sys.argv[1]).resolve()
write = "--write" in sys.argv[2:]
MAP = root / "docs/guides/api-map.md"
map_rows = {}

PORTED = ["error", "math", "population", "influence", "group", "opinion", "inequality", "game_theory",
          "network", "collective", "coordination", "coalition", "trust", "contagion"]
SCHEDULED = {}
WIRING = {"lib": "module declarations and the features: the [lib] module list (ADR-004)"}
# Rust type -> (Cyrius type, the `sng_<t>_` prefix of its functions). Each module adds its types at its milestone.
TYPES = {
    "SanghaError": ("SngErr", "error"),
    "SirState": ("SngSirState", "sir_state"),
    "TuckmanStage": ("SngTuckmanStage", "tuckman_stage"),
    "PayoffMatrix": ("SngPayoffMatrix", "payoff_matrix"),
    "Strategy": ("SngStrategy", "strategy"),
    "NashEquilibrium": ("SngNashEquilibrium", "nash_equilibrium"),
    "SocialNetwork": ("SngSocialNetwork", "network"),           # P6's own example: `sng_network_add_edge`
    "RankedBallot": ("SngRankedBallot", "ranked_ballot"),
    "VoteResult": ("SngVoteResult", "vote_result"),
    "AggregationMethod": ("SngAggregationMethod", "aggregation_method"),
    "PublicGoodsGame": ("SngPublicGoodsGame", "public_goods_game"),
    "PublicGoodsOutcome": ("SngPublicGoodsOutcome", "public_goods_outcome"),
    "AuctionType": ("SngAuctionType", "auction_type"),
    "AuctionResult": ("SngAuctionResult", "auction_result"),
    "TragedyOfCommons": ("SngTragedyOfCommons", "tragedy_of_commons"),
    "CoalitionGame": ("SngCoalitionGame", "coalition_game"),
    "ShapleyValues": ("SngShapleyValues", "shapley_values"),
    "StabilityStatus": ("SngStabilityStatus", "stability_status"),
    "CoalitionStructure": ("SngCoalitionStructure", "coalition_structure"),
    "TrustRelation": ("SngTrustRelation", "trust_relation"),
    "TrustNetwork": ("SngTrustNetwork", "trust_network"),
    "ReputationScore": ("SngReputationScore", "reputation_score"),
    "EmotionalState": ("SngEmotionalState", "emotional_state"),
    "SisState": ("SngSisState", "sis_state"),
    "HatfieldConfig": ("SngHatfieldConfig", "hatfield_config"),
}
MAPPED = {
    "error::SanghaError: Display": ["fn sng_error_message", "fn sng_error_name", "struct SngError"],
    "error::SanghaError: Serialize": ["fn sng_error_to_json"],
    "error::SanghaError: Deserialize": ["fn sng_error_from_json"],
    # `Opinion(pub f64)` is an f64 in the port (port plan §6): its constructor and codecs carry it.
    "opinion::struct Opinion": ["fn sng_opinion_new", "fn sng_opinion_to_json", "fn sng_opinion_from_json"],
    "opinion::Opinion::new": ["fn sng_opinion_new"],
    "opinion::Opinion: Serialize": ["fn sng_opinion_to_json"],
    "opinion::Opinion: Deserialize": ["fn sng_opinion_from_json"],
}
STDLIB = {"error::type Result": "lib/result.cyr's value-form Result, with SNG_ERR_* codes (ADR-005 row 1)"}
WAITING = {}


def snake(camel):
    return re.sub(r"(?<!^)([A-Z])", r"_\1", camel).lower()


def rust_source(module):
    src = (root / f"rust-old/src/{module}.rs").read_text()
    cut = src.find("#[cfg(test)]")
    return src if cut < 0 else src[:cut]


def rust_items(module):
    """(label, kind, type, name) for each public item."""
    src = rust_source(module)
    items = []
    impl = None
    depth = 0
    derives = []
    for line in src.splitlines():
        s = line.strip()
        dm = re.match(r"#\[derive\(([^)]*)\)\]", s)
        if dm and depth == 0:
            derives = [d.strip().split("::")[-1] for d in dm.group(1).split(",")]
        if depth == 0:
            im = re.match(r"impl(?:<[^>]*>)?\s+(?:(\w+(?:::\w+)*)\s+for\s+)?(\w+)", s)
            if im:
                impl = im.group(2) if im.group(1) is None else None
            tm = re.match(r"pub (struct|enum) (\w+)", s)
            if tm:
                kind, ty = tm.groups()
                items.append((f"{kind} {ty}", kind, ty, ty))
                for d in ("Serialize", "Deserialize"):
                    if d in derives:
                        items.append((f"{ty}: {d}", d, ty, ty))
                if "Error" in derives:
                    items.append((f"{ty}: Display", "Display", ty, ty))
                derives = []
            cm = re.match(r"pub const ([A-Z][A-Z0-9_]*)\s*:", s)
            if cm:
                items.append((f"const {cm.group(1)}", "const", None, cm.group(1)))
            am = re.match(r"pub type (\w+)", s)
            if am:
                items.append((f"type {am.group(1)}", "type", None, am.group(1)))
        tr = re.match(r"impl(?:<[^>]*>)?\s+(?:serde::)?(Deserialize)(?:<'de>)?\s+for\s+(\w+)", s)
        if tr and depth == 0:
            items.append((f"{tr.group(2)}: Deserialize", "Deserialize", tr.group(2), tr.group(2)))
        fm = re.match(r"pub (?:const )?fn (\w+)", s)
        if fm:
            if impl and depth >= 1:
                items.append((f"{impl}::{fm.group(1)}", "method", impl, fm.group(1)))
            elif depth == 0:
                items.append((fm.group(1), "fn", None, fm.group(1)))
        depth += line.count("{") - line.count("}")
        if depth == 0 and s.endswith("}"):
            impl = None
    for em in re.finditer(r"^pub enum (\w+) \{\n(.*?)^\}", src, re.M | re.S):
        kind = "variant" if em.group(1) == "SanghaError" else "member"
        for v in re.findall(r"^\s{4}([A-Z]\w+)", em.group(2), re.M):
            items.append((f"{em.group(1)}::{v}", kind, em.group(1), v))
    seen, out = set(), []
    for it in items:
        if it[0] not in seen:
            seen.add(it[0])
            out.append(it)
    return out


cyr = "\n".join(p.read_text() for p in sorted((root / "src").glob("*.cyr")))


def defined(spec):
    """`fn x`, `const X`, `struct X` or `enum X`, defined at the start of a line."""
    kind, name = spec.split(" ", 1)
    pat = {"fn": rf"^fn {name}\(", "const": rf"^(?:const {name}\s*=|var {name}\s*:)",
           "struct": rf"^struct {name}\b", "enum": rf"^enum {name}\b"}[kind]
    return re.search(pat, cyr, re.M) is not None


def counterpart(kind, ty, name):
    """The Cyrius names an item's rule gives, or None when the rule gives none."""
    t = TYPES.get(ty)
    if kind == "fn":
        return [f"fn sng_{name}"]
    if kind == "method" and t:
        return [f"fn sng_{t[1]}_{name}"]
    if kind in ("struct", "enum") and t:
        return [f"{kind} {t[0]}"]
    if kind == "Serialize" and t:
        return [f"fn sng_{t[1]}_to_json"]
    if kind == "Deserialize" and t:
        return [f"fn sng_{t[1]}_from_json"]
    if kind == "const":
        return [f"const SNG_{name}"]
    if kind == "variant":
        return [f"SngErr SNG_ERR_{snake(name).upper()}"]
    if kind == "member" and t:
        return [f"{t[0]} SNG_{t[1].upper()}_{snake(name).upper()}"]
    return None


def member_defined(spec):
    enum, name = spec.split(" ", 1)
    m = re.search(rf"^enum {enum} \{{(.*?)^\}}", cyr, re.M | re.S)
    return m is not None and re.search(rf"\b{name}\s*=", m.group(1)) is not None


problems = 0
seen = set()
files = sorted(p.stem for p in (root / "rust-old/src").glob("*.rs"))
for f in files:
    if f not in PORTED and f not in SCHEDULED and f not in WIRING:
        problems += 1
        print(f"UNACCOUNTED  rust-old/src/{f}.rs is neither PORTED, SCHEDULED nor WIRING")
for module in PORTED:
    items = rust_items(module)
    found = 0
    waiting = 0
    for label, kind, ty, name in items:
        key = f"{module}::{label}"
        if key in STDLIB:
            seen.add(key)
            found += 1
            map_rows.setdefault(module, []).append((label, [STDLIB[key]]))
            continue
        if key in WAITING:
            seen.add(key)
            waiting += 1
            continue
        names = MAPPED.get(key)
        if names is not None:
            seen.add(key)
        else:
            names = counterpart(kind, ty, name)
        if names is None:
            problems += 1
            print(f"MISSING  {key}: no rule gives its Cyrius name and MAPPED has no entry")
            continue
        absent = [n for n in names if not (member_defined(n) if kind in ("variant", "member") else defined(n))]
        map_rows.setdefault(module, []).append((label, names))
        if absent:
            problems += 1
            print(f"MISSING  {key}: {', '.join(absent)}")
        else:
            found += 1
    print(f"{module:<14} {found}/{len(items)} Rust public items have their Cyrius names"
          + (f" ({waiting} waiting for a later part)" if waiting else ""))
for key in list(MAPPED) + list(STDLIB) + list(WAITING):
    if key not in seen:
        problems += 1
        print(f"STALE    {key} names no public Rust item of a PORTED module")

def cyrius_name(spec):
    """`fn sng_x` -> `sng_x(…)`, `struct SngT` -> `SngT`, `SngErr SNG_ERR_X` -> `SNG_ERR_X`; prose stays prose."""
    kind, _, name = spec.partition(" ")
    if kind == "fn":
        return f"`{name}(…)`"
    if kind in ("const", "struct", "enum") or re.fullmatch(r"Sng\w+ SNG_\w+", spec):
        return f"`{name}`"
    return spec


lines = ["# sangha 1.1.0 → 2.0.0: the API map", "",
         "> **Generated** by `python3 -I -B scripts/surface_parity.py . --write`; the gates check it is current. Every",
         "> public item of the Rust crate 1.1.0 (`rust-old/src/`) beside the Cyrius names that carry it, module by",
         "> module. The [migration guide](migration-2.0.md) explains the rules;",
         "> [ADR-005](../adr/005-port-api-divergences.md) lists every deliberate difference.", ""]
total = 0
for module in PORTED:
    rows = map_rows.get(module, [])
    if not rows:
        continue                                 # math.rs: crate-private helpers only
    total += len(rows)
    lines += [f"## `{module}`", "", "| Rust 1.1.0 | Cyrius 2.0.0 |", "|---|---|"]
    for label, names in rows:
        lines.append(f"| `{label}` | " + ", ".join(cyrius_name(n) for n in names) + " |")
    lines.append("")
lines.append(f"{total} items in {sum(1 for m in PORTED if map_rows.get(m))} modules (math.rs's helpers are "
             "crate-private).")
text = "\n".join(lines) + "\n"
if write:
    MAP.parent.mkdir(parents=True, exist_ok=True)
    MAP.write_text(text)
elif not MAP.exists() or MAP.read_text() != text:
    problems += 1
    print(f"STALE    {MAP.relative_to(root)} (regenerate: python3 -I -B scripts/surface_parity.py . --write)")
print(f"surface parity: {len(PORTED)} modules ported, {len(SCHEDULED)} scheduled; {problems} problem(s)")
sys.exit(1 if problems else 0)
