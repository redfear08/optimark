"""Detect task duration and data-volume imbalance within Spark stages."""

from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
import math
import statistics
from typing import Any

from .analyzer import Finding
from .rules import metadata_for


@dataclass(frozen=True)
class _TaskSample:
    task_id: Any
    stage_id: Any
    stage_attempt_id: Any
    duration_ms: float | None
    data_bytes: float | None


class SkewRule:
    """Flag stage tasks that are unusually slow or process unusual data volume.

    Samples are grouped by stage and attempt. For each signal, the rule needs
    ``minimum_sample_size`` valid values and flags values above either the
    median ratio or the Tukey upper fence (Q3 + multiplier * IQR).
    """

    name = "task_skew"

    def __init__(
        self,
        *,
        enabled: bool | None = None,
        minimum_sample_size: int | None = None,
        skew_ratio: float | None = None,
        iqr_multiplier: float | None = None,
    ) -> None:
        defaults = metadata_for(self.name)
        enabled = defaults.enabled_by_default if enabled is None else enabled
        minimum_sample_size = (
            defaults.thresholds["minimum_sample_size"]
            if minimum_sample_size is None
            else minimum_sample_size
        )
        skew_ratio = defaults.thresholds["skew_ratio"] if skew_ratio is None else skew_ratio
        iqr_multiplier = (
            defaults.thresholds["iqr_multiplier"]
            if iqr_multiplier is None
            else iqr_multiplier
        )
        if not isinstance(enabled, bool):
            raise TypeError("enabled must be a bool")
        if isinstance(minimum_sample_size, bool) or not isinstance(minimum_sample_size, int):
            raise TypeError("minimum_sample_size must be an integer")
        if minimum_sample_size < 3:
            raise ValueError("minimum_sample_size must be at least 3")
        self._require_positive_number("skew_ratio", skew_ratio)
        self._require_positive_number("iqr_multiplier", iqr_multiplier, allow_zero=True)

        self.enabled = enabled
        self.minimum_sample_size = minimum_sample_size
        self.skew_ratio = float(skew_ratio)
        self.iqr_multiplier = float(iqr_multiplier)

    def analyze(self, evidence: Any) -> list[Finding]:
        """Analyze task records without collecting additional Spark data."""
        groups: dict[tuple[Any, Any], list[_TaskSample]] = defaultdict(list)
        for task in self._task_records(evidence):
            sample = self._sample(task)
            if sample is None:
                continue
            groups[(sample.stage_id, sample.stage_attempt_id)].append(sample)

        findings: list[Finding] = []
        for (stage_id, attempt_id), samples in groups.items():
            for signal, label in (
                ("duration_ms", "task duration"),
                ("data_bytes", "task data volume"),
            ):
                findings.extend(
                    self._analyze_signal(
                        signal=signal,
                        label=label,
                        samples=samples,
                        stage_id=stage_id,
                        attempt_id=attempt_id,
                    )
                )
        return findings

    def _analyze_signal(
        self,
        *,
        signal: str,
        label: str,
        samples: list[_TaskSample],
        stage_id: Any,
        attempt_id: Any,
    ) -> list[Finding]:
        valid = [
            (sample, getattr(sample, signal))
            for sample in samples
            if getattr(sample, signal) is not None
        ]
        if len(valid) < self.minimum_sample_size:
            return []

        values = [value for _, value in valid]
        median = statistics.median(values)
        q1 = self._percentile(values, 25)
        q3 = self._percentile(values, 75)
        iqr = q3 - q1
        robust_fence = q3 + self.iqr_multiplier * iqr
        ratio_fence = median * self.skew_ratio
        outliers = [
            (sample, value)
            for sample, value in valid
            if value > robust_fence
            or (median > 0 and value > median and value >= ratio_fence)
        ]
        if not outliers:
            return []

        outlier_details = [
            {
                "task_id": sample.task_id,
                "value": value,
                "median_ratio": value / median if median > 0 else None,
            }
            for sample, value in sorted(outliers, key=lambda pair: pair[1], reverse=True)
        ]
        return [
            Finding(
                rule=self.name,
                severity="warning",
                message=f"Stage {stage_id} has task {label} imbalance",
                evidence={
                    "stage_id": stage_id,
                    "stage_attempt_id": attempt_id,
                    "signal": signal,
                    "sample_size": len(valid),
                    "minimum_sample_size": self.minimum_sample_size,
                    "median": median,
                    "p25": q1,
                    "p75": q3,
                    "iqr": iqr,
                    "iqr_upper_fence": robust_fence,
                    "median_ratio_threshold": self.skew_ratio,
                    "outliers": outlier_details,
                },
            )
        ]

    @staticmethod
    def _task_records(evidence: Any) -> Iterable[Any]:
        if isinstance(evidence, Mapping):
            tasks = evidence.get("tasks", ())
            if isinstance(tasks, Mapping):
                return (task for batch in tasks.values() if isinstance(batch, list) for task in batch)
            if isinstance(tasks, Iterable) and not isinstance(tasks, (str, bytes)):
                return tasks
            return ()
        if isinstance(evidence, Iterable) and not isinstance(evidence, (str, bytes)):
            return evidence
        tasks = getattr(evidence, "tasks", ())
        if isinstance(tasks, Iterable) and not isinstance(tasks, (str, bytes)):
            return tasks
        return ()

    @classmethod
    def _sample(cls, task: Any) -> _TaskSample | None:
        if not isinstance(task, Mapping) and not hasattr(task, "__dict__"):
            return None

        fields = cls._mapping_part(task, "fields")
        ids = cls._mapping_part(task, "ids")
        metrics = cls._value(task, fields, "metrics", "task_metrics", "Task Metrics")
        if metrics is None:
            metrics = cls._attribute(task, "metrics")
        duration = cls._first_number(
            cls._value(task, fields, "duration_ms", "duration", "executor_run_time_ms", "Executor Run Time"),
            cls._value(metrics, {}, "executor_run_time_ms", "executorRunTime", "Executor Run Time"),
        )
        if duration is None:
            launch = cls._first_number(cls._value(task, fields, "launch_time", "launchTime", "Launch Time"))
            finish = cls._first_number(cls._value(task, fields, "finish_time", "finishTime", "Finish Time"))
            if launch is not None and finish is not None and finish >= launch:
                duration = finish - launch

        stage_id = cls._first_value(
            cls._value(task, ids, "stage_id", "stageId", "Stage ID"),
            cls._attribute(task, "stage_id"),
        )
        attempt_id = cls._first_value(
            cls._value(task, ids, "stage_attempt_id", "stageAttemptId", "Stage Attempt ID"),
            cls._attribute(task, "stage_attempt_id"),
        )
        task_id = cls._first_value(
            cls._value(task, ids, "task_id", "taskId", "Task ID"),
            cls._attribute(task, "task_id"),
        )

        input_bytes = cls._first_number(
            cls._value(task, fields, "input_bytes", "inputBytes"),
            cls._value(metrics, {}, "input_bytes", "inputBytes"),
            cls._nested_number(task, "inputMetrics", "bytesRead"),
            cls._nested_number(task, "Input Metrics", "Bytes Read"),
            cls._nested_number(metrics, "inputMetrics", "bytesRead"),
            cls._nested_number(metrics, "Input Metrics", "Bytes Read"),
        )
        shuffle_bytes = cls._first_number(
            cls._value(task, fields, "shuffle_read_bytes", "shuffleReadBytes"),
            cls._value(metrics, {}, "shuffle_read_bytes", "shuffleReadBytes"),
            cls._nested_number(task, "shuffleReadMetrics", "totalBytesRead"),
            cls._nested_number(task, "Shuffle Read Metrics", "Total Bytes Read"),
            cls._nested_number(metrics, "shuffleReadMetrics", "totalBytesRead"),
            cls._nested_number(metrics, "Shuffle Read Metrics", "Total Bytes Read"),
        )
        if shuffle_bytes is None:
            local_bytes = cls._first_number(
                cls._nested_number(metrics, "shuffleReadMetrics", "localBytesRead"),
                cls._nested_number(metrics, "Shuffle Read Metrics", "Local Bytes Read"),
                cls._nested_number(task, "shuffleReadMetrics", "localBytesRead"),
                cls._nested_number(task, "Shuffle Read Metrics", "Local Bytes Read"),
            )
            remote_bytes = cls._first_number(
                cls._nested_number(metrics, "shuffleReadMetrics", "remoteBytesRead"),
                cls._nested_number(metrics, "Shuffle Read Metrics", "Remote Bytes Read"),
                cls._nested_number(task, "shuffleReadMetrics", "remoteBytesRead"),
                cls._nested_number(task, "Shuffle Read Metrics", "Remote Bytes Read"),
            )
            if local_bytes is not None or remote_bytes is not None:
                shuffle_bytes = (local_bytes or 0) + (remote_bytes or 0)

        volume = None
        if input_bytes is not None or shuffle_bytes is not None:
            volume = (input_bytes or 0) + (shuffle_bytes or 0)

        return _TaskSample(
            task_id=task_id,
            stage_id=stage_id,
            stage_attempt_id=attempt_id,
            duration_ms=duration,
            data_bytes=volume,
        )

    @staticmethod
    def _mapping_part(record: Any, name: str) -> Mapping[str, Any]:
        if isinstance(record, Mapping):
            value = record.get(name)
        else:
            value = getattr(record, name, None)
        return value if isinstance(value, Mapping) else {}

    @staticmethod
    def _attribute(record: Any, name: str) -> Any:
        return getattr(record, name, None)

    @classmethod
    def _value(cls, record: Any, secondary: Mapping[str, Any], *names: str) -> Any:
        for name in names:
            if isinstance(record, Mapping) and name in record and record[name] is not None:
                return record[name]
            normalized = cls._normalize_key(name)
            if isinstance(record, Mapping):
                for key, value in record.items():
                    if cls._normalize_key(str(key)) == normalized and value is not None:
                        return value
            if normalized in {cls._normalize_key(key) for key in secondary}:
                for key, value in secondary.items():
                    if cls._normalize_key(key) == normalized and value is not None:
                        return value
            if not isinstance(record, Mapping):
                value = getattr(record, name, None)
                if value is not None:
                    return value
        return None

    @staticmethod
    def _nested_number(record: Any, parent: str, child: str) -> float | None:
        if not isinstance(record, Mapping):
            return None
        parent_value = record.get(parent)
        if not isinstance(parent_value, Mapping):
            normalized_parent = SkewRule._normalize_key(parent)
            parent_value = next(
                (
                    value
                    for key, value in record.items()
                    if SkewRule._normalize_key(str(key)) == normalized_parent
                ),
                None,
            )
        if not isinstance(parent_value, Mapping):
            return None
        child_key = SkewRule._normalize_key(child)
        value = next(
            (
                item
                for key, item in parent_value.items()
                if SkewRule._normalize_key(str(key)) == child_key
            ),
            None,
        )
        return SkewRule._number(value)

    @staticmethod
    def _normalize_key(value: str) -> str:
        return "".join(character.lower() for character in value if character.isalnum())

    @staticmethod
    def _number(value: Any) -> float | None:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return None
        result = float(value)
        return result if math.isfinite(result) and result >= 0 else None

    @classmethod
    def _first_number(cls, *values: Any) -> float | None:
        for value in values:
            number = cls._number(value)
            if number is not None:
                return number
        return None

    @staticmethod
    def _first_value(*values: Any) -> Any:
        return next((value for value in values if value is not None), None)

    @staticmethod
    def _percentile(values: list[float], percentile: float) -> float:
        ordered = sorted(values)
        position = (len(ordered) - 1) * percentile / 100
        lower = math.floor(position)
        upper = math.ceil(position)
        if lower == upper:
            return ordered[lower]
        weight = position - lower
        return ordered[lower] * (1 - weight) + ordered[upper] * weight

    @staticmethod
    def _require_positive_number(name: str, value: Any, *, allow_zero: bool = False) -> None:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TypeError(f"{name} must be a number")
        if not math.isfinite(float(value)) or value < 0 or (value == 0 and not allow_zero):
            qualifier = "non-negative" if allow_zero else "positive"
            raise ValueError(f"{name} must be a finite {qualifier} number")


__all__ = ["SkewRule"]
