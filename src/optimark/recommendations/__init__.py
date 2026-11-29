"""Cross-engine finding aggregation and recommendation APIs."""

from .engine import Recommendation, RecommendationEngine, RecommendationResult
from .explanations import explain_finding
from .scoring import FindingScore, SEVERITY_WEIGHTS, score_finding

__all__ = ["Recommendation", "RecommendationEngine", "RecommendationResult", "FindingScore",
           "SEVERITY_WEIGHTS", "score_finding", "explain_finding"]
