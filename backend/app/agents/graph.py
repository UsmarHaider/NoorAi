"""
Multi-Agent Graph

Flow (3 LLM calls):
1. Analyze + Discuss (LLM #1) → intent, keywords, search queries, direct_references
2. Dual-Path Search (no LLM) → vector search + knowledge fetch + data completion + scholar filter
3. Relevance Filter (LLM #2) → remove irrelevant results using inverted logic
4. Synthesize (LLM #3) → scholar-aware answer with citations
"""

from langgraph.graph import StateGraph, END
from app.agents.state import QuranAgentState
from app.agents.fast_agents import (
    analyze_and_discuss,
    dual_path_search,
    relevance_filter,
    fast_synthesize,
)
from app.services.multi_vector_store import DEFAULT_SCHOLARS
from app.agents.nodes import web_search


def should_web_search(state: QuranAgentState) -> str:
    """Check if web search needed."""
    quality = state.get("search_quality", "")
    needs_web = state.get("needs_web_search", False)
    web_results = state.get("web_results", [])

    if needs_web and not web_results and quality == "limited":
        return "web"
    return "synthesize"


def create_fast_graph() -> StateGraph:
    """Create 3-LLM-call graph: analyze → search → filter → synthesize."""

    graph = StateGraph(QuranAgentState)

    graph.add_node("discuss", analyze_and_discuss)
    graph.add_node("search", dual_path_search)
    graph.add_node("filter", relevance_filter)
    graph.add_node("web", web_search)
    graph.add_node("synthesize", fast_synthesize)

    graph.set_entry_point("discuss")

    graph.add_edge("discuss", "search")
    graph.add_edge("search", "filter")
    graph.add_conditional_edges("filter", should_web_search, {
        "web": "web",
        "synthesize": "synthesize"
    })
    graph.add_edge("web", "synthesize")
    graph.add_edge("synthesize", END)

    return graph.compile()


class QuranAgentGraph:
    """Fast multi-agent interface."""

    def __init__(self):
        self.graph = create_fast_graph()

    def invoke(self, query: str, include_web_search: bool = True, conversation_context: str = "", selected_scholars: list[str] | None = None, response_language: str = "roman_urdu") -> dict:
        initial_state: QuranAgentState = {
            "query": query,
            "messages": [],
            "intent": "",
            "keywords_urdu": [],
            "keywords_english": [],
            "keywords_arabic": [],
            "all_keywords": [],
            "topic": "",
            "related_topics": [],
            "related_search_terms": [],
            "specific_surahs": [],
            "sources_to_search": ["quran", "hadith", "tafseer"],
            "needs_web_search": include_web_search,
            "quran_results": [],
            "quran_best_score": 0.0,
            "hadith_results": [],
            "hadith_best_score": 0.0,
            "tafseer_results": [],
            "tafseer_best_score": 0.0,
            "web_results": [],
            "needs_reformulation": False,
            "reformulation_attempts": 0,
            "search_quality": "",
            "final_answer": "",
            "sources_used": [],
            "confidence": {},
            "next_agent": "",
            "is_complete": False,
            "search_plan": {},
            "discussion_complete": False,
            "review_complete": False,
            "needs_additional_search": False,
            "additional_queries": [],
            "additional_search_done": False,
            "conversation_context": conversation_context,
            "query_intent": "",
            "relevance_filter_stats": {},
            "selected_scholars": selected_scholars or DEFAULT_SCHOLARS,
            "direct_references": {"ayahs": [], "hadith": []},
            "response_language": response_language,
        }

        final = self.graph.invoke(initial_state)

        return {
            "answer": final.get("final_answer", ""),
            "sources": final.get("sources_used", []),
            "conversation": [
                {"agent": m["agent"], "message": m["content"]}
                for m in final.get("messages", [])
            ],
            "search_quality": final.get("search_quality", ""),
            "confidence": final.get("confidence", {}),
            "query_analysis": {
                "intent": final.get("intent", ""),
                "topic": final.get("topic", ""),
                "related_topics": final.get("related_topics", []),
                "keywords": {
                    "urdu": final.get("keywords_urdu", []),
                    "english": final.get("keywords_english", []),
                    "arabic": final.get("keywords_arabic", []),
                    "all": final.get("all_keywords", [])
                }
            },
            "results_count": {
                "quran": len(final.get("quran_results", [])),
                "hadith": len(final.get("hadith_results", [])),
                "tafseer": len(final.get("tafseer_results", []))
            }
        }

    async def ainvoke(self, query: str, include_web_search: bool = True, conversation_context: str = "", selected_scholars: list[str] | None = None, response_language: str = "roman_urdu") -> dict:
        return self.invoke(query, include_web_search, conversation_context, selected_scholars, response_language)


quran_agent = QuranAgentGraph()
