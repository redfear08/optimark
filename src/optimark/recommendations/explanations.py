"""Evidence-aware descriptions and cautious next steps for findings."""

from typing import Any

from ..models.finding import Finding


_GUIDANCE = {
    "observed_spill": ("Spark reported spill while executing tasks.",
                       "Inspect the affected stage and task spill metrics.",
                       "Spill alone does not establish that executor memory is undersized."),
    "high_observed_memory_ratio": ("Reported executor memory use is high relative to its reported maximum.",
                                   "Correlate memory, spill, and garbage-collection data by executor and stage.",
                                   "The ratio describes reported memory metrics, not a future capacity requirement."),
    "task_distribution_imbalance": ("Observed task counts differ across executors.",
                                    "Compare task duration and input-size distributions before changing allocation.",
                                    "Uneven counts alone do not prove task skew or low utilization."),
    "task_cpu_runtime_ratio": ("Task-level executor CPU time is available alongside task runtime.",
                               "Compare these metrics across stages and tasks.",
                               "This ratio is not host CPU utilization."),
    "null_fraction_exceeded": ("A configured null threshold was exceeded.",
                               "Inspect the affected column and validate the expected null policy.",
                               "The result applies to the check's reported scope and sample."),
    "row_count_drift": ("The observed row count differs from the configured baseline beyond tolerance.",
                        "Check input completeness and baseline freshness.",
                        "A count change is not by itself proof of a data defect."),
    "distribution_drift": ("An observed category distribution differs from its configured baseline.",
                           "Inspect the changed categories and validate the baseline period.",
                           "Distribution change does not establish its business cause."),
}


def explain_finding(finding: Finding) -> dict[str, Any]:
    default = (
        finding.message,
        "Review the evidence and source records associated with this finding.",
        "Interpret the result within the evidence and capability limits shown.",
    )
    likely_cause, next_step, caveat = _GUIDANCE.get(finding.code, default)
    return {
        "description": finding.message,
        "likely_cause": likely_cause,
        "safe_next_steps": [next_step],
        "caveats": [caveat],
        "evidence": dict(finding.evidence),
    }


__all__ = ["explain_finding"]
