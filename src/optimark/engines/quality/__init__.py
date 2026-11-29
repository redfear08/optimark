"""Configurable DataFrame checks and profiling."""

from .analyzer import QualityAnalysisResult, QualityAnalyzer
from .base import QualityCheckResult, QualityRule
from .rules import QUALITY_RULES, QualityRuleMetadata, build_quality_rules
from .schema import SchemaRule
from .nulls import NullsRule
from .duplicates import DuplicatesRule
from .profiling import ProfilingRule
from .anomalies import AnomaliesRule

__all__ = [
    "QualityAnalysisResult",
    "QualityAnalyzer",
    "QualityCheckResult",
    "QualityRule",
    "QualityRuleMetadata",
    "QUALITY_RULES",
    "build_quality_rules",
    "SchemaRule",
    "NullsRule",
    "DuplicatesRule",
    "ProfilingRule",
    "AnomaliesRule",
]
