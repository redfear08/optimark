"""Count null values for configured columns in one Spark aggregation."""

from collections.abc import Iterable
import math
from typing import Any

from .base import QualityCheckResult
from .utils import quoted_column, row_mapping


class NullsRule:
    name = "nulls"

    def __init__(
        self,
        *,
        enabled: bool = False,
        columns: Iterable[str] | None = None,
        max_null_fraction: float | None = None,
        scope: str = "full",
        sample_fraction: float = 0.1,
        seed: int = 0,
    ) -> None:
        self.enabled = self._bool("enabled", enabled)
        self.columns = self._columns(columns)
        self.max_null_fraction = self._fraction("max_null_fraction", max_null_fraction, optional=True)
        self.scope = self._scope(scope)
        self.sample_fraction = self._fraction("sample_fraction", sample_fraction)
        if scope == "sample" and self.sample_fraction == 0:
            raise ValueError("sample_fraction must be greater than 0 for sampled checks")
        if isinstance(seed, bool) or not isinstance(seed, int):
            raise TypeError("seed must be an integer")
        self.seed = seed

    def analyze(self, dataframe: Any) -> QualityCheckResult:
        available_columns = list(getattr(dataframe, "columns", ()))
        selected = list(self.columns) if self.columns is not None else available_columns
        missing = [column for column in selected if column not in available_columns]
        selected = [column for column in selected if column in available_columns]
        if not selected:
            return QualityCheckResult(
                name=self.name,
                status="unavailable",
                metrics={"missing_columns": missing},
                method=f"{self.scope}_aggregate",
                cost="one_full_scan" if self.scope == "full" else "sampled_scan",
                message="No configured columns are available for null analysis",
            )

        from pyspark.sql import functions as F

        source = self._source(dataframe)
        row_alias = "_optimark_row_count"
        count_aliases = {column: f"_optimark_null_{index}" for index, column in enumerate(selected)}
        expressions = [F.count(F.lit(1)).alias(row_alias)]
        for column, alias in count_aliases.items():
            expressions.append(
                F.sum(
                    F.when(quoted_column(F, column).isNull(), F.lit(1)).otherwise(F.lit(0))
                ).alias(alias)
            )
        rows = source.agg(*expressions).collect()
        aggregate = row_mapping(rows[0]) if rows else {}
        row_count = int(aggregate.get(row_alias) or 0)
        columns = {}
        issues = []
        for column, alias in count_aliases.items():
            null_count = int(aggregate.get(alias) or 0)
            null_fraction = null_count / row_count if row_count else 0.0
            columns[column] = {
                "null_count": null_count,
                "null_fraction": null_fraction,
                "null_percent": null_fraction * 100,
            }
            if self.max_null_fraction is not None and null_fraction > self.max_null_fraction:
                issues.append(
                    {
                        "code": "null_fraction_exceeded",
                        "column": column,
                        "observed_fraction": null_fraction,
                        "maximum_fraction": self.max_null_fraction,
                    }
                )

        if missing:
            issues.extend({"code": "missing_column", "column": column} for column in missing)
        return QualityCheckResult(
            name=self.name,
            status="issues_found" if issues else "passed",
            metrics={"row_count": row_count, "columns": columns, "missing_columns": missing},
            issues=issues,
            method="single_conditional_aggregate",
            cost="one_full_scan" if self.scope == "full" else "sampled_scan",
            message=("Null percentages are measured on the configured sample" if self.scope == "sample" else None),
        )

    def _source(self, dataframe: Any) -> Any:
        if self.scope == "full":
            return dataframe
        return dataframe.sample(withReplacement=False, fraction=self.sample_fraction, seed=self.seed)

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

    @staticmethod
    def _bool(name: str, value: Any) -> bool:
        if not isinstance(value, bool):
            raise TypeError(f"{name} must be a bool")
        return value

    @staticmethod
    def _fraction(name: str, value: float | None, *, optional: bool = False) -> float | None:
        if value is None and optional:
            return None
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TypeError(f"{name} must be a number")
        if not math.isfinite(float(value)) or not 0 <= value <= 1:
            raise ValueError(f"{name} must be between 0 and 1")
        return float(value)

    @staticmethod
    def _scope(scope: str) -> str:
        if scope not in {"full", "sample"}:
            raise ValueError("scope must be 'full' or 'sample'")
        return scope


__all__ = ["NullsRule"]
