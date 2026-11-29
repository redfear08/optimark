"""Detect duplicate full rows or selected business keys."""

from collections.abc import Iterable
import math
from typing import Any

from .base import QualityCheckResult
from .utils import quoted_column, row_mapping


class DuplicatesRule:
    name = "duplicates"

    def __init__(
        self,
        *,
        enabled: bool = False,
        keys: Iterable[str] | None = None,
        scope: str = "full",
        sample_fraction: float = 0.1,
        seed: int = 0,
    ) -> None:
        if not isinstance(enabled, bool):
            raise TypeError("enabled must be a bool")
        self.enabled = enabled
        self.keys = self._columns(keys)
        if scope not in {"full", "sample"}:
            raise ValueError("scope must be 'full' or 'sample'")
        self.scope = scope
        if isinstance(sample_fraction, bool) or not isinstance(sample_fraction, (int, float)):
            raise TypeError("sample_fraction must be a number")
        if not math.isfinite(float(sample_fraction)) or not 0 < sample_fraction <= 1:
            raise ValueError("sample_fraction must be greater than 0 and at most 1")
        self.sample_fraction = float(sample_fraction)
        if isinstance(seed, bool) or not isinstance(seed, int):
            raise TypeError("seed must be an integer")
        self.seed = seed

    def analyze(self, dataframe: Any) -> QualityCheckResult:
        columns = list(self.keys) if self.keys is not None else list(getattr(dataframe, "columns", ()))
        missing = [column for column in columns if column not in getattr(dataframe, "columns", ())]
        columns = [column for column in columns if column not in missing]
        if not columns:
            return QualityCheckResult(
                name=self.name,
                status="unavailable",
                metrics={"keys": [], "missing_columns": missing},
                method=f"{self.scope}_group_by",
                cost="full_dataset_shuffle" if self.scope == "full" else "sampled_shuffle",
                message="No columns are available for duplicate analysis",
            )

        from pyspark.sql import functions as F

        source = dataframe
        if self.scope == "sample":
            source = dataframe.sample(
                withReplacement=False,
                fraction=self.sample_fraction,
                seed=self.seed,
            )
        count_alias = "_optimark_duplicate_count"
        grouped = source.groupBy(*(quoted_column(F, column) for column in columns)).agg(
            F.count(F.lit(1)).alias(count_alias)
        )
        duplicate_groups = grouped.where(F.col(count_alias) > 1)
        summary = duplicate_groups.agg(
            F.count(F.lit(1)).alias("_optimark_duplicate_groups"),
            F.sum(F.col(count_alias)).alias("_optimark_rows_in_duplicate_groups"),
            F.sum(F.col(count_alias) - F.lit(1)).alias("_optimark_excess_rows"),
        ).collect()
        metrics = row_mapping(summary[0]) if summary else {}
        duplicate_groups_count = int(metrics.get("_optimark_duplicate_groups") or 0)
        rows_in_groups = int(metrics.get("_optimark_rows_in_duplicate_groups") or 0)
        excess_rows = int(metrics.get("_optimark_excess_rows") or 0)
        issue = []
        if excess_rows:
            issue.append(
                {
                    "code": "duplicates_found",
                    "keys": columns,
                    "duplicate_groups": duplicate_groups_count,
                    "excess_rows": excess_rows,
                }
            )
        if missing:
            issue.extend({"code": "missing_key_column", "column": column} for column in missing)

        return QualityCheckResult(
            name=self.name,
            status="issues_found" if issue else "passed",
            metrics={
                "keys": columns,
                "scope": self.scope,
                "duplicate_groups": duplicate_groups_count,
                "rows_in_duplicate_groups": rows_in_groups,
                "excess_rows": excess_rows,
                "missing_columns": missing,
                "sample_fraction": self.sample_fraction if self.scope == "sample" else None,
            },
            issues=issue,
            method="group_by_count",
            cost="full_dataset_shuffle" if self.scope == "full" else "sampled_shuffle",
            message=(
                "Duplicate counts cover only the deterministic sample"
                if self.scope == "sample"
                else "Full-data duplicate grouping may require a shuffle"
            ),
        )

    @staticmethod
    def _columns(columns: Iterable[str] | None) -> tuple[str, ...] | None:
        if columns is None:
            return None
        if isinstance(columns, (str, bytes)):
            raise TypeError("keys must be a sequence of column names")
        result = tuple(columns)
        if any(not isinstance(column, str) or not column for column in result):
            raise ValueError("keys must contain non-empty strings")
        if len(set(result)) != len(result):
            raise ValueError("keys must not contain duplicates")
        return result


__all__ = ["DuplicatesRule"]
