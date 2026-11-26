from typing import Any


def validate_spark_session(spark_session: Any) -> Any:
    """Validate and return a caller-supplied SparkSession."""
    if spark_session is None:
        raise TypeError("spark_session must not be None")

    spark_context = getattr(spark_session, "sparkContext", None)
    if spark_context is None:
        raise TypeError(
            "spark_session must provide a non-None sparkContext"
        )

    version = getattr(spark_session, "version", None)
    if not isinstance(version, str) or not version:
        raise TypeError(
            "spark_session must provide a non-empty string version"
        )

    return spark_session