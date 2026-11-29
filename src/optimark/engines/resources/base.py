"""Contracts and serializable results for resource analysis."""

from collections.abc import Mapping
from dataclasses import asdict, dataclass, field
from typing import Any, Literal, Protocol


@dataclass(frozen=True)
class ResourceFinding:
    """One resource observation supported by collected measurements."""

    rule: str
    code: str
    severity: str
    message: str
    evidence: Mapping[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ResourceRecommendation:
    """Advisory resource guidance tied to explicit evidence."""

    code: str
    summary: str
    evidence: Mapping[str, Any] = field(default_factory=dict)
    next_steps: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ResourceRuleResult:
    """Per-rule metric coverage and findings."""

    name: str
    status: Literal["available", "partially_available", "unavailable", "disabled"]
    available_metrics: list[str] = field(default_factory=list)
    unavailable_metrics: list[str] = field(default_factory=list)
    findings: list[ResourceFinding] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "status": self.status,
            "available_metrics": list(self.available_metrics),
            "unavailable_metrics": list(self.unavailable_metrics),
            "findings": [finding.to_dict() for finding in self.findings],
        }


@dataclass
class ResourceAnalysisResult:
    """Capability-aware output from one resource analysis run."""

    status: Literal["completed", "partial", "unavailable", "disabled", "completed_with_errors"]
    rules: list[ResourceRuleResult] = field(default_factory=list)
    findings: list[ResourceFinding] = field(default_factory=list)
    recommendations: list[ResourceRecommendation] = field(default_factory=list)
    errors: list[dict[str, str]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "rules": [item.to_dict() for item in self.rules],
            "findings": [item.to_dict() for item in self.findings],
            "recommendations": [item.to_dict() for item in self.recommendations],
            "errors": [dict(item) for item in self.errors],
        }


class ResourceRule(Protocol):
    name: str
    enabled: bool

    def analyze(self, evidence: Any) -> ResourceRuleResult: ...


__all__ = ["ResourceFinding", "ResourceRecommendation", "ResourceRuleResult", "ResourceAnalysisResult", "ResourceRule"]
