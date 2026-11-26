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

## Present package entry point

The package root `src/optimark/__init__.py` exposes the version. The client entry point is `OptimarkClient` in `src/optimark/client.py`; it validates the SparkSession supplied by the application through `src/optimark/session.py`, stores that same session, and uses an optional `OptimarkConfig`. Runtime analysis is not implemented yet.

```mermaid
flowchart TD
    A[Python application] --> B[Import OptimarkClient]
    B --> C[src/optimark/client.py]
    A --> D[Supply SparkSession]
    A -. optional .-> E[optimark.config.OptimarkConfig]
    D --> F[validate_spark_session]
    F --> G[OptimarkClient stores same session]
    E --> H[Client config]
    G --> U[Create Monitor with client]
    U --> V[Start and finish lifecycle]
    V --> W[Context manager propagates user exceptions]
    B -. package metadata .-> I[src/optimark/__init__.py]
    I --> J[Package version]
    H --> K[PerformanceConfig]
    H --> L[QualityConfig]
    H --> M[ResourceConfig]
    A -. optional verbosity setup .-> N[optimark.logging.configure_logging]
    N --> O[Named optimark logger]
    A -. errors .-> P[optimark.exceptions]
    P --> Q[OptimarkError]
    Q --> R[ConfigurationError]
    Q --> S[SparkCompatibilityError]
    Q --> T[CollectionError]
```

## Intended SDK analysis flow

The initial user-facing flow will attach to a Spark session supplied by the application. Configuration controls enabled engines and any costly quality scans. Collectors gather only available evidence; normalized models feed separate analyzers; the recommendation and reporting layers combine their results. Findings remain advisory, and data-quality actions remain opt-in/configurable.

```mermaid
flowchart TD
    A[User PySpark application] --> B[Optimark client]
    C[Optimark configuration] --> B
    B --> D[Validate supplied SparkSession]
    D --> E[Start and finish monitoring lifecycle]
    E --> F[Collectors]
    F --> F1[Event logs and Spark events]
    F --> F2[Execution plan]
    F --> F3[Available REST and runtime metrics]
    A -->|DataFrame and configured checks| G[Data quality collection]
    F1 --> H[Normalized execution models]
    F2 --> H
    F3 --> H
    H --> I[Performance engine]
    H --> J[Resource analysis engine]
    G --> K[Data quality engine]
    I --> L[Evidence-backed findings]
    J --> L
    K --> L
    L --> M[Recommendation engine]
    M --> N[JSON and HTML reports]
    M --> O[Programmatic summary]
```

## Review log

When a curriculum step is reviewed, record its pass/fail status and the checks run in the progress table. Update the diagrams when a new public entry point or a meaningful runtime handoff is implemented. Keep planned components visually distinct from components that exist in code.
