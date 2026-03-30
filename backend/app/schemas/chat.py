from pydantic import BaseModel, Field
from typing import Optional


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=1000, description="User's question in Roman Urdu")
    source_filter: Optional[str] = Field(None, description="Filter by source: quran, hadith, tafseer")
    top_k: int = Field(5, ge=1, le=10, description="Number of sources to retrieve")


class SourceInfo(BaseModel):
    source: str
    surah_name: str = ""
    surah_number: str = ""
    ayah_number: str = ""
    relevance_score: float = 0.0


class ChatResponse(BaseModel):
    answer: str
    sources: list[SourceInfo]
    query: str


class HealthResponse(BaseModel):
    status: str
    message: str
