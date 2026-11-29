"""Capability-aware orchestration for resource analysis evidence."""

from collections.abc import Iterable
from typing import Any

from ...config import ResourceConfig
from .base import ResourceAnalysisResult, ResourceRule, ResourceRuleResult
from .cpu import CpuRule
from .executors import ExecutorsRule
from .memory import MemoryRule
from .optimization import OptimizationRule


class ResourceAnalyzer:
    """Analyze already-collected Spark metrics; never collect or invent them."""

    def __init__(self, rules: Iterable[ResourceRule] | None = None,
                 config: ResourceConfig | None = None) -> None:
        self.config = config if config is not None else ResourceConfig()
        if not isinstance(self.config, ResourceConfig):
            raise TypeError("config must be a ResourceConfig")
        self.rules = tuple(rules) if rules is not None else self._build_rules()

    def _build_rules(self) -> tuple[ResourceRule, ...]:
        known = {"executors": {"imbalance_ratio"}, "memory": {"high_memory_ratio"}, "cpu": set()}
        for rule_name, settings in self.config.rules.items():
            supported = known.get(rule_name)
            if supported is None:
                raise ValueError(f"Unknown resource rule {rule_name!r}")
            unknown = set(settings.thresholds) - supported
            if unknown:
                raise ValueError(f"Unknown threshold(s) for {rule_name!r}: {', '.join(sorted(unknown))}")
        executor_settings = self.config.rules.get("executors")
        memory_settings = self.config.rules.get("memory")
        executor_threshold = executor_settings.thresholds.get("imbalance_ratio", 2.0) if executor_settings else 2.0
        memory_threshold = memory_settings.thresholds.get("high_memory_ratio", 0.9) if memory_settings else 0.9
        if executor_threshold < 1:
            raise ValueError("executors.imbalance_ratio must be at least 1")
        if memory_threshold > 1:
            raise ValueError("memory.high_memory_ratio must be at most 1")
        return (ExecutorsRule(imbalance_ratio=float(executor_threshold)),
                MemoryRule(high_memory_ratio=float(memory_threshold)), CpuRule())

    def analyze(self, evidence: Any) -> ResourceAnalysisResult:
        names = [self._name(rule, index) for index, rule in enumerate(self.rules)]
        if not self.config.enabled:
            return ResourceAnalysisResult("disabled", rules=[ResourceRuleResult(name, "disabled") for name in names])
        result = ResourceAnalysisResult("completed")
        for index, rule in enumerate(self.rules):
            name = names[index]
            settings = self.config.rules.get(name)
            enabled = settings.enabled if settings and settings.enabled is not None else getattr(rule, "enabled", True)
            if not enabled:
                result.rules.append(ResourceRuleResult(name, "disabled"))
                continue
            try:
                item = rule.analyze(evidence)
                if not isinstance(item, ResourceRuleResult):
                    raise TypeError(f"Rule {name!r} must return ResourceRuleResult")
                result.rules.append(item)
                result.findings.extend(item.findings)
            except Exception as exc:
                result.errors.append({"rule": name, "error_type": type(exc).__name__, "message": str(exc)})
        result.recommendations = OptimizationRule().analyze(result.findings)
        states = [item.status for item in result.rules if item.status != "disabled"]
        if result.errors:
            result.status = "completed_with_errors"
        elif states and all(state == "unavailable" for state in states):
            result.status = "unavailable"
        elif any(state in ("unavailable", "partially_available") for state in states):
            result.status = "partial"
        return result

    @staticmethod
    def _name(rule: ResourceRule, index: int) -> str:
        name = getattr(rule, "name", None)
        return name if isinstance(name, str) and name.strip() else f"rule_{index + 1}"


__all__ = ["ResourceAnalyzer"]
