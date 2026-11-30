"""Wrap an application's existing Spark job with Optimark monitoring."""

from collections.abc import Callable
from typing import Any

from optimark import Monitor, OptimarkConfig, create_client


def run_with_optimark(
    spark_session: Any,
    job: Callable[[Any], None],
    config: OptimarkConfig | None = None,
) -> None:
    """Run a caller-provided job inside Optimark's monitor lifecycle.

    The application creates and owns ``spark_session``. Optimark only attaches
    to it, and the job remains responsible for its Spark actions.
    """
    client = create_client(spark_session=spark_session, config=config)
    with Monitor(client):
        job(spark_session)


def main() -> None:
    """Run a small local Spark job with Optimark attached."""
    try:
        from pyspark.sql import SparkSession
    except ImportError as exc:
        raise SystemExit('Install the Spark extra with: python -m pip install "optimark-sdk[spark]"') from exc

    spark = SparkSession.builder.appName("optimark-quickstart").getOrCreate()
    try:
        run_with_optimark(
            spark,
            lambda session: session.range(1000).selectExpr("id % 10 AS bucket").groupBy("bucket").count().show(),
        )
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
