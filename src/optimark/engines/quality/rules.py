"""Metadata and constructors for the built-in data quality checks."""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any

from ...config import QualityConfig, QualityRuleSettings


@dataclass(frozen=True)
class QualityRuleMetadata:
    name: str
    description: str
    cost: str


QUALITY_RULES: Mapping[str, QualityRuleMetadata] = MappingProxyType(
    {
        "schema": QualityRuleMetadata("schema", "Compare actual and expected schema.", "metadata_only"),
        "nulls": QualityRuleMetadata("nulls", "Count nulls for selected columns.", "aggregate_scan"),
        "duplicates": QualityRuleMetadata("duplicates", "Find duplicate rows or business keys.", "group_by_shuffle"),
        "profiling": QualityRuleMetadata("profiling", "Profile selected columns and distributions.", "sampled_aggregates_and_optional_group_bys"),
        "anomalies": QualityRuleMetadata("anomalies", "Compare counts/distributions with configured baselines.", "count_and_optional_group_by"),
    }
)


def build_quality_rules(config: QualityConfig) -> tuple[Any, ...]:
    unknown = set(config.rules) - set(QUALITY_RULES)
    if unknown:
        raise ValueError(f"Unknown quality rule(s): {', '.join(sorted(unknown))}")

    from .anomalies import AnomaliesRule
    from .duplicates import DuplicatesRule
    from .nulls import NullsRule
    from .profiling import ProfilingRule
    from .schema import SchemaRule

    types = {
        "schema": SchemaRule,
        "nulls": NullsRule,
        "duplicates": DuplicatesRule,
        "profiling": ProfilingRule,
        "anomalies": AnomaliesRule,
    }
    result = []
    for name, rule_type in types.items():
        setting = config.rules.get(name)
        options = dict(setting.options) if setting is not None else {}
        enabled = bool(setting and setting.enabled)
        if name == "profiling":
            enabled = enabled and config.profiling_enabled
            options.setdefault("sample_fraction", config.sample_fraction)
        if name == "duplicates":
            options.setdefault("sample_fraction", config.sample_fraction)
        result.append(rule_type(enabled=enabled, **options))
    return tuple(result)


def configured_quality_settings(config: QualityConfig, name: str) -> QualityRuleSettings | None:
    return config.rules.get(name)


__all__ = ["QualityRuleMetadata", "QUALITY_RULES", "build_quality_rules", "configured_quality_settings"]
