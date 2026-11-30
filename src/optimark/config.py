from dataclasses import dataclass, field
from pathlib import Path
from math import isfinite
from types import MappingProxyType
from typing import Any, Literal, Mapping


def _require_bool(name: str, value: object) -> None:
    if not isinstance(value, bool):
        raise TypeError(f"{name} must be a bool")


@dataclass(frozen=True)
class RuleSettings:
    """Optional per-rule switch and threshold overrides."""

    enabled: bool | None = None
    thresholds: Mapping[str, int | float] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.enabled is not None:
            _require_bool("enabled", self.enabled)
        if not isinstance(self.thresholds, Mapping):
            raise TypeError("thresholds must be a mapping")
        copied: dict[str, int | float] = {}
        for name, value in self.thresholds.items():
            if not isinstance(name, str) or not name.strip():
                raise ValueError("threshold names must be non-empty strings")
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise TypeError(f"threshold {name!r} must be a number")
            if not isfinite(float(value)) or value < 0:
                raise ValueError(f"threshold {name!r} must be finite and non-negative")
            copied[name] = value
        object.__setattr__(self, "thresholds", MappingProxyType(copied))


def _freeze_option(value: Any) -> Any:
    if isinstance(value, Mapping):
        return MappingProxyType({key: _freeze_option(item) for key, item in value.items()})
    if isinstance(value, (list, tuple)):
        return tuple(_freeze_option(item) for item in value)
    if isinstance(value, set):
        return frozenset(_freeze_option(item) for item in value)
    return value


@dataclass(frozen=True)
class QualityRuleSettings:
    """Enable one quality check and provide its rule-specific options."""

    enabled: bool = True
    options: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        _require_bool("enabled", self.enabled)
        if not isinstance(self.options, Mapping):
            raise TypeError("options must be a mapping")
        if any(not isinstance(key, str) or not key.strip() for key in self.options):
            raise ValueError("option names must be non-empty strings")
        object.__setattr__(
            self,
            "options",
            MappingProxyType({key: _freeze_option(value) for key, value in self.options.items()}),
        )


@dataclass(frozen=True)
class PerformanceConfig:
    enabled: bool = True
    rules: Mapping[str, RuleSettings] = field(default_factory=dict)

    def __post_init__(self) -> None:
        _require_bool("enabled", self.enabled)
        if not isinstance(self.rules, Mapping):
            raise TypeError("rules must be a mapping")
        copied: dict[str, RuleSettings] = {}
        for name, settings in self.rules.items():
            if not isinstance(name, str) or not name.strip():
                raise ValueError("rule names must be non-empty strings")
            if not isinstance(settings, RuleSettings):
                raise TypeError(f"rules[{name!r}] must be a RuleSettings")
            copied[name] = settings
        object.__setattr__(self, "rules", MappingProxyType(copied))


@dataclass(frozen=True)
class QualityConfig:
    enabled: bool = True
    profiling_enabled: bool = False
    sample_fraction: float = 0.1
    rules: Mapping[str, QualityRuleSettings] = field(default_factory=dict)

    def __post_init__(self) -> None:
        _require_bool("enabled", self.enabled)
        _require_bool("profiling_enabled", self.profiling_enabled)

        fraction = self.sample_fraction
        if isinstance(fraction, bool) or not isinstance(fraction, (int, float)):
            raise TypeError("sample_fraction must be a number")
        if not isfinite(float(fraction)) or not 0 < fraction <= 1:
            raise ValueError("sample_fraction must be greater than 0 and at most 1")
        if not isinstance(self.rules, Mapping):
            raise TypeError("rules must be a mapping")
        copied: dict[str, QualityRuleSettings] = {}
        for name, settings in self.rules.items():
            if not isinstance(name, str) or not name.strip():
                raise ValueError("rule names must be non-empty strings")
            if not isinstance(settings, QualityRuleSettings):
                raise TypeError(f"rules[{name!r}] must be a QualityRuleSettings")
            copied[name] = settings
        object.__setattr__(self, "rules", MappingProxyType(copied))


@dataclass(frozen=True)
class ResourceConfig:
    enabled: bool = True
    rules: Mapping[str, RuleSettings] = field(default_factory=dict)

    def __post_init__(self) -> None:
        _require_bool("enabled", self.enabled)
        if not isinstance(self.rules, Mapping):
            raise TypeError("rules must be a mapping")
        copied: dict[str, RuleSettings] = {}
        for name, settings in self.rules.items():
            if not isinstance(name, str) or not name.strip():
                raise ValueError("rule names must be non-empty strings")
            if not isinstance(settings, RuleSettings):
                raise TypeError(f"rules[{name!r}] must be a RuleSettings")
            copied[name] = settings
        object.__setattr__(self, "rules", MappingProxyType(copied))


@dataclass(frozen=True)
class OutputConfig:
    directory: Path | None = None
    format: Literal["json", "html"] = "json"

    def __post_init__(self) -> None:
        if self.directory is not None and not isinstance(self.directory, Path):
            raise TypeError("directory must be a pathlib.Path or None")
        if self.format not in ("json", "html"):
            raise ValueError("format must be 'json' or 'html'")


@dataclass(frozen=True)
class CollectionConfig:
    event_log_path: str | None = None
    spark_rest_url: str | None = None
    application_id: str | None = None

    def __post_init__(self) -> None:
        if self.event_log_path is not None:
            if not isinstance(self.event_log_path, str):
                raise TypeError("event_log_path must be a string or None")
            if not self.event_log_path.strip():
                raise ValueError("event_log_path must not be empty")

        if self.spark_rest_url is not None:
            if not isinstance(self.spark_rest_url, str):
                raise TypeError("spark_rest_url must be a string or None")
            if not self.spark_rest_url.strip():
                raise ValueError("spark_rest_url must not be empty")

        if self.application_id is not None:
            if not isinstance(self.application_id, str):
                raise TypeError("application_id must be a string or None")
            if not self.application_id.strip():
                raise ValueError("application_id must not be empty")


@dataclass(frozen=True)
class OptimarkConfig:
    performance: PerformanceConfig = field(default_factory=PerformanceConfig)
    quality: QualityConfig = field(default_factory=QualityConfig)
    resources: ResourceConfig = field(default_factory=ResourceConfig)
    output: OutputConfig = field(default_factory=OutputConfig)
    collection: CollectionConfig = field(default_factory=CollectionConfig)

    def __post_init__(self) -> None:
        expected_types = {
            "performance": PerformanceConfig,
            "quality": QualityConfig,
            "resources": ResourceConfig,
            "output": OutputConfig,
            "collection": CollectionConfig,
        }
        for name, expected_type in expected_types.items():
            if not isinstance(getattr(self, name), expected_type):
                raise TypeError(f"{name} must be a {expected_type.__name__}")
