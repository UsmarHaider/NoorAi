"""
User Data Service

Handles user creation, bookmark management, and history tracking.
"""

from typing import Optional, List
from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy import desc
from app.models.user import (
    User, Bookmark, QueryHistory,
    BookmarkCreate, BookmarkUpdate, BookmarkResponse, HistoryResponse
)
from app.core.logging import agent_logger as logger


class UserService:
    """Service for user data operations."""

    MAX_HISTORY_PER_USER = 100

    def get_or_create_user(self, db: Session, user_id: str) -> User:
        """Get existing user or create new one."""
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            user = User(id=user_id)
            db.add(user)
            db.commit()
            db.refresh(user)
            logger.info(f"Created new user: {user_id}")
        else:
            user.last_active = datetime.utcnow()
            db.commit()
        return user

    # Bookmark operations
    def create_bookmark(
        self, db: Session, user_id: str, bookmark: BookmarkCreate
    ) -> Bookmark:
        """Create a new bookmark."""
        self.get_or_create_user(db, user_id)

        db_bookmark = Bookmark(
            user_id=user_id,
            query=bookmark.query,
            answer=bookmark.answer,
            topic=bookmark.topic,
            notes=bookmark.notes,
            confidence_score=bookmark.confidence_score,
            search_quality=bookmark.search_quality,
        )
        db_bookmark.sources = bookmark.sources
        db_bookmark.tags = bookmark.tags

        db.add(db_bookmark)
        db.commit()
        db.refresh(db_bookmark)
        logger.info(f"Created bookmark {db_bookmark.id} for user {user_id}")
        return db_bookmark

    def get_bookmarks(
        self, db: Session, user_id: str,
        skip: int = 0, limit: int = 50,
        tag: Optional[str] = None
    ) -> List[Bookmark]:
        """Get user's bookmarks with optional tag filter."""
        query = db.query(Bookmark).filter(Bookmark.user_id == user_id)

        if tag:
            # Filter by tag (check if tag is in JSON array)
            query = query.filter(Bookmark._tags.contains(f'"{tag}"'))

        return query.order_by(desc(Bookmark.created_at)).offset(skip).limit(limit).all()

    def get_bookmark(self, db: Session, user_id: str, bookmark_id: int) -> Optional[Bookmark]:
        """Get specific bookmark."""
        return db.query(Bookmark).filter(
            Bookmark.id == bookmark_id,
            Bookmark.user_id == user_id
        ).first()

    def update_bookmark(
        self, db: Session, user_id: str,
        bookmark_id: int, update: BookmarkUpdate
    ) -> Optional[Bookmark]:
        """Update bookmark tags/notes."""
        bookmark = self.get_bookmark(db, user_id, bookmark_id)
        if not bookmark:
            return None

        if update.tags is not None:
            bookmark.tags = update.tags
        if update.notes is not None:
            bookmark.notes = update.notes

        db.commit()
        db.refresh(bookmark)
        return bookmark

    def delete_bookmark(self, db: Session, user_id: str, bookmark_id: int) -> bool:
        """Delete a bookmark."""
        bookmark = self.get_bookmark(db, user_id, bookmark_id)
        if not bookmark:
            return False

        db.delete(bookmark)
        db.commit()
        logger.info(f"Deleted bookmark {bookmark_id} for user {user_id}")
        return True

    # History operations
    def add_to_history(
        self, db: Session, user_id: str,
        query: str, topic: Optional[str], intent: Optional[str],
        answer: str, sources_count: int, confidence_score: Optional[float]
    ):
        """Add query to history, maintaining max limit."""
        self.get_or_create_user(db, user_id)

        # Add new entry
        history_entry = QueryHistory(
            user_id=user_id,
            query=query,
            topic=topic,
            intent=intent,
            answer_preview=answer[:200] if answer else None,
            sources_count=sources_count,
            confidence_score=confidence_score,
        )
        db.add(history_entry)

        # Prune old entries if over limit
        count = db.query(QueryHistory).filter(QueryHistory.user_id == user_id).count()
        if count >= self.MAX_HISTORY_PER_USER:
            # Delete oldest entries
            oldest = db.query(QueryHistory).filter(
                QueryHistory.user_id == user_id
            ).order_by(QueryHistory.created_at).limit(count - self.MAX_HISTORY_PER_USER + 1).all()

            for entry in oldest:
                db.delete(entry)

        db.commit()

    def get_history(
        self, db: Session, user_id: str,
        skip: int = 0, limit: int = 50
    ) -> List[QueryHistory]:
        """Get user's query history."""
        return db.query(QueryHistory).filter(
            QueryHistory.user_id == user_id
        ).order_by(desc(QueryHistory.created_at)).offset(skip).limit(limit).all()

    def clear_history(self, db: Session, user_id: str):
        """Clear user's history."""
        db.query(QueryHistory).filter(QueryHistory.user_id == user_id).delete()
        db.commit()
        logger.info(f"Cleared history for user {user_id}")

    def get_user_stats(self, db: Session, user_id: str) -> dict:
        """Get user statistics."""
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            return {"exists": False}

        bookmarks_count = db.query(Bookmark).filter(Bookmark.user_id == user_id).count()
        history_count = db.query(QueryHistory).filter(QueryHistory.user_id == user_id).count()

        # Get unique topics from history
        topics = db.query(QueryHistory.topic).filter(
            QueryHistory.user_id == user_id,
            QueryHistory.topic.isnot(None)
        ).distinct().all()

        return {
            "exists": True,
            "created_at": user.created_at,
            "last_active": user.last_active,
            "bookmarks_count": bookmarks_count,
            "history_count": history_count,
            "topics_explored": [t[0] for t in topics if t[0]],
        }


# Singleton instance
user_service = UserService()
