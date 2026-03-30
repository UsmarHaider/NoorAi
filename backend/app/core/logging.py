"""
Structured Logging Configuration for Quran AI System

Provides:
1. Structured JSON logging for production
2. Colored console logging for development
3. Metrics tracking for search operations
"""

import logging
import json
import sys
from datetime import datetime
from typing import Any, Optional
from functools import wraps
import time

from app.core.config import get_settings

settings = get_settings()


class JSONFormatter(logging.Formatter):
    """Format logs as JSON for production environments."""

    def format(self, record: logging.LogRecord) -> str:
        log_data = {
            "timestamp": datetime.utcnow().isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
        }

        # Add extra fields if present
        if hasattr(record, "extra_data"):
            log_data["data"] = record.extra_data

        if record.exc_info:
            log_data["exception"] = self.formatException(record.exc_info)

        return json.dumps(log_data, ensure_ascii=False)


class ColoredFormatter(logging.Formatter):
    """Colored console formatter for development."""

    COLORS = {
        "DEBUG": "\033[36m",    # Cyan
        "INFO": "\033[32m",     # Green
        "WARNING": "\033[33m",  # Yellow
        "ERROR": "\033[31m",    # Red
        "CRITICAL": "\033[35m", # Magenta
    }
    RESET = "\033[0m"

    def format(self, record: logging.LogRecord) -> str:
        color = self.COLORS.get(record.levelname, self.RESET)
        record.levelname = f"{color}{record.levelname}{self.RESET}"
        return super().format(record)


def setup_logging(name: str = "quran_ai") -> logging.Logger:
    """
    Set up structured logging for the application.

    Args:
        name: Logger name

    Returns:
        Configured logger instance
    """
    logger = logging.getLogger(name)

    # Avoid duplicate handlers
    if logger.handlers:
        return logger

    logger.setLevel(logging.DEBUG if settings.debug else logging.INFO)

    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.DEBUG if settings.debug else logging.INFO)

    if settings.debug:
        # Colored output for development
        formatter = ColoredFormatter(
            "%(asctime)s | %(levelname)s | %(name)s | %(message)s",
            datefmt="%H:%M:%S"
        )
    else:
        # JSON output for production
        formatter = JSONFormatter()

    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    return logger


# Create main logger instances
logger = setup_logging("quran_ai")
search_logger = setup_logging("quran_ai.search")
agent_logger = setup_logging("quran_ai.agents")
api_logger = setup_logging("quran_ai.api")


class SearchMetrics:
    """Track search performance metrics."""

    def __init__(self):
        self.metrics = {
            "total_searches": 0,
            "successful_searches": 0,
            "failed_searches": 0,
            "search_errors": {},
            "avg_response_time": 0.0,
            "response_times": [],
            "source_distribution": {
                "quran": 0,
                "hadith": 0,
                "tafseer": 0,
            },
            "cache_hits": 0,
            "cache_misses": 0,
        }

    def increment(self, metric: str, tags: Optional[dict] = None):
        """Increment a counter metric."""
        if metric in self.metrics and isinstance(self.metrics[metric], int):
            self.metrics[metric] += 1
        elif metric == "search_errors" and tags:
            error_type = tags.get("type", "unknown")
            source = tags.get("source", "unknown")
            key = f"{source}:{error_type}"
            self.metrics["search_errors"][key] = self.metrics["search_errors"].get(key, 0) + 1

    def record_time(self, duration: float):
        """Record a response time."""
        self.metrics["response_times"].append(duration)
        # Keep only last 100 times
        if len(self.metrics["response_times"]) > 100:
            self.metrics["response_times"] = self.metrics["response_times"][-100:]
        self.metrics["avg_response_time"] = sum(self.metrics["response_times"]) / len(self.metrics["response_times"])

    def record_source(self, source: str, count: int):
        """Record source distribution."""
        if source in self.metrics["source_distribution"]:
            self.metrics["source_distribution"][source] += count

    def get_stats(self) -> dict:
        """Get current metrics."""
        return {
            **self.metrics,
            "success_rate": (
                self.metrics["successful_searches"] / self.metrics["total_searches"]
                if self.metrics["total_searches"] > 0 else 0
            ),
            "cache_hit_rate": (
                self.metrics["cache_hits"] / (self.metrics["cache_hits"] + self.metrics["cache_misses"])
                if (self.metrics["cache_hits"] + self.metrics["cache_misses"]) > 0 else 0
            ),
        }


# Global metrics instance
metrics = SearchMetrics()


def log_with_context(logger_instance: logging.Logger, level: str, message: str, **kwargs):
    """
    Log a message with additional context data.

    Args:
        logger_instance: Logger to use
        level: Log level (debug, info, warning, error, critical)
        message: Log message
        **kwargs: Additional context data
    """
    record = logging.LogRecord(
        name=logger_instance.name,
        level=getattr(logging, level.upper()),
        pathname="",
        lineno=0,
        msg=message,
        args=(),
        exc_info=None
    )
    record.extra_data = kwargs
    logger_instance.handle(record)


def log_search_error(source: str, query: str, error: Exception, context: Optional[dict] = None):
    """
    Log a search error with full context.

    Args:
        source: Search source (quran, hadith, tafseer)
        query: Search query
        error: Exception that occurred
        context: Additional context
    """
    metrics.increment("search_errors", tags={"source": source, "type": type(error).__name__})
    metrics.increment("failed_searches")

    search_logger.error(
        f"Search failed for [{source}]: {str(error)}",
        extra={
            "extra_data": {
                "source": source,
                "query": query[:100] if query else None,
                "error_type": type(error).__name__,
                "context": context,
            }
        },
        exc_info=True
    )


def log_search_success(source: str, query: str, results_count: int, duration: float):
    """
    Log a successful search with metrics.

    Args:
        source: Search source
        query: Search query
        results_count: Number of results found
        duration: Search duration in seconds
    """
    metrics.increment("successful_searches")
    metrics.record_time(duration)
    metrics.record_source(source, results_count)

    search_logger.info(
        f"Search [{source}]: {results_count} results in {duration:.3f}s",
        extra={
            "extra_data": {
                "source": source,
                "query": query[:50] if query else None,
                "results": results_count,
                "duration_ms": int(duration * 1000),
            }
        }
    )


def timed_operation(operation_name: str):
    """
    Decorator to time and log operations.

    Args:
        operation_name: Name of the operation for logging
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            start = time.time()
            try:
                result = func(*args, **kwargs)
                duration = time.time() - start
                logger.debug(f"{operation_name} completed in {duration:.3f}s")
                return result
            except Exception as e:
                duration = time.time() - start
                logger.error(f"{operation_name} failed after {duration:.3f}s: {str(e)}")
                raise
        return wrapper
    return decorator


def async_timed_operation(operation_name: str):
    """
    Async decorator to time and log operations.

    Args:
        operation_name: Name of the operation for logging
    """
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            start = time.time()
            try:
                result = await func(*args, **kwargs)
                duration = time.time() - start
                logger.debug(f"{operation_name} completed in {duration:.3f}s")
                return result
            except Exception as e:
                duration = time.time() - start
                logger.error(f"{operation_name} failed after {duration:.3f}s: {str(e)}")
                raise
        return wrapper
    return decorator


# Custom exception classes for better error handling
class QuranAIException(Exception):
    """Base exception for Quran AI system."""
    pass


class SearchException(QuranAIException):
    """Exception during search operations."""
    def __init__(self, source: str, message: str, query: Optional[str] = None):
        self.source = source
        self.query = query
        super().__init__(f"Search error [{source}]: {message}")


class VectorStoreException(QuranAIException):
    """Exception with vector store operations."""
    pass


class EmbeddingException(QuranAIException):
    """Exception during embedding generation."""
    pass


class SynthesisException(QuranAIException):
    """Exception during answer synthesis."""
    pass
