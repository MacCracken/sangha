//! Social networks — graph models, metrics, small-world properties.

use alloc::collections::VecDeque;
use alloc::format;
use alloc::vec;
use alloc::vec::Vec;
use serde::{Deserialize, Serialize};

use crate::error::{
    Result, SanghaError, allocation_failed, finite_result, node_out_of_bounds, try_filled_vec,
    validate_finite, validate_finite_at, validate_unit,
};
use crate::math::Lcg;

/// Sentinel distance for nodes a BFS has not reached.
const UNREACHED: usize = usize::MAX;

/// Largest adjacency list that [`local_clustering`] handles with a direct
/// pair test rather than sort + binary search.
const SMALL_NEIGHBORHOOD: usize = 16;

/// A social network represented as an adjacency list with weighted edges.
///
/// Edges are undirected: [`SocialNetwork::add_edge`] stores each edge under
/// both endpoints (a self-loop once). The fields are public for read access
/// and interop (e.g. passing `&net.edges` to [`crate::contagion`]); every
/// algorithm re-checks the structure it relies on, so a hand-edited network
/// produces an error rather than a panic.
///
/// Deserialization validates invariants automatically (see
/// [`SocialNetwork::validate`]).
#[derive(Debug, Clone, PartialEq, Serialize)]
#[non_exhaustive]
pub struct SocialNetwork {
    /// Number of nodes.
    pub node_count: usize,
    /// Adjacency list: `edges[i]` contains `(neighbor, weight)` pairs.
    pub edges: Vec<Vec<(usize, f64)>>,
}

impl<'de> Deserialize<'de> for SocialNetwork {
    fn deserialize<D: serde::Deserializer<'de>>(
        deserializer: D,
    ) -> core::result::Result<Self, D::Error> {
        #[derive(Deserialize)]
        struct Raw {
            node_count: usize,
            edges: Vec<Vec<(usize, f64)>>,
        }
        let raw = Raw::deserialize(deserializer)?;
        let net = SocialNetwork {
            node_count: raw.node_count,
            edges: raw.edges,
        };
        net.validate().map_err(serde::de::Error::custom)?;
        Ok(net)
    }
}

/// Error for an adjacency list whose length disagrees with `node_count` (cold path).
#[cold]
#[inline(never)]
fn shape_mismatch(len: usize, node_count: usize) -> SanghaError {
    SanghaError::InvalidNetwork(format!("edges length {len} != node_count {node_count}"))
}

impl SocialNetwork {
    /// Create an empty network with `n` nodes.
    ///
    /// # Panics
    ///
    /// Like `Vec::with_capacity`, panics if `n` adjacency lists cannot be
    /// allocated (capacity overflow). The generators in this module report
    /// that case as an error instead.
    #[must_use]
    pub fn new(n: usize) -> Self {
        Self {
            node_count: n,
            edges: vec![Vec::new(); n],
        }
    }

    /// Fallible [`SocialNetwork::new`] for sizes that come from callers.
    fn try_new(n: usize) -> Result<Self> {
        Ok(Self {
            node_count: n,
            edges: try_filled_vec(Vec::new(), n)?,
        })
    }

    /// O(1) structural check: one adjacency list per node.
    #[inline]
    fn check_shape(&self) -> Result<()> {
        if self.edges.len() == self.node_count {
            Ok(())
        } else {
            Err(shape_mismatch(self.edges.len(), self.node_count))
        }
    }

    /// Validate that this network is well-formed.
    ///
    /// Deserialization calls this automatically; call it yourself after
    /// editing the public fields directly.
    ///
    /// # Errors
    ///
    /// Returns [`SanghaError::InvalidNetwork`] if `edges.len() != node_count`
    /// or any neighbor index is out of bounds, and
    /// [`SanghaError::ComputationError`] if any edge weight is non-finite.
    pub fn validate(&self) -> Result<()> {
        self.check_shape()?;
        for (i, neighbors) in self.edges.iter().enumerate() {
            for &(j, w) in neighbors {
                if j >= self.node_count {
                    return Err(node_out_of_bounds(j, self.node_count));
                }
                validate_finite_at(w, "edge weight of node", i)?;
            }
        }
        Ok(())
    }

    /// Add an undirected edge between nodes `a` and `b` with given weight.
    ///
    /// Adding the same pair twice creates a parallel edge. Clustering and
    /// betweenness treat the network as a simple graph and ignore parallel
    /// edges and self-loops (path lengths are unaffected by them), while
    /// [`SocialNetwork::degree`], [`SocialNetwork::edge_count`] and
    /// [`density`] count every entry.
    ///
    /// # Errors
    ///
    /// Returns [`SanghaError::InvalidNetwork`] if node indices are out of bounds,
    /// or [`SanghaError::ComputationError`] if `weight` is not finite.
    pub fn add_edge(&mut self, a: usize, b: usize, weight: f64) -> Result<()> {
        if a >= self.node_count || b >= self.node_count {
            return Err(node_out_of_bounds(a.max(b), self.node_count));
        }
        self.check_shape()?;
        validate_finite(weight, "weight")?;
        self.edges[a].push((b, weight));
        if a != b {
            self.edges[b].push((a, weight));
        }
        Ok(())
    }

    /// Degree of a node (number of adjacency entries; a self-loop counts once).
    ///
    /// # Errors
    ///
    /// Returns [`SanghaError::InvalidNetwork`] if node index is out of bounds.
    #[must_use = "returns the degree without side effects"]
    pub fn degree(&self, node: usize) -> Result<usize> {
        if node >= self.node_count {
            return Err(node_out_of_bounds(node, self.node_count));
        }
        self.check_shape()?;
        Ok(self.edges[node].len())
    }

    /// Average degree across all nodes.
    #[inline]
    #[must_use]
    pub fn average_degree(&self) -> f64 {
        if self.node_count == 0 {
            return 0.0;
        }
        let total: usize = self.edges.iter().map(Vec::len).sum();
        total as f64 / self.node_count as f64
    }

    /// Total number of edges (each undirected edge counted once).
    #[inline]
    #[must_use]
    pub fn edge_count(&self) -> usize {
        let mut self_loops = 0;
        let total: usize = self
            .edges
            .iter()
            .enumerate()
            .map(|(node, neighbors)| {
                self_loops += neighbors.iter().filter(|&&(nb, _)| nb == node).count();
                neighbors.len()
            })
            .sum();
        // Undirected edges are stored twice (once per endpoint), self-loops only once.
        (total + self_loops) / 2
    }
}

/// Generate a Watts-Strogatz small-world network with the default seed (42).
///
/// Creates a ring lattice of `n` nodes each connected to `k` nearest neighbors,
/// then rewires each edge with probability `beta`.
///
/// - `beta = 0`: regular lattice (high clustering, long paths)
/// - `beta = 1`: random graph (low clustering, short paths)
/// - `beta ~ 0.1`: small-world (high clustering, short paths)
///
/// # Errors
///
/// Returns [`SanghaError::InvalidNetwork`] if `n < 4`, `k` is odd or zero, or
/// `k >= n`, and [`SanghaError::ComputationError`] if `beta` is not in `[0, 1]`.
///
/// Reference: Watts & Strogatz (1998), *Nature* 393.
#[must_use = "returns the generated network without side effects"]
pub fn watts_strogatz(n: usize, k: usize, beta: f64) -> Result<SocialNetwork> {
    watts_strogatz_with_seed(n, k, beta, 42)
}

/// Generate a Watts-Strogatz small-world network with a caller-supplied PRNG seed.
///
/// Follows the original procedure: lap by lap (`j = 1..=k/2`), the edge from
/// each node `i` to its `j`-th clockwise neighbor is, with probability `beta`,
/// reconnected to a node chosen uniformly at random, excluding self-loops and
/// duplicate edges. A node already linked to every other node keeps its edge.
///
/// See [`watts_strogatz`] for parameter details.
///
/// # Errors
///
/// Returns [`SanghaError::InvalidNetwork`] if `n < 4`, `k` is odd or zero, or
/// `k >= n`, and [`SanghaError::ComputationError`] if `beta` is not in `[0, 1]`.
#[must_use = "returns the generated network without side effects"]
pub fn watts_strogatz_with_seed(n: usize, k: usize, beta: f64, seed: u64) -> Result<SocialNetwork> {
    if n < 4 {
        return Err(SanghaError::InvalidNetwork("need at least 4 nodes".into()));
    }
    if !k.is_multiple_of(2) || k == 0 {
        return Err(SanghaError::InvalidNetwork("k must be even and > 0".into()));
    }
    if k >= n {
        return Err(SanghaError::InvalidNetwork("k must be less than n".into()));
    }
    validate_unit(beta, "beta")?;

    let mut net = SocialNetwork::try_new(n)?;

    // Create ring lattice
    let half_k = k / 2;
    for i in 0..n {
        for j in 1..=half_k {
            net.add_edge(i, (i + j) % n, 1.0)?;
        }
    }

    if beta > 0.0 {
        let mut rng = Lcg::new(seed);
        for j in 1..=half_k {
            for i in 0..n {
                if rng.next_f64() >= beta {
                    continue;
                }
                // Lattice edges are distinct and only node `i` rewires its own
                // clockwise edges, so (i, old) still exists here.
                let old = (i + j) % n;
                if net.edges[i].len() >= n - 1 {
                    continue; // linked to everyone: no valid new endpoint
                }
                let new = loop {
                    let candidate = rng.next_index(n);
                    if candidate != i && !net.edges[i].iter().any(|&(nb, _)| nb == candidate) {
                        break candidate;
                    }
                };
                net.edges[i].retain(|&(nb, _)| nb != old);
                net.edges[old].retain(|&(nb, _)| nb != i);
                net.add_edge(i, new, 1.0)?;
            }
        }
    }

    Ok(net)
}

/// Local clustering coefficient for one node into reusable buffers.
///
/// The network is treated as a simple graph: self-loops and parallel edges
/// are ignored. Each neighbor's adjacency is scanned once and matched against
/// the sorted neighbor set, so a hub costs `O(Σ deg(nb) · log k)` instead of
/// `O(k² · deg)`. The caller must have checked the network's shape.
fn local_clustering(
    network: &SocialNetwork,
    node: usize,
    neighbors: &mut Vec<usize>,
    linked: &mut Vec<usize>,
) -> Result<f64> {
    let n = network.node_count;
    let adjacency = &network.edges[node];
    // Small neighborhoods: dedup on insert and test each pair directly, which
    // beats sorting and binary search at this size. `any` is insensitive to
    // parallel edges, and checking the shorter list assumes the symmetric
    // adjacency that `add_edge` maintains.
    let small = adjacency.len() <= SMALL_NEIGHBORHOOD;
    neighbors.clear();
    neighbors.reserve(adjacency.len());
    for &(j, _) in adjacency {
        if j >= n {
            return Err(node_out_of_bounds(j, n));
        }
        if j != node && !(small && neighbors.contains(&j)) {
            neighbors.push(j);
        }
    }
    if !small {
        neighbors.sort_unstable();
        neighbors.dedup();
    }
    let k = neighbors.len();
    if k < 2 {
        return Ok(0.0);
    }
    let possible = k as f64 * (k as f64 - 1.0) / 2.0;

    if small {
        let mut links = 0usize;
        for (ia, &a) in neighbors.iter().enumerate() {
            for &b in &neighbors[ia + 1..] {
                let (from, to) = if network.edges[a].len() <= network.edges[b].len() {
                    (a, b)
                } else {
                    (b, a)
                };
                if network.edges[from].iter().any(|&(x, _)| x == to) {
                    links += 1;
                }
            }
        }
        return Ok(links as f64 / possible);
    }

    // Count each neighbor pair (a, b), a < b, that is itself linked. A pair
    // is recorded by b's position in `neighbors`, so parallel edges between
    // a and b cannot count it twice.
    let mut links = 0usize;
    for (ia, &a) in neighbors.iter().enumerate() {
        let later = &neighbors[ia + 1..];
        if k <= 64 {
            let mut seen = 0u64;
            for &(b, _) in &network.edges[a] {
                if let Ok(pos) = later.binary_search(&b) {
                    seen |= 1 << pos;
                }
            }
            links += seen.count_ones() as usize;
        } else {
            linked.clear();
            for &(b, _) in &network.edges[a] {
                if later.binary_search(&b).is_ok() {
                    linked.push(b);
                }
            }
            if linked.len() > 1 {
                linked.sort_unstable();
                linked.dedup();
            }
            links += linked.len();
        }
    }

    Ok(links as f64 / possible)
}

/// Local clustering coefficient for a node.
///
/// Fraction of pairs of distinct neighbors that are themselves connected.
/// Self-loops and parallel edges are ignored, and the adjacency is assumed
/// symmetric (as [`SocialNetwork::add_edge`] keeps it). Returns 0.0 for
/// nodes with fewer than two neighbors.
///
/// # Errors
///
/// Returns [`SanghaError::InvalidNetwork`] if `node` or any neighbor index is
/// out of bounds, or the adjacency list does not match `node_count`.
#[must_use = "returns the clustering coefficient without side effects"]
pub fn clustering_coefficient(network: &SocialNetwork, node: usize) -> Result<f64> {
    if node >= network.node_count {
        return Err(node_out_of_bounds(node, network.node_count));
    }
    network.check_shape()?;
    local_clustering(network, node, &mut Vec::new(), &mut Vec::new())
}

/// Average clustering coefficient across all nodes.
///
/// # Errors
///
/// Returns [`SanghaError::InvalidNetwork`] if the network is malformed.
#[must_use = "returns the average clustering coefficient without side effects"]
pub fn average_clustering_coefficient(network: &SocialNetwork) -> Result<f64> {
    if network.node_count == 0 {
        return Ok(0.0);
    }
    network.check_shape()?;
    let mut neighbors = Vec::new();
    let mut linked = Vec::new();
    let mut sum = 0.0;
    for i in 0..network.node_count {
        sum += local_clustering(network, i, &mut neighbors, &mut linked)?;
    }
    Ok(sum / network.node_count as f64)
}

/// Dunbar's number layers: typical social group sizes.
pub const DUNBAR_LAYERS: [usize; 4] = [5, 15, 50, 150];

/// Degree distribution of the network.
///
/// `dist[d]` is the number of nodes with degree `d`.
#[must_use = "returns the degree distribution without side effects"]
pub fn degree_distribution(network: &SocialNetwork) -> Vec<usize> {
    let mut dist = Vec::new();
    for edges in &network.edges {
        let deg = edges.len();
        if deg >= dist.len() {
            dist.resize(deg + 1, 0);
        }
        dist[deg] += 1;
    }
    dist
}

/// Network density: fraction of possible edges that exist.
///
/// `density = 2E / (n * (n - 1))` for undirected graphs.
/// Returns 0.0 for networks with fewer than 2 nodes. Self-loops and parallel
/// edges count toward `E`, so such networks can exceed 1.0.
#[inline]
#[must_use]
pub fn density(network: &SocialNetwork) -> f64 {
    let n = network.node_count;
    if n < 2 {
        return 0.0;
    }
    let e = network.edge_count() as f64;
    2.0 * e / (n as f64 * (n as f64 - 1.0))
}

/// Shortest unweighted path between two nodes via BFS.
///
/// Returns `Ok(None)` if no path exists (disconnected components).
/// Returns the node sequence from `source` to `target` inclusive.
///
/// # Errors
///
/// Returns [`SanghaError::InvalidNetwork`] if `source` or `target` >= `node_count`,
/// or the network is malformed.
#[must_use = "returns the path without side effects"]
pub fn shortest_path(
    network: &SocialNetwork,
    source: usize,
    target: usize,
) -> Result<Option<Vec<usize>>> {
    let n = network.node_count;
    if source >= n || target >= n {
        return Err(node_out_of_bounds(source.max(target), n));
    }
    network.check_shape()?;
    if source == target {
        return Ok(Some(vec![source]));
    }

    // parent[v] == UNREACHED means "not visited"; the source is its own parent.
    let mut parent = vec![UNREACHED; n];
    let mut queue = VecDeque::new();
    parent[source] = source;
    queue.push_back(source);

    while let Some(current) = queue.pop_front() {
        for &(neighbor, _) in &network.edges[current] {
            let slot = parent
                .get_mut(neighbor)
                .ok_or_else(|| node_out_of_bounds(neighbor, n))?;
            if *slot != UNREACHED {
                continue;
            }
            *slot = current;
            if neighbor == target {
                let mut path = vec![target];
                let mut node = target;
                while node != source {
                    node = parent[node];
                    path.push(node);
                }
                path.reverse();
                return Ok(Some(path));
            }
            queue.push_back(neighbor);
        }
    }

    Ok(None)
}

/// BFS hop distances from `source` into `dist` (`UNREACHED` if unreachable).
///
/// `dist` must be `node_count` long and is fully overwritten; `queue` is
/// scratch space. The caller must have checked the network's shape.
fn bfs_distances(
    network: &SocialNetwork,
    source: usize,
    dist: &mut [usize],
    queue: &mut VecDeque<usize>,
) -> Result<()> {
    dist.fill(UNREACHED);
    queue.clear();
    dist[source] = 0;
    queue.push_back(source);

    while let Some(current) = queue.pop_front() {
        let next = dist[current] + 1;
        for &(neighbor, _) in &network.edges[current] {
            let slot = dist
                .get_mut(neighbor)
                .ok_or_else(|| node_out_of_bounds(neighbor, network.node_count))?;
            if *slot == UNREACHED {
                *slot = next;
                queue.push_back(neighbor);
            }
        }
    }
    Ok(())
}

/// Mean shortest path length over all reachable pairs.
///
/// Only counts pairs `(i, j)` where `i < j` and a path exists.
/// Returns 0.0 if no pairs are reachable.
///
/// **Complexity**: O(n * (n + E)) — runs BFS from every node.
///
/// # Errors
///
/// Returns [`SanghaError::InvalidNetwork`] if the network is malformed.
#[must_use = "returns the average path length without side effects"]
pub fn average_path_length(network: &SocialNetwork) -> Result<f64> {
    let n = network.node_count;
    if n < 2 {
        return Ok(0.0);
    }
    network.check_shape()?;

    let mut dist = vec![UNREACHED; n];
    let mut queue = VecDeque::with_capacity(n);
    let mut total_dist: u128 = 0;
    let mut pair_count: u128 = 0;

    for source in 0..n {
        bfs_distances(network, source, &mut dist, &mut queue)?;
        for &d in dist.iter().skip(source + 1).filter(|&&d| d != UNREACHED) {
            total_dist += d as u128;
            pair_count += 1;
        }
    }

    if pair_count == 0 {
        Ok(0.0)
    } else {
        Ok(total_dist as f64 / pair_count as f64)
    }
}

/// Betweenness centrality for a single node.
///
/// Fraction of shortest paths between all pairs `(s, t)` that pass through `node`,
/// normalized by `(n-1)(n-2)/2` for undirected graphs.
///
/// `C_B(v) = Σ_{s≠v≠t} σ_st(v) / σ_st`
///
/// Computed with Brandes' (2001) dependency accumulation, reusing one set of
/// buffers across all sources. Parallel edges and self-loops are ignored.
///
/// **Complexity**: O(n * (n + E)).
///
/// # Errors
///
/// Returns [`SanghaError::InvalidNetwork`] if `node` >= `node_count`, or the
/// network is malformed, and [`SanghaError::ComputationError`] if the number
/// of shortest paths overflows `f64`.
///
/// Reference: Freeman (1977), *Sociometry* 40(1); Brandes (2001),
/// *Journal of Mathematical Sociology* 25(2).
#[must_use = "returns the betweenness centrality without side effects"]
pub fn betweenness_centrality(network: &SocialNetwork, node: usize) -> Result<f64> {
    let n = network.node_count;
    if node >= n {
        return Err(node_out_of_bounds(node, n));
    }
    network.check_shape()?;
    if n < 3 {
        return Ok(0.0);
    }

    let mut dist = vec![UNREACHED; n];
    let mut sigma = vec![0.0_f64; n]; // number of shortest paths from s
    let mut delta = vec![0.0_f64; n]; // dependency of s on each node
    let mut predecessors: Vec<Vec<usize>> = vec![Vec::new(); n];
    let mut order: Vec<usize> = Vec::with_capacity(n); // nodes in BFS order
    let mut queue: VecDeque<usize> = VecDeque::with_capacity(n);
    let mut centrality = 0.0;

    for s in 0..n {
        if s == node {
            continue;
        }

        // Reset only what the previous source touched.
        for &v in &order {
            dist[v] = UNREACHED;
            sigma[v] = 0.0;
            delta[v] = 0.0;
            predecessors[v].clear();
        }
        order.clear();

        dist[s] = 0;
        sigma[s] = 1.0;
        queue.push_back(s);

        while let Some(current) = queue.pop_front() {
            order.push(current);
            let next = dist[current] + 1;
            for &(neighbor, _) in &network.edges[current] {
                let slot = dist
                    .get_mut(neighbor)
                    .ok_or_else(|| node_out_of_bounds(neighbor, n))?;
                if *slot == UNREACHED {
                    *slot = next;
                    queue.push_back(neighbor);
                }
                // All of `current`'s entries for `neighbor` are seen now, so a
                // parallel edge shows up as `current` already being last.
                if *slot == next && predecessors[neighbor].last() != Some(&current) {
                    sigma[neighbor] += sigma[current];
                    predecessors[neighbor].push(current);
                }
            }
        }

        // Back-propagation of dependencies, farthest nodes first.
        for &w in order.iter().rev() {
            let coefficient = (1.0 + delta[w]) / sigma[w];
            for &pred in &predecessors[w] {
                delta[pred] += sigma[pred] * coefficient;
            }
        }

        centrality += delta[node];
    }

    // Each unordered pair {s, t} was counted from both endpoints, so dividing
    // by (n-1)(n-2) is the usual (n-1)(n-2)/2 normalization. (In f64: the
    // product overflows usize on 32-bit targets past ~65k nodes.)
    let norm = (n - 1) as f64 * (n - 2) as f64;
    // Path counts overflow to infinity only past ~2^1024 shortest paths.
    finite_result(centrality / norm, "betweenness centrality")
}

/// Generate a Barabási-Albert scale-free network with the default seed (42).
///
/// Starts with `m` fully-connected nodes, then adds `n - m` nodes each
/// connecting to `m` distinct existing nodes with probability proportional to
/// degree. With `m = 1` the seed is a single isolated node, so the first
/// newcomer attaches to it; the result is a tree with `n - 1` edges.
///
/// # Errors
///
/// Returns [`SanghaError::InvalidNetwork`] if `n < 2`, `m < 1`, or `m >= n`.
///
/// Reference: Barabási & Albert (1999), *Science* 286.
#[must_use = "returns the generated network without side effects"]
pub fn barabasi_albert(n: usize, m: usize) -> Result<SocialNetwork> {
    barabasi_albert_with_seed(n, m, 42)
}

/// Generate a Barabási-Albert scale-free network with a caller-supplied PRNG seed.
///
/// See [`barabasi_albert`] for parameter details. For `m >= 2`, the network
/// produced for a given seed is identical to sangha 1.0.
///
/// # Errors
///
/// Returns [`SanghaError::InvalidNetwork`] if `n < 2`, `m < 1`, or `m >= n`.
#[must_use = "returns the generated network without side effects"]
pub fn barabasi_albert_with_seed(n: usize, m: usize, seed: u64) -> Result<SocialNetwork> {
    if n < 2 {
        return Err(SanghaError::InvalidNetwork("need at least 2 nodes".into()));
    }
    if m < 1 {
        return Err(SanghaError::InvalidNetwork("m must be >= 1".into()));
    }
    if m >= n {
        return Err(SanghaError::InvalidNetwork("m must be less than n".into()));
    }

    let mut net = SocialNetwork::try_new(n)?;
    let mut rng = Lcg::new(seed);

    // Start with m fully-connected nodes
    for i in 0..m {
        for j in (i + 1)..m {
            net.add_edge(i, j, 1.0)?;
        }
    }

    // Degree-weighted sampling list: each node appears once per edge end
    // (2 per edge: m(m-1) for the seed clique plus 2m per newcomer).
    let mut stubs: Vec<usize> = Vec::new();
    let stub_count = m
        .checked_mul(2)
        .and_then(|two_m| two_m.checked_mul(n))
        .ok_or_else(|| allocation_failed(usize::MAX))?;
    stubs
        .try_reserve_exact(stub_count)
        .map_err(|_| allocation_failed(stub_count))?;
    for (i, neighbors) in net.edges.iter().enumerate().take(m) {
        stubs.extend(core::iter::repeat_n(i, neighbors.len()));
    }

    let mut targets = Vec::with_capacity(m);
    for new_node in m..n {
        targets.clear();
        if stubs.is_empty() {
            // Only for m == 1: the seed node has no edges yet.
            targets.push(0);
        } else {
            // The stub list always holds at least m distinct nodes, so this
            // rejection loop terminates.
            while targets.len() < m {
                let target = stubs[rng.next_index(stubs.len())];
                if !targets.contains(&target) {
                    targets.push(target);
                }
            }
        }

        for &target in &targets {
            net.add_edge(new_node, target, 1.0)?;
            stubs.push(new_node);
            stubs.push(target);
        }
    }

    Ok(net)
}

#[cfg(test)]
mod tests {
    use super::*;

    /// FNV-1a over the adjacency lists, for "identical network" regression tests.
    fn fingerprint(net: &SocialNetwork) -> u64 {
        let mut h: u64 = 1_469_598_103_934_665_603;
        for (i, nb) in net.edges.iter().enumerate() {
            for &(j, _) in nb {
                h = (h ^ (((i as u64) << 32) | j as u64)).wrapping_mul(1_099_511_628_211);
            }
        }
        h
    }

    fn complete_graph(n: usize) -> SocialNetwork {
        let mut net = SocialNetwork::new(n);
        for i in 0..n {
            for j in (i + 1)..n {
                net.add_edge(i, j, 1.0).unwrap();
            }
        }
        net
    }

    /// Edges of a WS network that are not ring-lattice edges.
    fn rewired_edges(net: &SocialNetwork, half_k: usize) -> usize {
        let n = net.node_count;
        let mut count = 0;
        for (i, nb) in net.edges.iter().enumerate() {
            for &(j, _) in nb {
                let d = (j + n - i) % n;
                if d.min(n - d) > half_k {
                    count += 1;
                }
            }
        }
        count / 2
    }

    #[test]
    fn test_empty_network() {
        let net = SocialNetwork::new(10);
        assert_eq!(net.node_count, 10);
        assert_eq!(net.edge_count(), 0);
        assert!((net.average_degree() - 0.0).abs() < 1e-10);
    }

    #[test]
    fn test_add_edge() {
        let mut net = SocialNetwork::new(5);
        net.add_edge(0, 1, 1.0).unwrap();
        assert_eq!(net.degree(0).unwrap(), 1);
        assert_eq!(net.degree(1).unwrap(), 1);
        assert_eq!(net.edge_count(), 1);
    }

    #[test]
    fn test_add_edge_rejects_non_finite_weight() {
        let mut net = SocialNetwork::new(2);
        assert!(net.add_edge(0, 1, f64::NAN).is_err());
        assert!(net.add_edge(0, 1, f64::INFINITY).is_err());
        assert_eq!(net.edge_count(), 0);
    }

    #[test]
    fn test_watts_strogatz_regular() {
        // beta=0: regular lattice
        let net = watts_strogatz(20, 4, 0.0).unwrap();
        assert_eq!(net.node_count, 20);
        // Each node should have degree 4 in regular lattice
        for i in 0..20 {
            assert_eq!(net.degree(i).unwrap(), 4);
        }
    }

    #[test]
    fn test_watts_strogatz_clustering() {
        // Ring lattice clustering: 3(k-2) / (4(k-1)) = 0.5 for k = 4
        let net = watts_strogatz(20, 4, 0.0).unwrap();
        let cc = average_clustering_coefficient(&net).unwrap();
        assert!((cc - 0.5).abs() < 1e-12, "{cc}");
    }

    #[test]
    fn test_watts_strogatz_rewiring_rate_matches_beta() {
        // Regression: 1.0 drew its uniform from [0, 0.5), rewiring ~2β of edges
        // (2969 of 5000 here). Expected β·E = 1500, sd ≈ 32.
        let net = watts_strogatz_with_seed(1000, 10, 0.3, 42).unwrap();
        let rewired = rewired_edges(&net, 5);
        assert!((1350..=1650).contains(&rewired), "rewired {rewired}");
        assert_eq!(net.edge_count(), 5000); // rewiring preserves the edge count
    }

    #[test]
    fn test_watts_strogatz_full_rewiring() {
        let net = watts_strogatz_with_seed(200, 6, 1.0, 7).unwrap();
        assert_eq!(net.edge_count(), 600);
        // Random endpoints: only a few land back on lattice positions.
        assert!(rewired_edges(&net, 3) > 550);
    }

    #[test]
    fn test_watts_strogatz_invalid_beta() {
        assert!(watts_strogatz(20, 4, -0.1).is_err());
        assert!(watts_strogatz(20, 4, 1.1).is_err());
        assert!(watts_strogatz(20, 4, f64::NAN).is_err());
    }

    #[test]
    fn test_watts_strogatz_saturated_node_terminates() {
        // n = 5, k = 4: every node is already linked to all others, so no edge
        // can be rewired. Must not loop forever.
        let net = watts_strogatz_with_seed(5, 4, 1.0, 3).unwrap();
        assert_eq!(net.edge_count(), 10);
        assert!((density(&net) - 1.0).abs() < 1e-12);
    }

    #[test]
    fn test_clustering_coefficient_complete() {
        // Complete graph of 4 nodes: clustering = 1.0
        let net = complete_graph(4);
        let cc = clustering_coefficient(&net, 0).unwrap();
        assert!((cc - 1.0).abs() < 1e-10);
    }

    #[test]
    fn test_clustering_ignores_self_loops_and_parallel_edges() {
        // Triangle 0-1-2 plus pendant 3 on node 0: C(0) = 1 / 3.
        let mut net = SocialNetwork::new(4);
        net.add_edge(0, 1, 1.0).unwrap();
        net.add_edge(0, 2, 1.0).unwrap();
        net.add_edge(1, 2, 1.0).unwrap();
        net.add_edge(0, 3, 1.0).unwrap();
        let plain = clustering_coefficient(&net, 0).unwrap();
        assert!((plain - 1.0 / 3.0).abs() < 1e-12);

        net.add_edge(0, 0, 1.0).unwrap(); // self-loop
        net.add_edge(0, 1, 1.0).unwrap(); // parallel edge
        net.add_edge(1, 2, 1.0).unwrap(); // parallel edge between neighbors
        let noisy = clustering_coefficient(&net, 0).unwrap();
        assert!((noisy - plain).abs() < 1e-12, "{noisy}");
    }

    #[test]
    fn test_clustering_large_neighborhood_with_parallel_edges() {
        // Hub with 100 neighbors (> 64, the bitmask path's limit) arranged in
        // a ring, plus parallel ring edges: 100 links of 4950 pairs.
        let mut net = SocialNetwork::new(101);
        for i in 1..=100 {
            net.add_edge(0, i, 1.0).unwrap();
            let next = if i == 100 { 1 } else { i + 1 };
            net.add_edge(i, next, 1.0).unwrap();
            net.add_edge(i, next, 1.0).unwrap();
        }
        let cc = clustering_coefficient(&net, 0).unwrap();
        assert!((cc - 100.0 / 4950.0).abs() < 1e-15, "{cc}");
        // A ring node: neighbors {0, i-1, i+1}, links 0-(i-1) and 0-(i+1).
        let ring = clustering_coefficient(&net, 5).unwrap();
        assert!((ring - 2.0 / 3.0).abs() < 1e-15, "{ring}");
    }

    #[test]
    fn test_clustering_star_hub_is_zero() {
        let mut net = SocialNetwork::new(6);
        for i in 1..6 {
            net.add_edge(0, i, 1.0).unwrap();
        }
        assert_eq!(clustering_coefficient(&net, 0).unwrap(), 0.0);
    }

    #[test]
    fn test_degree_distribution() {
        let mut net = SocialNetwork::new(4);
        net.add_edge(0, 1, 1.0).unwrap();
        net.add_edge(0, 2, 1.0).unwrap();
        let dist = degree_distribution(&net);
        // node 0: degree 2, nodes 1,2: degree 1, node 3: degree 0
        assert_eq!(dist[0], 1); // 1 node with degree 0
        assert_eq!(dist[1], 2); // 2 nodes with degree 1
        assert_eq!(dist[2], 1); // 1 node with degree 2
    }

    #[test]
    fn test_dunbar_layers() {
        assert_eq!(DUNBAR_LAYERS, [5, 15, 50, 150]);
    }

    #[test]
    fn test_network_serde_roundtrip() {
        let mut net = SocialNetwork::new(3);
        net.add_edge(0, 1, 0.5).unwrap();
        net.add_edge(2, 2, -1.5).unwrap();
        let json = serde_json::to_string(&net).unwrap();
        let back: SocialNetwork = serde_json::from_str(&json).unwrap();
        assert_eq!(net, back);
    }

    #[test]
    fn test_network_deserialize_rejects_malformed() {
        // Too few adjacency lists for node_count.
        let short = r#"{"node_count":3,"edges":[[],[]]}"#;
        assert!(serde_json::from_str::<SocialNetwork>(short).is_err());
        // Neighbor index out of bounds.
        let oob = r#"{"node_count":2,"edges":[[[5,1.0]],[]]}"#;
        assert!(serde_json::from_str::<SocialNetwork>(oob).is_err());
    }

    #[test]
    fn test_malformed_network_errors_instead_of_panicking() {
        let mut net = SocialNetwork::new(3);
        net.add_edge(0, 1, 1.0).unwrap();
        net.edges[1].push((9, 1.0)); // hand-edited: dangling neighbor
        assert!(net.validate().is_err());
        assert!(clustering_coefficient(&net, 1).is_err());
        assert!(average_clustering_coefficient(&net).is_err());
        assert!(shortest_path(&net, 0, 2).is_err());
        assert!(average_path_length(&net).is_err());
        assert!(betweenness_centrality(&net, 0).is_err());

        let mut short = SocialNetwork::new(3);
        short.edges.pop(); // fewer lists than nodes
        assert!(short.degree(2).is_err());
        assert!(short.add_edge(0, 2, 1.0).is_err());
        assert!(clustering_coefficient(&short, 2).is_err());
        assert!(shortest_path(&short, 0, 2).is_err());
    }

    #[test]
    fn test_add_edge_out_of_bounds() {
        let mut net = SocialNetwork::new(3);
        assert!(net.add_edge(0, 5, 1.0).is_err());
    }

    #[test]
    fn test_self_loop_edge_count() {
        let mut net = SocialNetwork::new(3);
        net.add_edge(0, 0, 1.0).unwrap(); // self-loop
        net.add_edge(0, 1, 1.0).unwrap(); // normal edge
        assert_eq!(net.edge_count(), 2);
    }

    #[test]
    fn test_watts_strogatz_with_seed_deterministic() {
        let net1 = super::watts_strogatz_with_seed(20, 4, 0.3, 123).unwrap();
        let net2 = super::watts_strogatz_with_seed(20, 4, 0.3, 123).unwrap();
        assert_eq!(net1, net2);
    }

    #[test]
    fn test_watts_strogatz_different_seeds_differ() {
        let net1 = super::watts_strogatz_with_seed(20, 4, 0.5, 1).unwrap();
        let net2 = super::watts_strogatz_with_seed(20, 4, 0.5, 999).unwrap();
        assert_ne!(fingerprint(&net1), fingerprint(&net2));
    }

    #[test]
    fn test_watts_strogatz_error_too_few_nodes() {
        assert!(watts_strogatz(3, 2, 0.0).is_err());
    }

    #[test]
    fn test_watts_strogatz_error_odd_k() {
        assert!(watts_strogatz(10, 3, 0.0).is_err());
    }

    #[test]
    fn test_watts_strogatz_error_k_ge_n() {
        assert!(watts_strogatz(6, 6, 0.0).is_err());
    }

    #[test]
    fn test_watts_strogatz_no_multi_edges() {
        // With high beta, rewiring shouldn't create duplicate edges or self-loops
        for seed in 0..20 {
            let net = watts_strogatz_with_seed(10, 4, 1.0, seed).unwrap();
            for (node, neighbors) in net.edges.iter().enumerate() {
                let mut seen = std::collections::HashSet::new();
                for &(nb, _) in neighbors {
                    assert_ne!(nb, node, "self-loop at {node}");
                    assert!(seen.insert(nb), "duplicate edge {node}->{nb}");
                }
            }
        }
    }

    #[test]
    fn test_clustering_coefficient_isolated() {
        let net = SocialNetwork::new(5);
        let cc = clustering_coefficient(&net, 0).unwrap();
        assert!((cc - 0.0).abs() < 1e-10);
    }

    #[test]
    fn test_clustering_coefficient_out_of_bounds() {
        let net = SocialNetwork::new(3);
        assert!(clustering_coefficient(&net, 5).is_err());
    }

    #[test]
    fn test_average_clustering_empty() {
        let net = SocialNetwork::new(0);
        let cc = average_clustering_coefficient(&net).unwrap();
        assert!((cc - 0.0).abs() < 1e-10);
    }

    #[test]
    fn test_average_clustering_matches_per_node() {
        let net = barabasi_albert_with_seed(120, 3, 9).unwrap();
        let mean: f64 = (0..120)
            .map(|i| clustering_coefficient(&net, i).unwrap())
            .sum::<f64>()
            / 120.0;
        let avg = average_clustering_coefficient(&net).unwrap();
        assert!((avg - mean).abs() < 1e-12);
    }

    #[test]
    fn test_degree_distribution_empty() {
        let net = SocialNetwork::new(0);
        let dist = degree_distribution(&net);
        assert!(dist.is_empty());
    }

    #[test]
    fn test_degree_out_of_bounds() {
        let net = SocialNetwork::new(3);
        assert!(net.degree(5).is_err());
    }

    #[test]
    fn test_zero_node_network() {
        let net = SocialNetwork::new(0);
        assert_eq!(net.node_count, 0);
        assert_eq!(net.edge_count(), 0);
        assert!((net.average_degree() - 0.0).abs() < 1e-10);
    }

    // --- density ---

    #[test]
    fn test_density_complete_graph() {
        let net = complete_graph(5);
        assert!((density(&net) - 1.0).abs() < 1e-10);
    }

    #[test]
    fn test_density_empty() {
        let net = SocialNetwork::new(10);
        assert!((density(&net) - 0.0).abs() < 1e-10);
    }

    #[test]
    fn test_density_single_node() {
        let net = SocialNetwork::new(1);
        assert!((density(&net) - 0.0).abs() < 1e-10);
    }

    // --- shortest_path ---

    #[test]
    fn test_shortest_path_direct() {
        let mut net = SocialNetwork::new(3);
        net.add_edge(0, 1, 1.0).unwrap();
        net.add_edge(1, 2, 1.0).unwrap();
        let path = shortest_path(&net, 0, 1).unwrap().unwrap();
        assert_eq!(path, vec![0, 1]);
    }

    #[test]
    fn test_shortest_path_indirect() {
        let mut net = SocialNetwork::new(4);
        net.add_edge(0, 1, 1.0).unwrap();
        net.add_edge(1, 2, 1.0).unwrap();
        net.add_edge(2, 3, 1.0).unwrap();
        let path = shortest_path(&net, 0, 3).unwrap().unwrap();
        assert_eq!(path, vec![0, 1, 2, 3]);
    }

    #[test]
    fn test_shortest_path_takes_shortcut() {
        // Ring 0-1-2-3-4-5-0: shortest 0 → 4 goes backwards through 5.
        let mut net = SocialNetwork::new(6);
        for i in 0..6 {
            net.add_edge(i, (i + 1) % 6, 1.0).unwrap();
        }
        let path = shortest_path(&net, 0, 4).unwrap().unwrap();
        assert_eq!(path, vec![0, 5, 4]);
    }

    #[test]
    fn test_shortest_path_no_path() {
        let net = SocialNetwork::new(3); // disconnected
        assert!(shortest_path(&net, 0, 2).unwrap().is_none());
    }

    #[test]
    fn test_shortest_path_self() {
        let net = SocialNetwork::new(3);
        let path = shortest_path(&net, 1, 1).unwrap().unwrap();
        assert_eq!(path, vec![1]);
    }

    #[test]
    fn test_shortest_path_out_of_bounds() {
        let net = SocialNetwork::new(3);
        assert!(shortest_path(&net, 0, 10).is_err());
    }

    // --- average_path_length ---

    #[test]
    fn test_average_path_length_complete() {
        let net = complete_graph(5);
        let apl = average_path_length(&net).unwrap();
        assert!((apl - 1.0).abs() < 1e-10);
    }

    #[test]
    fn test_average_path_length_line() {
        // 0-1-2-3: distances = {01:1, 02:2, 03:3, 12:1, 13:2, 23:1} = 10/6
        let mut net = SocialNetwork::new(4);
        net.add_edge(0, 1, 1.0).unwrap();
        net.add_edge(1, 2, 1.0).unwrap();
        net.add_edge(2, 3, 1.0).unwrap();
        let apl = average_path_length(&net).unwrap();
        assert!((apl - 10.0 / 6.0).abs() < 1e-10);
    }

    #[test]
    fn test_average_path_length_disconnected() {
        // Two components: {0,1} and {2,3}
        let mut net = SocialNetwork::new(4);
        net.add_edge(0, 1, 1.0).unwrap();
        net.add_edge(2, 3, 1.0).unwrap();
        let apl = average_path_length(&net).unwrap();
        // Only 2 reachable pairs, both distance 1
        assert!((apl - 1.0).abs() < 1e-10);
    }

    // --- betweenness_centrality ---

    #[test]
    fn test_betweenness_centrality_star_center() {
        // Star: center node 0 connected to 1,2,3,4
        let mut net = SocialNetwork::new(5);
        for i in 1..5 {
            net.add_edge(0, i, 1.0).unwrap();
        }
        let bc = betweenness_centrality(&net, 0).unwrap();
        assert!((bc - 1.0).abs() < 1e-10);
    }

    #[test]
    fn test_betweenness_centrality_leaf() {
        let mut net = SocialNetwork::new(5);
        for i in 1..5 {
            net.add_edge(0, i, 1.0).unwrap();
        }
        let bc = betweenness_centrality(&net, 1).unwrap();
        assert!((bc - 0.0).abs() < 1e-10);
    }

    #[test]
    fn test_betweenness_centrality_line_middle() {
        // 0-1-2: node 1 is on all paths between 0 and 2
        let mut net = SocialNetwork::new(3);
        net.add_edge(0, 1, 1.0).unwrap();
        net.add_edge(1, 2, 1.0).unwrap();
        let bc = betweenness_centrality(&net, 1).unwrap();
        assert!((bc - 1.0).abs() < 1e-10);
    }

    #[test]
    fn test_betweenness_centrality_path_of_five() {
        // Path 0-1-2-3-4. Unnormalized: node 1 → 3 pairs, node 2 → 4 pairs.
        // Normalized by (n-1)(n-2)/2 = 6.
        let mut net = SocialNetwork::new(5);
        for i in 0..4 {
            net.add_edge(i, i + 1, 1.0).unwrap();
        }
        assert!((betweenness_centrality(&net, 1).unwrap() - 3.0 / 6.0).abs() < 1e-12);
        assert!((betweenness_centrality(&net, 2).unwrap() - 4.0 / 6.0).abs() < 1e-12);
        assert!((betweenness_centrality(&net, 0).unwrap()).abs() < 1e-12);
    }

    #[test]
    fn test_betweenness_centrality_split_paths() {
        // Square 0-1-2-3-0: two shortest paths between opposite corners, so
        // each corner carries half of one pair: 0.5 / 3.
        let mut net = SocialNetwork::new(4);
        for i in 0..4 {
            net.add_edge(i, (i + 1) % 4, 1.0).unwrap();
        }
        for v in 0..4 {
            let bc = betweenness_centrality(&net, v).unwrap();
            assert!((bc - 0.5 / 3.0).abs() < 1e-12, "{v}: {bc}");
        }
    }

    #[test]
    fn test_betweenness_ignores_parallel_edges_and_self_loops() {
        // Square 0-1-2-3-0 has betweenness 1/6 everywhere; doubling 0-1 and
        // adding a self-loop must not change it (1.1 review: was 2/9).
        let mut net = SocialNetwork::new(4);
        for i in 0..4 {
            net.add_edge(i, (i + 1) % 4, 1.0).unwrap();
        }
        net.add_edge(0, 1, 1.0).unwrap();
        net.add_edge(2, 2, 1.0).unwrap();
        for v in 0..4 {
            let bc = betweenness_centrality(&net, v).unwrap();
            assert!((bc - 0.5 / 3.0).abs() < 1e-12, "{v}: {bc}");
        }
    }

    #[test]
    fn test_huge_generators_are_error_not_panic() {
        assert!(watts_strogatz(usize::MAX, 2, 0.0).is_err());
        assert!(barabasi_albert(usize::MAX, 1).is_err());
        assert!(barabasi_albert(usize::MAX, usize::MAX - 1).is_err());
    }

    #[test]
    fn test_clustering_small_and_large_paths_agree() {
        // Same 20-node neighborhood seen through both code paths: a hub with
        // 20 neighbors (large path) vs. a 12-neighbor subset (small path).
        let mut net = SocialNetwork::new(21);
        for i in 1..=20 {
            net.add_edge(0, i, 1.0).unwrap();
        }
        for i in (1..=20).step_by(2) {
            net.add_edge(i, i + 1, 1.0).unwrap(); // 10 links among neighbors
        }
        let big = clustering_coefficient(&net, 0).unwrap();
        assert!((big - 10.0 / 190.0).abs() < 1e-15, "{big}");

        let mut small = SocialNetwork::new(13);
        for i in 1..=12 {
            small.add_edge(0, i, 1.0).unwrap();
        }
        for i in (1..=12).step_by(2) {
            small.add_edge(i, i + 1, 1.0).unwrap();
            small.add_edge(i, i + 1, 1.0).unwrap(); // parallel: still one link
        }
        let little = clustering_coefficient(&small, 0).unwrap();
        assert!((little - 6.0 / 66.0).abs() < 1e-15, "{little}");
    }

    #[test]
    fn test_betweenness_centrality_out_of_bounds() {
        let net = SocialNetwork::new(3);
        assert!(betweenness_centrality(&net, 5).is_err());
    }

    // --- barabasi_albert ---

    #[test]
    fn test_barabasi_albert_node_count() {
        let net = barabasi_albert_with_seed(50, 3, 42).unwrap();
        assert_eq!(net.node_count, 50);
    }

    #[test]
    fn test_barabasi_albert_edge_count() {
        // m*(m-1)/2 initial edges + (n-m)*m added edges
        let n = 50;
        let m = 3;
        let net = barabasi_albert_with_seed(n, m, 42).unwrap();
        let expected = m * (m - 1) / 2 + (n - m) * m;
        assert_eq!(net.edge_count(), expected);
    }

    #[test]
    fn test_barabasi_albert_m1_is_a_tree() {
        // Regression: 1.0 produced a network with no edges at all for m = 1.
        let net = barabasi_albert_with_seed(20, 1, 42).unwrap();
        assert_eq!(net.edge_count(), 19);
        // A connected graph with n - 1 edges is a tree: every node reachable.
        for v in 1..20 {
            assert!(shortest_path(&net, 0, v).unwrap().is_some());
        }
    }

    #[test]
    fn test_barabasi_albert_seeded_output_unchanged_from_1_0() {
        // Fingerprints recorded from sangha 1.0.0: seeded worlds must not
        // change shape across the upgrade.
        let cases = [
            (100, 3, 42, 294, 0xcd21_6911_0e5e_bc87_u64),
            (50, 2, 7, 97, 0x1a7a_68a8_1053_4a8b),
            (30, 5, 123, 135, 0x69d9_84e6_4473_e205),
        ];
        for (n, m, seed, edges, fnv) in cases {
            let net = barabasi_albert_with_seed(n, m, seed).unwrap();
            assert_eq!(net.edge_count(), edges);
            assert_eq!(fingerprint(&net), fnv, "ba({n},{m},{seed})");
        }
    }

    #[test]
    fn test_barabasi_albert_deterministic() {
        let net1 = barabasi_albert_with_seed(30, 2, 123).unwrap();
        let net2 = barabasi_albert_with_seed(30, 2, 123).unwrap();
        assert_eq!(net1, net2);
    }

    #[test]
    fn test_barabasi_albert_different_seeds() {
        let net1 = barabasi_albert_with_seed(30, 2, 1).unwrap();
        let net2 = barabasi_albert_with_seed(30, 2, 999).unwrap();
        let dist1 = degree_distribution(&net1);
        let dist2 = degree_distribution(&net2);
        assert_ne!(dist1, dist2);
    }

    #[test]
    fn test_barabasi_albert_power_law() {
        // Scale-free: max degree should be much larger than average
        let net = barabasi_albert_with_seed(200, 3, 42).unwrap();
        let avg = net.average_degree();
        let max_deg = (0..200).map(|i| net.degree(i).unwrap()).max().unwrap();
        assert!(max_deg as f64 > avg * 2.0);
    }

    #[test]
    fn test_barabasi_albert_invalid_params() {
        assert!(barabasi_albert(1, 1).is_err()); // n < 2
        assert!(barabasi_albert(5, 0).is_err()); // m < 1
        assert!(barabasi_albert(5, 5).is_err()); // m >= n
    }
}
