//! Trust and reputation — trust propagation, reputation aggregation, decay, betrayal.

use alloc::format;
use alloc::vec;
use alloc::vec::Vec;
use serde::{Deserialize, Serialize};

use crate::error::{Result, SanghaError, validate_finite, validate_non_negative};
use crate::math::exp;

/// Check a trust level is finite and in `[-1, 1]`.
#[inline]
fn validate_trust_level(level: f64, name: &str) -> Result<()> {
    validate_finite(level, name)?;
    if (-1.0..=1.0).contains(&level) {
        Ok(())
    } else {
        Err(SanghaError::ComputationError(format!(
            "{name} must be in [-1, 1], got {level}"
        )))
    }
}

/// Error for an agent index outside the network (cold path).
#[cold]
#[inline(never)]
fn agent_out_of_bounds(index: usize, agent_count: usize) -> SanghaError {
    SanghaError::ComputationError(format!(
        "agent index {index} out of bounds for {agent_count} agents"
    ))
}

/// A directed trust relationship between two agents.
///
/// `trust_level` ranges from -1.0 (complete distrust) to 1.0 (complete trust).
///
/// Deserialization validates invariants automatically.
#[derive(Debug, Clone, Copy, PartialEq, Serialize)]
#[non_exhaustive]
pub struct TrustRelation {
    /// Index of the trusting agent.
    pub truster: usize,
    /// Index of the trusted agent.
    pub trustee: usize,
    /// Trust level in \[-1, 1\].
    pub trust_level: f64,
}

impl<'de> Deserialize<'de> for TrustRelation {
    fn deserialize<D: serde::Deserializer<'de>>(
        deserializer: D,
    ) -> core::result::Result<Self, D::Error> {
        #[derive(Deserialize)]
        struct Raw {
            truster: usize,
            trustee: usize,
            trust_level: f64,
        }
        let raw = Raw::deserialize(deserializer)?;
        TrustRelation::new(raw.truster, raw.trustee, raw.trust_level)
            .map_err(serde::de::Error::custom)
    }
}

impl TrustRelation {
    /// Create a new trust relation.
    ///
    /// # Errors
    ///
    /// Returns error if `trust_level` is not in \[-1, 1\] or not finite.
    pub fn new(truster: usize, trustee: usize, trust_level: f64) -> Result<Self> {
        validate_trust_level(trust_level, "trust_level")?;
        Ok(Self {
            truster,
            trustee,
            trust_level,
        })
    }
}

/// A directed weighted network representing trust between agents.
///
/// Unlike [`crate::network::SocialNetwork`], trust is asymmetric:
/// agent A trusting agent B does not imply B trusts A. Each ordered pair has
/// at most one relation; [`TrustNetwork::add_trust`] updates it in place.
///
/// Deserialization validates invariants automatically (see
/// [`TrustNetwork::validate`]).
#[derive(Debug, Clone, PartialEq, Serialize)]
#[non_exhaustive]
pub struct TrustNetwork {
    /// Number of agents.
    pub agent_count: usize,
    /// Directed adjacency list: `relations[i]` contains `(target, trust_level)` pairs.
    pub relations: Vec<Vec<(usize, f64)>>,
}

impl<'de> Deserialize<'de> for TrustNetwork {
    fn deserialize<D: serde::Deserializer<'de>>(
        deserializer: D,
    ) -> core::result::Result<Self, D::Error> {
        #[derive(Deserialize)]
        struct Raw {
            agent_count: usize,
            relations: Vec<Vec<(usize, f64)>>,
        }
        let raw = Raw::deserialize(deserializer)?;
        let net = TrustNetwork {
            agent_count: raw.agent_count,
            relations: raw.relations,
        };
        net.validate().map_err(serde::de::Error::custom)?;
        Ok(net)
    }
}

impl TrustNetwork {
    /// Create an empty trust network with `n` agents.
    #[must_use]
    pub fn new(n: usize) -> Self {
        Self {
            agent_count: n,
            relations: vec![Vec::new(); n],
        }
    }

    /// O(1) structural check: one relation list per agent.
    #[inline]
    fn check_shape(&self) -> Result<()> {
        if self.relations.len() == self.agent_count {
            Ok(())
        } else {
            Err(SanghaError::ComputationError(format!(
                "relations length {} != agent_count {}",
                self.relations.len(),
                self.agent_count
            )))
        }
    }

    /// Check both indices are in range and the network is well-shaped.
    #[inline]
    fn check_pair(&self, truster: usize, trustee: usize) -> Result<()> {
        if truster >= self.agent_count || trustee >= self.agent_count {
            return Err(agent_out_of_bounds(truster.max(trustee), self.agent_count));
        }
        self.check_shape()
    }

    /// Set the directed trust from `truster` to `trustee`.
    ///
    /// If a relation already exists it is updated in place (sangha 1.0
    /// appended a duplicate, so [`TrustNetwork::get_trust`] kept returning the
    /// stale first value).
    ///
    /// # Errors
    ///
    /// Returns error if indices are out of bounds or `trust_level` not in \[-1, 1\].
    pub fn add_trust(&mut self, truster: usize, trustee: usize, trust_level: f64) -> Result<()> {
        self.check_pair(truster, trustee)?;
        validate_trust_level(trust_level, "trust_level")?;
        let relations = &mut self.relations[truster];
        match relations.iter_mut().find(|(t, _)| *t == trustee) {
            Some(existing) => existing.1 = trust_level,
            None => relations.push((trustee, trust_level)),
        }
        Ok(())
    }

    /// Get trust level from `truster` to `trustee`, or `None` if no relation exists.
    ///
    /// # Errors
    ///
    /// Returns error if indices are out of bounds.
    #[must_use = "returns the trust level without side effects"]
    pub fn get_trust(&self, truster: usize, trustee: usize) -> Result<Option<f64>> {
        self.check_pair(truster, trustee)?;
        Ok(self.relations[truster]
            .iter()
            .find(|&&(t, _)| t == trustee)
            .map(|&(_, level)| level))
    }

    /// Validate that this network is well-formed.
    ///
    /// Deserialization calls this automatically; call it yourself after
    /// editing the public fields directly.
    ///
    /// # Errors
    ///
    /// Returns error if relations length mismatches agent_count, or any trust
    /// level is out of range or non-finite.
    pub fn validate(&self) -> Result<()> {
        self.check_shape()?;
        for (i, neighbors) in self.relations.iter().enumerate() {
            for &(target, level) in neighbors {
                if target >= self.agent_count {
                    return Err(SanghaError::ComputationError(format!(
                        "relations[{i}] has target {target} out of bounds"
                    )));
                }
                validate_trust_level(level, "trust_level")?;
            }
        }
        Ok(())
    }
}

/// Aggregated reputation score for an agent.
#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
#[non_exhaustive]
pub struct ReputationScore {
    /// Agent index.
    pub agent: usize,
    /// Reputation score (typically in \[-1, 1\]).
    pub score: f64,
}

impl ReputationScore {
    /// Create a new reputation score.
    #[inline]
    #[must_use]
    pub fn new(agent: usize, score: f64) -> Self {
        Self { agent, score }
    }
}

/// Exponential decay of trust over time without reinforcement.
///
/// `decayed_trust = trust_level * exp(-decay_rate * time_steps)`
///
/// # Errors
///
/// Returns error if `trust_level` not in \[-1, 1\], or `time_steps` or
/// `decay_rate` are negative or non-finite.
///
/// Reference: Golbeck (2005), *Computing and Applying Trust in Web-based Social Networks*.
#[inline]
#[must_use = "returns the decayed trust without side effects"]
pub fn trust_decay(trust_level: f64, time_steps: f64, decay_rate: f64) -> Result<f64> {
    validate_trust_level(trust_level, "trust_level")?;
    validate_non_negative(time_steps, "time_steps")?;
    validate_non_negative(decay_rate, "decay_rate")?;
    Ok(trust_level * exp(-decay_rate * time_steps))
}

/// Compute trust after a betrayal event.
///
/// `new_trust = max(-1, current_trust - severity * |current_trust|)`
///
/// Trust drops by `severity` times its magnitude: positive trust shrinks
/// toward zero (`t · (1 - s)`) and existing distrust deepens (`t · (1 + s)`,
/// floored at -1). Betrayal never raises trust; sangha 1.0 applied
/// `t · (1 - s)` to negative trust too, which *weakened* distrust.
///
/// Captures the asymmetry of trust: hard to build, easy to destroy.
///
/// # Errors
///
/// Returns error if `current_trust` not in \[-1, 1\] or `severity` not in \[0, 1\].
#[inline]
#[must_use = "returns the new trust level without side effects"]
pub fn betrayal_impact(current_trust: f64, severity: f64) -> Result<f64> {
    validate_trust_level(current_trust, "current_trust")?;
    validate_finite(severity, "severity")?;
    if !(0.0..=1.0).contains(&severity) {
        return Err(SanghaError::ComputationError(format!(
            "severity must be in [0, 1], got {severity}"
        )));
    }
    Ok((current_trust - severity * current_trust.abs()).max(-1.0))
}

/// Aggregate reputation of a target agent from all who have a trust relation to it.
///
/// Reputation is the weighted mean of trust opinions, weighted by absolute trust
/// (stronger opinions count more):
///
/// `R(t) = Σ trust(i,t) * |trust(i,t)| / Σ |trust(i,t)|`
///
/// Returns score 0.0 if no agent has a trust relation to the target.
///
/// # Errors
///
/// Returns error if `target` >= `agent_count`.
///
/// Reference: Resnick et al. (2000), *Reputation Systems*, CACM 43(12).
#[must_use = "returns the reputation score without side effects"]
pub fn reputation_aggregate(network: &TrustNetwork, target: usize) -> Result<ReputationScore> {
    if target >= network.agent_count {
        return Err(SanghaError::ComputationError(
            "target agent index out of bounds".into(),
        ));
    }

    let mut weighted_sum = 0.0;
    let mut weight_total = 0.0;

    for neighbors in &network.relations {
        for &(t, level) in neighbors {
            if t == target {
                let w = level.abs();
                weighted_sum += level * w;
                weight_total += w;
            }
        }
    }

    let score = if weight_total > 0.0 {
        weighted_sum / weight_total
    } else {
        0.0
    };

    Ok(ReputationScore::new(target, score))
}

/// Compute indirect trust from source to target via trust transitivity.
///
/// Uses discounted path product: for each path `P = (e_1, ..., e_k)` with `k <= max_hops`:
/// `path_trust(P) = Π trust(e_i) * decay^k`
///
/// Returns the maximum path trust over all paths of length <= `max_hops`.
/// Returns 0.0 if no path exists within the hop limit.
/// Returns 1.0 if `source == target` (implicit self-trust).
///
/// Signs multiply, so two distrust edges make a trusting path (structural
/// balance: the enemy of my enemy is my friend). If the target is reachable
/// only through distrust, the result is negative.
///
/// The search runs layer by layer and prunes a partial path only when another
/// one reaching the same node in no more hops dominates it for every
/// continuation: it keeps each node's largest value and, in signed networks,
/// also its smallest, since a later negative edge flips the order. The result
/// is therefore exact and independent of edge order (sangha 1.0 kept only the
/// largest value, which made signed networks order-dependent), and each hop
/// costs at most `O(n + E)`.
///
/// # Errors
///
/// Returns error if `source` or `target` >= `agent_count`, `max_hops` is 0,
/// `decay` is not in (0, 1\], or the network is malformed.
///
/// Reference: Golbeck (2005), *Computing and Applying Trust in Web-based Social Networks*;
/// Cartwright & Harary (1956), *Psychological Review* 63(5).
#[must_use = "returns the propagated trust without side effects"]
pub fn trust_propagation(
    network: &TrustNetwork,
    source: usize,
    target: usize,
    max_hops: usize,
    decay: f64,
) -> Result<f64> {
    network.check_pair(source, target)?;
    if max_hops == 0 {
        return Err(SanghaError::ComputationError("max_hops must be > 0".into()));
    }
    validate_finite(decay, "decay")?;
    if !(0.0..=1.0).contains(&decay) || decay == 0.0 {
        return Err(SanghaError::ComputationError(format!(
            "decay must be in (0, 1], got {decay}"
        )));
    }

    if source == target {
        return Ok(1.0);
    }

    let n = network.agent_count;
    // Only signed networks need minima: without negative edges a smaller
    // partial product can never become the larger one.
    let signed = network.relations.iter().flatten().any(|&(_, t)| t < 0.0);

    // (max, min) decayed partial-path values committed at each node by
    // earlier layers (paths with no more hops than the current one).
    const UNSEEN: (f64, f64) = (f64::NEG_INFINITY, f64::INFINITY);
    let mut best = vec![UNSEEN; n];
    best[source] = (1.0, 1.0);

    // (max, min) reached at each node by the layer being built. Within a
    // layer any other value is dominated for every continuation, so the
    // frontier holds at most two entries per node.
    let mut layer = vec![UNSEEN; n];
    let mut touched: Vec<usize> = Vec::new();

    // frontier: (node, decayed path value)
    let mut frontier: Vec<(usize, f64)> = vec![(source, 1.0)];

    for _ in 0..max_hops {
        for &(node, value) in &frontier {
            for &(neighbor, edge_trust) in &network.relations[node] {
                let slot = layer
                    .get_mut(neighbor)
                    .ok_or_else(|| agent_out_of_bounds(neighbor, n))?;
                if *slot == UNSEEN {
                    touched.push(neighbor);
                }
                let candidate = value * edge_trust * decay;
                slot.0 = slot.0.max(candidate);
                if signed {
                    slot.1 = slot.1.min(candidate);
                }
            }
        }

        frontier.clear();
        for &v in &touched {
            let (hi, lo) = core::mem::replace(&mut layer[v], UNSEEN);
            let committed = &mut best[v];
            let raises_max = hi > committed.0;
            let lowers_min = signed && lo < committed.1;
            if raises_max {
                committed.0 = hi;
                frontier.push((v, hi));
            }
            if lowers_min {
                committed.1 = lo;
                if !(raises_max && lo == hi) {
                    frontier.push((v, lo));
                }
            }
        }
        touched.clear();

        if frontier.is_empty() {
            break;
        }
    }

    let result = best[target].0;
    if result == f64::NEG_INFINITY {
        Ok(0.0)
    } else {
        Ok(result)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    // --- TrustRelation ---

    #[test]
    fn test_trust_relation_valid() {
        let r = TrustRelation::new(0, 1, 0.5).unwrap();
        assert_eq!(r.truster, 0);
        assert_eq!(r.trustee, 1);
        assert!((r.trust_level - 0.5).abs() < 1e-10);
    }

    #[test]
    fn test_trust_relation_out_of_range() {
        assert!(TrustRelation::new(0, 1, 1.5).is_err());
        assert!(TrustRelation::new(0, 1, -1.5).is_err());
    }

    #[test]
    fn test_trust_relation_nan() {
        assert!(TrustRelation::new(0, 1, f64::NAN).is_err());
    }

    #[test]
    fn test_trust_relation_boundaries() {
        assert!(TrustRelation::new(0, 1, 1.0).is_ok());
        assert!(TrustRelation::new(0, 1, -1.0).is_ok());
        assert!(TrustRelation::new(0, 1, 0.0).is_ok());
    }

    // --- TrustNetwork ---

    #[test]
    fn test_trust_network_add_and_get() {
        let mut net = TrustNetwork::new(3);
        net.add_trust(0, 1, 0.8).unwrap();
        let level = net.get_trust(0, 1).unwrap();
        assert_eq!(level, Some(0.8));
    }

    #[test]
    fn test_trust_network_get_nonexistent() {
        let net = TrustNetwork::new(3);
        assert_eq!(net.get_trust(0, 1).unwrap(), None);
    }

    #[test]
    fn test_trust_network_out_of_bounds() {
        let mut net = TrustNetwork::new(3);
        assert!(net.add_trust(0, 5, 0.5).is_err());
        assert!(net.get_trust(5, 0).is_err());
    }

    #[test]
    fn test_trust_network_asymmetric() {
        let mut net = TrustNetwork::new(3);
        net.add_trust(0, 1, 0.9).unwrap();
        // Reverse direction has no trust
        assert_eq!(net.get_trust(1, 0).unwrap(), None);
    }

    // --- trust_decay ---

    #[test]
    fn test_trust_decay_zero_time() {
        let d = trust_decay(0.8, 0.0, 0.5).unwrap();
        assert!((d - 0.8).abs() < 1e-10);
    }

    #[test]
    fn test_trust_decay_positive() {
        let d = trust_decay(0.8, 10.0, 0.1).unwrap();
        let expected = 0.8 * (-1.0_f64).exp();
        assert!((d - expected).abs() < 1e-10);
    }

    #[test]
    fn test_trust_decay_negative_trust() {
        let d = trust_decay(-0.5, 5.0, 0.2).unwrap();
        assert!(d > -0.5); // decays toward zero
        assert!(d < 0.0); // still negative
    }

    #[test]
    fn test_trust_decay_invalid_rate() {
        assert!(trust_decay(0.5, 1.0, -0.1).is_err());
    }

    // --- betrayal_impact ---

    #[test]
    fn test_betrayal_full_severity() {
        let t = betrayal_impact(0.8, 1.0).unwrap();
        assert!((t - 0.0).abs() < 1e-10);
    }

    #[test]
    fn test_betrayal_zero_severity() {
        let t = betrayal_impact(0.8, 0.0).unwrap();
        assert!((t - 0.8).abs() < 1e-10);
    }

    #[test]
    fn test_betrayal_half() {
        let t = betrayal_impact(0.8, 0.5).unwrap();
        assert!((t - 0.4).abs() < 1e-10);
    }

    #[test]
    fn test_betrayal_invalid_severity() {
        assert!(betrayal_impact(0.5, 1.5).is_err());
        assert!(betrayal_impact(0.5, -0.1).is_err());
    }

    // --- reputation_aggregate ---

    #[test]
    fn test_reputation_unanimous() {
        let mut net = TrustNetwork::new(4);
        net.add_trust(0, 3, 0.8).unwrap();
        net.add_trust(1, 3, 0.8).unwrap();
        net.add_trust(2, 3, 0.8).unwrap();
        let rep = reputation_aggregate(&net, 3).unwrap();
        assert!((rep.score - 0.8).abs() < 1e-10);
    }

    #[test]
    fn test_reputation_mixed() {
        let mut net = TrustNetwork::new(3);
        net.add_trust(0, 2, 0.9).unwrap();
        net.add_trust(1, 2, -0.3).unwrap();
        let rep = reputation_aggregate(&net, 2).unwrap();
        // weighted: (0.9*0.9 + (-0.3)*0.3) / (0.9 + 0.3) = (0.81 - 0.09) / 1.2 = 0.6
        assert!((rep.score - 0.6).abs() < 1e-10);
    }

    #[test]
    fn test_reputation_no_trusters() {
        let net = TrustNetwork::new(3);
        let rep = reputation_aggregate(&net, 0).unwrap();
        assert!((rep.score - 0.0).abs() < 1e-10);
    }

    #[test]
    fn test_reputation_out_of_bounds() {
        let net = TrustNetwork::new(3);
        assert!(reputation_aggregate(&net, 5).is_err());
    }

    // --- trust_propagation ---

    #[test]
    fn test_propagation_direct() {
        let mut net = TrustNetwork::new(3);
        net.add_trust(0, 1, 0.8).unwrap();
        let t = trust_propagation(&net, 0, 1, 3, 0.9).unwrap();
        // Direct: 0.8 * 0.9^1 = 0.72
        assert!((t - 0.72).abs() < 1e-10);
    }

    #[test]
    fn test_propagation_two_hops() {
        let mut net = TrustNetwork::new(3);
        net.add_trust(0, 1, 0.8).unwrap();
        net.add_trust(1, 2, 0.8).unwrap();
        let t = trust_propagation(&net, 0, 2, 3, 1.0).unwrap();
        // 0.8 * 0.8 * 1.0^2 = 0.64
        assert!((t - 0.64).abs() < 1e-10);
    }

    #[test]
    fn test_propagation_no_path() {
        let net = TrustNetwork::new(3);
        let t = trust_propagation(&net, 0, 2, 5, 0.9).unwrap();
        assert!((t - 0.0).abs() < 1e-10);
    }

    #[test]
    fn test_propagation_hop_limit() {
        let mut net = TrustNetwork::new(4);
        net.add_trust(0, 1, 0.8).unwrap();
        net.add_trust(1, 2, 0.8).unwrap();
        net.add_trust(2, 3, 0.8).unwrap();
        // Path exists at 3 hops but max_hops = 2
        let t = trust_propagation(&net, 0, 3, 2, 0.9).unwrap();
        assert!((t - 0.0).abs() < 1e-10);
    }

    #[test]
    fn test_propagation_self() {
        let net = TrustNetwork::new(3);
        let t = trust_propagation(&net, 1, 1, 3, 0.9).unwrap();
        assert!((t - 1.0).abs() < 1e-10);
    }

    #[test]
    fn test_propagation_invalid() {
        let net = TrustNetwork::new(3);
        assert!(trust_propagation(&net, 0, 5, 3, 0.9).is_err()); // OOB
        assert!(trust_propagation(&net, 0, 1, 0, 0.9).is_err()); // max_hops=0
        assert!(trust_propagation(&net, 0, 1, 3, 0.0).is_err()); // decay=0
        assert!(trust_propagation(&net, 0, 1, 3, 1.5).is_err()); // decay>1
    }

    // --- serde roundtrips ---

    #[test]
    fn test_trust_relation_serde_roundtrip() {
        let r = TrustRelation::new(0, 1, 0.7).unwrap();
        let json = serde_json::to_string(&r).unwrap();
        let back: TrustRelation = serde_json::from_str(&json).unwrap();
        assert_eq!(r, back);
    }

    #[test]
    fn test_trust_network_serde_roundtrip() {
        let mut net = TrustNetwork::new(3);
        net.add_trust(0, 1, 0.5).unwrap();
        net.add_trust(2, 0, -1.0).unwrap();
        let json = serde_json::to_string(&net).unwrap();
        let back: TrustNetwork = serde_json::from_str(&json).unwrap();
        assert_eq!(net, back);
    }

    #[test]
    fn test_trust_network_deserialize_rejects_invalid() {
        // Regression: TrustNetwork deserialized unchecked, and a malformed one
        // made trust_propagation panic.
        let short = r#"{"agent_count":3,"relations":[[],[]]}"#;
        assert!(serde_json::from_str::<TrustNetwork>(short).is_err());
        let oob = r#"{"agent_count":2,"relations":[[[7,0.5]],[]]}"#;
        assert!(serde_json::from_str::<TrustNetwork>(oob).is_err());
        let level = r#"{"agent_count":2,"relations":[[[1,1.5]],[]]}"#;
        assert!(serde_json::from_str::<TrustNetwork>(level).is_err());
    }

    #[test]
    fn test_edited_trust_network_errors_instead_of_panicking() {
        let mut net = TrustNetwork::new(3);
        net.add_trust(0, 1, 0.5).unwrap();
        net.relations[1].push((9, 0.5));
        assert!(trust_propagation(&net, 0, 2, 3, 0.9).is_err());

        let mut short = TrustNetwork::new(3);
        short.relations.pop();
        assert!(short.get_trust(2, 0).is_err());
        assert!(short.add_trust(2, 0, 0.5).is_err());
        assert!(trust_propagation(&short, 0, 2, 3, 0.9).is_err());
    }

    #[test]
    fn test_reputation_score_serde_roundtrip() {
        let r = ReputationScore::new(2, 0.75);
        let json = serde_json::to_string(&r).unwrap();
        let back: ReputationScore = serde_json::from_str(&json).unwrap();
        assert_eq!(r, back);
    }

    #[test]
    fn test_add_trust_updates_existing_relation() {
        let mut net = TrustNetwork::new(2);
        net.add_trust(0, 1, 0.9).unwrap();
        net.add_trust(0, 1, 0.2).unwrap();
        assert_eq!(net.get_trust(0, 1).unwrap(), Some(0.2));
        assert_eq!(net.relations[0].len(), 1);
        // Reputation sees one opinion, not two.
        assert!((reputation_aggregate(&net, 1).unwrap().score - 0.2).abs() < 1e-15);
    }

    #[test]
    fn test_betrayal_deepens_distrust() {
        // Regression: 1.0 returned -0.25 here, *raising* trust after betrayal.
        let t = betrayal_impact(-0.5, 0.5).unwrap();
        assert!((t - (-0.75)).abs() < 1e-15);
        assert_eq!(betrayal_impact(-0.8, 1.0).unwrap(), -1.0); // floored
        assert_eq!(betrayal_impact(0.0, 1.0).unwrap(), 0.0);
        // Never increases trust, for any input.
        for i in -10..=10 {
            let t = f64::from(i) / 10.0;
            for j in 0..=10 {
                let s = f64::from(j) / 10.0;
                assert!(betrayal_impact(t, s).unwrap() <= t);
            }
        }
    }

    #[test]
    fn test_propagation_keeps_best_path() {
        // Weak direct edge vs strong two-hop path.
        let mut net = TrustNetwork::new(3);
        net.add_trust(0, 2, 0.1).unwrap();
        net.add_trust(0, 1, 0.9).unwrap();
        net.add_trust(1, 2, 0.9).unwrap();
        let t = trust_propagation(&net, 0, 2, 3, 0.9).unwrap();
        assert!((t - 0.9 * 0.9 * 0.81).abs() < 1e-15);
    }

    #[test]
    fn test_propagation_signed_is_order_independent() {
        // Two 2-hop routes reach X = 3: via 1 (0.1) and via 2 (-0.9); then X
        // distrusts the target 4 (-1). Best: 1 · (-0.9) · (-1) · d³ = 0.9 d³.
        // sangha 1.0 dropped the -0.9 route whenever the 0.1 route was
        // explored first, returning -0.1 d³.
        let build = |via_trust_first: bool| {
            let mut net = TrustNetwork::new(5);
            let (first, second) = if via_trust_first { (1, 2) } else { (2, 1) };
            net.add_trust(0, first, 1.0).unwrap();
            net.add_trust(0, second, 1.0).unwrap();
            net.add_trust(1, 3, 0.1).unwrap();
            net.add_trust(2, 3, -0.9).unwrap();
            net.add_trust(3, 4, -1.0).unwrap();
            net
        };
        let d: f64 = 0.9;
        for order in [true, false] {
            let t = trust_propagation(&build(order), 0, 4, 5, d).unwrap();
            assert!((t - 0.9 * d * d * d).abs() < 1e-15, "order {order}: {t}");
        }
    }

    #[test]
    fn test_propagation_layer_width_is_bounded() {
        // Layered DAG of 20 levels × 8 nodes, fully connected level to level,
        // with signed weights: without per-layer dedup the frontier could grow
        // with the number of improving paths. Must finish fast and match the
        // brute-force maximum on a smaller instance.
        let levels = 20;
        let width = 8;
        let n = levels * width + 1;
        let mut net = TrustNetwork::new(n);
        for l in 0..levels - 1 {
            for a in 0..width {
                for b in 0..width {
                    let w = if (a + b + l) % 3 == 0 {
                        -0.9
                    } else {
                        0.5 + 0.05 * b as f64
                    };
                    net.add_trust(l * width + a, (l + 1) * width + b, w)
                        .unwrap();
                }
            }
        }
        for a in 0..width {
            net.add_trust(n - 1, a, 1.0).unwrap();
        }
        let t = trust_propagation(&net, n - 1, n - 2, levels + 1, 0.95).unwrap();
        assert!(t.is_finite());
        let small = trust_propagation(&net, n - 1, 3 * width + 2, 4, 0.95).unwrap();
        assert!((small - brute_force(&net, n - 1, 3 * width + 2, 4, 0.95)).abs() < 1e-12);
    }

    #[test]
    fn test_propagation_only_distrust_reachable_is_negative() {
        let mut net = TrustNetwork::new(2);
        net.add_trust(0, 1, -0.6).unwrap();
        let t = trust_propagation(&net, 0, 1, 3, 0.5).unwrap();
        assert!((t - (-0.3)).abs() < 1e-15);
    }

    /// Exhaustive max over all walks of 1..=max_hops edges (reference).
    fn brute_force(net: &TrustNetwork, s: usize, t: usize, hops: usize, d: f64) -> f64 {
        fn walk(
            net: &TrustNetwork,
            v: usize,
            t: usize,
            left: usize,
            val: f64,
            d: f64,
            best: &mut f64,
        ) {
            if left == 0 {
                return;
            }
            for &(nb, w) in &net.relations[v] {
                let nv = val * w * d;
                if nb == t && nv > *best {
                    *best = nv;
                }
                walk(net, nb, t, left - 1, nv, d, best);
            }
        }
        let mut best = f64::NEG_INFINITY;
        walk(net, s, t, hops, 1.0, d, &mut best);
        if best == f64::NEG_INFINITY { 0.0 } else { best }
    }

    #[test]
    fn test_propagation_matches_brute_force_on_signed_graphs() {
        let mut x: u64 = 0x2545_f491_4f6c_dd1d;
        let mut rnd = || {
            x ^= x << 13;
            x ^= x >> 7;
            x ^= x << 17;
            x
        };
        for _ in 0..200 {
            let n = 6;
            let mut net = TrustNetwork::new(n);
            for a in 0..n {
                for b in 0..n {
                    if a != b && rnd() % 3 == 0 {
                        let level = (rnd() % 21) as f64 / 10.0 - 1.0;
                        net.add_trust(a, b, level).unwrap();
                    }
                }
            }
            for hops in 1..=4 {
                let fast = trust_propagation(&net, 0, 5, hops, 0.8).unwrap();
                let slow = brute_force(&net, 0, 5, hops, 0.8);
                assert!((fast - slow).abs() < 1e-12, "hops {hops}: {fast} vs {slow}");
            }
        }
    }

    #[test]
    fn test_trust_relation_deserialize_rejects_invalid() {
        // trust_level > 1.0 is invalid
        let json = r#"{"truster":0,"trustee":1,"trust_level":2.0}"#;
        let result: core::result::Result<TrustRelation, _> = serde_json::from_str(json);
        assert!(result.is_err());
    }
}
