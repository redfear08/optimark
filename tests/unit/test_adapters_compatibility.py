from optimark.adapters import AdapterCapability, AdapterResult, DatabricksAdapter, EnvironmentAdapter, GlueAdapter, LocalAdapter
from optimark.compatibility import check_compatibility, detect_spark_features, validate_java_version, validate_python_version
from optimark.exceptions import SparkCompatibilityError


class FakeAdapter(EnvironmentAdapter):
    name = "fake"

    def detect(self):
        return True

    def collect(self):
        return AdapterResult(self.name, True, capabilities={"fixture": AdapterCapability(True)}, started=self._started)


def test_adapter_contract_lifecycle_and_local_capabilities():
    adapter = FakeAdapter()
    assert adapter.detect()
    assert adapter.collect().started is False
    adapter.start()
    assert adapter.collect().started is True
    adapter.stop()
    assert adapter.collect().started is False

    local = LocalAdapter(environment={}, telemetry_provider=lambda: {"executor_count": 2})
    result = local.collect()
    assert result.detected
    assert result.metadata["telemetry"] == {"executor_count": 2}
    assert result.capabilities["telemetry"].available


def test_glue_adapter_reports_fixture_metadata_and_absent_telemetry():
    adapter = GlueAdapter(environment={
        "AWS_GLUE_VERSION": "4.0", "JOB_NAME": "daily", "JOB_RUN_ID": "run-1",
        "WORKER_TYPE": "G.1X", "NUMBER_OF_WORKERS": "2",
    })
    result = adapter.collect()
    assert adapter.detect() and result.detected
    assert result.metadata["glue_version"] == "4.0"
    assert result.metadata["job_name"] == "daily"
    assert not result.capabilities["cloudwatch_telemetry"].available
    assert not GlueAdapter(environment={}).collect().detected


def test_databricks_adapter_reports_runtime_and_injected_telemetry():
    adapter = DatabricksAdapter(
        environment={"DATABRICKS_RUNTIME_VERSION": "14.3", "DATABRICKS_CLUSTER_ID": "cluster-1"},
        telemetry_provider=lambda: {"executor_count": 3},
    )
    result = adapter.collect()
    assert result.detected
    assert result.metadata["runtime_version"] == "14.3"
    assert result.metadata["cluster_id"] == "cluster-1"
    assert result.capabilities["cluster_telemetry"].available
    assert result.metadata["telemetry"]["executor_count"] == 3
    assert not DatabricksAdapter(environment={}).detect()


def test_compatibility_support_matrix_and_unavailable_features():
    supported = check_compatibility(
        spark_version="3.5.7", pyspark_version="3.5.7", python_version="3.12.0", java_version="17.0.10"
    )
    assert supported.compatible is True
    assert check_compatibility().compatible is None
    assert check_compatibility(
        spark_version="3.5.7", pyspark_version="3.5.6", python_version="3.12", java_version="17"
    ).compatible is False
    for validate in (lambda: validate_python_version("3.9.18"), lambda: validate_python_version("3.13.0"),
                     lambda: validate_java_version("19")):
        try:
            validate()
        except SparkCompatibilityError:
            pass
        else:
            raise AssertionError("unsupported runtime was accepted")
    assert not detect_spark_features(None)["sql"].available


def test_spark_feature_detection_handles_connect_like_sessions():
    class ConnectLike:
        def sql(self):
            return None

        def createDataFrame(self):
            return None

        @property
        def sparkContext(self):
            raise RuntimeError("not exposed")

    features = detect_spark_features(ConnectLike())
    assert features["sql"].available
    assert features["create_dataframe"].available
    assert not features["classic_spark_context"].available
    assert not features["jvm_bridge"].available
