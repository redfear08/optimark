"""Validate the Spark runtime supplied to Optimark."""

import re
import sys
from dataclasses import dataclass
from typing import Any

from ..exceptions import SparkCompatibilityError
from ..session import validate_spark_session


_SPARK_VERSION_PATTERN = re.compile(r"^(\d+)\.(\d+)\.(\d+)(?:[-+].*)?$")
_JAVA_VERSION_PATTERN = re.compile(r"^(?:1\.)?(\d+)(?:[._+-].*)?$")
_SPARK_TARGET = (3, 5)
_SUPPORTED_JAVA_MAJORS = {8, 11, 17}
_MIN_JAVA_8_UPDATE = 371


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
    match = _JAVA_VERSION_PATTERN.fullmatch(java_version)
    if match is None:
        raise SparkCompatibilityError(
            f"Cannot parse Java version {java_version!r} from the Spark JVM"
        )

    java_major = int(match.group(1))
    if java_major not in _SUPPORTED_JAVA_MAJORS:
        supported = ", ".join(str(version) for version in sorted(_SUPPORTED_JAVA_MAJORS))
        raise SparkCompatibilityError(
            f"Unsupported Java version {java_version!r}; "
            f"Spark 3.5 supports Java {supported}"
        )

    if java_major == 8:
        update_match = re.match(r"^1\.8\.0_(\d+)", java_version)
        if update_match is None or int(update_match.group(1)) < _MIN_JAVA_8_UPDATE:
            raise SparkCompatibilityError(
                f"Unsupported Java 8 version {java_version!r}; "
                f"use Java 8 update {_MIN_JAVA_8_UPDATE} or later"
            )


def validate_spark_environment(spark_session: Any) -> SparkEnvironment:
    """Validate a caller-supplied Spark 3.5.x environment and report capabilities.

    Validation is read-only: it inspects the supplied Spark session and JVM,
    but does not create a session or trigger a Spark action.
    """
    validate_spark_session(spark_session)

    version = spark_session.version
    match = _SPARK_VERSION_PATTERN.fullmatch(version)
    if match is None:
        raise SparkCompatibilityError(
            f"Cannot parse Spark version {version!r}; expected a version like 3.5.0"
        )

    spark_version_parts = tuple(int(part) for part in match.groups())
    if spark_version_parts[:2] != _SPARK_TARGET:
        raise SparkCompatibilityError(
            f"Unsupported Spark version {version!r}; "
            "Optimark currently supports Spark 3.5.x"
        )

    try:
        import pyspark
    except ImportError as exc:
        raise SparkCompatibilityError(
            "PySpark must be installed to validate the supplied SparkSession"
        ) from exc

    pyspark_version = getattr(pyspark, "__version__", None)
    pyspark_match = (
        _SPARK_VERSION_PATTERN.fullmatch(pyspark_version)
        if isinstance(pyspark_version, str)
        else None
    )
    if pyspark_match is None:
        raise SparkCompatibilityError(
            f"Cannot parse installed PySpark version {pyspark_version!r}"
        )
    pyspark_version_parts = tuple(int(part) for part in pyspark_match.groups())
    if pyspark_version_parts != spark_version_parts:
        raise SparkCompatibilityError(
            f"PySpark version {pyspark_version!r} does not match Spark runtime "
            f"version {version!r}; use matching 3.5.x patch versions"
        )

    if sys.version_info < (3, 10):
        python_version = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
        raise SparkCompatibilityError(
            f"Unsupported Python version {python_version}; Optimark requires Python 3.10 or later"
        )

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
        python_version=(
            f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
        ),
        java_version=java_version,
        capabilities=tuple(required_capabilities),
    )
