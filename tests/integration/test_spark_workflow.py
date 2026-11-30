"""Local Spark integration covering collection, quality, resources, and reports."""

import json

import pytest

from optimark.collectors import ExecutionPlanCollector
from optimark.client import OptimarkClient
from optimark.config import QualityConfig, QualityRuleSettings
from optimark.engines.quality import QualityAnalyzer
from optimark.engines.resources import ResourceAnalyzer
from optimark.recommendations import RecommendationEngine
from optimark.reporting import JsonReport
from optimark.spark.validator import validate_spark_environment

pytestmark = pytest.mark.integration


@pytest.fixture(scope="session")
def spark():
    pytest.importorskip("pyspark")
    from pyspark.sql import SparkSession

    session = (
        SparkSession.builder.master("local[2]")
        .appName("optimark-phase10-integration")
        .config("spark.ui.enabled", "false")
        .config("spark.sql.shuffle.partitions", "2")
        .getOrCreate()
    )
    yield session
    session.stop()


def test_local_spark_analysis_to_versioned_report(spark):
    import pyspark

    environment = validate_spark_environment(spark)
    assert environment.spark_version == pyspark.__version__

    dataframe = (
        spark.range(0, 40)
        .selectExpr("id", "CASE WHEN id % 4 = 0 THEN CAST(NULL AS STRING) ELSE CAST(id AS STRING) END AS value")
        .repartition(2, "id")
        .sortWithinPartitions("id")
    )
    plan = ExecutionPlanCollector(dataframe).collect()
    assert "physical_plan" in plan["plans"]
    assert plan["operator_count"] > 0

    quality = QualityAnalyzer(config=QualityConfig(rules={
        "nulls": QualityRuleSettings(options={"columns": ["value"], "max_null_fraction": 0.1})
    })).analyze(dataframe)
    nulls = next(check for check in quality.checks if check.name == "nulls")
    assert nulls.status == "issues_found"
    assert nulls.metrics["columns"]["value"]["null_count"] == 10

    resources = ResourceAnalyzer().analyze({
        "executors": [{"id": "1", "memoryUsed": 950, "maxMemory": 1000}],
        "tasks": [{"executor_id": "1", "metrics": {
            "executor_cpu_time_ns": 500_000_000, "executor_run_time_ms": 1000,
            "memory_bytes_spilled": 64, "disk_bytes_spilled": 128,
        }}],
    })
    combined = RecommendationEngine().analyze(quality, resources)
    report = json.loads(JsonReport().render(
        combined,
        collection_metadata={"spark_version": environment.spark_version, "application": "integration"},
    ))
    assert report["schema_version"] == "1.0"
    assert report["collection_metadata"]["spark_version"] == environment.spark_version
    assert any(item["engine"] == "quality" for item in report["analysis"]["findings"])
    assert any(item["engine"] == "resources" for item in report["analysis"]["findings"])

    integrated = OptimarkClient(spark).analyze(
        evidence={"executors": [{"id": "1"}], "tasks": []}, dataframe=dataframe
    )
    assert integrated.status == "completed"
    assert integrated.report["analysis"]["status"] == "completed"
    assert integrated.evidence["operator_count"] > 0
    assert integrated.to_dict()["collection_metadata"]["spark_environment"]["spark_version"] == spark.version
