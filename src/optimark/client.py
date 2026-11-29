from typing import Any

from .config import OptimarkConfig
from .spark.validator import validate_spark_environment


class OptimarkClient:
    """Main entry point for using Optimark."""

    def __init__(
        self,
        spark_session: Any,
        config: OptimarkConfig | None = None,
    ) -> None:
        self.spark_environment = validate_spark_environment(spark_session)
        self.spark_session = spark_session
        self.config = config if config is not None else OptimarkConfig()
