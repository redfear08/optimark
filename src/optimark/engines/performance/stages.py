"""Rank slow-stage candidates and report long-tail tasks and retries."""

from collections import defaultdict
from collections.abc import Mapping
import math
import statistics
from typing import Any

from .analyzer import Finding
from .evidence import first_number, number, records, stage_identity, value
from .rules import metadata_for


class StagesRule:
    """Analyze relative stage/task timing without claiming a critical path."""

    name = "stages"

    def __init__(
        self,
        *,
        enabled: bool | None = None,
        minimum_stage_sample_size: int | None = None,
        slow_stage_ratio: float | None = None,
        minimum_task_sample_size: int | None = None,
        long_tail_ratio: float | None = None,
        iqr_multiplier: float | None = None,
    ) -> None:
        defaults = metadata_for(self.name)
        self.enabled = defaults.enabled_by_default if enabled is None else enabled
        self.minimum_stage_sample_size = self._resolve_int(
            "minimum_stage_sample_size", minimum_stage_sample_size, defaults.thresholds, 2
        )
        self.slow_stage_ratio = self._resolve_float(
            "slow_stage_ratio", slow_stage_ratio, defaults.thresholds
        )
        self.minimum_task_sample_size = self._resolve_int(
            "minimum_task_sample_size", minimum_task_sample_size, defaults.thresholds, 3
        )
        self.long_tail_ratio = self._resolve_float(
            "long_tail_ratio", long_tail_ratio, defaults.thresholds
        )
        self.iqr_multiplier = self._resolve_float(
            "iqr_multiplier", iqr_multiplier, defaults.thresholds, allow_zero=True
        )
        if not isinstance(self.enabled, bool):
            raise TypeError("enabled must be a bool")

    def analyze(self, evidence: Any) -> list[Finding]:
        stages = records(evidence, "stages")
        tasks = records(evidence, "tasks")
        findings = self._slow_stage_findings(stages)
        task_groups: dict[tuple[Any, Any], list[Any]] = defaultdict(list)
        for task in tasks:
            task_groups[stage_identity(task)].append(task)
        for identity, stage_tasks in task_groups.items():
            task_groups[identity] = self._deduplicate_tasks(stage_tasks)
        findings.extend(self._task_findings(task_groups))
        findings.extend(self._retry_findings(stages, task_groups))
        return findings

    def _slow_stage_findings(self, stages: list[Any]) -> list[Finding]:
        stage_durations = []
        for stage in stages:
            duration = self._duration(stage)
            if duration is not None:
                stage_id, attempt_id = stage_identity(stage)
                stage_durations.append((stage_id, attempt_id, duration))
        if len(stage_durations) < self.minimum_stage_sample_size:
            return []

        durations = [duration for _, _, duration in stage_durations]
        median = statistics.median(durations)
        q1 = self._percentile(durations, 25)
        q3 = self._percentile(durations, 75)
        fence = q3 + self.iqr_multiplier * (q3 - q1)
        slow = [
            row
            for row in stage_durations
            if row[2] > fence
            or (median > 0 and row[2] > median and row[2] >= median * self.slow_stage_ratio)
        ]
        if not slow:
            return []
        ranking = [
            {"stage_id": sid, "stage_attempt_id": attempt, "duration_ms": duration}
            for sid, attempt, duration in sorted(slow, key=lambda row: row[2], reverse=True)
        ]
        return [
            Finding(
                rule=self.name,
                severity="warning",
                message="Some stages are slow relative to the observed application stages",
                evidence={
                    "classification": "slow_stage_candidates",
                    "sample_size": len(stage_durations),
                    "median_duration_ms": median,
                    "p25_duration_ms": q1,
                    "p75_duration_ms": q3,
                    "iqr_upper_fence_ms": fence,
                    "slow_stage_ratio_threshold": self.slow_stage_ratio,
                    "ranked_stages": ranking,
                    "critical_path_established": False,
                },
            )
        ]

    def _task_findings(
        self,
        task_groups: Mapping[tuple[Any, Any], list[Any]],
    ) -> list[Finding]:
        findings = []
        for (stage_id, attempt_id), stage_tasks in task_groups.items():
            durations = []
            for task in stage_tasks:
                duration = self._duration(task)
                if duration is not None:
                    task_id = value(task, "task_id", "taskId", "Task ID")
                    durations.append((task_id, duration))
            if len(durations) < self.minimum_task_sample_size:
                continue
            values = [duration for _, duration in durations]
            median = statistics.median(values)
            q1 = self._percentile(values, 25)
            q3 = self._percentile(values, 75)
            fence = q3 + self.iqr_multiplier * (q3 - q1)
            outliers = [
                (task_id, duration)
                for task_id, duration in durations
                if duration > fence
                or (median > 0 and duration > median and duration >= median * self.long_tail_ratio)
            ]
            if not outliers:
                continue
            findings.append(
                Finding(
                    rule=self.name,
                    severity="warning",
                    message=f"Stage {stage_id} has long-tail task candidates",
                    evidence={
                        "classification": "long_tail_tasks",
                        "stage_id": stage_id,
                        "stage_attempt_id": attempt_id,
                        "sample_size": len(durations),
                        "median_duration_ms": median,
                        "p95_duration_ms": self._percentile(values, 95),
                        "iqr_upper_fence_ms": fence,
                        "long_tail_ratio_threshold": self.long_tail_ratio,
                        "tasks": [
                            {"task_id": task_id, "duration_ms": duration}
                            for task_id, duration in sorted(outliers, key=lambda row: row[1], reverse=True)
                        ],
                    },
                )
            )
        return findings

    def _retry_findings(
        self,
        stages: list[Any],
        task_groups: Mapping[tuple[Any, Any], list[Any]],
    ) -> list[Finding]:
        stage_attempts: dict[Any, set[Any]] = defaultdict(set)
        for stage in stages:
            stage_id, attempt_id = stage_identity(stage)
            if stage_id is not None and attempt_id is not None:
                stage_attempts[stage_id].add(attempt_id)

        tasks_by_stage: dict[Any, list[Any]] = defaultdict(list)
        for (stage_id, _), stage_tasks in task_groups.items():
            tasks_by_stage[stage_id].extend(stage_tasks)

        findings = []
        stage_ids = set(tasks_by_stage) | set(stage_attempts)
        for stage_id in stage_ids:
            stage_tasks = tasks_by_stage.get(stage_id, [])
            attempts_by_task: dict[Any, set[Any]] = defaultdict(set)
            failed_records: set[tuple[Any, Any]] = set()
            for index, task in enumerate(stage_tasks):
                task_id = value(task, "task_id", "taskId", "Task ID")
                attempt = value(task, "attempt", "task_attempt", "taskAttempt", "Attempt")
                failed = value(task, "failed", "Failed")
                if task_id is None:
                    task_id = ("unknown-task", index)
                if attempt is not None:
                    attempts_by_task[task_id].add(attempt)
                if failed is True:
                    failed_records.add((task_id, attempt))

            retry_task_ids = sorted(
                [task_id for task_id, attempts in attempts_by_task.items() if len(attempts) > 1 or any(self._positive(a) for a in attempts)],
                key=str,
            )
            retry_count = sum(
                max(len(attempts) - 1, 1 if any(self._positive(attempt) for attempt in attempts) else 0)
                for attempts in attempts_by_task.values()
            )
            failed_task_ids = sorted({task_id for task_id, _ in failed_records}, key=str)
            stage_retry_attempts = sorted(
                attempt for attempt in stage_attempts.get(stage_id, set()) if self._positive(attempt)
            )
            if not retry_task_ids and not failed_task_ids and not stage_retry_attempts:
                continue
            findings.append(
                Finding(
                    rule=self.name,
                    severity="warning",
                    message=f"Stage {stage_id} contains failed or retried task evidence",
                    evidence={
                        "classification": "retry_evidence",
                        "stage_id": stage_id,
                        "stage_attempt_ids": sorted(stage_attempts.get(stage_id, set())),
                        "retry_task_ids": retry_task_ids,
                        "observed_retry_count": retry_count,
                        "failed_task_ids": failed_task_ids,
                        "stage_retry_attempt_ids": stage_retry_attempts,
                    },
                )
            )
        return findings

    @staticmethod
    def _deduplicate_tasks(tasks: list[Any]) -> list[Any]:
        """Keep the latest record for each observed task attempt."""
        unique: dict[tuple[Any, Any], Any] = {}
        for index, task in enumerate(tasks):
            task_id = value(task, "task_id", "taskId", "Task ID")
            attempt = value(task, "attempt", "task_attempt", "taskAttempt", "Attempt")
            key = (task_id if task_id is not None else ("unknown", index), attempt)
            unique[key] = task
        return list(unique.values())

    @staticmethod
    def _duration(record: Any) -> float | None:
        direct = first_number(
            record,
            "duration_ms",
            "duration",
            "executor_run_time_ms",
            "executorRunTime",
            "Executor Run Time",
        )
        if direct is None:
            task_metrics = value(record, "metrics", "task_metrics", "Task Metrics")
            direct = first_number(
                task_metrics,
                "duration_ms",
                "duration",
                "executor_run_time_ms",
                "executorRunTime",
                "Executor Run Time",
            )
        if direct is not None:
            return direct
        start = first_number(record, "submission_time", "submissionTime", "launch_time", "launchTime")
        end = first_number(record, "completion_time", "completionTime", "finish_time", "finishTime")
        if start is not None and end is not None and end >= start:
            return end - start
        return None

    @staticmethod
    def _positive(value: Any) -> bool:
        numeric = number(value)
        return numeric is not None and numeric > 0

    @staticmethod
    def _percentile(values: list[float], percentile: float) -> float:
        ordered = sorted(values)
        position = (len(ordered) - 1) * percentile / 100
        lower, upper = math.floor(position), math.ceil(position)
        if lower == upper:
            return ordered[lower]
        weight = position - lower
        return ordered[lower] * (1 - weight) + ordered[upper] * weight

    @staticmethod
    def _resolve_int(name: str, override: int | None, defaults: Mapping[str, int | float], minimum: int) -> int:
        result = defaults[name] if override is None else override
        if isinstance(result, bool) or not isinstance(result, int) or result < minimum:
            raise ValueError(f"{name} must be an integer greater than or equal to {minimum}")
        return result

    @staticmethod
    def _resolve_float(
        name: str,
        override: float | None,
        defaults: Mapping[str, int | float],
        *,
        allow_zero: bool = False,
    ) -> float:
        result = defaults[name] if override is None else override
        if isinstance(result, bool) or not isinstance(result, (int, float)):
            raise TypeError(f"{name} must be a number")
        if not math.isfinite(float(result)) or result < 0 or (result == 0 and not allow_zero):
            raise ValueError(f"{name} must be finite and positive")
        return float(result)


__all__ = ["StagesRule"]
