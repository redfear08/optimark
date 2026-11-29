"""Data collectors that gather Spark execution evidence."""

from .base import BaseCollector, Capability
from .event_log import EventLogCollector
from .event_parser import EventLogParser
from .execution_plan import ExecutionPlanCollector
from .spark_rest import SparkRestCollector

__all__ = [
    "BaseCollector",
    "Capability",
    "EventLogCollector",
    "EventLogParser",
    "ExecutionPlanCollector",
    "SparkRestCollector",
]
