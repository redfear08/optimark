"""Databricks runtime metadata adapter with optional telemetry injection."""

from collections.abc import Mapping
from typing import Any

from .base import AdapterCapability, AdapterResult, EnvironmentAdapter


_DATABRICKS_KEYS = {
    "runtime_version": ("DATABRICKS_RUNTIME_VERSION",),
    "cluster_id": ("DATABRICKS_CLUSTER_ID", "DB_CLUSTER_ID"),
    "is_driver": ("DB_IS_DRIVER",),
    "job_id": ("DATABRICKS_JOB_ID", "DB_JOB_ID"),
    "job_run_id": ("DATABRICKS_JOB_RUN_ID", "DB_JOB_RUN_ID"),
}


class DatabricksAdapter(EnvironmentAdapter):
    """Read Databricks runtime variables; do not make workspace API calls."""

    name = "databricks"

    def __init__(self, *, environment: Mapping[str, str] | None = None,
                 telemetry_provider: Any = None) -> None:
        super().__init__()
        import os

        self.environment = dict(os.environ if environment is None else environment)
        self.telemetry_provider = telemetry_provider

    def detect(self) -> bool:
        return any(key in self.environment for keys in _DATABRICKS_KEYS.values() for key in keys)

    def collect(self) -> AdapterResult:
        detected = self.detect()
        metadata = {name: self.environment[key] for name, keys in _DATABRICKS_KEYS.items()
                    for key in keys if key in self.environment and self.environment[key] != ""}
        capabilities = {
            "runtime_metadata": AdapterCapability(
                bool(metadata.get("runtime_version")),
                None if metadata.get("runtime_version") else "Databricks Runtime version is unavailable",
                "environment",
            ),
            "cluster_metadata": AdapterCapability(
                bool(metadata.get("cluster_id")),
                None if metadata.get("cluster_id") else "Databricks cluster ID is unavailable",
                "environment",
            ),
            "job_metadata": AdapterCapability(
                bool(metadata.get("job_id") or metadata.get("job_run_id")),
                None if metadata.get("job_id") or metadata.get("job_run_id") else "Databricks job identifiers are unavailable",
                "environment",
            ),
            "cluster_telemetry": AdapterCapability(False, "No Databricks telemetry provider was configured"),
        }
        if self.telemetry_provider is not None:
            try:
                telemetry = self.telemetry_provider()
                if not isinstance(telemetry, Mapping):
                    raise TypeError("telemetry provider must return a mapping")
                metadata["telemetry"] = dict(telemetry)
                capabilities["cluster_telemetry"] = AdapterCapability(True, source="injected_provider")
            except Exception as exc:
                capabilities["cluster_telemetry"] = AdapterCapability(False, f"Provider failed: {type(exc).__name__}")
        if not detected:
            capabilities["runtime_metadata"] = AdapterCapability(False, "Databricks runtime was not detected")
        return AdapterResult(self.name, detected, metadata, capabilities, self._started)


__all__ = ["DatabricksAdapter"]
