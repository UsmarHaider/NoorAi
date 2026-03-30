"""
Shared State for LangGraph Multi-Agent System.

All agents read from and write to this shared state.
This enables agent communication and collaboration.
"""

from typing import TypedDict, Annotated, Sequence
from langgraph.graph.message import add_messages


class AgentMessage(TypedDict):
    """Message format for agent communication."""
    agent: str
    content: str
    data: dict


def merge_messages(left: list[AgentMessage], right: list[AgentMessage]) -> list[AgentMessage]:
    """Merge agent messages."""
    return left + right


class QuranAgentState(TypedDict):
    """
    Shared state between all agents.

    This is the "message bus" where agents communicate.
    """

    # Original user query
    query: str

    # Agent conversation/messages
    messages: Annotated[Sequence[AgentMessage], merge_messages]

    # Query analysis results
    intent: str
    keywords_urdu: list[str]
    keywords_english: list[str]
    keywords_arabic: list[str]
    all_keywords: list[str]  # Combined keywords for comprehensive search
    topic: str
    related_topics: list[str]  # Related Islamic concepts
    related_search_terms: list[str]  # LLM-generated English/Urdu search terms for topic expansion
    specific_surahs: list[str]  # Specific surahs to search
    sources_to_search: list[str]  # ["quran", "hadith"]
    needs_web_search: bool

    # Search results
    quran_results: list[dict]
    quran_best_score: float
    hadith_results: list[dict]
    hadith_best_score: float
    tafseer_results: list[dict]  # Complete tafseer (all chunks combined)
    tafseer_best_score: float
    web_results: list[dict]

    # Evaluation
    needs_reformulation: bool
    reformulation_attempts: int
    search_quality: str  # "good", "medium", "poor"

    # Final output
    final_answer: str
    sources_used: list[dict]
    confidence: dict  # Confidence score with breakdown

    # Control flow
    next_agent: str
    is_complete: bool

    # Conversational agent fields
    search_plan: dict  # Planned searches from agent discussion
    discussion_complete: bool
    review_complete: bool
    needs_additional_search: bool
    additional_queries: list[str]
    additional_search_done: bool

    # Relevance filtering
    query_intent: str  # Intent classification (verse_lookup, hadith_lookup, etc.)
    relevance_filter_stats: dict  # Stats from post-retrieval relevance filter

    # Conversation memory context
    conversation_context: str  # Previous conversation context for follow-ups

    # Scholar selection and knowledge agent
    selected_scholars: list[str]  # ["bayan_ul_quran"] default
    direct_references: dict  # {"ayahs": [...], "hadith": [...]}

    # Response language preference
    response_language: str  # "roman_urdu" | "urdu" | "english"
