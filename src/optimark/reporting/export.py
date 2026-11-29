"""Consistent JSON/HTML file export using OutputConfig."""

from datetime import datetime, timezone
from pathlib import Path
import re
from typing import Any, Literal

from ..config import OutputConfig
from .html_report import HtmlReport
from .json_report import JsonReport


class ReportExporter:
    """Write reports under one configured directory with safe file names."""

    def __init__(self, config: OutputConfig | None = None) -> None:
        self.config = config if config is not None else OutputConfig()
        if not isinstance(self.config, OutputConfig):
            raise TypeError("config must be an OutputConfig")

    def export(self, analysis: Any, *, format: Literal["json", "html"] | None = None,
               filename: str | None = None, collection_metadata: dict[str, Any] | None = None) -> Path:
        output_format = format or self.config.format
        if output_format not in ("json", "html"):
            raise ValueError("format must be 'json' or 'html'")
        name = filename or f"optimark-report-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}"
        if not isinstance(name, str) or not name.strip() or Path(name).name != name or name in (".", ".."):
            raise ValueError("filename must be a non-empty file name without directory components")
        suffix = Path(name).suffix.lower()
        if suffix in (".json", ".html"):
            if suffix != f".{output_format}":
                raise ValueError("filename extension must match the selected report format")
            stem = Path(name).stem
        else:
            stem = name
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", stem):
            raise ValueError("filename may contain only letters, numbers, dots, underscores, and hyphens")
        destination_dir = self.config.directory or (Path.cwd() / "optimark-reports")
        destination_dir.mkdir(parents=True, exist_ok=True)
        destination = destination_dir / f"{stem}.{output_format}"
        if output_format == "json":
            content = JsonReport().render(analysis, collection_metadata=collection_metadata)
        else:
            content = HtmlReport().render(analysis, collection_metadata=collection_metadata)
        destination.write_text(content, encoding="utf-8", newline="\n")
        return destination


__all__ = ["ReportExporter"]
