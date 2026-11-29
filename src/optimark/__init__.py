from .api import create_client
from .client import OptimarkClient
from .config import (
    CollectionConfig,
    OptimarkConfig,
    OutputConfig,
    PerformanceConfig,
    QualityConfig,
    QualityRuleSettings,
    ResourceConfig,
    RuleSettings,
)
from .exceptions import (
    CollectionError,
    ConfigurationError,
    OptimarkError,
    SparkCompatibilityError,
)
from .logging import configure_logging
from .monitor import Monitor
from .models import Finding
from .recommendations import RecommendationEngine, RecommendationResult
from .reporting import HtmlReport, JsonReport, ReportExporter, ReportSummary

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "create_client",
    "OptimarkClient",
    "OptimarkConfig",
    "PerformanceConfig",
    "RuleSettings",
    "QualityConfig",
    "QualityRuleSettings",
    "ResourceConfig",
    "OutputConfig",
    "CollectionConfig",
    "Monitor",
    "Finding",
    "RecommendationEngine",
    "RecommendationResult",
    "JsonReport",
    "HtmlReport",
    "ReportSummary",
    "ReportExporter",
    "configure_logging",
    "OptimarkError",
    "ConfigurationError",
    "SparkCompatibilityError",
    "CollectionError",
]
