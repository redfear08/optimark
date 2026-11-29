"""Compact overview with stable links to detailed finding identifiers."""

from collections import Counter
from collections.abc import Mapping
from typing import Any

from ..models.finding import Finding
from ..recommendations.scoring import normalize_severity
from .json_report import to_plain_data


_SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}


class ReportSummary:
    """Build a concise summary from a recommendation result or report envelope."""

    def build(self, analysis: Any, *, limit: int = 5) -> dict[str, Any]:
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 0:
            raise ValueError("limit must be a non-negative integer")
        data = to_plain_data(analysis)
        if isinstance(data, Mapping) and "analysis" in data:
            data = data["analysis"]
        if not isinstance(data, Mapping):
            raise TypeError("analysis must serialize to a mapping")
        findings = data.get("findings", [])
        if not isinstance(findings, list):
            findings = []
        normalized = [self._finding(item) for item in findings]
        normalized = [item for item in normalized if item is not None]
        normalized.sort(key=lambda item: (
            _SEVERITY_ORDER[normalize_severity(item["severity"])],
            item["code"], item["finding_id"],
        ))
        counts = Counter(item["engine"] for item in normalized)
        severities = Counter(normalize_severity(item["severity"]) for item in normalized)
        return {
            "finding_count": len(normalized),
            "counts_by_engine": dict(sorted(counts.items())),
            "counts_by_severity": dict(sorted(severities.items(), key=lambda pair: _SEVERITY_ORDER[pair[0]])),
            "top_findings": [
                {"finding_id": item["finding_id"], "engine": item["engine"],
                 "severity": normalize_severity(item["severity"]), "message": item["message"]}
                for item in normalized[:limit]
            ],
        }

    @staticmethod
    def _finding(item: Any) -> dict[str, str] | None:
        if isinstance(item, Finding):
            data = item.to_dict()
        elif isinstance(item, Mapping):
            data = item
        else:
            return None
        code = str(data.get("code", data.get("rule", "unknown")))
        evidence = data.get("evidence", {})
        finding_id = data.get("finding_id")
        if not finding_id:
            finding_id = Finding(
                engine=str(data.get("engine", "unknown")), rule=str(data.get("rule", "unknown")),
                code=code, message=str(data.get("message", code)),
                severity=normalize_severity(data.get("severity")), confidence=float(data.get("confidence", 0.5)),
                evidence=evidence if isinstance(evidence, Mapping) else {},
            ).finding_id
        return {"finding_id": str(finding_id), "engine": str(data.get("engine", "unknown")),
                "severity": normalize_severity(data.get("severity")), "message": str(data.get("message", code)),
                "code": code}


__all__ = ["ReportSummary"]
