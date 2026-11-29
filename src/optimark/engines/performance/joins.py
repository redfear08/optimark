"""Classify join operators found in an execution plan."""

from collections.abc import Mapping
import re
from typing import Any

from .analyzer import Finding
from .rules import metadata_for


_JOIN_OPERATORS = (
    "BroadcastHashJoin",
    "SortMergeJoin",
    "ShuffledHashJoin",
    "BroadcastNestedLoopJoin",
)
_JOIN_PATTERN = re.compile(r"\b(" + "|".join(_JOIN_OPERATORS) + r")\b")


class JoinRule:
    """Report plan join strategies and keep recommendations conditional."""

    name = "joins"

    def __init__(self, *, enabled: bool | None = None) -> None:
        defaults = metadata_for(self.name)
        self.enabled = defaults.enabled_by_default if enabled is None else enabled
        if not isinstance(self.enabled, bool):
            raise TypeError("enabled must be a bool")

    def analyze(self, evidence: Any) -> list[Finding]:
        counts = self._operator_counts(evidence)
        findings = []
        for operator in _JOIN_OPERATORS:
            count = counts.get(operator, 0)
            if count <= 0:
                continue
            findings.append(
                Finding(
                    rule=self.name,
                    severity="info" if operator != "BroadcastNestedLoopJoin" else "warning",
                    message=f"Execution plan contains {operator}",
                    evidence={
                        "operator": operator,
                        "count": count,
                        "recommendation": (
                            "Review join inputs, estimates, and plan statistics before changing strategy; "
                            "the operator alone does not establish a bottleneck."
                        ),
                    },
                )
            )
        return findings

    @classmethod
    def _operator_counts(cls, evidence: Any) -> dict[str, int]:
        if not isinstance(evidence, Mapping):
            return {}
        operators = evidence.get("operators")
        counts: dict[str, int] = {}
        if isinstance(operators, Mapping):
            for name in _JOIN_OPERATORS:
                raw_count = operators.get(name, 0)
                if isinstance(raw_count, int) and not isinstance(raw_count, bool) and raw_count > 0:
                    counts[name] = raw_count
        plans = evidence.get("plans")
        plan_text = ""
        if isinstance(plans, Mapping):
            physical = plans.get("physical_plan")
            if isinstance(physical, str):
                plan_text = physical
        if not plan_text:
            raw = evidence.get("physical_plan", evidence.get("plan"))
            if isinstance(raw, str):
                plan_text = raw
        parsed_counts: dict[str, int] = {}
        for operator in _JOIN_PATTERN.findall(plan_text):
            parsed_counts[operator] = parsed_counts.get(operator, 0) + 1
        for operator, count in parsed_counts.items():
            counts[operator] = max(counts.get(operator, 0), count)
        return counts


__all__ = ["JoinRule"]
