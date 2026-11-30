from optimark.collectors.event_parser import EventLogParser
from optimark.collectors.spark_rest import SparkRestCollector


def test_event_parser_tracks_recognized_unknown_and_invalid_records():
    parser = EventLogParser()
    events = [
        {"Event": "SparkListenerTaskEnd", "Stage ID": 3, "Task Info": {"Task ID": 7, "Executor ID": "2"}},
        {"Event": "SparkListenerMadeUp"},
        {"not_event": "bad"},
    ]

    parsed = list(parser.parse(events))

    assert parsed[0]["category"] == "task"
    assert parsed[0]["ids"] == {"stage_id": 3, "task_id": 7, "executor_id": "2"}
    assert parser.unknown_event_count == 1
    assert parser.invalid_event_count == 1


def test_spark_rest_collects_endpoints_and_task_pages(monkeypatch):
    collector = SparkRestCollector("http://localhost:4040", "app 1", include_tasks=True, page_size=2)
    requests = []

    def response(path, params=None):
        requests.append((path, params))
        if path == "/applications":
            return [{"id": "app 1"}]
        if path.endswith("/stages"):
            return [{"stageId": 4, "attemptId": 0}]
        if path.endswith("/allexecutors"):
            return [{"id": "1"}]
        if params["offset"] == 0:
            return [{"taskId": 1}, {"taskId": 2}]
        return [{"taskId": 3}]

    monkeypatch.setattr(collector, "_request_json", response)
    result = collector.collect()

    assert result["stages"][0]["stageId"] == 4
    assert result["tasks"]["4:0"] == [{"taskId": 1}, {"taskId": 2}, {"taskId": 3}]
    assert requests[-2:] == [
        ("/applications/app%201/stages/4/0/taskList", {"offset": 0, "length": 2}),
        ("/applications/app%201/stages/4/0/taskList", {"offset": 2, "length": 2}),
    ]


def test_spark_rest_reports_bad_shapes_without_crashing(monkeypatch):
    collector = SparkRestCollector("https://spark.example")
    monkeypatch.setattr(collector, "_request_json", lambda path, params=None: {"unexpected": True})

    result = collector.collect()

    assert result["applications"] == []
    assert "unexpected JSON shape" in result["unavailable_endpoints"]["/applications"]


def test_spark_rest_reports_http_errors_as_unavailable(monkeypatch):
    collector = SparkRestCollector("https://spark.example", "app")
    monkeypatch.setattr(collector, "_request_json", lambda path, params=None: RuntimeError("HTTP 403"))

    result = collector.collect()

    assert result["unavailable_endpoints"]["/applications"] == "HTTP 403"
