# Production readiness and limits

## Test layers

- Unit tests use fixtures and do not need Spark.
- `tests/integration/test_spark_workflow.py` starts local Spark and exercises session validation, plan capture, a quality aggregate, resource analysis, recommendation aggregation, and JSON serialization.
- GitHub Actions runs unit tests across Python 3.10–3.12 with a 70% unit coverage floor, and runs the local integration workload on Python 3.11 with Java 17.

## SDK overhead benchmark

Run `python benchmarks/benchmark_sdk_overhead.py --iterations 200 --tasks 1000`. The script reports median and p95 wall time for resource analysis and recommendation aggregation over synthetic already-collected evidence. Record Python, CPU, task count, and iteration count when comparing runs.

This microbenchmark measures only Python-side analysis. It excludes Spark actions, REST/event-log collection, network latency, JVM listeners, and cloud telemetry. It is not a production cluster overhead estimate. No universal performance guarantee is implied.

## Runtime and integration limits

- The declared Spark target is 3.5.x with exact Spark/PySpark patch matching. The declared Python range is 3.10–3.12, matching CI. Python/Java support is checked at runtime; maintain a tested environment matrix when changing these policies.
- Glue and Databricks metadata paths are fixture-tested; run a representative environment check before relying on vendor-specific fields.
- Telemetry provider callbacks are owned by the application and must respect its credentials and permission boundaries.
- Recommendations are diagnostic and advisory. Optimark does not mutate Spark settings or rerun workloads.
- This repository does not yet define license terms or publish packages to a package index.

## Tagged GitHub release

1. Update the version in `pyproject.toml` and run unit tests, integration tests, lint, and a local build.
2. Commit and push the version change to the default branch.
3. Create and push a matching version tag, for example `git tag v0.1.1` followed by `git push <remote> v0.1.1`.
4. The tag workflow checks that the tag matches the project version, reruns tests/lint, builds wheel and source distributions, checks the artifacts, and attaches them to a GitHub Release.

The workflow does not publish to PyPI. Add trusted publishing only after package ownership, credentials, release policy, and license terms are configured.
