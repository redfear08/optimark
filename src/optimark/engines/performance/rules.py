"""Central metadata, defaults, and configuration for performance rules."""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any

from ...config import PerformanceConfig, RuleSettings


@dataclass(frozen=True)
class RuleMetadata:
    """User-facing information and default thresholds for one rule."""

    name: str
    description: str
    enabled_by_default: bool
    thresholds: Mapping[str, int | float]


def _metadata(
    name: str,
    description: str,
    **thresholds: int | float,
) -> RuleMetadata:
    return RuleMetadata(
        name=name,
        description=description,
        enabled_by_default=True,
        thresholds=MappingProxyType(thresholds),
    )


RULE_METADATA: Mapping[str, RuleMetadata] = MappingProxyType(
    {
        "task_skew": _metadata(
            "task_skew",
            "Detect within-stage task duration and data-volume outliers.",
            minimum_sample_size=5,
            skew_ratio=3.0,
            iqr_multiplier=1.5,
        ),
        "shuffle": _metadata(
            "shuffle",
            "Report shuffle volume, fetch wait, and spill with stage evidence.",
            large_shuffle_bytes=64 * 1024 * 1024,
            high_fetch_wait_ms=1000,
            min_spill_bytes=1,
        ),
        "joins": _metadata(
            "joins",
            "Classify join operators and surface patterns for review.",
        ),
        "partitions": _metadata(
            "partitions",
            "Detect supported tiny, oversized, and imbalanced partition evidence.",
            minimum_sample_size=5,
            tiny_partition_bytes=16 * 1024 * 1024,
            oversized_partition_bytes=512 * 1024 * 1024,
            size_ratio=3.0,
            iqr_multiplier=1.5,
        ),
        "stages": _metadata(
            "stages",
            "Rank slow-stage candidates and report long-tail tasks and retries.",
            minimum_stage_sample_size=3,
            slow_stage_ratio=2.0,
            minimum_task_sample_size=5,
            long_tail_ratio=3.0,
            iqr_multiplier=1.5,
        ),
    }
)


def metadata_for(name: str) -> RuleMetadata:
    """Return metadata for a known rule, with a clear error for unknown names."""
    try:
        return RULE_METADATA[name]
    except KeyError as exc:
        raise ValueError(f"Unknown performance rule: {name}") from exc


def settings_for(name: str, config: PerformanceConfig | None = None) -> tuple[bool, dict[str, Any]]:
    """Resolve a rule's enable switch and thresholds from defaults and overrides."""
    metadata = metadata_for(name)
    settings = config.rules.get(name) if config is not None else None
    enabled = metadata.enabled_by_default if settings is None or settings.enabled is None else settings.enabled
    thresholds = dict(metadata.thresholds)
    if settings is not None:
        unknown = set(settings.thresholds) - set(metadata.thresholds)
        if unknown:
            names = ", ".join(sorted(unknown))
            raise ValueError(f"Unknown threshold(s) for rule {name!r}: {names}")
        thresholds.update(settings.thresholds)
    return enabled, thresholds


def build_default_rules(config: PerformanceConfig | None = None) -> tuple[Any, ...]:
    """Build configured built-in rules in stable order."""
    settings = config if config is not None else PerformanceConfig()
    unknown_rules = set(settings.rules) - set(RULE_METADATA)
    if unknown_rules:
        names = ", ".join(sorted(unknown_rules))
        raise ValueError(f"Unknown performance rule(s): {names}")

    from .joins import JoinRule
    from .partitions import PartitionRule
    from .shuffle import ShuffleRule
    from .skew import SkewRule
    from .stages import StagesRule

    rule_types = {
        "task_skew": SkewRule,
        "shuffle": ShuffleRule,
        "joins": JoinRule,
        "partitions": PartitionRule,
        "stages": StagesRule,
    }
    rules = []
    for name, rule_type in rule_types.items():
        enabled, thresholds = settings_for(name, settings)
        rules.append(rule_type(enabled=enabled, **thresholds))
    return tuple(rules)


__all__ = ["RuleMetadata", "RULE_METADATA", "metadata_for", "settings_for", "build_default_rules"]
