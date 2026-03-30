"""
Semantic Re-ranking Service

Uses cross-encoder model to re-rank initial retrieval results
for better relevance ordering.

Model: cross-encoder/ms-marco-MiniLM-L-6-v2
- Optimized for question-answering relevance
- Fast inference (~10ms per pair)
- Good multilingual support
"""

import time
from typing import Optional
from app.core.logging import search_logger as logger


class RerankerService:
    """
    Cross-encoder based semantic re-ranking.

    Re-ranks top candidates from vector search to improve
    final result quality.
    """

    def __init__(self, model_name: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"):
        """
        Initialize reranker with cross-encoder model.

        Args:
            model_name: HuggingFace model name for cross-encoder
        """
        self.model_name = model_name
        self._model = None
        self._initialized = False
        self._available = True  # Track if model loading succeeded

    def _lazy_init(self):
        """Lazy initialization to avoid startup delay."""
        if not self._initialized:
            try:
                from sentence_transformers import CrossEncoder
                logger.info(f"Loading cross-encoder model: {self.model_name}")
                self._model = CrossEncoder(self.model_name)
                self._initialized = True
                logger.info("Cross-encoder model loaded successfully")
            except ImportError:
                logger.warning("sentence-transformers not installed. Re-ranking disabled.")
                self._available = False
                self._initialized = True
            except Exception as e:
                logger.warning(f"Failed to load cross-encoder model: {e}. Re-ranking disabled.")
                self._available = False
                self._initialized = True

    def rerank(
        self,
        query: str,
        results: list[dict],
        top_k: int = 8,
        text_field: str = "text",
        min_score: float = -10.0
    ) -> list[dict]:
        """
        Re-rank results using cross-encoder.

        Args:
            query: Original user query
            results: List of search results to rerank
            top_k: Number of results to return after reranking
            text_field: Field name containing text to compare
            min_score: Minimum cross-encoder score to include

        Returns:
            Re-ranked list of results with added 'rerank_score'
        """
        if not results:
            return results

        self._lazy_init()

        # If model not available, return original order
        if not self._available or self._model is None:
            return results[:top_k]

        start_time = time.time()

        # Extract texts for comparison
        texts = []
        for r in results:
            # Build text from available fields
            text_parts = []
            metadata = r.get("metadata", {})

            # Try multiple text fields
            if metadata.get(text_field):
                text_parts.append(str(metadata[text_field]))
            if metadata.get("urdu_translation"):
                text_parts.append(str(metadata["urdu_translation"]))
            if metadata.get("text"):
                text_parts.append(str(metadata["text"])[:500])
            if metadata.get("arabic_text"):
                text_parts.append(str(metadata["arabic_text"])[:200])

            texts.append(" ".join(text_parts) if text_parts else "")

        # Filter out empty texts
        valid_pairs = [(i, r, t) for i, (r, t) in enumerate(zip(results, texts)) if t.strip()]

        if not valid_pairs:
            return results[:top_k]

        # Create query-document pairs
        pairs = [[query, t] for _, _, t in valid_pairs]

        try:
            # Get cross-encoder scores
            scores = self._model.predict(pairs)

            # Add scores to results
            for (i, r, _), score in zip(valid_pairs, scores):
                r["rerank_score"] = float(score)
                # Combine with original score (weighted average)
                original_score = r.get("score", 0)
                r["combined_score"] = 0.3 * original_score + 0.7 * (float(score) + 10) / 20  # Normalize

            # Filter by minimum score
            filtered = [r for r in results if r.get("rerank_score", min_score) >= min_score]

            # Sort by combined score
            reranked = sorted(filtered, key=lambda x: x.get("combined_score", 0), reverse=True)

            elapsed = time.time() - start_time
            logger.debug(f"Reranked {len(results)} -> {len(reranked[:top_k])} results in {elapsed:.3f}s")

            return reranked[:top_k]

        except Exception as e:
            logger.warning(f"Re-ranking failed: {e}. Returning original order.")
            return results[:top_k]

    def rerank_by_source(
        self,
        query: str,
        quran_results: list[dict],
        hadith_results: list[dict],
        tafseer_results: list[dict],
        top_k_per_source: Optional[dict] = None
    ) -> dict:
        """
        Re-rank results from each source separately.

        Args:
            query: User query
            quran_results: Quran search results
            hadith_results: Hadith search results
            tafseer_results: Tafseer search results
            top_k_per_source: Dict of {source: top_k} limits

        Returns:
            Dict with reranked results per source
        """
        top_k = top_k_per_source or {"quran": 8, "hadith": 8, "tafseer": 5}

        return {
            "quran": self.rerank(
                query, quran_results,
                top_k=top_k.get("quran", 8),
                text_field="urdu_translation"
            ),
            "hadith": self.rerank(
                query, hadith_results,
                top_k=top_k.get("hadith", 8),
                text_field="text"
            ),
            "tafseer": self.rerank(
                query, tafseer_results,
                top_k=top_k.get("tafseer", 5),
                text_field="text"
            ),
        }

    def is_available(self) -> bool:
        """Check if reranker is available."""
        self._lazy_init()
        return self._available


# Singleton instance
reranker = RerankerService()


def rerank_search_results(
    query: str,
    quran_results: list[dict],
    hadith_results: list[dict],
    tafseer_results: list[dict]
) -> dict:
    """
    Convenience function to rerank all search results.
    """
    return reranker.rerank_by_source(
        query, quran_results, hadith_results, tafseer_results
    )
