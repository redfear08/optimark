"""Measure CPU-side analysis cost on synthetic collected evidence.

Run with ``python benchmarks/benchmark_sdk_overhead.py --iterations 1000``.
This benchmark excludes Spark job execution, collection, network access, and JVM
listener overhead. It measures only the SDK's in-process evidence analysis.
"""

import argparse
import json
from statistics import median
from time import perf_counter

from optimark.engines.resources import ResourceAnalyzer
from optimark.recommendations import RecommendationEngine


def run(iterations: int, task_count: int) -> dict[str, float | int | str]:
    tasks = [
        {"executor_id": str(index % 4), "metrics": {
            "executor_cpu_time_ns": 40_000_000,
            "executor_run_time_ms": 50,
            "memory_bytes_spilled": 0,
            "disk_bytes_spilled": 0,
        }}
        for index in range(task_count)
    ]
    evidence = {
        "executors": [{"id": str(index), "memoryUsed": 700, "maxMemory": 1000, "totalGCTime": 20}
                      for index in range(4)],
        "tasks": tasks,
    }
    resource_analyzer = ResourceAnalyzer()
    recommendation_engine = RecommendationEngine()
    durations_ms = []
    for _ in range(iterations):
        started = perf_counter()
        resource_result = resource_analyzer.analyze(evidence)
        recommendation_engine.analyze(resource_result)
        durations_ms.append((perf_counter() - started) * 1000)
    ordered = sorted(durations_ms)
    p95_index = min(len(ordered) - 1, int(0.95 * len(ordered)))
    return {
        "benchmark": "in_process_resource_analysis",
        "iterations": iterations,
        "tasks_per_iteration": task_count,
        "median_ms": round(median(durations_ms), 4),
        "p95_ms": round(ordered[p95_index], 4),
        "scope": "Python analysis only; excludes Spark execution and telemetry collection",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--iterations", type=int, default=200)
    parser.add_argument("--tasks", type=int, default=1000)
    args = parser.parse_args()
    if args.iterations <= 0 or args.tasks <= 0:
        parser.error("--iterations and --tasks must be positive")
    print(json.dumps(run(args.iterations, args.tasks), indent=2))


if __name__ == "__main__":
    main()
