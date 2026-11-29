"""Orchestrate enabled performance rules over already-collected evidence."""

from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass, field
from typing import Any, Literal, Protocol

from ...config import PerformanceConfig


@dataclass(frozen=True)
class Finding:
    """One evidence-backed observation produced by a performance rule."""

    rule: str
    severity: str
    message: str
    evidence: Mapping[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class RuleError:
    """A rule failure that did not prevent other enabled rules from running."""

    rule: str
    error_type: str
    message: str

    def to_dict(self) -> dict[str, str]:
        return asdict(self)


@dataclass
class PerformanceAnalysisResult:
    """Stable result shape returned for enabled, disabled, and partial runs."""

    status: Literal["completed", "completed_with_errors", "disabled"]
    findings: list[Finding] = field(default_factory=list)
    rules_run: list[str] = field(default_factory=list)
    rules_skipped: list[str] = field(default_factory=list)
    errors: list[RuleError] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "findings": [finding.to_dict() for finding in self.findings],
            "rules_run": list(self.rules_run),
            "rules_skipped": list(self.rules_skipped),
            "errors": [error.to_dict() for error in self.errors],
        }


class PerformanceRule(Protocol):
    """Contract implemented by each independently enabled analysis rule."""

    name: str
    enabled: bool

    def analyze(self, evidence: Any) -> Iterable[Finding]:
        """Return findings without collecting additional Spark data."""


class PerformanceAnalyzer:
    """Run configured rules against evidence supplied by the caller."""

    def __init__(
        self,
        rules: Iterable[PerformanceRule] | None = None,
        config: PerformanceConfig | None = None,
    ) -> None:
        self.config = config if config is not None else PerformanceConfig()
        if not isinstance(self.config, PerformanceConfig):
            raise TypeError("config must be a PerformanceConfig")
        if rules is None:
            from .rules import build_default_rules

            self.rules = build_default_rules(self.config)
        else:
            self.rules = tuple(rules)
            for name, settings in self.config.rules.items():
                if settings.thresholds:
                    raise ValueError(
                        "Per-rule threshold overrides require the built-in rules; "
                        "omit the explicit rules argument or configure the rule directly"
                    )

    def analyze(self, evidence: Any) -> PerformanceAnalysisResult:
        """Run enabled rules and return findings, skips, and isolated errors."""
        rule_names = [self._rule_name(rule, index) for index, rule in enumerate(self.rules)]
        if not self.config.enabled:
            return PerformanceAnalysisResult(
                status="disabled",
                rules_skipped=rule_names,
            )

        result = PerformanceAnalysisResult(status="completed")
        for index, rule in enumerate(self.rules):
            name = rule_names[index]
            override = self.config.rules.get(name)
            enabled = (
                override.enabled
                if override is not None and override.enabled is not None
                else getattr(rule, "enabled", False)
            )
            if not enabled:
                result.rules_skipped.append(name)
                continue

            result.rules_run.append(name)
            try:
                findings = rule.analyze(evidence)
                for finding in findings:
                    if not isinstance(finding, Finding):
                        raise TypeError(
                            f"Rule {name!r} returned {type(finding).__name__}; "
                            "rules must return Finding instances"
                        )
                    result.findings.append(finding)
            except Exception as exc:
                result.errors.append(
                    RuleError(
                        rule=name,
                        error_type=type(exc).__name__,
                        message=str(exc),
                    )
                )

        if result.errors:
            result.status = "completed_with_errors"
        return result

    @staticmethod
    def _rule_name(rule: PerformanceRule, index: int) -> str:
        name = getattr(rule, "name", None)
        if isinstance(name, str) and name.strip():
            return name
        return f"rule_{index + 1}"


__all__ = [
    "Finding",
    "RuleError",
    "PerformanceAnalysisResult",
    "PerformanceRule",
    "PerformanceAnalyzer",
]
