"""Analyze task CPU time without misrepresenting it as host CPU utilization."""

from typing import Any

from .base import ResourceFinding, ResourceRuleResult
from .utils import metric, nested_metric, records


class CpuRule:
    name = "cpu"
    enabled = True

    def analyze(self, evidence: Any) -> ResourceRuleResult:
        tasks = records(evidence, "tasks", "task_summaries")
        cpu_ns: list[float] = []
        runtime_ms: list[float] = []
        for task in tasks:
            cpu = nested_metric(task, ("metrics", "task_metrics", "Task Metrics"),
                                ("executor_cpu_time_ns", "executorCpuTime", "Executor CPU Time"))
            runtime = nested_metric(task, ("metrics", "task_metrics", "Task Metrics"),
                                    ("executor_run_time_ms", "executorRunTime", "Executor Run Time"))
            cpu = cpu if cpu is not None else metric(task, "executor_cpu_time_ns", "executorCpuTime")
            runtime = runtime if runtime is not None else metric(task, "executor_run_time_ms", "executorRunTime")
            if cpu is not None:
                cpu_ns.append(cpu)
            if runtime is not None:
                runtime_ms.append(runtime)
        available = [name for name, values in (("executor_cpu_time_ns", cpu_ns), ("executor_run_time_ms", runtime_ms)) if values]
        unavailable = [name for name, values in (("executor_cpu_time_ns", cpu_ns), ("executor_run_time_ms", runtime_ms)) if not values]
        unavailable.append("host_cpu_utilization")
        findings = []
        if cpu_ns and runtime_ms:
            cpu_ms = sum(cpu_ns) / 1_000_000
            wall_ms = sum(runtime_ms)
            if wall_ms > 0:
                findings.append(ResourceFinding(self.name, "task_cpu_runtime_ratio", "info",
                    "Task executor CPU time is available; this ratio is not host CPU utilization.",
                    {"executor_cpu_time_ns": sum(cpu_ns), "executor_run_time_ms": wall_ms,
                     "cpu_to_task_runtime_ratio": cpu_ms / wall_ms}))
        status = "available" if not unavailable[:-1] else "partially_available" if available else "unavailable"
        return ResourceRuleResult(self.name, status, available, unavailable, findings)


__all__ = ["CpuRule"]
