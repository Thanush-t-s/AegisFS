"""Observational fusion of rule and anomaly results; never performs actions.

The three fixed strategies are candidates for validation, not calibrated risk
scores. A missing inference always falls back to the existing rule decision.
"""
from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class HybridAssessment:
    alerted: bool
    strategy: str
    quality: str
    evidence_completeness: str
    limitations: tuple[str, ...]


def assess_hybrid(result, ml, strategy='rule_only'):
    if strategy not in ('rule_only', 'rule_or_anomaly', 'rule_and_anomaly'):
        raise ValueError('unsupported hybrid strategy')
    rule = result.assessment.severity in ('medium', 'high', 'critical')
    state = getattr(ml, 'state', None)
    score, threshold = getattr(ml, 'score', None), getattr(ml, 'threshold', None)
    available = (state in ('anomaly_observed', 'inlier_observed')
                 and all(isinstance(value, (int, float)) and not isinstance(value, bool)
                         and isfinite(value) for value in (score, threshold)))
    if available:
        available = (score < threshold) == (state == 'anomaly_observed')
    limitations = set(result.assessment.limitations)
    if not available:
        alerted = rule
        limitations.add('ml_inference_unavailable_rule_fallback')
    elif strategy == 'rule_or_anomaly':
        alerted = rule or state == 'anomaly_observed'
    elif strategy == 'rule_and_anomaly':
        alerted = rule and state == 'anomaly_observed'
    else:
        alerted = rule
    limitations.add('anomaly_is_not_malware_or_a_probability')
    return HybridAssessment(alerted, strategy, result.assessment.quality,
                            result.assessment.evidence_completeness,
                            tuple(sorted(limitations)))
