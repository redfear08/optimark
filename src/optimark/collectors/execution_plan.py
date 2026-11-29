"""Capture and summarize plans exposed by a Spark DataFrame."""

from collections import Counter
from collections.abc import Mapping
from contextlib import redirect_stdout
from io import StringIO
import re
from typing import Any

from ..exceptions import CollectionError
from .base import BaseCollector, Capability


# Match operator names as plan nodes, allowing Spark's optional whole-stage
# markers (for example ``*(2) SortMergeJoin``) before the operator.
_OPERATOR_NAMES = (
    "BroadcastHashJoin",
    "BroadcastNestedLoopJoin",
    "ShuffledHashJoin",
    "SortMergeJoin",
    "CartesianProduct",
    "BroadcastExchange",
    "ShuffleExchange",
    "Exchange",
    "Sort",
)
_OPERATOR_PATTERN = re.compile(
    r"(?:^|\s)(?:\*\(\d+\)\s*)?(" + "|".join(_OPERATOR_NAMES) + r")(?=\s|$)"
)
_PLAN_SECTIONS = (
    ("Parsed Logical Plan", "parsed_logical_plan"),
    ("Analyzed Logical Plan", "analyzed_logical_plan"),
    ("Optimized Logical Plan", "optimized_logical_plan"),
    ("Physical Plan", "physical_plan"),
)


class ExecutionPlanCollector(BaseCollector):
    """Collect explain output and operator counts from a supplied DataFrame.

    The collector does not trigger a Spark action. Plan text can contain query
    details, so callers should handle the returned plan fields as sensitive.
    """

    def __init__(self, dataframe: Any) -> None:
        self.dataframe = dataframe

    @property
    def name(self) -> str:
        return "execution_plan"

    @property
    def capabilities(self) -> Mapping[str, Capability]:
        explain = getattr(self.dataframe, "explain", None)
        if not callable(explain):
            return {
                "execution_plan": Capability(
                    available=False,
                    reason="The supplied DataFrame does not provide explain()",
                )
            }
        return {"execution_plan": Capability(available=True)}

    def collect(self) -> dict[str, Any]:
        capability = self.capabilities["execution_plan"]
        if not capability.available:
            raise CollectionError(capability.reason or "Execution plan explain is unavailable")

        output = StringIO()
        try:
            with redirect_stdout(output):
                self.dataframe.explain(mode="extended")
        except Exception as exc:
            raise CollectionError("Could not capture the Spark execution plan") from exc

        captured = output.getvalue().strip()
        plans = self._split_plan_sections(captured)
        physical_plan = plans.get("physical_plan", "")
        operators = Counter(_OPERATOR_PATTERN.findall(physical_plan))

        return {
            "plans": plans,
            "operators": dict(operators),
            "operator_count": sum(operators.values()),
        }

    @staticmethod
    def _split_plan_sections(output: str) -> dict[str, str]:
        """Split explain text into plan sections recognized across Spark versions."""
        lines = output.splitlines()
        headers: list[tuple[int, str, str]] = []
        for index, line in enumerate(lines):
            normalized = line.strip().strip("=").strip()
            for header, key in _PLAN_SECTIONS:
                if normalized.startswith(header):
                    headers.append((index, header, key))
                    break
        plans: dict[str, str] = {}

        for start, _, key in headers:
            next_starts = [idx for idx, _, _ in headers if idx > start]
            end = min(next_starts, default=len(lines))
            section = "\n".join(lines[start + 1 : end]).strip()
            if section:
                plans[key] = section

        # Preserve output from Spark implementations with different headings.
        if not plans and output:
            plans["explain_output"] = output
        return plans
