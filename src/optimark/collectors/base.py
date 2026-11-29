from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Mapping


@dataclass(frozen=True)
class Capability:
    """Availability of one collector feature."""

    available: bool
    reason: str | None = None


class BaseCollector(ABC):
    """Contract for Optimark data collectors."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Stable name for this collector."""

    @property
    @abstractmethod
    def capabilities(self) -> Mapping[str, Capability]:
        """Report available features and why any are unavailable."""

    @abstractmethod
    def collect(self) -> object:
        """Return collected data without inventing unavailable measurements."""