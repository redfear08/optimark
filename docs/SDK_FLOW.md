# Optimark SDK Flow

This document tracks the verified implementation and the intended SDK entry flow. The architecture diagram is a roadmap view; components are added only as their curriculum steps are completed.

## Current verified progress

| Phase and step | Area | Status | Verification |
| --- | --- | --- | --- |
| 1 | Package metadata and editable install | Passed | Clean Python 3.12 virtual environment installed `optimark-sdk[dev]`; installed package imported and reported version `0.1.0`. |
| 2 | Public package version | Passed | `optimark.__version__` is `0.1.0` and is exported in `__all__`. |
| 3 | SDK and engine configuration | Passed | Defaults construct; all engine configs reject non-boolean `enabled` values with a clear `TypeError`. |
| 4 | SDK exception hierarchy | Passed | Specific exceptions inherit from `OptimarkError`; messages are preserved when caught as the base class. |
| 5 | SDK logging | Passed | Import leaves root logging unchanged; `configure_logging()` sets the `optimark` logger level without adding handlers. |
| 2.6 | Main SDK client | Passed | A fake supplied SparkSession and explicit config are retained; omitted config creates a fresh `OptimarkConfig`. |
| 2.7 | SparkSession validation and attachment | Passed | Rechecked after constructor cleanup: client retains a valid supplied session; `None` and a plain object fail clearly; no Spark session builder or creation call exists. |
| 2.8 | Monitor lifecycle and context manager | Passed | Start/finish transitions work; context entry starts, exit finishes, and exceptions raised in the user block propagate. |
| 2.9 | Configuration layering and policies | Passed | Safe defaults, independent engine switches, nested instance isolation, immutability, custom options, profiling bounds, output validation, nested config types, and collection string/blank-value rejection pass targeted checks. |
| 2.10 | Public API and usage example | Passed | All public `__all__` exports resolve; `create_client` accepts the supplied session; `examples/quickstart.py` runs a caller-provided job inside Monitor and propagates job errors. |
| 3.11 | Spark environment validation | Targeted checks passed; runtime integration pending | Fake-session checks cover matching/mismatched Spark and PySpark versions, supported/unsupported Java versions, stopped contexts, missing APIs, and no Spark actions. This host has no PySpark and Java 19, outside the Spark 3.5 support set, so a real local Spark combination could not be exercised. |
| 3.12 | Collector interface and capabilities | Passed | `BaseCollector` imports; a concrete fake collector provides its name, capability availability/reason, and result; instantiating the abstract base raises `TypeError`. |
| 3.13 | Streaming event-log reader | Passed | Valid and empty JSON Lines files work; malformed JSON and non-object records are skipped and counted; events are yielded lazily; missing paths raise `CollectionError`; malformed contents are not logged. |
| 3.14 | Event-log event parser | Passed | Fixture checks cover all six event categories, job-to-stage and task-to-stage/executor IDs, selected metrics, SQL text omission, invalid/unknown counts, and lazy iteration. |
| 3.15 | Execution plan collector | Targeted checks passed; live Spark integration pending | Fake DataFrame fixtures confirmed all four explain sections, Exchange/Sort/SortMergeJoin/BroadcastExchange counts, extended-mode invocation, unsupported capability handling, wrapped explain failures, and fallback output handling. A real Spark DataFrame has not been exercised. |
| 3.16 | Normalized execution models | Passed | Application, Job, Stage, Task, and ExecutionMetrics checks confirmed missing fields serialize as `None`, nested metrics serialize, and collection defaults are independent. |
| 3.17 | Spark REST collector | Targeted checks passed; live Spark endpoint pending | A local HTTP server verified app/stage/executor retrieval, offset/length task pages, caller auth-header forwarding, a 503 endpoint reported while other data remained available, and rejection of URL-embedded credentials. |
| 4.18 | Performance analyzer | Targeted checks passed | Verified built-in rule construction, independent rule enablement, threshold override propagation, and disabled rules through the analyzer. Earlier fixture checks also covered findings and isolated rule errors. |
| 4.19 | Task skew rule | Targeted checks passed after registry integration | Balanced fixtures stayed clean; skewed duration and data volume were detected; undersized samples were ignored; default thresholds now come from the registry. |
| 4.20 | Shuffle rule | Targeted checks passed | Stage metrics and parsed event-style task metrics produced stage-attributed read/write, fetch-wait, and spill evidence; missing metrics produced no findings. |
| 4.21 | Join rule | Targeted checks passed | Fixtures classified all four supported join operators exactly once from operator counts plus plan text; absent join data produced no finding; guidance remains conditional. |
| 4.22 | Partition rule | Targeted checks passed | Fixtures detected tiny, oversized, and imbalanced sizes; missing size data produced no finding; checks use configurable size thresholds and no universal partition-count rule. |
| 4.23 | Stage analysis rule | Targeted checks passed | Fixtures ranked slow-stage candidates, detected long-tail task IDs and task retries, deduplicated repeated task-attempt records, and reported stage retries without task records; critical-path status remains false. |
| 4.24 | Performance rule registry and settings | Targeted checks passed | Verified defaults for all five rules, per-rule disable and threshold overrides, immutable threshold mappings, and errors for unknown rules or thresholds. |
| 5.25 | Quality analyzer | Targeted Spark checks passed; supported JVM pending | A local Spark SQL fixture verified unconfigured checks are skipped, configured checks run, and skipped check names are returned. |
| 5.26 | Schema rule | Targeted Spark checks passed; supported JVM pending | StructType and mapping expectations verified missing/added/reordered columns, type changes, nullability changes, and matching schemas without a row scan. |
| 5.27 | Null checks | Targeted Spark checks passed; supported JVM pending | A 5-row fixture returned correct null counts/percentages and threshold findings from the single conditional aggregate. |
| 5.28 | Duplicate checks | Targeted Spark checks passed; supported JVM pending | The fixture found duplicate full rows and business keys; sample scope reported its method and shuffle cost. |
| 5.29 | Profiling | Targeted Spark checks passed; supported JVM pending | Verified selected columns, sampled fraction reporting, approximate distinct count, min/max, top-k distributions, and the `profiling_enabled` gate. |
| 5.30 | Anomaly checks | Targeted Spark checks passed; supported JVM pending | Synthetic row-count and category-distribution shifts were detected; no configured baseline returned `unavailable`. |
| 6.31 | Resource analyzer | Targeted checks passed | Verified completed/partial/unavailable/disabled status, result serialization, unavailable capabilities, isolated rule behavior, and that it analyzes supplied evidence only. |
| 6.32 | Executor analysis | Targeted checks passed | Verified parsed executor-added/removed event counts and ID comparison, task distribution imbalance, missing-data behavior, and imbalance thresholds. |
| 6.33 | Memory analysis | Targeted checks passed | Verified reported memory ratio, executor/task GC, observed spill, zero-valued metrics as present, missing-data reporting, and threshold overrides. |
| 6.34 | CPU analysis | Targeted checks passed | Verified `executorCpuTime` nanoseconds and `executorRunTime` milliseconds, task CPU/runtime ratio, zero-valued metrics, and host CPU utilization marked unavailable. |
| 6.35 | Resource optimization diagnostics | Targeted checks passed | Verified recommendations carry the triggering evidence and are advisory; no cluster settings are mutated. |
| 7.36 | Common finding model | Targeted checks passed | Verified required-field/severity/confidence validation, stable content ID, provenance/evidence serialization, and rejection of invalid values. |
| 7.37 | Recommendation aggregation | Targeted checks passed | Results from performance, quality, and resource engines normalize; matching code/evidence deduplicate across engines and preserve both sources; ordering is repeatable. |
| 7.38 | Transparent scoring | Targeted checks passed | Verified score formula (severity weight × evidence confidence), severity normalization, priority ordering, and explicit non-probabilistic caveat. |
| 7.39 | Evidence-aware explanations | Targeted checks passed | Known and fallback findings retain evidence and include safe next steps and caveats; serialized results round-trip through JSON. |
| 8.40 | Versioned JSON report | Targeted checks passed | Verified schema version, UTC timestamp, complete recommendation payload, collection metadata, deterministic rendering, and JSON parsing. |
| 8.41 | Self-contained HTML report | Targeted checks passed | Verified inline styles/no hosted assets and HTML escaping for report title, metadata, finding text, and evidence payload. |
| 8.42 | Concise summary | Targeted checks passed | Verified engine/severity counts, severity ordering, top-finding IDs that link to detailed findings, and zero-item limits. |
| 8.43 | Report export | Targeted checks passed | Verified configured directory and JSON/HTML output, UTF-8 content, and rejection of traversal names, invalid extensions, unsupported formats, and unsafe characters. |

## Present package entry point

The package root `src/optimark/__init__.py` exposes the public API, including `create_client`, `OptimarkClient`, configuration types, `Monitor`, public exceptions, and `configure_logging`. `create_client` in `src/optimark/api.py` builds the client around the SparkSession supplied by the application. The client checks matching Spark and PySpark patch versions, Python and Java support, context state, and required APIs, then stores the supplied session with a `SparkEnvironment` summary. Validation inspects the attached context and JVM without running a Spark action. The runtime checks have been exercised with fakes; a real PySpark/JVM combination remains to be tested. The performance analyzer exists as a standalone module and is not wired into the client lifecycle yet.

```mermaid
flowchart TD
    A[Python application] --> B[Import public names from optimark]
    B --> C[src/optimark/__init__.py public exports]
    C --> D[create_client in api.py]
    D --> E[OptimarkClient]
    A --> F[Supply SparkSession]
    F --> G[validate_spark_environment]
    G --> R[Check active context, Spark 3.5.x, Python, Java, APIs]
    R --> E
    A -. optional .-> H[OptimarkConfig]
    H --> E
    E --> I[Client stores session, config, SparkEnvironment]
    I --> J[Create Monitor with client]
    J --> K[Start and finish lifecycle]
    K --> L[Context manager propagates user exceptions]
    H --> M[Engine and profiling settings]
    H --> N[Output settings]
    H --> O[Collection settings]
    A -. optional verbosity setup .-> P[configure_logging]
    A -. error handling .-> Q[Optimark exception hierarchy]
```

## Intended SDK analysis flow

The initial user-facing flow attaches to a Spark session supplied by the application. Configuration controls enabled engines, individual performance/resource rules, and quality checks. The event-log reader streams local JSON Lines records into the Step 14 parser, which classifies event categories and extracts identifiers and relationships. The Step 15 execution-plan collector accepts a caller-provided DataFrame, captures explain output without running an action, and summarizes selected physical-plan operators. Step 16 defines SDK-owned application, job, stage, task, and metrics models with optional fields and predictable serialization. Step 17 adds Spark REST collection for application, stage, executor, and optional task data. Steps 18–24 provide the performance analyzer and its configured rules. Phase 5 adds a separate `QualityAnalyzer` for a caller-provided DataFrame. It runs only configured checks and reports skipped checks, methods, and scan costs. Profiling requires both rule configuration and `profiling_enabled`; absent anomaly baselines are reported as unavailable. Phase 6 adds `ResourceAnalyzer` over already-collected evidence. It reports metric coverage, executor/task distribution, observed memory/GC/spill, and task CPU/runtime where available; host CPU utilization remains unavailable unless a supported measurement is supplied. Phase 7 converts engine-specific findings into a shared `Finding` model, aggregates and deduplicates by code plus evidence, merges provenance, applies an explainable heuristic priority score, and generates concise explanations with caveats. Phase 8 packages analysis and collection metadata into versioned JSON, renders a self-contained escaped HTML report, creates a concise summary linked by finding IDs, and exports either format through configured output paths. Recommendations remain advisory and do not change cluster settings. The quality and resource engines do not create or own a Spark session.

```mermaid
flowchart TD
    A[User PySpark application] --> B[Optimark client]
    C[Optimark configuration] --> B
    B --> D[Validate session and Spark environment]
    D --> E[Start and finish monitoring lifecycle]
    E --> F[Collector interface Step 12]
    F --> F1[EventLogCollector streaming JSON Lines]
    F1 --> F1a[EventLogParser classifies and links IDs]
    F1a --> H[Plain event records]
    A -->|DataFrame| F2[ExecutionPlanCollector Step 15]
    F2 --> F2a[Extended explain output and physical operator counts]
    F --> F3[SparkRestCollector Step 17]
    F3 --> F3a[Applications, stages, executors, optional paged tasks]
    A -->|DataFrame| G[QualityAnalyzer Step 25]
    C --> G
    G --> G1[SchemaRule Step 26]
    G --> G2[NullsRule Step 27]
    G --> G3[DuplicatesRule Step 28]
    G --> G4[ProfilingRule Step 29]
    G --> G5[AnomaliesRule Step 30]
    H --> H1[Execution models Step 16]
    F2a --> H1
    F3a --> H1
    H1 --> I[PerformanceAnalyzer Step 18]
    C --> I4[PerformanceConfig per-rule settings Step 24]
    I4 --> I
    I --> I1[SkewRule Step 19]
    I --> I5[ShuffleRule Step 20]
    I --> I6[JoinRule Step 21]
    I --> I7[PartitionRule Step 22]
    I --> I8[StagesRule Step 23]
    I1 --> I2[Evidence-based thresholds and checks]
    I5 --> I2
    I6 --> I2
    I7 --> I2
    I8 --> I2
    I2 --> I3[Enabled rules return findings]
    I3 --> L0[Engine findings]
    H1 --> J[ResourceAnalyzer Step 31]
    C --> J
    J --> J1[ExecutorsRule Step 32]
    J --> J2[MemoryRule Step 33]
    J --> J3[CpuRule Step 34]
    J1 --> J4[Capability and evidence results]
    J2 --> J4
    J3 --> J4
    J4 --> J5[OptimizationRule Step 35 advisory guidance]
    I3 --> R[RecommendationEngine Step 37]
    G6 --> R
    J4 --> R
    R --> R1[Common Finding Step 36]
    R1 --> R2[Deduplicate and merge provenance]
    R2 --> R3[Transparent scoring Step 38]
    R3 --> R4[Explanation and safe steps Step 39]
    R4 --> S[Report packaging Step 40]
    S --> S1[Versioned JSON]
    S --> S2[Self-contained escaped HTML Step 41]
    S --> S3[Summary with finding links Step 42]
    S1 --> S4[ReportExporter Step 43]
    S2 --> S4
    G1 --> G6[Quality results and skipped checks]
    G2 --> G6
    G3 --> G6
    G4 --> G6
    G5 --> G6
    G6 --> K[Data quality findings]
    R4 --> L[Ordered evidence-backed recommendations]
    S4 --> M[JSON and HTML output files]
    S3 --> N[Programmatic summary]
```

## Review log

When a curriculum step is reviewed, record its pass/fail status and the checks run in the progress table. Update the diagrams when a new public entry point or a meaningful runtime handoff is implemented. Keep planned components visually distinct from components that exist in code.
