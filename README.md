# Optimark SDK

Optimark is a Python SDK for Spark performance diagnosis, configurable DataFrame quality checks, and measured resource analysis. It attaches to a `SparkSession` created and owned by your application. It does not create a hidden Spark session or change cluster settings.

## Requirements

- Python 3.10–3.12
- Spark and PySpark 3.5.x at the same patch version
- Java 8 update 371 or later, Java 11, or Java 17

The Spark 3.5 support matrix is checked at runtime. See [installation](docs/INSTALLATION.md) for details.

## Install

After a package release is published to your package index:

```bash
python -m pip install "optimark-sdk[spark]"
```

For development from a checkout:

```bash
python -m pip install -e ".[dev,spark]"
```

## Quick start

```python
from pyspark.sql import SparkSession
from optimark import Monitor, create_client

spark = SparkSession.builder.appName("my-job").getOrCreate()
try:
    client = create_client(spark_session=spark)
    with Monitor(client):
        result = spark.range(1000).selectExpr("id % 10 AS bucket").groupBy("bucket").count()
        result.show()
finally:
    spark.stop()
```

Or run the full example with `python examples/quickstart.py`. The application owns Spark session creation and shutdown. For a single analysis-and-report entry point, configure collection/output and call `client.analyze(...)`. Quality checks run only when a DataFrame is passed and the individual checks are enabled in config.

## Core workflow

1. Collect evidence with the event-log, REST, or execution-plan collector.
2. Run configured performance, quality, or resource analyzers.
3. Combine findings with `RecommendationEngine`.
4. Build a versioned JSON or self-contained HTML report and export it.

```python
from optimark import JsonReport, RecommendationEngine
from optimark.engines.resources import ResourceAnalyzer

resource_result = ResourceAnalyzer().analyze(collected_evidence)
recommendations = RecommendationEngine().analyze(resource_result)
report_json = JsonReport().render(
    recommendations,
    collection_metadata={"application_id": "app-123", "source": "spark_rest"},
)
```

Findings and recommendations are evidence-backed and advisory. Missing telemetry is reported as unavailable. See [configuration](docs/CONFIGURATION.md), [troubleshooting](docs/TROUBLESHOOTING.md), and the [SDK flow](docs/SDK_FLOW.md).

## Development

```bash
python -m pip install -e ".[dev,spark]"
pytest -q
pytest -q -m integration
python -m ruff check src tests benchmarks
python benchmarks/benchmark_sdk_overhead.py --iterations 200 --tasks 1000
```

The benchmark measures Python-side analysis of already-collected evidence. It does not measure Spark execution, telemetry collection, network calls, or listener overhead. See [production readiness notes](docs/PRODUCTION_READINESS.md).

## License

License terms have not yet been added to this repository.
