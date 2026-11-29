"""Normalize, deduplicate, score, and order findings from all engines."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
import json
from typing import Any

from ..models.finding import Finding
from .explanations import explain_finding
from .scoring import infer_confidence, normalize_severity, score_finding


@dataclass(frozen=True)
class Recommendation:
    finding: Finding
    score: Mapping[str, Any]
    explanation: Mapping[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {"finding": self.finding.to_dict(), "score": dict(self.score), "explanation": dict(self.explanation)}


@dataclass
class RecommendationResult:
    findings: list[Finding] = field(default_factory=list)
    recommendations: list[Recommendation] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "findings": [item.to_dict() for item in self.findings],
            "recommendations": [item.to_dict() for item in self.recommendations],
        }


class RecommendationEngine:
    """Accept common findings, engine results, or iterable findings/mappings."""

    def analyze(self, *sources: Any) -> RecommendationResult:
        normalized = []
        for source in sources:
            normalized.extend(self._extract(source))
        deduplicated = self._deduplicate(normalized)
        ordered = sorted(deduplicated, key=lambda item: (
            -score_finding(item).priority_score,
            item.engine, item.code, item.finding_id,
        ))
        recommendations = [
            Recommendation(item, score_finding(item).to_dict(), explain_finding(item))
            for item in ordered
        ]
        return RecommendationResult(ordered, recommendations)

    def _extract(self, source: Any, engine_hint: str | None = None) -> list[Finding]:
        if source is None:
            return []
        if isinstance(source, Finding):
            return [source]
        if isinstance(source, Mapping):
            if "findings" in source:
                inferred = engine_hint
                if inferred is None and "rules_run" in source:
                    inferred = "performance"
                elif inferred is None and "rules" in source:
                    inferred = "resources"
                return self._extract(source["findings"], inferred)
            if "checks" in source:
                return self._quality_findings(source["checks"])
            if "recommendations" in source and not any(k in source for k in ("code", "rule", "message")):
                return self._extract(source.get("findings", []), engine_hint)
            return self._mapping_finding(source, engine_hint)
        if hasattr(source, "findings"):
            module = type(source).__module__
            inferred_engine = engine_hint
            if ".performance." in module:
                inferred_engine = "performance"
            elif ".resources." in module:
                inferred_engine = "resources"
            return self._extract(getattr(source, "findings"), inferred_engine)
        if hasattr(source, "checks"):
            return self._quality_findings(getattr(source, "checks"))
        if hasattr(source, "to_dict"):
            return self._extract(source.to_dict(), engine_hint)
        if isinstance(source, Iterable) and not isinstance(source, (str, bytes)):
            result = []
            for item in source:
                result.extend(self._extract(item, engine_hint))
            return result
        return []

    def _quality_findings(self, checks: Iterable[Any]) -> list[Finding]:
        result = []
        for check in checks:
            check_data = check if isinstance(check, Mapping) else check.to_dict() if hasattr(check, "to_dict") else {}
            check_name = str(check_data.get("name", "quality"))
            for issue in check_data.get("issues", []):
                if not isinstance(issue, Mapping):
                    continue
                code = str(issue.get("code", check_name))
                result.append(Finding(
                    engine="quality", rule=check_name, code=code,
                    message=f"Quality check '{check_name}' reported {code}.",
                    severity=normalize_severity(issue.get("severity", "warning")),
                    confidence=infer_confidence(issue, {"source": "dataframe_check"}),
                    evidence=dict(issue), provenance={"source": "dataframe_check", "check": check_name},
                ))
        return result

    def _mapping_finding(self, item: Mapping[str, Any], engine_hint: str | None = None) -> list[Finding]:
        if not any(key in item for key in ("code", "rule", "message")):
            return []
        data = dict(item)
        engine = str(data.get("engine", engine_hint or "unknown"))
        rule = str(data.get("rule", data.get("name", "unknown")))
        evidence = data.get("evidence", {})
        evidence = dict(evidence) if isinstance(evidence, Mapping) else {"value": evidence}
        provenance = data.get("provenance", {})
        provenance = dict(provenance) if isinstance(provenance, Mapping) else {"source": str(provenance)}
        code = str(data.get("code", rule))
        confidence = data.get("confidence")
        if confidence is None:
            confidence = infer_confidence(evidence, provenance)
        return [Finding(
            engine=engine, rule=rule, code=code,
            message=str(data.get("message", code.replace("_", " "))),
            severity=normalize_severity(data.get("severity")), confidence=confidence,
            evidence=evidence, provenance=provenance,
        )]

    @staticmethod
    def _deduplicate(items: list[Finding]) -> list[Finding]:
        grouped: dict[str, list[Finding]] = {}
        for item in items:
            key = json.dumps({"code": item.code, "evidence": item.evidence}, sort_keys=True,
                             separators=(",", ":"), default=repr)
            grouped.setdefault(key, []).append(item)
        result = []
        for group in grouped.values():
            primary = max(group, key=lambda item: (score_finding(item).priority_score, item.engine, item.rule))
            sources = sorted({(item.engine, item.rule) for item in group})
            provenance = dict(primary.provenance)
            provenance["sources"] = [{"engine": engine, "rule": rule} for engine, rule in sources]
            result.append(Finding(
                engine=primary.engine, rule=primary.rule, code=primary.code, message=primary.message,
                severity=normalize_severity(max(group, key=lambda item: score_finding(item).priority_score).severity),
                confidence=max(item.confidence for item in group), evidence=primary.evidence,
                provenance=provenance,
            ))
        return result


__all__ = ["Recommendation", "RecommendationResult", "RecommendationEngine"]
