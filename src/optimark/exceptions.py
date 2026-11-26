class OptimarkError(Exception):
    """Base exception for errors raised by Optimark."""


class ConfigurationError(OptimarkError):
    """Raised when SDK configuration is invalid."""


class SparkCompatibilityError(OptimarkError):
    """Raised when the Spark environment is unsupported."""


class CollectionError(OptimarkError):
    """Raised when Spark telemetry cannot be collected."""