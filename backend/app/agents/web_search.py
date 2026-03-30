"""
Web Search Agent - Uses DuckDuckGo to find additional context.
"""

from app.agents.base import BaseAgent, MessageBus

try:
    from duckduckgo_search import DDGS
    DDGS_AVAILABLE = True
except ImportError:
    DDGS_AVAILABLE = False


class WebSearchAgent(BaseAgent):
    """Searches the web for Islamic scholarly context."""

    name = "WebSearchAgent"
    description = "Searches web for additional Islamic scholarly context"

    def __init__(self, message_bus: MessageBus):
        super().__init__(message_bus)

    async def execute(self, query: str, max_results: int = 5) -> dict:
        """Search web for additional context."""

        if not DDGS_AVAILABLE:
            self.send_message(
                content="Web search unavailable (duckduckgo-search not installed)",
                data={"error": "DDGS not available"}
            )
            return {"results": [], "error": "DDGS not available"}

        analysis = self.bus.get_context("query_analysis", {})

        # Build search query
        search_terms = []
        if analysis.get("keywords_english"):
            search_terms.extend(analysis["keywords_english"][:3])
        if analysis.get("topic"):
            search_terms.append(analysis["topic"])

        # Add Islamic context
        search_query = f"{query} Islam Quran Hadith scholarly"
        if search_terms:
            search_query = f"{' '.join(search_terms)} Islam Quran Hadith"

        try:
            results = []
            with DDGS() as ddgs:
                for r in ddgs.text(search_query, max_results=max_results):
                    results.append({
                        "title": r.get("title", ""),
                        "body": r.get("body", ""),
                        "href": r.get("href", "")
                    })

            result = {
                "results": results,
                "query_used": search_query
            }

            self.bus.set_context("web_results", result)

            self.send_message(
                content=f"Web search found {len(results)} results for: {search_query}",
                data=result
            )

            return result

        except Exception as e:
            error_result = {"results": [], "error": str(e)}
            self.send_message(
                content=f"Web search failed: {str(e)}",
                data=error_result
            )
            return error_result
