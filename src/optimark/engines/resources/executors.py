"""Executor lifecycle and task distribution analysis."""

from collections import Counter
from typing import Any

from .base import ResourceFinding, ResourceRuleResult
from .utils import records, value


class ExecutorsRule:
    name = "executors"
    enabled = True

    def __init__(self, *, imbalance_ratio: float = 2.0) -> None:
        self.imbalance_ratio = imbalance_ratio

    def analyze(self, evidence: Any) -> ResourceRuleResult:
        executors = records(evidence, "executors", "executor_summaries")
        tasks = records(evidence, "tasks", "task_summaries")
        events = records(evidence, "events", "event_records")
        counts = Counter(str(value(task, "executor_id", "executorId", "Executor ID")) for task in tasks
                         if value(task, "executor_id", "executorId", "Executor ID") is not None)
        additions = sum(self._event_kind(event) == "added" for event in events)
        removals = sum(self._event_kind(event) == "removed" for event in events)
        lifecycle_ids = {
            str(value(event, "executor_id", "executorId", "Executor ID", "execId"))
            for event in events
            if self._event_kind(event) in ("added", "removed")
            and value(event, "executor_id", "executorId", "Executor ID", "execId") is not None
        }
        observed = {str(value(executor, "id", "executor_id", "executorId")) for executor in executors
                    if value(executor, "id", "executor_id", "executorId") is not None}
        task_ids = set(counts)
        available = []
        unavailable = []
        findings = []
        if executors:
            available.append("executor_summaries")
        else:
            unavailable.append("executor_summaries")
        if tasks:
            available.append("task_distribution")
            active_counts = [counts[item] for item in observed if counts.get(item, 0) > 0] or list(counts.values())
            if len(active_counts) >= 2 and min(active_counts) > 0:
                ratio = max(active_counts) / min(active_counts)
                if ratio >= self.imbalance_ratio:
                    findings.append(ResourceFinding(
                        self.name, "task_distribution_imbalance", "warning",
                        "Task records are distributed unevenly across observed executors.",
                        {"tasks_by_executor": dict(counts), "max_to_min_ratio": ratio},
                    ))
        else:
            unavailable.append("task_distribution")
        if events:
            available.append("executor_lifecycle_events")
            findings.append(ResourceFinding(
                self.name, "executor_lifecycle_summary", "info",
                "Executor lifecycle counts are derived from the collected event records.",
                {"added_events": additions, "removed_events": removals,
                 "executor_ids_in_summaries": sorted(observed), "executor_ids_in_task_records": sorted(task_ids)},
            ))
            if observed and lifecycle_ids:
                findings[-1] = ResourceFinding(
                    self.name, "executor_lifecycle_summary", "info",
                    "Executor lifecycle counts and IDs are compared with the collected executor summaries where available.",
                    {"added_events": additions, "removed_events": removals,
                     "executor_ids_in_summaries": sorted(observed),
                     "executor_ids_in_lifecycle_events": sorted(lifecycle_ids),
                     "summary_ids_without_lifecycle_event": sorted(observed - lifecycle_ids),
                     "comparison_scope": "best_effort; event logs may be incomplete"},
                )
        else:
            unavailable.append("executor_lifecycle_events")
        status = "available" if not unavailable else "partially_available" if available else "unavailable"
        return ResourceRuleResult(self.name, status, available, unavailable, findings)

    @staticmethod
    def _event_kind(event: Any) -> str | None:
        kind = str(value(event, "Event", "event", "event_type", "type") or "").lower()
        if "executoradded" in kind or "executor added" in kind:
            return "added"
        if "executorremoved" in kind or "executor removed" in kind:
            return "removed"
        return None


__all__ = ["ExecutorsRule"]
