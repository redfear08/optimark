"""Shared contracts and result types for DataFrame quality checks."""

from collections.abc import Mapping
from dataclasses import asdict, dataclass, field
from typing import Any, Literal, Protocol


@dataclass
class QualityCheckResult:
    """Result from one configured check, including its method and cost notes."""

    name: str
    status: Literal["passed", "issues_found", "unavailable"]
    metrics: Mapping[str, Any] = field(default_factory=dict)
    issues: list[Mapping[str, Any]] = field(default_factory=list)
    method: str | None = None
    cost: str | None = None
    message: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class QualityRule(Protocol):
    """Contract for a quality rule operating on a caller-supplied DataFrame."""

    name: str
    enabled: bool

    def analyze(self, dataframe: Any) -> QualityCheckResult:
        """Return a result without constructing or owning a SparkSession."""


__all__ = ["QualityCheckResult", "QualityRule"]
