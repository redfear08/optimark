# Troubleshooting

## Spark session rejected

Optimark currently accepts classic Spark 3.5.x sessions. The installed PySpark patch version must exactly match `spark.version`. Check both from the same Python environment and cluster distribution. Spark Connect sessions do not expose a classic `SparkContext`/JVM bridge and are not accepted by the client validator.

## Java or Python is unsupported

Optimark supports Python 3.10 through 3.12. For Spark 3.5, use Java 8 update 371 or later, Java 11, or Java 17. Set `JAVA_HOME` before starting Python so the Spark JVM uses the intended runtime.

## No executor, memory, or CPU findings

Resource analyzers only consume supplied evidence. Check the returned `available_metrics` and `unavailable_metrics`; configured capacity does not fill in missing usage metrics. Host CPU utilization is unavailable unless a collector/provider supplies an actual measurement. Task CPU time is not host CPU utilization.

## Glue or Databricks information is missing

Adapters read metadata exposed in the process environment. If the runtime does not expose a variable, its capability is marked unavailable. CloudWatch and workspace telemetry require a `telemetry_provider` callback supplied by the application. The SDK does not make AWS or Databricks API calls automatically.

## Quality checks take longer than expected

Quality checks may trigger one or more Spark actions. Inspect each result's `method` and `cost`, reduce the selected columns, and use sampling options when the rule supports them. Profiling is disabled unless explicitly enabled in both the rule settings and `QualityConfig`.

## Reports contain sensitive details

Reports can include evidence values, execution-plan text, application identifiers, and collection metadata. Choose an access-controlled output directory and avoid adding secrets to metadata. HTML output escapes text, but report contents remain sensitive operational data.
