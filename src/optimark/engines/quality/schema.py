"""Compare a DataFrame schema with explicit expected schema metadata."""

from collections.abc import Mapping
from typing import Any

from .base import QualityCheckResult
from .utils import actual_schema


class SchemaRule:
    name = "schema"

    def __init__(self, *, enabled: bool = False, expected_schema: Any = None) -> None:
        if not isinstance(enabled, bool):
            raise TypeError("enabled must be a bool")
        self.enabled = enabled
        self.expected_schema = expected_schema

    def analyze(self, dataframe: Any) -> QualityCheckResult:
        expected_schema = self._expected_fields(self.expected_schema)
        if not expected_schema:
            return QualityCheckResult(
                name=self.name,
                status="unavailable",
                method="schema_metadata_only",
                cost="no_data_scan",
                message="No non-empty expected_schema was configured",
            )

        actual_columns, actual = actual_schema(dataframe)
        expected_columns = list(expected_schema)
        missing = [column for column in expected_columns if column not in actual]
        added = [column for column in actual_columns if column not in expected_schema]
        expected_order = [column for column in expected_columns if column in actual]
        actual_order = [column for column in actual_columns if column in expected_schema]
        reordered = actual_order != expected_order
        type_changes = {}
        nullability_changes = {}

        for column, specification in expected_schema.items():
            if column not in actual:
                continue
            if isinstance(specification, (str, type)) or callable(getattr(specification, "simpleString", None)):
                expected_type = specification
                expected_nullable = None
            elif isinstance(specification, Mapping):
                expected_type = specification.get("type")
                expected_nullable = specification.get("nullable")
                if expected_nullable is not None and not isinstance(expected_nullable, bool):
                    raise TypeError(f"expected_schema[{column!r}].nullable must be a bool")
            else:
                raise TypeError(
                    f"expected_schema[{column!r}] must be a type string or a mapping"
                )
            actual_type, actual_nullable = actual[column]
            expected_type_name = self._type_name(expected_type)
            if expected_type_name is not None and self._normalize_type(expected_type_name) != self._normalize_type(actual_type):
                type_changes[column] = {"expected": expected_type_name, "actual": actual_type}
            if expected_nullable is not None and expected_nullable != actual_nullable:
                nullability_changes[column] = {
                    "expected": expected_nullable,
                    "actual": actual_nullable,
                }

        issues = []
        for code, value in (
            ("missing_columns", missing),
            ("added_columns", added),
            ("type_changes", type_changes),
            ("nullability_changes", nullability_changes),
            ("column_order_changed", reordered),
        ):
            if value:
                issues.append({"code": code, "details": value})

        return QualityCheckResult(
            name=self.name,
            status="issues_found" if issues else "passed",
            metrics={
                "expected_columns": expected_columns,
                "actual_columns": actual_columns,
                "missing_columns": missing,
                "added_columns": added,
                "column_order_changed": reordered,
                "type_changes": type_changes,
                "nullability_changes": nullability_changes,
            },
            issues=issues,
            method="schema_metadata_comparison",
            cost="no_data_scan",
        )

    @staticmethod
    def _expected_fields(expected: Any) -> Mapping[str, Any] | None:
        if isinstance(expected, Mapping):
            return expected
        fields = getattr(expected, "fields", None)
        if fields is None:
            return None
        return {
            field.name: {"type": field.dataType, "nullable": bool(field.nullable)}
            for field in fields
        }

    @staticmethod
    def _type_name(expected_type: Any) -> str | None:
        if expected_type is None:
            return None
        simple = getattr(expected_type, "simpleString", None)
        if callable(simple):
            return str(simple())
        if isinstance(expected_type, type):
            aliases = {
                int: "int",
                float: "double",
                str: "string",
                bool: "boolean",
                bytes: "binary",
            }
            return aliases.get(expected_type, expected_type.__name__).lower()
        return str(expected_type)

    @staticmethod
    def _normalize_type(type_name: str) -> str:
        normalized = type_name.strip().lower()
        if normalized.endswith("type()"):
            normalized = normalized[:-6]
        aliases = {
            "integer": "int",
            "long": "bigint",
            "short": "smallint",
            "byte": "tinyint",
            "bool": "boolean",
            "str": "string",
            "float32": "float",
            "float64": "double",
        }
        return aliases.get(normalized, normalized)


__all__ = ["SchemaRule"]
