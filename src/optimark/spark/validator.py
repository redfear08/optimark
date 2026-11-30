"""Validate the Spark runtime supplied to Optimark."""

from dataclasses import dataclass
from typing import Any

from ..compatibility import (
    validate_java_version,
    validate_python_version,
    validate_spark_pair,
    validate_spark_version,
)
from ..exceptions import SparkCompatibilityError
from ..session import validate_spark_session



@dataclass(frozen=True)
class SparkEnvironment:
    """Runtime facts confirmed during Spark environment validation."""

    spark_version: str
    pyspark_version: str
    python_version: str
    java_version: str
    capabilities: tuple[str, ...]


def _read_java_version(spark_context: Any) -> str:
    """Read the version from the JVM attached to this classic PySpark context."""
    jvm = getattr(spark_context, "_jvm", None)
    if jvm is None:
        raise SparkCompatibilityError(
            "Cannot inspect the JVM version from the supplied SparkContext"
        )

    try:
        java_version = jvm.java.lang.System.getProperty("java.version")
    except Exception as exc:
        raise SparkCompatibilityError(
            "Could not read java.version from the Spark JVM"
        ) from exc

    if not isinstance(java_version, str) or not java_version:
        raise SparkCompatibilityError(
            "The Spark JVM returned an empty or invalid java.version"
        )
    return java_version


def _validate_context_is_running(spark_context: Any) -> None:
    """Reject a stopped SparkContext without submitting a Spark job.

    PySpark does not expose a public Python ``isStopped`` method. This check
    uses its Java bridge to call SparkContext.isStopped(), a read-only JVM API.
    """
    java_context = getattr(spark_context, "_jsc", None)
    if java_context is None:
        raise SparkCompatibilityError(
            "The supplied SparkContext is stopped or its Java context is unavailable"
        )

    try:
        stopped = bool(java_context.sc().isStopped())
    except Exception as exc:
        raise SparkCompatibilityError(
            "Could not verify whether the supplied SparkContext is running"
        ) from exc

    if stopped:
        raise SparkCompatibilityError("The supplied SparkContext has been stopped")


def _validate_java_version(java_version: str) -> None:
    validate_java_version(java_version)


def validate_spark_environment(spark_session: Any) -> SparkEnvironment:
    """Validate a caller-supplied Spark 3.5.x environment and report capabilities.

    Validation is read-only: it inspects the supplied Spark session and JVM,
    but does not create a session or trigger a Spark action.
    """
    validate_spark_session(spark_session)

    version = spark_session.version
    validate_spark_version(version)

    try:
        import pyspark
    except ImportError as exc:
        raise SparkCompatibilityError(
            "PySpark must be installed to validate the supplied SparkSession"
        ) from exc

    pyspark_version = getattr(pyspark, "__version__", None)
    validate_spark_pair(version, pyspark_version)
    python_version = validate_python_version()

    required_capabilities = {
        "sql": getattr(spark_session, "sql", None),
        "createDataFrame": getattr(spark_session, "createDataFrame", None),
    }
    missing = [
        capability
        for capability, method in required_capabilities.items()
        if not callable(method)
    ]
    if missing:
        missing_text = ", ".join(missing)
        raise SparkCompatibilityError(
            f"SparkSession is missing required capabilities: {missing_text}"
        )

    spark_context = spark_session.sparkContext
    _validate_context_is_running(spark_context)
    java_version = _read_java_version(spark_context)
    _validate_java_version(java_version)

    return SparkEnvironment(
        spark_version=version,
        pyspark_version=pyspark_version,
        python_version=python_version,
        java_version=java_version,
        capabilities=tuple(required_capabilities),
    )
