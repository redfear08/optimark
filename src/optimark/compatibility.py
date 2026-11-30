"""Central Spark, Python, Java, and SparkSession feature compatibility checks."""

import re
import sys
from dataclasses import asdict, dataclass, field
from typing import Any, Mapping

from .exceptions import SparkCompatibilityError


SUPPORT_MATRIX = {
    "spark": "3.5.x",
    "pyspark": "same exact patch version as Spark, within 3.5.x",
    "python": ">=3.10,<3.13 (tested support range)",
    "java": "8u371+, 11, or 17",
}
_SPARK_PATTERN = re.compile(r"^(\d+)\.(\d+)\.(\d+)(?:[-+].*)?$")
_JAVA_PATTERN = re.compile(r"^(?:1\.)?(\d+)(?:[._+-].*)?$")
_SPARK_TARGET = (3, 5)
_JAVA_MAJORS = {8, 11, 17}
_MIN_JAVA_8_UPDATE = 371


@dataclass(frozen=True)
class CompatibilityCheck:
    name: str
    available: bool
    compatible: bool | None
    value: str | None = None
    reason: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class CompatibilityReport:
    checks: list[CompatibilityCheck] = field(default_factory=list)

    @property
    def compatible(self) -> bool | None:
        if any(check.compatible is False for check in self.checks):
            return False
        if self.checks and all(check.compatible is True for check in self.checks):
            return True
        return None

    @property
    def unavailable(self) -> dict[str, str]:
        return {check.name: check.reason or "Not available" for check in self.checks if not check.available}

    def to_dict(self) -> dict[str, Any]:
        return {"compatible": self.compatible, "support_matrix": dict(SUPPORT_MATRIX),
                "checks": [check.to_dict() for check in self.checks], "unavailable": self.unavailable}


def parse_spark_version(version: str) -> tuple[int, int, int]:
    if not isinstance(version, str):
        raise SparkCompatibilityError("Spark version must be a string")
    match = _SPARK_PATTERN.fullmatch(version)
    if match is None:
        raise SparkCompatibilityError(f"Cannot parse Spark version {version!r}; expected a version like 3.5.0")
    return tuple(int(part) for part in match.groups())


def validate_spark_version(version: str) -> tuple[int, int, int]:
    parsed = parse_spark_version(version)
    if parsed[:2] != _SPARK_TARGET:
        raise SparkCompatibilityError(f"Unsupported Spark version {version!r}; Optimark currently supports Spark 3.5.x")
    return parsed


def validate_spark_pair(spark_version: str, pyspark_version: str) -> None:
    spark = validate_spark_version(spark_version)
    pyspark = parse_spark_version(pyspark_version)
    if pyspark != spark:
        raise SparkCompatibilityError(
            f"PySpark version {pyspark_version!r} does not match Spark runtime version "
            f"{spark_version!r}; use matching 3.5.x patch versions"
        )


def validate_python_version(version: str | tuple[int, int, int] | None = None) -> str:
    if version is None:
        parts = sys.version_info[:3]
        display = ".".join(str(item) for item in parts)
    elif isinstance(version, str):
        try:
            parts = tuple(int(item) for item in version.split(".")[:3])
        except ValueError as exc:
            raise SparkCompatibilityError(f"Cannot parse Python version {version!r}") from exc
        if len(parts) < 2:
            raise SparkCompatibilityError(f"Cannot parse Python version {version!r}")
        parts = (*parts, 0)[:3]
        display = version
    else:
        parts = tuple(version)
        if len(parts) < 2:
            raise SparkCompatibilityError(f"Cannot parse Python version {version!r}")
        parts = (*parts, 0)[:3]
        display = ".".join(str(item) for item in parts)
    if parts < (3, 10, 0) or parts >= (3, 13, 0):
        raise SparkCompatibilityError(f"Unsupported Python version {display}; Optimark supports Python 3.10 through 3.12")
    return display


def validate_java_version(java_version: str) -> None:
    match = _JAVA_PATTERN.fullmatch(java_version) if isinstance(java_version, str) else None
    if match is None:
        raise SparkCompatibilityError(f"Cannot parse Java version {java_version!r} from the Spark JVM")
    major = int(match.group(1))
    if major not in _JAVA_MAJORS:
        supported = ", ".join(str(version) for version in sorted(_JAVA_MAJORS))
        raise SparkCompatibilityError(f"Unsupported Java version {java_version!r}; Spark 3.5 supports Java {supported}")
    if major == 8:
        update = re.match(r"^1\.8\.0_(\d+)", java_version)
        if update is None or int(update.group(1)) < _MIN_JAVA_8_UPDATE:
            raise SparkCompatibilityError(
                f"Unsupported Java 8 version {java_version!r}; use Java 8 update {_MIN_JAVA_8_UPDATE} or later"
            )


def check_compatibility(*, spark_version: str | None = None, pyspark_version: str | None = None,
                        python_version: str | tuple[int, int, int] | None = None,
                        java_version: str | None = None) -> CompatibilityReport:
    """Report each supplied runtime check without raising for missing facts."""
    checks: list[CompatibilityCheck] = []
    for name, value, validator in (
        ("spark", spark_version, validate_spark_version),
        ("python", python_version, validate_python_version),
        ("java", java_version, validate_java_version),
    ):
        if value is None:
            checks.append(CompatibilityCheck(name, False, None, reason=f"{name} version was not supplied"))
            continue
        try:
            display = value if isinstance(value, str) else ".".join(map(str, value))
            validator(value)
            checks.append(CompatibilityCheck(name, True, True, str(display)))
        except (SparkCompatibilityError, TypeError, ValueError) as exc:
            checks.append(CompatibilityCheck(name, True, False, str(value), str(exc)))

    if spark_version is None or pyspark_version is None:
        checks.append(CompatibilityCheck("spark_pyspark_match", False, None,
                                         reason="Both Spark and PySpark versions are required"))
    else:
        try:
            validate_spark_pair(spark_version, pyspark_version)
            checks.append(CompatibilityCheck("spark_pyspark_match", True, True,
                                             f"{spark_version} / {pyspark_version}"))
        except SparkCompatibilityError as exc:
            checks.append(CompatibilityCheck("spark_pyspark_match", True, False,
                                             f"{spark_version} / {pyspark_version}", str(exc)))
    return CompatibilityReport(checks)


def detect_spark_features(spark_session: Any) -> dict[str, CompatibilityCheck]:
    """Read feature availability from an attached session without Spark actions."""
    features: dict[str, CompatibilityCheck] = {}
    if spark_session is None:
        return {name: CompatibilityCheck(name, False, None, reason="No SparkSession supplied")
                for name in ("sql", "create_dataframe", "classic_spark_context", "jvm_bridge", "spark_ui")}
    for name, method_name in (("sql", "sql"), ("create_dataframe", "createDataFrame")):
        try:
            available = callable(getattr(spark_session, method_name, None))
        except Exception:
            available = False
        features[name] = CompatibilityCheck(name, available, available, method_name,
                                            None if available else f"SparkSession.{method_name} is unavailable")
    try:
        context = getattr(spark_session, "sparkContext", None)
    except Exception:
        context = None
    context_available = context is not None
    features["classic_spark_context"] = CompatibilityCheck(
        "classic_spark_context", context_available, context_available, "sparkContext",
        None if context_available else "Classic SparkContext is unavailable (possibly Spark Connect)",
    )
    try:
        jvm_available = getattr(context, "_jvm", None) is not None if context is not None else False
    except Exception:
        jvm_available = False
    features["jvm_bridge"] = CompatibilityCheck(
        "jvm_bridge", jvm_available, jvm_available, "SparkContext._jvm",
        None if jvm_available else "Py4J JVM bridge is unavailable",
    )
    try:
        ui_url = getattr(context, "uiWebUrl", None) if context is not None else None
    except Exception:
        ui_url = None
    features["spark_ui"] = CompatibilityCheck(
        "spark_ui", bool(ui_url), bool(ui_url), str(ui_url) if ui_url else None,
        None if ui_url else "Spark UI URL is not available from this SparkContext",
    )
    return features


__all__ = ["SUPPORT_MATRIX", "CompatibilityCheck", "CompatibilityReport", "parse_spark_version",
           "validate_spark_version", "validate_spark_pair", "validate_python_version", "validate_java_version",
           "check_compatibility", "detect_spark_features"]
