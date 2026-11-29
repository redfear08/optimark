"""Performance analysis orchestration and result types."""

from .analyzer import (
    Finding,
    PerformanceAnalysisResult,
    PerformanceAnalyzer,
    PerformanceRule,
    RuleError,
)
from .skew import SkewRule
from .shuffle import ShuffleRule
from .joins import JoinRule
from .partitions import PartitionRule
from .stages import StagesRule
from .rules import RULE_METADATA, RuleMetadata, build_default_rules

__all__ = [
    "Finding",
    "PerformanceAnalysisResult",
    "PerformanceAnalyzer",
    "PerformanceRule",
    "RuleError",
    "SkewRule",
    "ShuffleRule",
    "JoinRule",
    "PartitionRule",
    "StagesRule",
    "RuleMetadata",
    "RULE_METADATA",
    "build_default_rules",
]
