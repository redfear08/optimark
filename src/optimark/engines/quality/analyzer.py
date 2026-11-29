"""Run only configured quality checks against a caller-supplied DataFrame."""

from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any, Literal

from ...config import QualityConfig
from .base import QualityCheckResult, QualityRule
from .rules import QUALITY_RULES, build_quality_rules


@dataclass
class QualityAnalysisResult:
    status: Literal["completed", "disabled"]
    checks: list[QualityCheckResult] = field(default_factory=list)
    skipped_checks: list[dict[str, str]] = field(default_factory=list)
    errors: list[dict[str, str]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "checks": [check.to_dict() for check in self.checks],
            "skipped_checks": [dict(item) for item in self.skipped_checks],
            "errors": [dict(item) for item in self.errors],
        }


class QualityAnalyzer:
    """Orchestrate opt-in checks without creating Spark sessions or actions itself."""

    def __init__(
        self,
        rules: Iterable[QualityRule] | None = None,
        config: QualityConfig | None = None,
    ) -> None:
        self.config = config if config is not None else QualityConfig()
        if not isinstance(self.config, QualityConfig):
            raise TypeError("config must be a QualityConfig")
        self.rules = tuple(rules) if rules is not None else build_quality_rules(self.config)

    def analyze(self, dataframe: Any) -> QualityAnalysisResult:
        result = QualityAnalysisResult(status="completed")
        if not self.config.enabled:
            result.status = "disabled"
            result.skipped_checks = [
                {"check": name, "reason": "quality engine is disabled"}
                for name in self._known_names()
            ]
            return result

        seen: set[str] = set()
        for rule in self.rules:
            name = self._rule_name(rule)
            seen.add(name)
            setting = self.config.rules.get(name)
            enabled = setting.enabled if setting is not None else False
            if name == "profiling" and enabled and not self.config.profiling_enabled:
                result.skipped_checks.append(
                    {"check": name, "reason": "profiling_enabled is false"}
                )
                continue
            if not enabled or not getattr(rule, "enabled", False):
                result.skipped_checks.append(
                    {"check": name, "reason": "check is not enabled in QualityConfig.rules"}
                )
                continue
            try:
                check = rule.analyze(dataframe)
                if not isinstance(check, QualityCheckResult):
                    raise TypeError("quality rules must return QualityCheckResult")
                result.checks.append(check)
            except Exception as exc:
                result.errors.append(
                    {"check": name, "error_type": type(exc).__name__, "message": str(exc)}
                )

        if rules_missing := (set(self.config.rules) - seen):
            result.skipped_checks.extend(
                {"check": name, "reason": "configured check implementation was not supplied"}
                for name in sorted(rules_missing)
            )
        return result

    @staticmethod
    def _rule_name(rule: QualityRule) -> str:
        name = getattr(rule, "name", None)
        return name if isinstance(name, str) and name.strip() else type(rule).__name__

    def _known_names(self) -> list[str]:
        return sorted(
            set(QUALITY_RULES)
            | set(self.config.rules)
            | {self._rule_name(rule) for rule in self.rules}
        )


__all__ = ["QualityAnalysisResult", "QualityAnalyzer"]
