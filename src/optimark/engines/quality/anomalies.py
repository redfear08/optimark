"""Compare current counts and selected distributions with history baselines."""

from collections.abc import Mapping
import math
from typing import Any

from .base import QualityCheckResult
from .utils import quoted_column, row_mapping


class AnomaliesRule:
    name = "anomalies"

    def __init__(
        self,
        *,
        enabled: bool = False,
        baseline: Mapping[str, Any] | None = None,
        row_count_change_fraction: float = 0.1,
        distribution_change_fraction: float = 0.1,
    ) -> None:
        if not isinstance(enabled, bool):
            raise TypeError("enabled must be a bool")
        self.enabled = enabled
        self.baseline = baseline
        self.row_count_change_fraction = self._fraction(
            "row_count_change_fraction", row_count_change_fraction
        )
        self.distribution_change_fraction = self._fraction(
            "distribution_change_fraction", distribution_change_fraction
        )

    def analyze(self, dataframe: Any) -> QualityCheckResult:
        if not isinstance(self.baseline, Mapping) or not self.baseline:
            return QualityCheckResult(
                name=self.name,
                status="unavailable",
                method="baseline_comparison",
                cost="no_data_scan",
                message="No historical baseline is configured",
            )
        expected_count = self.baseline.get("row_count")
        distributions = self.baseline.get("distributions", {})
        if expected_count is None and not distributions:
            return QualityCheckResult(
                name=self.name,
                status="unavailable",
                metrics={"baseline_available": False},
                method="baseline_comparison",
                cost="no_data_scan",
                message="The baseline contains neither row_count nor distributions",
            )
        if distributions and not isinstance(distributions, Mapping):
            raise TypeError("baseline.distributions must be a mapping")

        from pyspark.sql import functions as F

        columns = set(getattr(dataframe, "columns", ()))
        missing = [column for column in distributions if column not in columns]
        if missing:
            return QualityCheckResult(
                name=self.name,
                status="unavailable",
                metrics={"missing_baseline_columns": missing},
                method="baseline_comparison",
                cost="no_data_scan",
                message="One or more baseline distribution columns are absent",
            )

        issues = []
        metrics: dict[str, Any] = {"baseline_available": True}
        if expected_count is not None:
            if isinstance(expected_count, bool) or not isinstance(expected_count, int) or expected_count < 0:
                raise ValueError("baseline.row_count must be a non-negative integer")
            observed_count = int(dataframe.count())
            change = abs(observed_count - expected_count) / max(expected_count, 1)
            metrics["row_count"] = {
                "baseline": expected_count,
                "observed": observed_count,
                "relative_change": change,
                "tolerance": self.row_count_change_fraction,
            }
            if change > self.row_count_change_fraction:
                issues.append(
                    {
                        "code": "row_count_drift",
                        **metrics["row_count"],
                    }
                )

        distribution_results = {}
        for column, baseline in distributions.items():
            if not isinstance(baseline, Mapping):
                raise TypeError(f"baseline.distributions[{column!r}] must be a mapping")
            baseline_fractions = {}
            for category, fraction in baseline.items():
                baseline_fractions[category] = self._fraction(
                    f"baseline.distributions[{column!r}][{category!r}]", fraction
                )

            frequency_alias = "_optimark_baseline_frequency"
            rows = dataframe.groupBy(quoted_column(F, column)).agg(
                F.count(F.lit(1)).alias(frequency_alias)
            ).collect()
            observed_counts = {}
            total = 0
            for row in rows:
                item = row_mapping(row)
                category = item.get(column)
                count = int(item.get(frequency_alias) or 0)
                observed_counts[category] = count
                total += count
            observed_fractions = {
                category: count / total if total else 0.0
                for category, count in observed_counts.items()
            }
            category_changes = []
            for category in sorted(set(baseline_fractions) | set(observed_fractions), key=repr):
                before = baseline_fractions.get(category, 0.0)
                after = observed_fractions.get(category, 0.0)
                delta = abs(after - before)
                if delta > self.distribution_change_fraction:
                    category_changes.append(
                        {
                            "value": category,
                            "baseline_fraction": before,
                            "observed_fraction": after,
                            "absolute_change": delta,
                        }
                    )
            distribution_results[column] = {
                "baseline": baseline_fractions,
                "observed": observed_fractions,
                "changes": category_changes,
                "tolerance": self.distribution_change_fraction,
            }
            if category_changes:
                issues.append(
                    {
                        "code": "distribution_drift",
                        "column": column,
                        "changes": category_changes,
                    }
                )

        metrics["distributions"] = distribution_results
        return QualityCheckResult(
            name=self.name,
            status="issues_found" if issues else "passed",
            metrics=metrics,
            issues=issues,
            method="exact_count_and_full_group_by_distributions",
            cost="one_count_action_plus_one_full_group_by_per_baseline_column",
        )

    @staticmethod
    def _fraction(name: str, value: Any) -> float:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TypeError(f"{name} must be a number")
        if not math.isfinite(float(value)) or not 0 <= value <= 1:
            raise ValueError(f"{name} must be between 0 and 1")
        return float(value)


__all__ = ["AnomaliesRule"]
