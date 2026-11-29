"""Spark-optional helpers shared by quality rules."""

from collections.abc import Mapping
from typing import Any


def quoted_column(functions: Any, name: str) -> Any:
    """Reference a literal Spark column name, including dots/backticks safely."""
    escaped = name.replace("`", "``")
    return functions.col(f"`{escaped}`")


def row_mapping(row: Any) -> dict[str, Any]:
    if isinstance(row, Mapping):
        return dict(row)
    as_dict = getattr(row, "asDict", None)
    if callable(as_dict):
        return as_dict(recursive=True)
    return {}


def actual_schema(dataframe: Any) -> tuple[list[str], dict[str, tuple[str, bool]]]:
    schema = getattr(dataframe, "schema", None)
    fields = getattr(schema, "fields", None)
    if fields is None:
        return [], {}
    names = []
    result: dict[str, tuple[str, bool]] = {}
    for field in fields:
        name = field.name
        data_type = field.dataType
        simple = getattr(data_type, "simpleString", None)
        type_name = simple() if callable(simple) else str(data_type)
        names.append(name)
        result[name] = (type_name, bool(field.nullable))
    return names, result


def simple_type(type_name: str) -> bool:
    name = type_name.lower()
    return name.startswith(
        (
            "boolean",
            "tinyint",
            "smallint",
            "int",
            "bigint",
            "float",
            "double",
            "decimal",
            "string",
            "char",
            "varchar",
            "date",
            "timestamp",
            "binary",
        )
    )


__all__ = ["quoted_column", "row_mapping", "actual_schema", "simple_type"]
