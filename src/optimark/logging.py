import logging


def get_logger(name: str | None = None) -> logging.Logger:
    """Return an Optimark logger."""
    logger_name = "optimark" if name is None else f"optimark.{name}"
    return logging.getLogger(logger_name)


def configure_logging(level: int = logging.INFO) -> None:
    """Set the verbosity of Optimark loggers.

    The application remains responsible for configuring log handlers.
    """
    get_logger().setLevel(level)