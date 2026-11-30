import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from optimark.config import OutputConfig
from optimark.engines.performance.analyzer import Finding as PerformanceFinding, PerformanceAnalysisResult
from optimark.engines.quality.analyzer import QualityAnalysisResult
from optimark.engines.quality.base import QualityCheckResult
from optimark.engines.resources.base import ResourceAnalysisResult, ResourceFinding
from optimark.models import Finding
from optimark.recommendations import RecommendationEngine
from optimark.reporting import HtmlReport, JsonReport, ReportExporter, ReportSummary


def test_cross_engine_aggregation_deduplication_and_scoring():
    performance = PerformanceAnalysisResult(status="completed", findings=[
        PerformanceFinding("shuffle", "warning", "Spill observed", {"stage_id": 2, "bytes": 100})
    ])
    resources = ResourceAnalysisResult(status="completed", findings=[
        ResourceFinding("memory", "observed_spill", "warning", "Spill observed", {"stage_id": 2, "bytes": 100})
    ])
    quality = QualityAnalysisResult(status="completed", checks=[QualityCheckResult(
        name="nulls", status="issues_found", issues=[{"code": "null_fraction_exceeded", "column": "name"}]
    )])
    engine = RecommendationEngine()
    result = engine.analyze(performance, resources, quality)
    # The performance and resource codes differ, so only exact code/evidence pairs deduplicate.
    assert {item.engine for item in result.findings} == {"performance", "resources", "quality"}
    assert len(result.recommendations) == 3
    assert all("priority_score" in item.score for item in result.recommendations)
    assert result.to_dict() == engine.analyze(quality, resources, performance).to_dict()

    same = engine.analyze(
        {"engine": "performance", "rule": "a", "code": "shared", "severity": "warning", "message": "one", "evidence": {"id": 1}},
        {"engine": "resources", "rule": "b", "code": "shared", "severity": "warning", "message": "two", "evidence": {"id": 1}},
    )
    assert len(same.findings) == 1
    assert len(same.findings[0].provenance["sources"]) == 2


def test_versioned_json_html_summary_and_safe_export(tmp_path: Path):
    finding = Finding(
        engine="quality", rule="nulls", code="null_fraction_exceeded",
        message="Unsafe <script>alert(1)</script>", severity="high", confidence=0.9,
        evidence={"column": "<img src=x onerror=alert(1)>"}, provenance={"source": "fixture"},
    )
    analysis = RecommendationEngine().analyze(finding)
    timestamp = datetime(2026, 11, 30, tzinfo=timezone.utc)
    rendered = JsonReport().render(analysis, collection_metadata={"spark": "3.5.7"}, generated_at=timestamp)
    report = json.loads(rendered)
    assert report["schema_version"] == "1.0"
    assert report["generated_at"] == "2026-11-30T00:00:00+00:00"
    assert report["collection_metadata"]["spark"] == "3.5.7"
    assert len(report["analysis"]["recommendations"]) == 1

    html = HtmlReport(title="Unsafe <title>").render(
        analysis, collection_metadata={"cluster": "<hostile>"}, generated_at=timestamp
    )
    assert html.startswith("<!doctype html>") and "<style>" in html
    assert "<script>" not in html and "&lt;script&gt;" in html
    assert "&lt;img src=x onerror=alert(1)&gt;" in html and "&lt;hostile&gt;" in html
    summary = ReportSummary().build(report)
    assert summary["finding_count"] == 1
    assert summary["top_findings"][0]["finding_id"] == report["analysis"]["findings"][0]["finding_id"]

    exporter = ReportExporter(OutputConfig(directory=tmp_path, format="json"))
    json_path = exporter.export(analysis, filename="results.json")
    html_path = exporter.export(analysis, format="html", filename="results-html")
    assert json.loads(json_path.read_text(encoding="utf-8"))["schema_version"] == "1.0"
    assert html_path.read_text(encoding="utf-8").startswith("<!doctype html>")
    with pytest.raises(ValueError):
        exporter.export(analysis, filename="../escape.json")
