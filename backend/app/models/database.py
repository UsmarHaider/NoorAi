"""
SQLite Database Configuration

Lightweight persistence for user data:
- Users (anonymous UUID)
- Bookmarks
- Query History
"""

import os
from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from app.core.logging import agent_logger as logger

# Database path - in data directory
DATA_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
    "data"
)

# Ensure data directory exists
os.makedirs(DATA_DIR, exist_ok=True)

DB_PATH = os.path.join(DATA_DIR, "quran_ai.db")

# Create engine
engine = create_engine(
    f"sqlite:///{DB_PATH}",
    connect_args={"check_same_thread": False},  # SQLite specific
    echo=False
)

# Create session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Base class for models
Base = declarative_base()


def get_db():
    """Get database session (dependency injection)."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """Initialize database tables."""
    # Import models to register them
    from app.models.user import User, Bookmark, QueryHistory  # noqa: F401

    Base.metadata.create_all(bind=engine)
    logger.info(f"Database initialized at: {DB_PATH}")
