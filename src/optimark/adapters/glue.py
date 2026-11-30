"""AWS Glue environment metadata adapter with optional telemetry injection."""

from collections.abc import Mapping
from typing import Any

from .base import AdapterCapability, AdapterResult, EnvironmentAdapter, LocalAdapter


_GLUE_KEYS = {
    "glue_version": ("AWS_GLUE_VERSION", "GLUE_VERSION"),
    "job_name": ("JOB_NAME",),
    "job_run_id": ("JOB_RUN_ID",),
    "worker_type": ("WORKER_TYPE",),
    "number_of_workers": ("NUMBER_OF_WORKERS",),
}


class GlueAdapter(EnvironmentAdapter):
    """Read Glue-provided environment metadata and optional caller telemetry.

    The adapter makes no AWS API calls. CloudWatch/IAM-backed data can be
    supplied through ``telemetry_provider`` when the host application has it.
    """

    name = "glue"

    def __init__(self, *, environment: Mapping[str, str] | None = None,
                 telemetry_provider: Any = None) -> None:
        super().__init__()
        self._local = LocalAdapter(environment=environment)
        self.environment = self._local.environment
        self.telemetry_provider = telemetry_provider

    def detect(self) -> bool:
        marker = self.environment.get("AWS_EXECUTION_ENV", "").lower()
        return any(key in self.environment for key in ("AWS_GLUE_VERSION", "GLUE_VERSION")) or "glue" in marker

    def collect(self) -> AdapterResult:
        detected = self.detect()
        metadata = {name: self.environment[key] for name, keys in _GLUE_KEYS.items()
                    for key in keys if key in self.environment and self.environment[key] != ""}
        capabilities = {
            "glue_runtime_metadata": AdapterCapability(
                bool(metadata.get("glue_version")),
                None if metadata.get("glue_version") else "Glue runtime version was not exposed in the environment",
                "environment",
            ),
            "job_metadata": AdapterCapability(
                bool(metadata.get("job_name") or metadata.get("job_run_id")),
                None if metadata.get("job_name") or metadata.get("job_run_id") else "Glue job identifiers are unavailable",
                "environment",
            ),
            "worker_metadata": AdapterCapability(
                bool(metadata.get("worker_type") or metadata.get("number_of_workers")),
                None if metadata.get("worker_type") or metadata.get("number_of_workers") else "Glue worker details are unavailable",
                "environment",
            ),
            "cloudwatch_telemetry": AdapterCapability(False, "No CloudWatch telemetry provider was configured"),
        }
        if self.telemetry_provider is not None:
            try:
                telemetry = self.telemetry_provider()
                if not isinstance(telemetry, Mapping):
                    raise TypeError("telemetry provider must return a mapping")
                metadata["telemetry"] = dict(telemetry)
                capabilities["cloudwatch_telemetry"] = AdapterCapability(True, source="injected_provider")
            except Exception as exc:
                capabilities["cloudwatch_telemetry"] = AdapterCapability(False, f"Provider failed: {type(exc).__name__}")
        if not detected:
            capabilities["glue_runtime_metadata"] = AdapterCapability(False, "AWS Glue runtime was not detected")
        return AdapterResult(self.name, detected, metadata, capabilities, self._started)


__all__ = ["GlueAdapter"]
