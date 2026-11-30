"""Common adapter contracts, capability results, and lifecycle handling."""

from abc import ABC, abstractmethod
from collections.abc import Mapping
from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class AdapterCapability:
    available: bool
    reason: str | None = None
    source: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class AdapterResult:
    adapter: str
    detected: bool
    metadata: Mapping[str, Any] = field(default_factory=dict)
    capabilities: Mapping[str, AdapterCapability] = field(default_factory=dict)
    started: bool = False

    @property
    def unavailable_capabilities(self) -> dict[str, str]:
        return {name: capability.reason or "Unavailable" for name, capability in self.capabilities.items()
                if not capability.available}

    def to_dict(self) -> dict[str, Any]:
        return {
            "adapter": self.adapter,
            "detected": self.detected,
            "metadata": dict(self.metadata),
            "capabilities": {name: item.to_dict() for name, item in self.capabilities.items()},
            "unavailable_capabilities": self.unavailable_capabilities,
            "started": self.started,
        }


class EnvironmentAdapter(ABC):
    """Base adapter for optional runtime metadata and telemetry providers."""

    name = "base"

    def __init__(self) -> None:
        self._started = False

    @abstractmethod
    def detect(self) -> bool:
        """Return true only when the adapter's runtime can be identified."""

    @abstractmethod
    def collect(self) -> AdapterResult:
        """Return available metadata and explicit reasons for gaps."""

    def start(self) -> None:
        """Start adapter-owned observation, if any."""
        self._started = True

    def stop(self) -> None:
        """Stop adapter-owned observation."""
        self._started = False


class LocalAdapter(EnvironmentAdapter):
    """Baseline local adapter; accepts injected telemetry and uses no network."""

    name = "local"

    def __init__(self, *, spark_session: Any = None, telemetry_provider: Any = None,
                 environment: Mapping[str, str] | None = None) -> None:
        super().__init__()
        import os
        import platform

        self.spark_session = spark_session
        self.telemetry_provider = telemetry_provider
        self.environment = dict(os.environ if environment is None else environment)
        self._platform = platform.platform()
        self._python = platform.python_version()

    def detect(self) -> bool:
        return True

    def collect(self) -> AdapterResult:
        metadata: dict[str, Any] = {"platform": self._platform, "python_version": self._python}
        capabilities = {
            "runtime_metadata": AdapterCapability(True, source="python_runtime"),
            "spark_version": AdapterCapability(False, "No SparkSession was supplied"),
            "telemetry": AdapterCapability(False, "No local telemetry provider was configured"),
        }
        if self.spark_session is not None:
            version = getattr(self.spark_session, "version", None)
            if isinstance(version, str) and version:
                metadata["spark_version"] = version
                capabilities["spark_version"] = AdapterCapability(True, source="supplied_spark_session")
            else:
                capabilities["spark_version"] = AdapterCapability(False, "Supplied session exposes no Spark version")
        self._collect_telemetry(metadata, capabilities)
        return AdapterResult(self.name, True, metadata, capabilities, self._started)

    def _collect_telemetry(self, metadata: dict[str, Any], capabilities: dict[str, AdapterCapability]) -> None:
        if self.telemetry_provider is None:
            return
        try:
            values = self.telemetry_provider()
            if not isinstance(values, Mapping):
                raise TypeError("telemetry provider must return a mapping")
        except Exception as exc:
            capabilities["telemetry"] = AdapterCapability(False, f"Provider failed: {type(exc).__name__}")
            return
        metadata["telemetry"] = dict(values)
        capabilities["telemetry"] = AdapterCapability(True, source="injected_provider")


__all__ = ["AdapterCapability", "AdapterResult", "EnvironmentAdapter", "LocalAdapter"]
