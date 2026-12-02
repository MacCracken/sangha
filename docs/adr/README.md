# Architecture Decision Records

| ADR | Title | Status |
|---|---|---|
| [001](001-flat-module-architecture.md) | Flat module architecture | Accepted |
| [002](002-adjacency-slice-pattern.md) | Adjacency slice pattern for network functions | Accepted; carried into the port by 008 |
| [003](003-bitmask-coalition-games.md) | Bitmask indexing for coalition games | Accepted |
| [004](004-cyrius-port-accuracy-reference.md) | Port to Cyrius, with Rust 1.1.0 as the functional spec and accuracy as the reference | Accepted |
| [005](005-port-api-divergences.md) | API differences between 1.1.0 (Rust) and 2.0.0 (Cyrius) | Accepted |
| [006](006-correctly-rounded-primitives.md) | Correctly rounded primitives | Accepted |
| [007](007-serde-compatible-json.md) | serde-compatible JSON | Accepted; amended at M0 part 3c (probe 7) |
| [008](008-adjacency-pool-and-ownership.md) | One adjacency type, a scratch pool, and fallible allocation | Accepted; amended at M0 part 3a (per-node arrays) |

New ADRs use the next free three-digit number and [`template.md`](template.md). Numbers are never reused.
