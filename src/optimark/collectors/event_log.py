import json
import logging
from collections.abc import Iterator
from pathlib import Path
from typing import Any, Mapping

from ..exceptions import CollectionError
from .base import BaseCollector, Capability


logger = logging.getLogger(__name__)


class EventLogCollector(BaseCollector):
    """Read a local Spark event log as JSON Lines."""

    def __init__(self, path: str | Path | None) -> None:
        self.path = Path(path) if path is not None else None
        self.malformed_lines = 0

    @property
    def name(self) -> str:
        return "event_log"

    @property
    def capabilities(self) -> Mapping[str, Capability]:
        if self.path is None:
            return {
                "event_log": Capability(
                    available=False,
                    reason="No event log path was configured",
                )
            }
        if not self.path.is_file():
            return {
                "event_log": Capability(
                    available=False,
                    reason="The configured event log file does not exist",
                )
            }
        return {"event_log": Capability(available=True)}

    def collect(self) -> Iterator[dict[str, Any]]:
        if self.path is None:
            raise CollectionError("No event log path was configured")

        self.malformed_lines = 0
        try:
            with self.path.open("r", encoding="utf-8") as event_file:
                for line_number, line in enumerate(event_file, start=1):
                    if not line.strip():
                        continue

                    try:
                        event = json.loads(line)
                    except json.JSONDecodeError:
                        self.malformed_lines += 1
                        continue

                    if not isinstance(event, dict):
                        self.malformed_lines += 1
                        continue

                    yield event
        except (OSError, UnicodeError) as exc:
            raise CollectionError(
                f"Could not read event log at {self.path}"
            ) from exc
        finally:
            if self.malformed_lines:
                logger.warning(
                    "Skipped %d malformed event-log lines from %s",
                    self.malformed_lines,
                    self.path,
                )