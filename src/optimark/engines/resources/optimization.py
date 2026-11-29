"""Turn observed resource findings into advisory, evidence-backed guidance."""

from typing import Iterable

from .base import ResourceFinding, ResourceRecommendation


class OptimizationRule:
    """Produce recommendations without mutating cluster or SDK settings."""

    name = "optimization"

    def analyze(self, findings: Iterable[ResourceFinding]) -> list[ResourceRecommendation]:
        recommendations = []
        for finding in findings:
            if finding.code == "observed_spill":
                summary = "Review the stage and task workload that produced the reported spill."
                steps = ("Inspect task and stage spill distribution.",
                         "Compare partition sizes and executor memory configuration before considering changes.")
            elif finding.code == "high_observed_memory_ratio":
                summary = "Review executor memory pressure using the reported memory measurements."
                steps = ("Correlate memory use with spill and garbage-collection metrics.",
                         "Validate the workload and executor metrics before adjusting capacity.")
            elif finding.code == "task_distribution_imbalance":
                summary = "Inspect task assignment and skew across the observed executors."
                steps = ("Compare per-executor task counts with task durations and input sizes.",)
            elif finding.code == "task_cpu_runtime_ratio":
                summary = "Use task CPU-time metrics alongside runtime to investigate compute behavior."
                steps = ("Compare CPU time and runtime by stage; host CPU utilization was not measured.",)
            else:
                continue
            recommendations.append(ResourceRecommendation(
                code=f"review_{finding.code}", summary=summary,
                evidence={"finding_code": finding.code, **dict(finding.evidence)}, next_steps=steps,
            ))
        return recommendations


__all__ = ["OptimizationRule"]
