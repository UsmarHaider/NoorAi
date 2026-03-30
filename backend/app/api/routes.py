from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from typing import Optional, List
from sqlalchemy.orm import Session
import uuid
from app.agents.graph import quran_agent
from app.agents.streaming import stream_agent_response
from app.services.conversation_memory import get_conversation_memory, conversation_manager
from app.services.scholar_comparison import (
    scholar_comparison_service,
    audio_service,
    SCHOLARS,
    RECITERS
)
from app.services.response_cache import response_cache
from app.services.user_service import user_service
from app.models.database import get_db, init_db
from app.models.user import (
    BookmarkCreate, BookmarkUpdate, BookmarkResponse,
    HistoryResponse, UserStatsResponse
)
from app.core.logging import api_logger as logger, metrics

router = APIRouter()


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=1000)
    include_web_search: bool = Field(default=False, description="Include web search for context")
    session_id: Optional[str] = Field(default=None, description="Session ID for conversation continuity")
    selected_scholars: List[str] = Field(default=["bayan_ul_quran"], description="Scholar slugs for tafseer filtering")
    response_language: str = Field(default="roman_urdu", description="Response language: roman_urdu | urdu | english")


class AgentConversation(BaseModel):
    agent: str
    message: str


class SourceInfo(BaseModel):
    type: str
    reference: str
    score: float
    # Quran metadata
    arabic_text: Optional[str] = None
    urdu_translation: Optional[str] = None
    surah_name: Optional[str] = None
    surah_number: Optional[str] = None
    ayah_number: Optional[str] = None
    # Hadith metadata
    text: Optional[str] = None
    book: Optional[str] = None
    hadith_number: Optional[str] = None
    chapter: Optional[str] = None
    # Tafseer metadata
    scholar: Optional[str] = None
    verse_key: Optional[str] = None


class ChatResponse(BaseModel):
    answer: str
    sources: list[SourceInfo]
    conversation: list[AgentConversation]
    search_quality: str
    confidence: Optional[dict] = None
    query_analysis: dict


class HealthResponse(BaseModel):
    status: str
    message: str


@router.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint."""
    return HealthResponse(
        status="healthy",
        message="Qur'an AI Multi-Agent System is running"
    )


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """
    Process a question using the multi-agent system.

    Agents collaborate to:
    1. Analyze query intent
    2. Search Qur'an and Hadith
    3. Evaluate and reformulate if needed
    4. Synthesize final answer

    Returns answer with agent conversation showing their collaboration.
    """
    try:
        # Get or create session for conversation memory
        session_id = request.session_id or str(uuid.uuid4())
        memory = get_conversation_memory(session_id)

        # Resolve pronouns if this is a follow-up question
        query = request.question
        if memory.is_follow_up(query):
            query = memory.resolve_pronouns(query)
            logger.info(f"Resolved follow-up query: '{request.question}' -> '{query}'")

        # Get conversation context for the prompt
        context = memory.get_context_prompt()

        # Check response cache for identical queries (include language in key)
        cache_query = f"{query}__lang:{request.response_language}"
        cached = response_cache.get_response(cache_query, request.include_web_search)
        if cached:
            logger.info(f"Response cache hit for: {query[:50]}...")
            # Still store in conversation memory for context continuity
            topics = [cached.get("query_analysis", {}).get("topic", "")]
            memory.add_turn(
                query=request.question,
                response=cached["answer"],
                sources=cached["sources"],
                topics=topics
            )
            return ChatResponse(
                answer=cached["answer"],
                sources=[SourceInfo(**s) for s in cached["sources"]],
                conversation=[AgentConversation(**c) for c in cached["conversation"]],
                search_quality=cached["search_quality"],
                confidence=cached.get("confidence"),
                query_analysis=cached["query_analysis"]
            )

        result = quran_agent.invoke(
            query=query,
            include_web_search=request.include_web_search,
            conversation_context=context,
            selected_scholars=request.selected_scholars,
            response_language=request.response_language,
        )

        # Store turn in conversation memory
        topics = [result["query_analysis"].get("topic", "")] if result.get("query_analysis") else []
        memory.add_turn(
            query=request.question,
            response=result["answer"],
            sources=result["sources"],
            topics=topics
        )

        # Cache the response for future identical queries
        response_cache.set_response(cache_query, request.include_web_search, result)

        # Add session_id and suggested follow-ups to response
        response = ChatResponse(
            answer=result["answer"],
            sources=[SourceInfo(**s) for s in result["sources"]],
            conversation=[AgentConversation(**c) for c in result["conversation"]],
            search_quality=result["search_quality"],
            confidence=result.get("confidence"),
            query_analysis=result["query_analysis"]
        )

        return response

    except Exception as e:
        logger.error(f"Chat error: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Error processing request: {str(e)}"
        )


@router.get("/")
async def root():
    """Root endpoint with API info."""
    return {
        "name": "Qur'an AI Multi-Agent System",
        "version": "2.0.0",
        "description": "LangGraph-based multi-agent Q&A system",
        "agents": [
            "Coordinator - Analyzes and coordinates query",
            "QuranScholar - Searches Qur'an verses",
            "HadithScholar - Searches Hadith collections",
            "TafseerScholar - Finds scholarly explanations",
            "Synthesizer - Creates comprehensive answer"
        ],
        "endpoints": {
            "/api/chat": "POST - Ask a question (agents collaborate)",
            "/api/chat/stream": "POST - Stream agent thinking in real-time",
            "/api/health": "GET - Health check"
        }
    }


@router.post("/chat/stream")
async def chat_stream(request: ChatRequest):
    """
    Stream agent thinking and communication in real-time.

    Uses Server-Sent Events (SSE) to push updates as agents:
    1. Analyze the query
    2. Discuss and plan search
    3. Search sources (Quran, Hadith, Tafseer)
    4. Generate comprehensive answer

    Events:
    - agent_start: Agent begins working
    - agent_thinking: Agent's thought process
    - agent_message: Agent communication
    - search_start: Search begins
    - search_result: Found relevant source
    - synthesis_start: Answer generation begins
    - synthesis_chunk: Chunk of final answer
    - complete: Final result with all data
    - error: Error occurred
    """
    # Get or create session for conversation memory
    session_id = request.session_id or str(uuid.uuid4())
    memory = get_conversation_memory(session_id)

    # Resolve pronouns if this is a follow-up question
    query = request.question
    if memory.is_follow_up(query):
        query = memory.resolve_pronouns(query)
        logger.info(f"Resolved follow-up query: '{request.question}' -> '{query}'")

    async def event_generator():
        final_result = None
        async for event in stream_agent_response(
            query=query,
            include_web_search=request.include_web_search,
            session_id=session_id,
            selected_scholars=request.selected_scholars,
            response_language=request.response_language,
        ):
            yield event

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
            "X-Session-ID": session_id
        }
    )


@router.get("/session/{session_id}/context")
async def get_session_context(session_id: str):
    """Get conversation context for a session."""
    memory = get_conversation_memory(session_id)
    return {
        "session_id": session_id,
        "turns_count": len(memory.history),
        "context": memory.context,
        "suggested_queries": memory.get_related_queries(),
        "is_active": len(memory.history) > 0
    }


@router.delete("/session/{session_id}")
async def clear_session(session_id: str):
    """Clear conversation history for a session."""
    conversation_manager.delete_session(session_id)
    return {"message": f"Session {session_id} cleared"}


@router.get("/metrics")
async def get_metrics():
    """Get search metrics and statistics."""
    return metrics.get_stats()


# Scholar Comparison Endpoints
@router.get("/scholars")
async def get_scholars():
    """Get list of available scholars with their information."""
    return {
        "scholars": [
            {"name": name, **info.__dict__}
            for name, info in SCHOLARS.items()
        ]
    }


@router.get("/tafseer/compare/{verse_key}")
async def compare_tafseer(verse_key: str, scholars: Optional[str] = None):
    """
    Get tafseer comparison from multiple scholars for a verse.

    Args:
        verse_key: Verse reference (e.g., "2:255" or "2-255")
        scholars: Comma-separated list of scholars (optional, defaults to all)
    """
    # Normalize verse_key format
    verse_key = verse_key.replace("-", ":")

    scholar_list = scholars.split(",") if scholars else None
    result = scholar_comparison_service.get_multi_scholar_tafseer(verse_key, scholar_list)
    return result


@router.get("/tafseer/topic/{topic}")
async def compare_scholars_on_topic(topic: str, scholars: Optional[str] = None):
    """
    Compare what different scholars say about a topic.

    Args:
        topic: Topic to search for
        scholars: Comma-separated list of scholars (optional)
    """
    scholar_list = scholars.split(",") if scholars else None
    result = scholar_comparison_service.compare_scholars_on_topic(topic, scholar_list)
    return result


# Audio Endpoints
@router.get("/reciters")
async def get_reciters():
    """Get list of available Quran reciters."""
    return {
        "reciters": audio_service.get_available_reciters()
    }


@router.get("/audio/verse/{surah}/{ayah}")
async def get_verse_audio(surah: int, ayah: int, reciter: str = "mishary"):
    """
    Get audio URL for a specific verse.

    Args:
        surah: Surah number (1-114)
        ayah: Ayah number
        reciter: Reciter key (mishary, sudais, minshawi, etc.)
    """
    if not 1 <= surah <= 114:
        raise HTTPException(status_code=400, detail="Invalid surah number")

    return audio_service.get_verse_audio_url(surah, ayah, reciter)


@router.get("/audio/surah/{surah}")
async def get_surah_audio(surah: int, reciter: str = "mishary"):
    """
    Get audio URL for entire surah.

    Args:
        surah: Surah number (1-114)
        reciter: Reciter key
    """
    if not 1 <= surah <= 114:
        raise HTTPException(status_code=400, detail="Invalid surah number")

    return audio_service.get_surah_audio_url(surah, reciter)


# Cache Endpoints
@router.get("/cache/stats")
async def get_cache_stats():
    """Get caching statistics."""
    return response_cache.get_stats()


@router.post("/cache/clear")
async def clear_cache():
    """Clear all caches."""
    response_cache.clear_all()
    return {"message": "All caches cleared"}


# User Endpoints
@router.get("/user/{user_id}/stats", response_model=UserStatsResponse)
async def get_user_stats(user_id: str, db: Session = Depends(get_db)):
    """Get user statistics."""
    return user_service.get_user_stats(db, user_id)


# Bookmark Endpoints
@router.post("/user/{user_id}/bookmarks", response_model=BookmarkResponse)
async def create_bookmark(
    user_id: str,
    bookmark: BookmarkCreate,
    db: Session = Depends(get_db)
):
    """Create a new bookmark."""
    db_bookmark = user_service.create_bookmark(db, user_id, bookmark)
    return BookmarkResponse(
        id=db_bookmark.id,
        query=db_bookmark.query,
        answer=db_bookmark.answer,
        sources=db_bookmark.sources,
        topic=db_bookmark.topic,
        tags=db_bookmark.tags,
        notes=db_bookmark.notes,
        confidence_score=db_bookmark.confidence_score,
        search_quality=db_bookmark.search_quality,
        created_at=db_bookmark.created_at
    )


@router.get("/user/{user_id}/bookmarks", response_model=List[BookmarkResponse])
async def get_bookmarks(
    user_id: str,
    skip: int = 0,
    limit: int = 50,
    tag: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Get user's bookmarks."""
    bookmarks = user_service.get_bookmarks(db, user_id, skip, limit, tag)
    return [
        BookmarkResponse(
            id=b.id,
            query=b.query,
            answer=b.answer,
            sources=b.sources,
            topic=b.topic,
            tags=b.tags,
            notes=b.notes,
            confidence_score=b.confidence_score,
            search_quality=b.search_quality,
            created_at=b.created_at
        )
        for b in bookmarks
    ]


@router.get("/user/{user_id}/bookmarks/{bookmark_id}", response_model=BookmarkResponse)
async def get_bookmark(
    user_id: str,
    bookmark_id: int,
    db: Session = Depends(get_db)
):
    """Get specific bookmark."""
    bookmark = user_service.get_bookmark(db, user_id, bookmark_id)
    if not bookmark:
        raise HTTPException(status_code=404, detail="Bookmark not found")
    return BookmarkResponse(
        id=bookmark.id,
        query=bookmark.query,
        answer=bookmark.answer,
        sources=bookmark.sources,
        topic=bookmark.topic,
        tags=bookmark.tags,
        notes=bookmark.notes,
        confidence_score=bookmark.confidence_score,
        search_quality=bookmark.search_quality,
        created_at=bookmark.created_at
    )


@router.patch("/user/{user_id}/bookmarks/{bookmark_id}", response_model=BookmarkResponse)
async def update_bookmark(
    user_id: str,
    bookmark_id: int,
    update: BookmarkUpdate,
    db: Session = Depends(get_db)
):
    """Update bookmark tags/notes."""
    bookmark = user_service.update_bookmark(db, user_id, bookmark_id, update)
    if not bookmark:
        raise HTTPException(status_code=404, detail="Bookmark not found")
    return BookmarkResponse(
        id=bookmark.id,
        query=bookmark.query,
        answer=bookmark.answer,
        sources=bookmark.sources,
        topic=bookmark.topic,
        tags=bookmark.tags,
        notes=bookmark.notes,
        confidence_score=bookmark.confidence_score,
        search_quality=bookmark.search_quality,
        created_at=bookmark.created_at
    )


@router.delete("/user/{user_id}/bookmarks/{bookmark_id}")
async def delete_bookmark(
    user_id: str,
    bookmark_id: int,
    db: Session = Depends(get_db)
):
    """Delete a bookmark."""
    if not user_service.delete_bookmark(db, user_id, bookmark_id):
        raise HTTPException(status_code=404, detail="Bookmark not found")
    return {"message": "Bookmark deleted"}


# History Endpoints
@router.get("/user/{user_id}/history", response_model=List[HistoryResponse])
async def get_history(
    user_id: str,
    skip: int = 0,
    limit: int = 50,
    db: Session = Depends(get_db)
):
    """Get user's query history."""
    history = user_service.get_history(db, user_id, skip, limit)
    return [
        HistoryResponse(
            id=h.id,
            query=h.query,
            topic=h.topic,
            intent=h.intent,
            answer_preview=h.answer_preview,
            sources_count=h.sources_count,
            confidence_score=h.confidence_score,
            created_at=h.created_at
        )
        for h in history
    ]


@router.delete("/user/{user_id}/history")
async def clear_history(user_id: str, db: Session = Depends(get_db)):
    """Clear user's history."""
    user_service.clear_history(db, user_id)
    return {"message": "History cleared"}
