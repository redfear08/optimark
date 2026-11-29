"""Self-contained HTML report rendering with escaped evidence content."""

from html import escape
import json
from typing import Any

from .json_report import JsonReport, to_plain_data


class HtmlReport:
    """Render a portable HTML document with inline styles and escaped data."""

    def __init__(self, *, title: str = "Optimark Analysis Report") -> None:
        self.title = title

    def render(self, analysis: Any, *, collection_metadata: dict[str, Any] | None = None,
               generated_at: Any = None) -> str:
        envelope = JsonReport().build(
            analysis, collection_metadata=collection_metadata, generated_at=generated_at
        )
        data = envelope["analysis"]
        findings = data.get("findings", []) if isinstance(data, dict) else []
        findings_html = []
        for finding in findings if isinstance(findings, list) else []:
            if not isinstance(finding, dict):
                continue
            severity = escape(str(finding.get("severity", "info")))
            summary = escape(str(finding.get("message", finding.get("code", "Finding"))))
            safe_json = escape(json.dumps(finding, ensure_ascii=False, indent=2, sort_keys=True))
            findings_html.append(
                f'<article class="finding"><span class="severity">{severity}</span>'
                f'<h2>{summary}</h2><details><summary>Evidence and provenance</summary>'
                f'<pre>{safe_json}</pre></details></article>'
            )
        if not findings_html:
            findings_html.append("<p>No findings were included in this report.</p>")
        metadata = escape(json.dumps(envelope["collection_metadata"], ensure_ascii=False, indent=2, sort_keys=True))
        analysis_json = escape(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True))
        return """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title><style>
body{{font:16px/1.5 system-ui,sans-serif;max-width:1000px;margin:2rem auto;padding:0 1rem;color:#182230;background:#f7f9fc}}
h1{{margin-bottom:.25rem}} .meta{{color:#475467;font-size:.9rem}} .finding,section{{background:white;border:1px solid #d0d5dd;border-radius:8px;padding:1rem;margin:1rem 0}}
.severity{{display:inline-block;font-weight:700;text-transform:uppercase;color:#175cd3}} pre{{white-space:pre-wrap;overflow-wrap:anywhere;background:#f2f4f7;padding:.75rem;border-radius:6px}}
</style></head><body><h1>{title}</h1><p class="meta">Schema {version} · Generated {generated}</p>
<section><h2>Collection metadata</h2><pre>{metadata}</pre></section><section><h2>Findings</h2>{findings}</section>
<details><summary>Complete analysis payload</summary><pre>{analysis}</pre></details></body></html>""".format(
            title=escape(self.title), version=escape(envelope["schema_version"]),
            generated=escape(envelope["generated_at"]), metadata=metadata,
            findings="".join(findings_html), analysis=analysis_json,
        )


__all__ = ["HtmlReport"]
