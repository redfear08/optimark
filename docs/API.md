# API guide

## End-to-end client

`OptimarkClient.analyze()` is the integrated entry point. It combines caller-provided evidence with any configured event log, Spark REST endpoint, and an optional DataFrame execution plan, then runs the configured engines, aggregates recommendations, builds a summary, and optionally exports JSON or HTML.

```python
from pathlib import Path
from optimark import CollectionConfig, OptimarkConfig, OutputConfig, create_client

config = OptimarkConfig(
    collection=CollectionConfig(event_log_path="/var/log/spark/events.json"),
    output=OutputConfig(directory=Path("reports"), format="json"),
)
client = create_client(spark, config=config)
result = client.analyze(dataframe=df, export=True)
print(result.summary)
print(result.output_path)
```

DataFrame quality checks remain opt-in through `QualityConfig.rules`. Collection failures are recorded in `result.collection_metadata["collection_errors"]` and do not erase other evidence. `result.to_dict()` returns a serializable result map.

## Attach to your Spark session

```python
from optimark import Monitor, create_client

client = create_client(spark_session=spark)  # `spark` is created by your application
with Monitor(client):
    run_my_spark_job(spark)
```

Optimark validates the supplied classic Spark session and stores a runtime summary. `Monitor` provides an optional lifecycle context; call `client.analyze()` to run the configured end-to-end analysis workflow.

## Collect execution evidence

```python
from optimark.collectors import EventLogCollector, EventLogParser, ExecutionPlanCollector
from optimark.collectors.spark_rest import SparkRestCollector

raw_events = EventLogCollector("/path/to/spark-event-log").collect()
parsed_events = list(EventLogParser().parse(raw_events))
plan = ExecutionPlanCollector(dataframe).collect()  # explain only; no Spark action
rest = SparkRestCollector("http://localhost:4040", "application-id").collect()
```

Collectors report capability gaps and may report unavailable endpoints. Plan text and evidence can contain application details; handle reports according to your data policies.

## Analyze data quality

```python
from optimark import QualityConfig, QualityRuleSettings
from optimark.engines.quality import QualityAnalyzer

quality = QualityAnalyzer(config=QualityConfig(rules={
    "nulls": QualityRuleSettings(options={
        "columns": ["customer_id"],
        "max_null_fraction": 0.01,
    }),
})).analyze(dataframe)
```

Only configured checks run. Some checks trigger Spark actions; check result cost/method fields and configure sampling where supported.

## Analyze and report findings

```python
from pathlib import Path
from optimark import OutputConfig, ReportExporter, RecommendationEngine
from optimark.engines.performance import PerformanceAnalyzer
from optimark.engines.resources import ResourceAnalyzer

performance = PerformanceAnalyzer().analyze({"tasks": parsed_events})
resources = ResourceAnalyzer().analyze(rest)
combined = RecommendationEngine().analyze(performance, quality, resources)
path = ReportExporter(OutputConfig(directory=Path("reports"), format="json")).export(
    combined,
    collection_metadata={"application_id": "application-id", "spark_version": spark.version},
)
```

`RecommendationEngine` normalizes the three engine result types, deduplicates findings with matching codes and evidence, retains provenance, and orders by a heuristic review priority. The score is not a probability or an estimate of runtime savings. Export format is `json` or `html`; HTML is self-contained and escapes untrusted report text.

## Environment adapters

`LocalAdapter`, `GlueAdapter`, and `DatabricksAdapter` expose environment metadata and capability status. Glue and Databricks adapters read runtime-provided environment variables. They do not call cloud APIs. Supply a `telemetry_provider` callback to integrate telemetry collected by your host application; otherwise telemetry is marked unavailable.
