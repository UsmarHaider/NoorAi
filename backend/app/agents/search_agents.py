"""
Search Agents - Quran and Hadith search in Pinecone.
"""

from app.agents.base import BaseAgent, MessageBus
from app.services.vector_store import vector_store


class QuranSearchAgent(BaseAgent):
    """Searches Qur'an verses in Pinecone."""

    name = "QuranAgent"
    description = "Searches Qur'an ayat from vector database"

    def __init__(self, message_bus: MessageBus):
        super().__init__(message_bus)

    async def execute(self, query: str, top_k: int = 5) -> dict:
        """Search for relevant Qur'an verses."""

        # Get analysis from QueryAnalyzer if available
        analysis = self.bus.get_context("query_analysis", {})

        # Try multiple query variations
        queries_to_try = [query]

        if analysis:
            # Add Urdu keywords
            if analysis.get("keywords_urdu"):
                queries_to_try.append(" ".join(analysis["keywords_urdu"]))
            # Add English keywords
            if analysis.get("keywords_english"):
                queries_to_try.append(" ".join(analysis["keywords_english"]))

        best_results = []
        best_score = 0

        for q in queries_to_try:
            results = vector_store.search(
                query=q,
                top_k=top_k,
                filter_dict={"source": "quran"}
            )

            if results and results[0]["score"] > best_score:
                best_score = results[0]["score"]
                best_results = results

        # Format results
        formatted = []
        for r in best_results:
            meta = r.get("metadata", {})
            formatted.append({
                "surah_name": meta.get("surah_name", ""),
                "surah_number": meta.get("surah_number", ""),
                "ayah_number": meta.get("ayah_number", ""),
                "arabic_text": meta.get("arabic_text", ""),
                "urdu_translation": meta.get("urdu_translation", ""),
                "score": r.get("score", 0)
            })

        result = {
            "results": formatted,
            "best_score": best_score,
            "query_used": queries_to_try[0] if not formatted else "multiple"
        }

        # Store in context
        self.bus.set_context("quran_results", result)

        # Message to other agents
        score_status = "good" if best_score > 0.5 else "low" if best_score > 0.3 else "poor"
        self.send_message(
            content=f"Found {len(formatted)} Qur'an ayat. Best score: {best_score:.3f} ({score_status})",
            data=result
        )

        return result


class HadithSearchAgent(BaseAgent):
    """Searches Hadith in Pinecone."""

    name = "HadithAgent"
    description = "Searches Hadith from vector database"

    def __init__(self, message_bus: MessageBus):
        super().__init__(message_bus)

    async def execute(self, query: str, top_k: int = 5) -> dict:
        """Search for relevant Hadith."""

        analysis = self.bus.get_context("query_analysis", {})

        queries_to_try = [query]

        if analysis:
            if analysis.get("keywords_english"):
                queries_to_try.append(" ".join(analysis["keywords_english"]))
            if analysis.get("keywords_arabic"):
                queries_to_try.append(" ".join(analysis["keywords_arabic"]))

        best_results = []
        best_score = 0

        for q in queries_to_try:
            results = vector_store.search(
                query=q,
                top_k=top_k,
                filter_dict={"source": "hadith"}
            )

            if results and results[0]["score"] > best_score:
                best_score = results[0]["score"]
                best_results = results

        formatted = []
        for r in best_results:
            meta = r.get("metadata", {})
            formatted.append({
                "book": meta.get("book", ""),
                "hadith_number": meta.get("hadith_number", ""),
                "text": meta.get("text", ""),
                "arabic_text": meta.get("arabic_text", ""),
                "score": r.get("score", 0)
            })

        result = {
            "results": formatted,
            "best_score": best_score
        }

        self.bus.set_context("hadith_results", result)

        score_status = "good" if best_score > 0.5 else "low" if best_score > 0.3 else "poor"
        self.send_message(
            content=f"Found {len(formatted)} Hadith. Best score: {best_score:.3f} ({score_status})",
            data=result
        )

        return result
