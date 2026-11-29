"""Analyze observed memory, garbage-collection, and spill metrics."""

from typing import Any

from .base import ResourceFinding, ResourceRuleResult
from .utils import metric, nested_metric, records


class MemoryRule:
    name = "memory"
    enabled = True

    def __init__(self, *, high_memory_ratio: float = 0.9) -> None:
        self.high_memory_ratio = high_memory_ratio

    def analyze(self, evidence: Any) -> ResourceRuleResult:
        executors = records(evidence, "executors", "executor_summaries")
        tasks = records(evidence, "tasks", "task_summaries")
        available: list[str] = []
        unavailable: list[str] = []
        findings: list[ResourceFinding] = []
        observed = {key: [] for key in ("memory_used", "max_memory", "gc_time_ms", "task_gc_time_ms",
                                         "memory_bytes_spilled", "disk_bytes_spilled")}
        for executor in executors:
            for key, names in {
                "memory_used": ("memoryUsed", "memory_used"),
                "max_memory": ("maxMemory", "max_memory"),
                "gc_time_ms": ("totalGCTime", "total_gc_time", "jvm_gc_time_ms"),
            }.items():
                value_ = metric(executor, *names)
                if value_ is not None:
                    observed[key].append(value_)
        for task in tasks:
            for key, names in {
                "task_gc_time_ms": ("jvm_gc_time_ms", "jvmGCTime", "JVM GC Time"),
                "memory_bytes_spilled": ("memory_bytes_spilled", "memoryBytesSpilled", "Memory Bytes Spilled"),
                "disk_bytes_spilled": ("disk_bytes_spilled", "diskBytesSpilled", "Disk Bytes Spilled"),
            }.items():
                value_ = nested_metric(task, ("metrics", "task_metrics", "Task Metrics"), names)
                if value_ is None:
                    value_ = metric(task, *names)
                if value_ is not None:
                    observed[key].append(value_)
        for key, values in observed.items():
            (available if values else unavailable).append(key)
        if observed["memory_bytes_spilled"] or observed["disk_bytes_spilled"]:
            spills = {key: sum(values) for key, values in observed.items() if "spilled" in key and values}
            findings.append(ResourceFinding(self.name, "observed_spill", "warning",
                "Spark task metrics report observed memory or disk spill.", spills))
        if observed["memory_used"] and observed["max_memory"]:
            used = sum(observed["memory_used"])
            capacity = sum(observed["max_memory"])
            if capacity > 0:
                ratio = used / capacity
                if ratio >= self.high_memory_ratio:
                    findings.append(ResourceFinding(self.name, "high_observed_memory_ratio", "warning",
                        "Reported executor memory use is high relative to reported maximum memory.",
                        {"memory_used_bytes": used, "max_memory_bytes": capacity, "ratio": ratio}))
        if observed["gc_time_ms"] or observed["task_gc_time_ms"]:
            findings.append(ResourceFinding(self.name, "observed_gc_time", "info",
                "Garbage-collection time is reported by collected Spark metrics.",
                {"executor_gc_time_ms": sum(observed["gc_time_ms"]),
                 "task_gc_time_ms": sum(observed["task_gc_time_ms"])}))
        status = "available" if not unavailable else "partially_available" if available else "unavailable"
        return ResourceRuleResult(self.name, status, available, unavailable, findings)


__all__ = ["MemoryRule"]
