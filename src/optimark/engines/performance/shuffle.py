"""Report stage-attributed shuffle, fetch-wait, and spill evidence."""

from collections import defaultdict
from collections.abc import Mapping
from typing import Any

from .analyzer import Finding
from .evidence import first_number, nested_number, records, stage_identity, value
from .rules import metadata_for


class ShuffleRule:
    """Find substantial shuffle/fetch/spill measurements without causal claims."""

    name = "shuffle"

    def __init__(
        self,
        *,
        enabled: bool | None = None,
        large_shuffle_bytes: int | None = None,
        high_fetch_wait_ms: int | None = None,
        min_spill_bytes: int | None = None,
    ) -> None:
        defaults = metadata_for(self.name)
        self.enabled = defaults.enabled_by_default if enabled is None else enabled
        self.large_shuffle_bytes = self._resolve(
            "large_shuffle_bytes", large_shuffle_bytes, defaults.thresholds
        )
        self.high_fetch_wait_ms = self._resolve(
            "high_fetch_wait_ms", high_fetch_wait_ms, defaults.thresholds
        )
        self.min_spill_bytes = self._resolve("min_spill_bytes", min_spill_bytes, defaults.thresholds)
        if not isinstance(self.enabled, bool):
            raise TypeError("enabled must be a bool")

    def analyze(self, evidence: Any) -> list[Finding]:
        stages = records(evidence, "stages")
        if stages:
            grouped = [(stage, self._stage_metrics(stage)) for stage in stages]
        else:
            grouped = self._aggregate_tasks(records(evidence, "tasks"))

        findings: list[Finding] = []
        for stage, metrics in grouped:
            stage_id, attempt_id = stage_identity(stage)
            read_bytes = metrics["shuffle_read_bytes"]
            write_bytes = metrics["shuffle_write_bytes"]
            shuffle_bytes = (read_bytes or 0) + (write_bytes or 0)
            fetch_wait = metrics["shuffle_fetch_wait_time_ms"]
            spilled_memory = metrics["memory_bytes_spilled"]
            spilled_disk = metrics["disk_bytes_spilled"]

            observations = []
            if shuffle_bytes >= self.large_shuffle_bytes and shuffle_bytes > 0:
                observations.append("substantial shuffle volume")
            if fetch_wait is not None and fetch_wait >= self.high_fetch_wait_ms:
                observations.append("elevated shuffle fetch wait")
            if (spilled_memory or 0) >= self.min_spill_bytes and (spilled_memory or 0) > 0:
                observations.append("memory spill")
            if (spilled_disk or 0) >= self.min_spill_bytes and (spilled_disk or 0) > 0:
                observations.append("disk spill")
            if not observations:
                continue

            findings.append(
                Finding(
                    rule=self.name,
                    severity="warning" if fetch_wait or spilled_memory or spilled_disk else "info",
                    message=f"Stage {stage_id} has shuffle measurements to review",
                    evidence={
                        "stage_id": stage_id,
                        "stage_attempt_id": attempt_id,
                        "job_ids": value(stage, "job_ids", "jobIds") if isinstance(stage, Mapping) or hasattr(stage, "job_ids") else None,
                        "observations": observations,
                        "shuffle_read_bytes": read_bytes,
                        "shuffle_write_bytes": write_bytes,
                        "shuffle_bytes_total": shuffle_bytes,
                        "shuffle_fetch_wait_time_ms": fetch_wait,
                        "memory_bytes_spilled": spilled_memory,
                        "disk_bytes_spilled": spilled_disk,
                        "thresholds": {
                            "large_shuffle_bytes": self.large_shuffle_bytes,
                            "high_fetch_wait_ms": self.high_fetch_wait_ms,
                            "min_spill_bytes": self.min_spill_bytes,
                        },
                        "interpretation": "Measurements identify evidence to inspect; they do not establish a cause by themselves.",
                    },
                )
            )
        return findings

    @staticmethod
    def _stage_metrics(stage: Any) -> dict[str, float | None]:
        return {
            "shuffle_read_bytes": first_number(stage, "shuffle_read_bytes", "shuffleReadBytes"),
            "shuffle_write_bytes": first_number(stage, "shuffle_write_bytes", "shuffleWriteBytes"),
            "shuffle_fetch_wait_time_ms": first_number(
                stage,
                "shuffle_fetch_wait_time_ms",
                "shuffleFetchWaitTimeMs",
                "shuffleReadFetchWaitTime",
            ),
            "memory_bytes_spilled": first_number(stage, "memory_bytes_spilled", "memoryBytesSpilled"),
            "disk_bytes_spilled": first_number(stage, "disk_bytes_spilled", "diskBytesSpilled"),
        }

    def _aggregate_tasks(self, tasks: list[Any]) -> list[tuple[Any, dict[str, float | None]]]:
        grouped: dict[tuple[Any, Any], list[Any]] = defaultdict(list)
        for task in tasks:
            grouped[stage_identity(task)].append(task)
        output = []
        for (stage_id, attempt_id), stage_tasks in grouped.items():
            metrics: dict[str, float | None] = {}
            for output_name, names in (
                ("shuffle_read_bytes", ("shuffle_read_bytes", "shuffleReadBytes", "totalBytesRead")),
                ("shuffle_write_bytes", ("shuffle_write_bytes", "shuffleWriteBytes", "bytesWritten")),
                ("shuffle_fetch_wait_time_ms", ("shuffle_fetch_wait_time_ms", "fetchWaitTime")),
                ("memory_bytes_spilled", ("memory_bytes_spilled", "memoryBytesSpilled")),
                ("disk_bytes_spilled", ("disk_bytes_spilled", "diskBytesSpilled")),
            ):
                values = []
                for task in stage_tasks:
                    task_metrics = value(task, "metrics", "task_metrics", "Task Metrics")
                    metric_source = task_metrics if task_metrics is not None else task
                    direct = first_number(task, *names)
                    if direct is None:
                        direct = first_number(metric_source, *names)
                    if direct is None and output_name == "shuffle_write_bytes":
                        direct = nested_number(
                            metric_source,
                            ("shuffleWriteMetrics", "Shuffle Write Metrics"),
                            ("bytesWritten", "Bytes Written"),
                        )
                    if direct is None and output_name == "shuffle_read_bytes":
                        direct = nested_number(
                            metric_source,
                            ("shuffleReadMetrics", "Shuffle Read Metrics"),
                            ("totalBytesRead", "Total Bytes Read"),
                        )
                    if direct is None and output_name == "shuffle_fetch_wait_time_ms":
                        direct = nested_number(
                            metric_source,
                            ("shuffleReadMetrics", "Shuffle Read Metrics"),
                            ("fetchWaitTime", "Fetch Wait Time"),
                        )
                    values.append(direct)
                available = [item for item in values if item is not None]
                metrics[output_name] = sum(available) if available else None
            output.append(({"stage_id": stage_id, "stage_attempt_id": attempt_id}, metrics))
        return output

    @staticmethod
    def _resolve(name: str, value_override: int | None, defaults: Mapping[str, int | float]) -> int:
        result = defaults[name] if value_override is None else value_override
        if isinstance(result, bool) or not isinstance(result, int) or result < 0:
            raise ValueError(f"{name} must be a non-negative integer")
        return result


__all__ = ["ShuffleRule"]
