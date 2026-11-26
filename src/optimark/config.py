from dataclasses import dataclass


@dataclass(frozen=True)
class PerformanceConfig:
    enabled: bool = True

    def __post_init__(self) -> None:
        if not isinstance(self.enabled, bool):
            raise TypeError("enabled must be a bool")


@dataclass(frozen=True)
class QualityConfig:
    enabled: bool = True

    def __post_init__(self) -> None:
        if not isinstance(self.enabled, bool):
            raise TypeError("enabled must be a bool")


@dataclass(frozen=True)
class ResourceConfig:
    enabled: bool = True

    def __post_init__(self) -> None:
        if not isinstance(self.enabled, bool):
            raise TypeError("enabled must be a bool")


@dataclass(frozen=True)
class OptimarkConfig:
    performance: PerformanceConfig = PerformanceConfig()
    quality: QualityConfig = QualityConfig()
    resources: ResourceConfig = ResourceConfig()