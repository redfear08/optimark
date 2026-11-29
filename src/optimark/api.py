from typing import Any

from .client import OptimarkClient
from .config import OptimarkConfig


def create_client(
    spark_session: Any,
    config: OptimarkConfig | None = None,
) -> OptimarkClient:
    """Create an Optimark client attached to the supplied SparkSession."""
    return OptimarkClient(spark_session=spark_session, config=config)