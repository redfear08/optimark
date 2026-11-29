"""Adapters for optional resource measurements from Spark REST and events."""

from collections.abc import Iterable, Mapping
from typing import Any

from ..performance.evidence import number, value


def records(evidence: Any, *names: str) -> list[Any]:
    for name in names:
        collection = value(evidence, name)
        if isinstance(collection, Mapping):
            return [record for group in collection.values() if isinstance(group, list) for record in group]
        if isinstance(collection, Iterable) and not isinstance(collection, (str, bytes)):
            return list(collection)
    return []


def metric(record: Any, *names: str) -> float | None:
    return number(value(record, *names))


def nested_metric(record: Any, parent_names: tuple[str, ...], child_names: tuple[str, ...]) -> float | None:
    parent = value(record, *parent_names)
    return metric(parent, *child_names)


__all__ = ["records", "metric", "nested_metric", "value"]
