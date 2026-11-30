# Configuration

`OptimarkConfig` composes independent `performance`, `quality`, and `resources` configurations with `output` and `collection` options. Config objects are immutable; create new instances when changing policy.

```python
from pathlib import Path
from optimark import (
    OptimarkConfig, OutputConfig, PerformanceConfig, QualityConfig,
    QualityRuleSettings, ResourceConfig, RuleSettings, CollectionConfig,
)

config = OptimarkConfig(
    performance=PerformanceConfig(rules={
        "task_skew": RuleSettings(thresholds={"minimum_sample_size": 8, "skew_ratio": 4.0}),
    }),
    quality=QualityConfig(
        profiling_enabled=True,
        sample_fraction=0.2,
        rules={"profiling": QualityRuleSettings(options={"columns": ["amount"]})},
    ),
    resources=ResourceConfig(rules={
        "memory": RuleSettings(thresholds={"high_memory_ratio": 0.85}),
    }),
    output=OutputConfig(directory=Path("reports"), format="html"),
    collection=CollectionConfig(event_log_path="/data/app.eventlog"),
)
```

## Policy notes

- Each engine can be disabled independently with its `enabled` flag.
- Quality checks are opt-in through `QualityRuleSettings`; profiling also requires `profiling_enabled=True`.
- Performance and resource thresholds are rule-specific. Unknown rules or threshold names fail clearly.
- A configured threshold does not stand in for a measured value. When an engine cannot observe a metric, it reports that capability gap.
- `OutputConfig.directory` must be a `pathlib.Path`. `ReportExporter` uses `optimark-reports` in the current directory when no directory is set.
- Collection options identify configured inputs. They do not implicitly cause every collector to run.

See the rule docstrings and analyzer results for per-check options, methods, and costs.
