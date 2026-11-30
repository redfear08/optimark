"""Public client and end-to-end analysis orchestration."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping

from .collectors.event_log import EventLogCollector
from .collectors.event_parser import EventLogParser
from .collectors.execution_plan import ExecutionPlanCollector
from .collectors.spark_rest import SparkRestCollector
from .config import OptimarkConfig
from .engines.performance import PerformanceAnalyzer
from .engines.quality import QualityAnalyzer
from .engines.resources import ResourceAnalyzer
from .recommendations import RecommendationEngine
from .reporting.export import ReportExporter
from .reporting.json_report import JsonReport, to_plain_data
from .reporting.summary import ReportSummary
from .spark.validator import validate_spark_environment


@dataclass
class OptimarkAnalysisResult:
    """Serializable outputs from collection, analysis, and report generation."""

    status: str
    collection_metadata: dict[str, Any] = field(default_factory=dict)
    evidence: dict[str, Any] = field(default_factory=dict)
    performance: Any = None
    quality: Any = None
    resources: Any = None
    recommendations: Any = None
    summary: dict[str, Any] = field(default_factory=dict)
    report: dict[str, Any] = field(default_factory=dict)
    output_path: Path | None = None

    def to_dict(self) -> dict[str, Any]:
        def convert(value: Any) -> Any:
            if value is None:
                return None
            method = getattr(value, "to_dict", None)
            return to_plain_data(method() if callable(method) else value)

        return {
            "status": self.status,
            "collection_metadata": dict(self.collection_metadata),
            "evidence": self.evidence,
            "performance": convert(self.performance),
            "quality": convert(self.quality),
            "resources": convert(self.resources),
            "recommendations": convert(self.recommendations),
            "summary": self.summary,
            "report": self.report,
            "output_path": str(self.output_path) if self.output_path else None,
        }


class OptimarkClient:
    """Main entry point for using Optimark with an application-owned session."""

    def __init__(self, spark_session: Any, config: OptimarkConfig | None = None) -> None:
        self.spark_environment = validate_spark_environment(spark_session)
        self.spark_session = spark_session
        self.config = config if config is not None else OptimarkConfig()

    def analyze(
        self,
        evidence: Mapping[str, Any] | None = None,
        *,
        dataframe: Any | None = None,
        application_id: str | None = None,
        export: bool = False,
        format: str | None = None,
        filename: str | None = None,
        collection_metadata: Mapping[str, Any] | None = None,
    ) -> OptimarkAnalysisResult:
        """Collect configured evidence, analyze it, and prepare a report.

        Quality rules only run when a DataFrame is supplied and those rules
        are explicitly enabled in ``config.quality.rules``. The caller may
        also provide pre-collected evidence to merge with configured sources.
        """
        if evidence is not None and not isinstance(evidence, Mapping):
            raise TypeError("evidence must be a mapping or None")
        if collection_metadata is not None and not isinstance(collection_metadata, Mapping):
            raise TypeError("collection_metadata must be a mapping or None")
        if not isinstance(export, bool):
            raise TypeError("export must be a bool")

        collected: dict[str, Any] = dict(evidence or {})
        metadata: dict[str, Any] = dict(collection_metadata or {})
        errors: list[dict[str, str]] = []
        collection = self.config.collection

        if collection.event_log_path:
            try:
                raw_events = list(EventLogCollector(collection.event_log_path).collect())
                collected.setdefault("events", raw_events)
                parsed = list(EventLogParser().parse(raw_events))
                collected.setdefault("parsed_events", parsed)
                collected.setdefault("tasks", [item for item in parsed if item["category"] == "task"])
                metadata["event_log"] = {"path": collection.event_log_path, "events": len(raw_events)}
            except Exception as exc:
                errors.append({"source": "event_log", "error_type": type(exc).__name__, "message": str(exc)})

        if collection.spark_rest_url:
            try:
                rest = SparkRestCollector(
                    collection.spark_rest_url,
                    application_id or collection.application_id,
                ).collect()
                for key in ("applications", "stages", "executors", "tasks"):
                    if rest.get(key):
                        if key == "tasks" and isinstance(rest[key], Mapping):
                            rest[key] = [task for batch in rest[key].values() for task in batch]
                        if key == "tasks" and collected.get(key):
                            existing = collected[key]
                            if isinstance(existing, Mapping):
                                existing = [task for batch in existing.values() if isinstance(batch, list) for task in batch]
                            collected[key] = list(existing) + list(rest[key])
                        else:
                            collected[key] = rest[key]
                metadata["spark_rest"] = {
                    "application_id": rest.get("application_id"),
                    "unavailable_endpoints": rest.get("unavailable_endpoints", {}),
                }
            except Exception as exc:
                errors.append({"source": "spark_rest", "error_type": type(exc).__name__, "message": str(exc)})

        if dataframe is not None:
            try:
                plan = ExecutionPlanCollector(dataframe).collect()
                collected["plans"] = plan.get("plans", {})
                collected["operators"] = plan.get("operators", {})
                collected["operator_count"] = plan.get("operator_count", 0)
                metadata["execution_plan"] = {"captured": True}
            except Exception as exc:
                errors.append({"source": "execution_plan", "error_type": type(exc).__name__, "message": str(exc)})

        if dataframe is None:
            quality = {"status": "not_requested", "checks": [], "skipped_checks": [], "errors": []}
        else:
            quality = QualityAnalyzer(config=self.config.quality).analyze(dataframe)

        performance = PerformanceAnalyzer(config=self.config.performance).analyze(collected)
        resources = ResourceAnalyzer(config=self.config.resources).analyze(collected)
        recommendations = RecommendationEngine().analyze(performance, quality, resources)
        recommendation_data = recommendations.to_dict()
        summary = ReportSummary().build(recommendation_data)
        metadata.setdefault("spark_environment", to_plain_data(self.spark_environment))
        metadata.setdefault("collection_errors", errors)
        analysis_payload = {
            "status": "completed_with_collection_errors" if errors else "completed",
            "performance": performance.to_dict(),
            "quality": quality.to_dict() if hasattr(quality, "to_dict") else quality,
            "resources": resources.to_dict(),
            "recommendations": recommendation_data,
            "findings": [item.to_dict() for item in recommendations.findings],
            "summary": summary,
        }
        report = JsonReport().build(analysis_payload, collection_metadata=metadata)
        output_path = None
        if export:
            output_path = ReportExporter(self.config.output).export(
                analysis_payload,
                format=format,
                filename=filename,
                collection_metadata=metadata,
            )
        status = "completed_with_collection_errors" if errors else "completed"
        return OptimarkAnalysisResult(
            status=status,
            collection_metadata=metadata,
            evidence=collected,
            performance=performance,
            quality=quality,
            resources=resources,
            recommendations=recommendations,
            summary=summary,
            report=report,
            output_path=output_path,
        )
