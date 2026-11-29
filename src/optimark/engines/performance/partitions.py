"""Inspect partition-size evidence without prescribing a universal count."""

from collections import defaultdict
from collections.abc import Mapping
import math
import statistics
from typing import Any

from .analyzer import Finding
from .evidence import first_number, number, records, stage_identity, value
from .rules import metadata_for


class PartitionRule:
    """Flag configured tiny/oversized partitions and within-stage imbalance."""

    name = "partitions"

    def __init__(
        self,
        *,
        enabled: bool | None = None,
        minimum_sample_size: int | None = None,
        tiny_partition_bytes: int | None = None,
        oversized_partition_bytes: int | None = None,
        size_ratio: float | None = None,
        iqr_multiplier: float | None = None,
    ) -> None:
        defaults = metadata_for(self.name)
        self.enabled = defaults.enabled_by_default if enabled is None else enabled
        self.minimum_sample_size = self._resolve_int(
            "minimum_sample_size", minimum_sample_size, defaults.thresholds, minimum=3
        )
        self.tiny_partition_bytes = self._resolve_int(
            "tiny_partition_bytes", tiny_partition_bytes, defaults.thresholds
        )
        self.oversized_partition_bytes = self._resolve_int(
            "oversized_partition_bytes", oversized_partition_bytes, defaults.thresholds
        )
        self.size_ratio = self._resolve_float("size_ratio", size_ratio, defaults.thresholds)
        self.iqr_multiplier = self._resolve_float(
            "iqr_multiplier", iqr_multiplier, defaults.thresholds, allow_zero=True
        )
        if not isinstance(self.enabled, bool):
            raise TypeError("enabled must be a bool")
        if self.oversized_partition_bytes <= self.tiny_partition_bytes:
            raise ValueError("oversized_partition_bytes must exceed tiny_partition_bytes")

    def analyze(self, evidence: Any) -> list[Finding]:
        groups: dict[tuple[Any, Any], list[tuple[Any, float]]] = defaultdict(list)
        task_records = records(evidence, "tasks")
        if not task_records and isinstance(evidence, (list, tuple)):
            task_records = list(evidence)
        for task in task_records:
            size = self._partition_size(task)
            if size is not None:
                groups[stage_identity(task)].append((value(task, "task_id", "taskId", "Task ID"), size))

        explicit_sizes = value(evidence, "partition_sizes", "partitionSizes")
        if isinstance(explicit_sizes, Mapping):
            for stage_key, sizes in explicit_sizes.items():
                if not isinstance(sizes, (list, tuple)):
                    continue
                stage_id, attempt_id = self._parse_stage_key(stage_key)
                for index, raw_size in enumerate(sizes):
                    size = number(raw_size)
                    if size is not None:
                        groups[(stage_id, attempt_id)].append((index, size))
        elif isinstance(explicit_sizes, (list, tuple)):
            for index, raw_size in enumerate(explicit_sizes):
                size = number(raw_size)
                if size is not None:
                    groups[(None, None)].append((index, size))

        findings: list[Finding] = []
        for (stage_id, attempt_id), samples in groups.items():
            sizes = [size for _, size in samples]
            tiny = [(task_id, size) for task_id, size in samples if size < self.tiny_partition_bytes]
            oversized = [
                (task_id, size)
                for task_id, size in samples
                if size > self.oversized_partition_bytes
            ]
            if tiny:
                findings.append(
                    self._finding(
                        stage_id,
                        attempt_id,
                        "tiny_partitions",
                        "Some observed partitions are below the configured size threshold",
                        sizes,
                        tiny,
                    )
                )
            if oversized:
                findings.append(
                    self._finding(
                        stage_id,
                        attempt_id,
                        "oversized_partitions",
                        "Some observed partitions exceed the configured size threshold",
                        sizes,
                        oversized,
                    )
                )
            if len(sizes) >= self.minimum_sample_size:
                median = statistics.median(sizes)
                q1 = self._percentile(sizes, 25)
                q3 = self._percentile(sizes, 75)
                iqr = q3 - q1
                fence = q3 + self.iqr_multiplier * iqr
                outliers = [
                    (task_id, size)
                    for task_id, size in samples
                    if size > fence or (median > 0 and size >= median * self.size_ratio)
                ]
                if outliers:
                    findings.append(
                        Finding(
                            rule=self.name,
                            severity="warning",
                            message=f"Stage {stage_id} has imbalanced observed partition sizes",
                            evidence={
                                "stage_id": stage_id,
                                "stage_attempt_id": attempt_id,
                                "classification": "imbalanced_partitions",
                                "sample_size": len(sizes),
                                "median_bytes": median,
                                "p25_bytes": q1,
                                "p75_bytes": q3,
                                "iqr_upper_fence_bytes": fence,
                                "size_ratio_threshold": self.size_ratio,
                                "outliers": self._outlier_details(outliers),
                            },
                        )
                    )
        return findings

    @staticmethod
    def _partition_size(task: Any) -> float | None:
        direct = first_number(task, "partition_size_bytes", "partitionSizeBytes", "input_bytes", "inputBytes")
        if direct is not None:
            return direct
        metrics = value(task, "metrics", "task_metrics", "Task Metrics")
        from_task = first_number(task, "bytesRead", "inputBytes")
        if from_task is not None:
            return from_task
        nested = value(task, "inputMetrics", "Input Metrics")
        if isinstance(nested, Mapping):
            return first_number(nested, "bytesRead", "Bytes Read")
        if isinstance(metrics, Mapping):
            nested = value(metrics, "inputMetrics", "Input Metrics")
            if isinstance(nested, Mapping):
                return first_number(nested, "bytesRead", "Bytes Read")
        return first_number(metrics, "input_bytes", "inputBytes")

    def _finding(
        self,
        stage_id: Any,
        attempt_id: Any,
        classification: str,
        message: str,
        all_sizes: list[float],
        outliers: list[tuple[Any, float]],
    ) -> Finding:
        return Finding(
            rule=self.name,
            severity="warning" if classification == "oversized_partitions" else "info",
            message=f"Stage {stage_id}: {message}",
            evidence={
                "stage_id": stage_id,
                "stage_attempt_id": attempt_id,
                "classification": classification,
                "sample_size": len(all_sizes),
                "tiny_partition_bytes": self.tiny_partition_bytes,
                "oversized_partition_bytes": self.oversized_partition_bytes,
                "observed_min_bytes": min(all_sizes),
                "observed_max_bytes": max(all_sizes),
                "outliers": self._outlier_details(outliers),
                "partition_count_recommendation": None,
            },
        )

    @staticmethod
    def _outlier_details(outliers: list[tuple[Any, float]]) -> list[dict[str, Any]]:
        return [
            {"partition_id": identity, "size_bytes": size}
            for identity, size in sorted(outliers, key=lambda item: item[1], reverse=True)[:10]
        ]

    @staticmethod
    def _parse_stage_key(key: Any) -> tuple[Any, Any]:
        if isinstance(key, tuple) and len(key) == 2:
            return key
        if isinstance(key, str) and ":" in key:
            stage, attempt = key.split(":", 1)
            return stage, attempt
        return key, None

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
    def _resolve_int(
        name: str,
        override: int | None,
        defaults: Mapping[str, int | float],
        *,
        minimum: int = 0,
    ) -> int:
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


__all__ = ["PartitionRule"]
