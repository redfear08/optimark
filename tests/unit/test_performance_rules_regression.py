from optimark.engines.performance import (
    JoinRule,
    PartitionRule,
    ShuffleRule,
    SkewRule,
    StagesRule,
)


def test_join_rule_reads_operators_and_physical_plan():
    findings = JoinRule().analyze({"operators": {"BroadcastNestedLoopJoin": 1},
                                   "plans": {"physical_plan": "SortMergeJoin\nSortMergeJoin"}})

    assert {finding.evidence["operator"] for finding in findings} == {
        "BroadcastNestedLoopJoin", "SortMergeJoin"
    }


def test_shuffle_rule_reports_stage_metrics():
    findings = ShuffleRule(large_shuffle_bytes=10, high_fetch_wait_ms=5).analyze(
        {"stages": [{"stageId": 2, "attemptId": 0, "shuffleReadBytes": 20,
                     "shuffleReadFetchWaitTime": 7, "diskBytesSpilled": 1}]}
    )

    assert findings[0].evidence["observations"] == [
        "substantial shuffle volume", "elevated shuffle fetch wait", "disk spill"
    ]


def test_skew_rule_flags_extreme_task_outlier():
    tasks = [
        {"stageId": 1, "stageAttemptId": 0, "taskId": index,
         "duration": duration, "inputMetrics": {"bytesRead": 10}}
        for index, duration in enumerate([10, 11, 12, 13, 1000])
    ]

    findings = SkewRule(minimum_sample_size=5).analyze({"tasks": tasks})

    assert any("duration" in finding.message for finding in findings)
    assert all(finding.evidence["stage_id"] == 1 for finding in findings)


def test_partition_rule_detects_configured_small_and_large_samples():
    rule = PartitionRule(tiny_partition_bytes=10, oversized_partition_bytes=100,
                         minimum_sample_size=3)
    findings = rule.analyze({"partition_sizes": {"2:0": [1, 5, 8, 150]}})

    codes = {finding.evidence["classification"] for finding in findings}
    assert "tiny_partitions" in codes
    assert "oversized_partitions" in codes


def test_stage_rule_surfaces_slow_stages_and_failed_retries():
    stages = [
        {"stageId": index, "attemptId": 0, "duration": duration}
        for index, duration in enumerate([10, 11, 12, 1000])
    ]
    stages[-1]["attempts"] = 2
    tasks = [{"stageId": 2, "stageAttemptId": 0, "taskId": 5, "attempt": 1,
              "failed": True, "duration": 500}]

    findings = StagesRule().analyze({"stages": stages, "tasks": tasks})

    assert findings
    assert any("slow" in finding.message for finding in findings)
    assert any(finding.evidence.get("classification") == "retry_evidence" for finding in findings)
