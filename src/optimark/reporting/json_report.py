"""Versioned JSON serialization for complete Optimark analysis results."""

from collections.abc import Mapping
from datetime import datetime, timezone
from enum import Enum
import json
from pathlib import Path
from typing import Any


REPORT_SCHEMA_VERSION = "1.0"


def to_plain_data(value: Any) -> Any:
    """Convert common SDK values to JSON-compatible data without losing fields."""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, Mapping):
        return {str(key): to_plain_data(item) for key, item in value.items()}
    if isinstance(value, (set, frozenset)):
        return [to_plain_data(item) for item in sorted(value, key=repr)]
    if isinstance(value, (list, tuple)):
        return [to_plain_data(item) for item in value]
    if hasattr(value, "to_dict"):
        return to_plain_data(value.to_dict())
    if hasattr(value, "__dataclass_fields__"):
        from dataclasses import fields

        return {item.name: to_plain_data(getattr(value, item.name)) for item in fields(value)}
    raise TypeError(f"Cannot serialize {type(value).__name__} in an Optimark report")


class JsonReport:
    """Build and render a versioned report envelope with collection metadata."""

    schema_version = REPORT_SCHEMA_VERSION

    def build(self, analysis: Any, *, collection_metadata: Mapping[str, Any] | None = None,
              generated_at: datetime | None = None) -> dict[str, Any]:
        if collection_metadata is not None and not isinstance(collection_metadata, Mapping):
            raise TypeError("collection_metadata must be a mapping or None")
        timestamp = generated_at or datetime.now(timezone.utc)
        if not isinstance(timestamp, datetime):
            raise TypeError("generated_at must be a datetime")
        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=timezone.utc)
        return {
            "schema_version": self.schema_version,
            "generated_at": timestamp.astimezone(timezone.utc).isoformat(timespec="seconds"),
            "collection_metadata": to_plain_data(collection_metadata or {}),
            "analysis": to_plain_data(analysis),
        }

    def render(self, analysis: Any, *, collection_metadata: Mapping[str, Any] | None = None,
               generated_at: datetime | None = None, indent: int = 2) -> str:
        report = self.build(analysis, collection_metadata=collection_metadata, generated_at=generated_at)
        return json.dumps(report, ensure_ascii=False, indent=indent, sort_keys=True, allow_nan=False)


__all__ = ["JsonReport", "REPORT_SCHEMA_VERSION", "to_plain_data"]
