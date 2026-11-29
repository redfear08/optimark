"""Common finding model shared by Optimark's analysis engines."""

from collections.abc import Mapping
from dataclasses import asdict, dataclass, field
import json
import math
from typing import Any, Literal


Severity = Literal["critical", "high", "medium", "low", "info"]


@dataclass(frozen=True)
class Finding:
    """A normalized observation with evidence and source provenance.

    Confidence is an explainable evidence-strength heuristic in the range
    0..1. It is not a statistical probability.
    """

    engine: str
    rule: str
    code: str
    message: str
    severity: Severity
    confidence: float
    evidence: Mapping[str, Any] = field(default_factory=dict)
    provenance: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for name in ("engine", "rule", "code", "message"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string")
        if self.severity not in ("critical", "high", "medium", "low", "info"):
            raise ValueError("severity must be critical, high, medium, low, or info")
        if isinstance(self.confidence, bool) or not isinstance(self.confidence, (int, float)):
            raise TypeError("confidence must be a number")
        if not math.isfinite(float(self.confidence)) or not 0 <= self.confidence <= 1:
            raise ValueError("confidence must be between 0 and 1")
        if not isinstance(self.evidence, Mapping) or not isinstance(self.provenance, Mapping):
            raise TypeError("evidence and provenance must be mappings")

    @property
    def finding_id(self) -> str:
        """Stable identifier derived from source-independent finding content."""
        payload = json.dumps(
            {"code": self.code, "evidence": self.evidence},
            sort_keys=True, separators=(",", ":"), default=repr,
        )
        import hashlib
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]

    def to_dict(self) -> dict[str, Any]:
        result = asdict(self)
        result["finding_id"] = self.finding_id
        return result


__all__ = ["Finding", "Severity"]
