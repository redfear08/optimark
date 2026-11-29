"""Transparent, heuristic severity and evidence-strength scoring."""

from dataclasses import dataclass

from ..models.finding import Finding


SEVERITY_WEIGHTS = {"critical": 1.0, "high": 0.8, "medium": 0.6, "low": 0.4, "info": 0.2}
_LEGACY_SEVERITY = {"error": "high", "warning": "medium", "info": "info"}


@dataclass(frozen=True)
class FindingScore:
    severity: str
    confidence: float
    priority_score: float
    formula: str = "severity_weight * evidence_confidence"
    caveat: str = "Heuristic priority for review order; not a probability or measured impact."

    def to_dict(self) -> dict[str, object]:
        return {
            "severity": self.severity,
            "confidence": self.confidence,
            "priority_score": self.priority_score,
            "formula": self.formula,
            "caveat": self.caveat,
        }


def normalize_severity(severity: object) -> str:
    value = str(severity or "info").lower()
    value = _LEGACY_SEVERITY.get(value, value)
    return value if value in SEVERITY_WEIGHTS else "info"


def infer_confidence(evidence: object, provenance: object = None) -> float:
    """Return an explicit heuristic based on evidence presence and traceability."""
    if not evidence:
        return 0.4
    if isinstance(provenance, dict) and provenance.get("source_ids"):
        return 0.9
    if isinstance(provenance, dict) and provenance.get("source") in ("spark_rest", "event_log", "dataframe_check", "execution_plan"):
        return 0.85
    return 0.7


def score_finding(finding: Finding) -> FindingScore:
    severity = normalize_severity(finding.severity)
    return FindingScore(severity, float(finding.confidence),
                        round(SEVERITY_WEIGHTS[severity] * finding.confidence, 4))


__all__ = ["FindingScore", "SEVERITY_WEIGHTS", "normalize_severity", "infer_confidence", "score_finding"]
