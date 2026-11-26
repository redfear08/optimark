from typing import Any

from .config import OptimarkConfig
from .session import validate_spark_session


class OptimarkClient:
    """Main entry point for using Optimark."""

    def __init__(
        self,
        spark_session: Any,
        config: OptimarkConfig | None = None,
    ) -> None:
        # self.spark_session = spark_session
        self.config = config if config is not None else OptimarkConfig()
        self.spark_session = validate_spark_session(spark_session)