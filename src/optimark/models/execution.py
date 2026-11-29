"""Normalized, serializable models for Spark execution data."""

from dataclasses import asdict, dataclass, field
import json
from typing import Any


class SerializableModel:
    """Shared predictable dictionary and JSON serialization for SDK models."""

    def to_dict(self) -> dict[str, Any]:
        """Return all declared fields, including fields whose value is ``None``."""
        return asdict(self)

    def to_json(self, *, indent: int | None = None) -> str:
        """Serialize the model with stable key ordering."""
        return json.dumps(self.to_dict(), sort_keys=True, indent=indent)


@dataclass
class ExecutionMetrics(SerializableModel):
    """Common task, input, output, shuffle, and spill measurements.

    Metrics are optional because Spark versions and event types expose
    different subsets. ``additional`` preserves measurements not represented
    by a named field yet.
    """

    executor_deserialize_time_ms: int | None = None
    executor_run_time_ms: int | None = None
    executor_cpu_time_ns: int | None = None
    result_size_bytes: int | None = None
    jvm_gc_time_ms: int | None = None
    result_serialization_time_ms: int | None = None
    memory_bytes_spilled: int | None = None
    disk_bytes_spilled: int | None = None
    input_bytes: int | None = None
    input_records: int | None = None
    output_bytes: int | None = None
    output_records: int | None = None
    shuffle_read_bytes: int | None = None
    shuffle_read_records: int | None = None
    shuffle_write_bytes: int | None = None
    shuffle_write_records: int | None = None
    shuffle_fetch_wait_time_ms: int | None = None
    additional: dict[str, Any] = field(default_factory=dict)


@dataclass
class Application(SerializableModel):
    """Application identity and lifecycle timestamps."""

    application_id: str | None = None
    name: str | None = None
    start_time: int | str | None = None
    end_time: int | str | None = None


@dataclass
class Job(SerializableModel):
    """Job identity, associated stages, lifecycle, and outcome."""

    job_id: int | None = None
    stage_ids: list[int] = field(default_factory=list)
    stage_attempts: list[list[int]] = field(default_factory=list)
    submission_time: int | None = None
    completion_time: int | None = None
    result: str | None = None


@dataclass
class Stage(SerializableModel):
    """Stage identity, task count, lifecycle, and optional aggregate metrics."""

    stage_id: int | None = None
    attempt_id: int | None = None
    name: str | None = None
    number_of_tasks: int | None = None
    submission_time: int | None = None
    completion_time: int | None = None
    job_ids: list[int] = field(default_factory=list)
    metrics: ExecutionMetrics | None = None


@dataclass
class Task(SerializableModel):
    """Task identity, parent references, status, and optional metrics."""

    task_id: int | None = None
    stage_id: int | None = None
    stage_attempt_id: int | None = None
    executor_id: str | None = None
    index: int | None = None
    attempt: int | None = None
    launch_time: int | None = None
    finish_time: int | None = None
    failed: bool | None = None
    killed: bool | None = None
    metrics: ExecutionMetrics | None = None


__all__ = ["Application", "Job", "Stage", "Task", "ExecutionMetrics"]
