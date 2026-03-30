"""
Composite Confidence Scoring Service

Combines multiple signals to produce a single confidence score
for answer quality assessment.

Signals:
1. Intent classification confidence (0.25 weight)
2. Best search score (0.25 weight)
3. Citation verification rate (0.20 weight)
4. Source coverage ratio (0.15 weight)
5. Authority average (0.15 weight)
"""

from dataclasses import dataclass, field
from typing import Optional
from app.core.logging import agent_logger as logger


@dataclass
class ConfidenceScore:
    """Composite confidence score with breakdown."""

    overall: float  # 0.0 - 1.0

    # Component scores
    intent_confidence: float
    search_confidence: float
    citation_confidence: float
    coverage_confidence: float
    authority_confidence: float

    # Quality tier
    tier: str  # "high", "medium", "low"

    # Explanation
    explanation: str
    warnings: list[str] = field(default_factory=list)


class ConfidenceScorer:
    """
    Calculates composite confidence score from multiple signals.
    """

    # Component weights (must sum to 1.0)
    WEIGHTS = {
        "intent": 0.25,
        "search": 0.25,
        "citation": 0.20,
        "coverage": 0.15,
        "authority": 0.15,
    }

    # Tier thresholds
    TIER_THRESHOLDS = {
        "high": 0.75,
        "medium": 0.50,
    }

    def calculate(
        self,
        intent_confidence: float = 0.7,
        quran_best_score: float = 0.0,
        hadith_best_score: float = 0.0,
        tafseer_best_score: float = 0.0,
        citation_rate: float = 1.0,
        quran_count: int = 0,
        hadith_count: int = 0,
        tafseer_count: int = 0,
        authority_scores: Optional[list[float]] = None
    ) -> ConfidenceScore:
        """
        Calculate composite confidence score.

        Args:
            intent_confidence: Intent classification confidence (0-1)
            quran_best_score: Best Quran search score (0-1)
            hadith_best_score: Best Hadith search score (0-1)
            tafseer_best_score: Best Tafseer search score (0-1)
            citation_rate: Citation verification rate (0-1)
            quran_count: Number of Quran results
            hadith_count: Number of Hadith results
            tafseer_count: Number of Tafseer results
            authority_scores: List of authority boost values

        Returns:
            ConfidenceScore with overall score and breakdown
        """
        warnings = []

        # 1. Intent confidence (normalized)
        intent_score = min(max(intent_confidence, 0.0), 1.0)
        if intent_score < 0.7:
            warnings.append("Query intent unclear")

        # 2. Search confidence (best score across sources)
        search_score = max(quran_best_score, hadith_best_score, tafseer_best_score)
        if search_score < 0.4:
            warnings.append("Low search relevance scores")

        # 3. Citation confidence
        citation_score = min(max(citation_rate, 0.0), 1.0)
        if citation_score < 0.8:
            unverified_pct = (1 - citation_rate) * 100
            warnings.append(f"Some citations unverified ({unverified_pct:.0f}%)")

        # 4. Source coverage (how many source types have results)
        source_count = sum([
            1 if quran_count > 0 else 0,
            1 if hadith_count > 0 else 0,
            1 if tafseer_count > 0 else 0,
        ])
        coverage_score = source_count / 3.0

        # Also factor in result quantity (diminishing returns)
        total_results = quran_count + hadith_count + tafseer_count
        quantity_bonus = min(total_results / 15.0, 1.0) * 0.3  # Up to 30% bonus
        coverage_score = min(coverage_score + quantity_bonus, 1.0)

        if source_count < 2:
            warnings.append("Limited source diversity")

        # 5. Authority confidence
        if authority_scores and len(authority_scores) > 0:
            # Normalize authority scores (typically 1.0-1.3)
            normalized_authority = [(s - 1.0) / 0.3 for s in authority_scores]
            authority_score = min(max(sum(normalized_authority) / len(normalized_authority), 0.0), 1.0)
        else:
            authority_score = 0.5  # Default if no authority info

        # Calculate weighted overall score
        overall = (
            self.WEIGHTS["intent"] * intent_score +
            self.WEIGHTS["search"] * search_score +
            self.WEIGHTS["citation"] * citation_score +
            self.WEIGHTS["coverage"] * coverage_score +
            self.WEIGHTS["authority"] * authority_score
        )

        # Determine tier
        if overall >= self.TIER_THRESHOLDS["high"]:
            tier = "high"
        elif overall >= self.TIER_THRESHOLDS["medium"]:
            tier = "medium"
        else:
            tier = "low"

        # Generate explanation
        explanation = self._generate_explanation(
            overall, tier, intent_score, search_score,
            citation_score, coverage_score, authority_score
        )

        return ConfidenceScore(
            overall=round(overall, 3),
            intent_confidence=round(intent_score, 3),
            search_confidence=round(search_score, 3),
            citation_confidence=round(citation_score, 3),
            coverage_confidence=round(coverage_score, 3),
            authority_confidence=round(authority_score, 3),
            tier=tier,
            explanation=explanation,
            warnings=warnings
        )

    def _generate_explanation(
        self, overall, tier, intent, search, citation, coverage, authority
    ) -> str:
        """Generate human-readable confidence explanation."""
        if tier == "high":
            return f"High confidence ({overall:.0%}): Strong search results with verified citations from authoritative sources."
        elif tier == "medium":
            weak_areas = []
            if search < 0.5:
                weak_areas.append("search relevance")
            if citation < 0.8:
                weak_areas.append("citation verification")
            if coverage < 0.6:
                weak_areas.append("source diversity")

            if weak_areas:
                return f"Medium confidence ({overall:.0%}): Could improve {', '.join(weak_areas)}."
            return f"Medium confidence ({overall:.0%}): Adequate results from available sources."
        else:
            return f"Low confidence ({overall:.0%}): Limited relevant sources found. Please verify with a scholar."


# Singleton instance
confidence_scorer = ConfidenceScorer()


def calculate_confidence(
    state: dict,
    citation_rate: float = 1.0,
    authority_scores: Optional[list[float]] = None
) -> ConfidenceScore:
    """
    Convenience function to calculate confidence from agent state.
    """
    # Extract intent confidence from search plan
    search_plan = state.get("search_plan", {})
    intent_confidence = search_plan.get("intent_confidence", 0.7)

    return confidence_scorer.calculate(
        intent_confidence=intent_confidence,
        quran_best_score=state.get("quran_best_score", 0),
        hadith_best_score=state.get("hadith_best_score", 0),
        tafseer_best_score=state.get("tafseer_best_score", 0),
        citation_rate=citation_rate,
        quran_count=len(state.get("quran_results", [])),
        hadith_count=len(state.get("hadith_results", [])),
        tafseer_count=len(state.get("tafseer_results", [])),
        authority_scores=authority_scores
    )
