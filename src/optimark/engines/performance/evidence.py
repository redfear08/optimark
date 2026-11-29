"""Small adapters for normalized models and Spark-shaped evidence mappings."""

from collections.abc import Iterable, Mapping
import math
from typing import Any


def key_name(value: str) -> str:
    return "".join(char.lower() for char in value if char.isalnum())


def value(record: Any, *names: str) -> Any:
    """Read a field from a model, raw Spark mapping, or parsed-event wrapper."""
    if record is None:
        return None
    sources: list[Any] = [record]
    if isinstance(record, Mapping):
        for wrapper in ("fields", "ids", "metrics", "task_metrics", "Task Metrics"):
            wrapped = record.get(wrapper)
            if wrapped is not None:
                sources.append(wrapped)
    else:
        for wrapper in ("fields", "ids", "metrics", "task_metrics"):
            wrapped = getattr(record, wrapper, None)
            if wrapped is not None:
                sources.append(wrapped)

    for source in sources:
        for name in names:
            if isinstance(source, Mapping):
                if name in source and source[name] is not None:
                    return source[name]
                normalized = key_name(name)
                for key, item in source.items():
                    if key_name(str(key)) == normalized and item is not None:
                        return item
            else:
                item = getattr(source, name, None)
                if item is not None:
                    return item
    return None


def number(item: Any) -> float | None:
    if isinstance(item, bool) or not isinstance(item, (int, float)):
        return None
    result = float(item)
    return result if math.isfinite(result) and result >= 0 else None


def first_number(record: Any, *names: str) -> float | None:
    return number(value(record, *names))


def records(evidence: Any, name: str) -> list[Any]:
    collection = value(evidence, name)
    if isinstance(collection, Mapping):
        return [item for batch in collection.values() if isinstance(batch, list) for item in batch]
    if isinstance(collection, Iterable) and not isinstance(collection, (str, bytes)):
        return list(collection)
    return []


def stage_identity(record: Any) -> tuple[Any, Any]:
    return (
        value(record, "stage_id", "stageId", "Stage ID"),
        value(record, "stage_attempt_id", "attempt_id", "attemptId", "Stage Attempt ID"),
    )


def nested_number(record: Any, parent_names: tuple[str, ...], child_names: tuple[str, ...]) -> float | None:
    parent = value(record, *parent_names)
    return number(value(parent, *child_names))


__all__ = ["value", "number", "first_number", "records", "stage_identity", "nested_number"]
