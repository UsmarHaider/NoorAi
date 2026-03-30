"""
User, Bookmark, and History Models

Anonymous user tracking via UUID for:
- Bookmarking favorite Q&A pairs
- Query history (last 100)
- Personalized suggestions
"""

import uuid
import json
from datetime import datetime
from typing import Optional, List
from sqlalchemy import Column, String, Integer, Float, DateTime, Text, ForeignKey
from sqlalchemy.orm import relationship
from pydantic import BaseModel, Field
from app.models.database import Base


# SQLAlchemy Models
class User(Base):
    """Anonymous user model."""
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    created_at = Column(DateTime, default=datetime.utcnow)
    last_active = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Settings (stored as JSON string)
    _preferences = Column("preferences", Text, default="{}")

    # Relationships
    bookmarks = relationship("Bookmark", back_populates="user", cascade="all, delete-orphan")
    history = relationship("QueryHistory", back_populates="user", cascade="all, delete-orphan")

    @property
    def preferences(self) -> dict:
        """Get preferences as dict."""
        return json.loads(self._preferences) if self._preferences else {}

    @preferences.setter
    def preferences(self, value: dict):
        """Set preferences from dict."""
        self._preferences = json.dumps(value)


class Bookmark(Base):
    """Bookmarked Q&A pair."""
    __tablename__ = "bookmarks"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False)

    # Q&A content
    query = Column(Text, nullable=False)
    answer = Column(Text, nullable=False)
    _sources = Column("sources", Text, default="[]")  # JSON array

    # Metadata
    topic = Column(String(100))
    _tags = Column("tags", Text, default="[]")  # JSON array
    notes = Column(Text)

    # Scores
    confidence_score = Column(Float)
    search_quality = Column(String(20))

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    user = relationship("User", back_populates="bookmarks")

    @property
    def sources(self) -> list:
        """Get sources as list."""
        return json.loads(self._sources) if self._sources else []

    @sources.setter
    def sources(self, value: list):
        """Set sources from list."""
        self._sources = json.dumps(value)

    @property
    def tags(self) -> list:
        """Get tags as list."""
        return json.loads(self._tags) if self._tags else []

    @tags.setter
    def tags(self, value: list):
        """Set tags from list."""
        self._tags = json.dumps(value)


class QueryHistory(Base):
    """User query history."""
    __tablename__ = "query_history"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False)

    # Query info
    query = Column(Text, nullable=False)
    topic = Column(String(100))
    intent = Column(String(50))

    # Response summary
    answer_preview = Column(Text)  # First 200 chars
    sources_count = Column(Integer)
    confidence_score = Column(Float)

    # Timestamp
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    user = relationship("User", back_populates="history")


# Pydantic Schemas for API
class BookmarkCreate(BaseModel):
    """Schema for creating a bookmark."""
    query: str = Field(..., min_length=2)
    answer: str
    sources: List[dict] = []
    topic: Optional[str] = None
    tags: List[str] = []
    notes: Optional[str] = None
    confidence_score: Optional[float] = None
    search_quality: Optional[str] = None


class BookmarkUpdate(BaseModel):
    """Schema for updating a bookmark."""
    tags: Optional[List[str]] = None
    notes: Optional[str] = None


class BookmarkResponse(BaseModel):
    """Schema for bookmark response."""
    id: int
    query: str
    answer: str
    sources: List[dict]
    topic: Optional[str] = None
    tags: List[str]
    notes: Optional[str] = None
    confidence_score: Optional[float] = None
    search_quality: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class HistoryResponse(BaseModel):
    """Schema for history item response."""
    id: int
    query: str
    topic: Optional[str] = None
    intent: Optional[str] = None
    answer_preview: Optional[str] = None
    sources_count: Optional[int] = None
    confidence_score: Optional[float] = None
    created_at: datetime

    class Config:
        from_attributes = True


class UserStatsResponse(BaseModel):
    """Schema for user statistics response."""
    exists: bool
    created_at: Optional[datetime] = None
    last_active: Optional[datetime] = None
    bookmarks_count: int = 0
    history_count: int = 0
    topics_explored: List[str] = []
