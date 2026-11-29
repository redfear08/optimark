"""Classify Spark event-log entries and extract their useful identifiers."""

from collections.abc import Iterable, Iterator, Mapping
from typing import Any


ParsedEvent = dict[str, Any]

_EVENT_CATEGORIES = {
    "SparkListenerApplicationStart": "application",
    "SparkListenerApplicationEnd": "application",
    "SparkListenerJobStart": "job",
    "SparkListenerJobEnd": "job",
    "SparkListenerStageSubmitted": "stage",
    "SparkListenerStageCompleted": "stage",
    "SparkListenerTaskStart": "task",
    "SparkListenerTaskGettingResult": "task",
    "SparkListenerTaskEnd": "task",
    "SparkListenerExecutorAdded": "executor",
    "SparkListenerExecutorRemoved": "executor",
    "SparkListenerExecutorBlacklisted": "executor",
    "SparkListenerExecutorUnblacklisted": "executor",
    "SparkListenerExecutorExcluded": "executor",
    "SparkListenerExecutorUnexcluded": "executor",
    "SparkListenerExecutorBlacklistedForStage": "executor",
    "SparkListenerExecutorUnblacklistedForStage": "executor",
    "SparkListenerExecutorExcludedForStage": "executor",
    "SparkListenerExecutorUnexcludedForStage": "executor",
    "SparkListenerExecutorMetricsUpdate": "executor",
    "SparkListenerStageExecutorMetrics": "executor",
    "SparkListenerSQLExecutionStart": "sql",
    "SparkListenerSQLExecutionEnd": "sql",
    "SparkListenerSQLAdaptiveExecutionUpdate": "sql",
    "SparkListenerSQLAdaptiveSQLMetricUpdates": "sql",
    "SparkListenerDriverAccumUpdates": "sql",
}


class EventLogParser:
    """Turn raw Spark event dictionaries into compact categorized records."""

    def __init__(self) -> None:
        self.unknown_event_count = 0
        self.invalid_event_count = 0

    def parse(self, events: Iterable[Mapping[str, Any]]) -> Iterator[ParsedEvent]:
        """Yield one compact record per recognized event, without buffering the log."""
        self.unknown_event_count = 0
        self.invalid_event_count = 0

        for event in events:
            if not isinstance(event, Mapping):
                self.invalid_event_count += 1
                continue

            raw_event_type = event.get("Event")
            if not isinstance(raw_event_type, str):
                self.invalid_event_count += 1
                continue

            event_type = raw_event_type.rsplit(".", maxsplit=1)[-1]
            category = _EVENT_CATEGORIES.get(event_type)
            if category is None:
                self.unknown_event_count += 1
                continue

            yield self._parse_known_event(category, raw_event_type, event_type, event)

    def _parse_known_event(
        self,
        category: str,
        raw_event_type: str,
        event_type: str,
        event: Mapping[str, Any],
    ) -> ParsedEvent:
        ids: dict[str, Any] = {}
        fields: dict[str, Any] = {}

        if category == "application":
            self._copy_fields(event, ids, {"application_id": "App ID"})
            self._copy_fields(
                event,
                fields,
                {
                    "application_name": "App Name",
                    "timestamp": "Timestamp",
                },
            )

        elif category == "job":
            self._copy_fields(event, ids, {"job_id": "Job ID"})
            self._copy_fields(
                event,
                fields,
                {
                    "submission_time": "Submission Time",
                    "completion_time": "Completion Time",
                    "job_result": "Job Result",
                },
            )
            if event_type == "SparkListenerJobStart":
                self._extract_job_stages(event, ids)

        elif category == "stage":
            stage_info = event.get("Stage Info")
            if isinstance(stage_info, Mapping):
                self._copy_fields(
                    stage_info,
                    ids,
                    {
                        "stage_id": "Stage ID",
                        "stage_attempt_id": "Stage Attempt ID",
                    },
                )
                self._copy_fields(
                    stage_info,
                    fields,
                    {
                        "stage_name": "Stage Name",
                        "number_of_tasks": "Number of Tasks",
                        "submission_time": "Submission Time",
                        "completion_time": "Completion Time",
                    },
                )

        elif category == "task":
            self._copy_fields(
                event,
                ids,
                {
                    "stage_id": "Stage ID",
                    "stage_attempt_id": "Stage Attempt ID",
                },
            )
            task_info = event.get("Task Info")
            if isinstance(task_info, Mapping):
                self._copy_fields(
                    task_info,
                    ids,
                    {
                        "task_id": "Task ID",
                        "executor_id": "Executor ID",
                    },
                )
                self._copy_fields(
                    task_info,
                    fields,
                    {
                        "task_index": "Index",
                        "task_attempt": "Attempt",
                        "launch_time": "Launch Time",
                        "finish_time": "Finish Time",
                        "failed": "Failed",
                        "killed": "Killed",
                    },
                )
            task_metrics = event.get("Task Metrics")
            if isinstance(task_metrics, Mapping):
                fields["task_metrics"] = dict(task_metrics)

        elif category == "executor":
            executor_id = event.get("Executor ID", event.get("execId"))
            if executor_id is not None:
                ids["executor_id"] = executor_id
            self._copy_fields(
                event,
                ids,
                {
                    "stage_id": "Stage ID",
                    "stage_attempt_id": "Stage Attempt ID",
                },
            )
            self._copy_fields(
                event,
                fields,
                {
                    "timestamp": "Timestamp",
                    "reason": "Removed Reason",
                },
            )
            executor_info = event.get("Executor Info")
            if isinstance(executor_info, Mapping):
                self._copy_fields(
                    executor_info,
                    fields,
                    {
                        "host": "Host",
                        "total_cores": "Total Cores",
                    },
                )
            executor_updates = event.get("executorUpdates")
            if isinstance(executor_updates, Mapping):
                fields["executor_metrics"] = dict(executor_updates)
            accum_updates = event.get("accumUpdates")
            if isinstance(accum_updates, list):
                fields["accumulator_updates"] = accum_updates

        elif category == "sql":
            self._copy_fields(
                event,
                ids,
                {"execution_id": "executionId"},
            )
            self._copy_fields(event, fields, {"timestamp": "time"})

        return {
            "category": category,
            "event_type": raw_event_type,
            "ids": ids,
            "fields": fields,
        }

    @staticmethod
    def _copy_fields(
        source: Mapping[str, Any],
        destination: dict[str, Any],
        field_map: Mapping[str, str],
    ) -> None:
        for output_name, source_name in field_map.items():
            value = source.get(source_name)
            if value is not None:
                destination[output_name] = value

    @staticmethod
    def _extract_job_stages(
        event: Mapping[str, Any],
        ids: dict[str, Any],
    ) -> None:
        stage_infos = event.get("Stage Infos")
        if not isinstance(stage_infos, list):
            return

        stage_ids: list[int] = []
        stage_attempts: list[tuple[int, int]] = []

        for stage_info in stage_infos:
            if not isinstance(stage_info, Mapping):
                continue

            stage_id = stage_info.get("Stage ID")
            if not isinstance(stage_id, int):
                continue

            attempt_id = stage_info.get("Stage Attempt ID", 0)
            if not isinstance(attempt_id, int):
                attempt_id = 0

            stage_ids.append(stage_id)
            stage_attempts.append((stage_id, attempt_id))

        if stage_ids:
            ids["stage_ids"] = stage_ids
            ids["stage_attempts"] = stage_attempts
