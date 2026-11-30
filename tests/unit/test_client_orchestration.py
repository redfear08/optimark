from pathlib import Path
import json

import pytest

from optimark import CollectionConfig, OptimarkConfig, OutputConfig, QualityConfig, QualityRuleSettings
from optimark.client import OptimarkClient


class _Environment:
    def to_dict(self):
        return {"spark_version": "3.5.1", "python_version": "3.12"}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr("optimark.client.validate_spark_environment", lambda session: _Environment())
    return OptimarkClient(object())


def test_analyze_combines_explicit_evidence_and_returns_report(client):
    result = client.analyze(
        evidence={"operators": {"SortMergeJoin": 1}, "tasks": [], "stages": []},
        collection_metadata={"application_id": "app-7"},
    )

    assert result.status == "completed"
    assert result.collection_metadata["application_id"] == "app-7"
    assert result.quality["status"] == "not_requested"
    assert result.report["schema_version"] == "1.0"
    assert result.summary["finding_count"] >= 1
    assert result.to_dict()["recommendations"]["recommendations"]
    json.dumps(result.to_dict())


def test_quality_rules_only_run_when_explicitly_enabled(monkeypatch):
    monkeypatch.setattr("optimark.client.validate_spark_environment", lambda session: _Environment())
    config = OptimarkConfig(quality=QualityConfig(rules={"schema": QualityRuleSettings(options={"expected_schema": []})}))
    client = OptimarkClient(object(), config)

    class Frame:
        schema = []

        def explain(self, mode):
            print("== Physical Plan ==\nRange")

    result = client.analyze(dataframe=Frame())

    assert result.quality.status == "completed"
    assert [check.name for check in result.quality.checks] == ["schema"]
    assert result.evidence["operators"] == {}


def test_configured_event_log_is_collected_and_normalized(client, tmp_path):
    event_log = tmp_path / "events.jsonl"
    event_log.write_text(
        '{"Event":"SparkListenerTaskEnd","Stage ID":2,"Stage Attempt ID":0,'
        '"Task Info":{"Task ID":9,"Executor ID":"1","Index":0,"Launch Time":100,"Finish Time":200}}\n',
        encoding="utf-8",
    )
    configured = OptimarkClient.__new__(OptimarkClient)
    configured.spark_environment = _Environment()
    configured.spark_session = object()
    configured.config = OptimarkConfig(collection=CollectionConfig(event_log_path=str(event_log)))

    result = configured.analyze()

    assert len(result.evidence["events"]) == 1
    assert result.evidence["tasks"][0]["ids"]["task_id"] == 9
    assert result.collection_metadata["event_log"]["events"] == 1


def test_export_writes_report_to_configured_directory(client, tmp_path):
    client.config = OptimarkConfig(output=OutputConfig(directory=tmp_path, format="json"))

    result = client.analyze(export=True, filename="audit-report")

    assert result.output_path == tmp_path / "audit-report.json"
    assert result.output_path.is_file()
    assert '"schema_version": "1.0"' in result.output_path.read_text(encoding="utf-8")


def test_analyze_rejects_non_mapping_evidence(client):
    with pytest.raises(TypeError, match="evidence must be a mapping"):
        client.analyze(evidence=[])
