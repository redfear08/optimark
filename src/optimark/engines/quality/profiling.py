"""Profile selected DataFrame columns with explicit sampling and cost metadata."""

from collections.abc import Iterable
import math
from typing import Any

from .base import QualityCheckResult
from .utils import actual_schema, quoted_column, row_mapping, simple_type


class ProfilingRule:
    name = "profiling"

    def __init__(
        self,
        *,
        enabled: bool = False,
        columns: Iterable[str] | None = None,
        sample_fraction: float = 0.1,
        seed: int = 0,
        include_distinct_counts: bool = True,
        include_ranges: bool = True,
        include_distributions: bool = False,
        top_k: int = 10,
    ) -> None:
        if not isinstance(enabled, bool):
            raise TypeError("enabled must be a bool")
        self.enabled = enabled
        self.columns = self._columns(columns)
        if isinstance(sample_fraction, bool) or not isinstance(sample_fraction, (int, float)):
            raise TypeError("sample_fraction must be a number")
        if not math.isfinite(float(sample_fraction)) or not 0 < sample_fraction <= 1:
            raise ValueError("sample_fraction must be greater than 0 and at most 1")
        self.sample_fraction = float(sample_fraction)
        if isinstance(seed, bool) or not isinstance(seed, int):
            raise TypeError("seed must be an integer")
        self.seed = seed
        for name, value in (
            ("include_distinct_counts", include_distinct_counts),
            ("include_ranges", include_ranges),
            ("include_distributions", include_distributions),
        ):
            if not isinstance(value, bool):
                raise TypeError(f"{name} must be a bool")
        self.include_distinct_counts = include_distinct_counts
        self.include_ranges = include_ranges
        self.include_distributions = include_distributions
        if isinstance(top_k, bool) or not isinstance(top_k, int) or top_k <= 0:
            raise ValueError("top_k must be a positive integer")
        self.top_k = top_k

    def analyze(self, dataframe: Any) -> QualityCheckResult:
        available = list(getattr(dataframe, "columns", ()))
        selected = list(self.columns) if self.columns is not None else available
        missing = [column for column in selected if column not in available]
        selected = [column for column in selected if column in available]
        if self.columns is not None and not selected:
            return QualityCheckResult(
                name=self.name,
                status="unavailable",
                metrics={"missing_columns": missing},
                method="sampled_profile",
                cost="no_data_scan",
                message="No selected profiling columns exist in the DataFrame",
            )

        from pyspark.sql import functions as F

        sampled = dataframe.sample(
            withReplacement=False,
            fraction=self.sample_fraction,
            seed=self.seed,
        )
        row_alias = "_optimark_profile_row_count"
        expressions = [F.count(F.lit(1)).alias(row_alias)]
        aliases: dict[str, dict[str, str]] = {}
        supported_types: dict[str, bool] = {}
        _, schema = actual_schema(dataframe)
        for index, column in enumerate(selected):
            column_aliases: dict[str, str] = {}
            source = quoted_column(F, column)
            data_type = schema.get(column, ("", True))[0]
            supported = simple_type(data_type)
            supported_types[column] = supported
            if self.include_distinct_counts and supported:
                alias = f"_optimark_distinct_{index}"
                expressions.append(F.approx_count_distinct(source, rsd=0.05).alias(alias))
                column_aliases["approx_distinct_count"] = alias
            if self.include_ranges and supported:
                min_alias, max_alias = f"_optimark_min_{index}", f"_optimark_max_{index}"
                expressions.extend([F.min(source).alias(min_alias), F.max(source).alias(max_alias)])
                column_aliases["min"] = min_alias
                column_aliases["max"] = max_alias
            aliases[column] = column_aliases

        rows = sampled.agg(*expressions).collect()
        aggregate = row_mapping(rows[0]) if rows else {}
        row_count = int(aggregate.get(row_alias) or 0)
        profiles = {}
        for column, column_aliases in aliases.items():
            profile = {}
            for metric, alias in column_aliases.items():
                profile[metric] = aggregate.get(alias)
            if self.include_distributions:
                if not supported_types[column]:
                    profile["distribution_unavailable"] = "complex Spark type"
                    profiles[column] = profile
                    continue
                frequency_alias = "_optimark_frequency"
                distribution_rows = (
                    sampled.groupBy(quoted_column(F, column))
                    .agg(F.count(F.lit(1)).alias(frequency_alias))
                    .orderBy(F.desc(frequency_alias))
                    .limit(self.top_k)
                    .collect()
                )
                distribution = []
                for row in distribution_rows:
                    item = row_mapping(row)
                    value = item.get(column)
                    count = int(item.get(frequency_alias) or 0)
                    distribution.append(
                        {
                            "value": value,
                            "count": count,
                            "fraction": count / row_count if row_count else 0.0,
                        }
                    )
                profile["top_values"] = distribution
                profile["distribution_method"] = "exact_top_k_group_by_on_sample"
            profiles[column] = profile

        if missing:
            status = "issues_found"
        else:
            status = "passed"
        return QualityCheckResult(
            name=self.name,
            status=status,
            metrics={
                "row_count": row_count,
                "columns": profiles,
                "missing_columns": missing,
                "sample_fraction_requested": self.sample_fraction,
                "seed": self.seed,
                "sample_count_is_not_guaranteed_to_equal_fraction": True,
            },
            issues=[{"code": "missing_column", "column": column} for column in missing],
            method="sampled_aggregate_and_optional_top_k_group_by",
            cost=(
                "sampled_aggregate_plus_one_group_by_per_selected_column"
                if self.include_distributions
                else "sampled_aggregate"
            ),
        )

    @staticmethod
    def _columns(columns: Iterable[str] | None) -> tuple[str, ...] | None:
        if columns is None:
            return None
        if isinstance(columns, (str, bytes)):
            raise TypeError("columns must be a sequence of column names")
        result = tuple(columns)
        if any(not isinstance(column, str) or not column for column in result):
            raise ValueError("columns must contain non-empty strings")
        if len(set(result)) != len(result):
            raise ValueError("columns must not contain duplicates")
        return result


__all__ = ["ProfilingRule"]
