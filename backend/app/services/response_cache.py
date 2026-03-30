"""
Multi-layer Response Caching Service

Caching layers (from fastest to compute-intensive):
1. Exact query match -> Full response
2. Query hash -> Search results
3. Text hash -> Embedding vectors
"""

import hashlib
import time
from collections import OrderedDict
from typing import Optional, Any
from dataclasses import dataclass, field
from threading import Lock
from app.core.logging import agent_logger as logger


@dataclass
class CacheEntry:
    """Cache entry with metadata."""
    value: Any
    created_at: float
    hits: int = 0
    ttl: Optional[float] = None


class LRUCache:
    """Thread-safe LRU cache with TTL support."""

    def __init__(self, maxsize: int = 1000, default_ttl: Optional[float] = None):
        self.maxsize = maxsize
        self.default_ttl = default_ttl
        self._cache: OrderedDict[str, CacheEntry] = OrderedDict()
        self._lock = Lock()
        self._total_hits = 0
        self._total_misses = 0

    def _hash_key(self, key: str) -> str:
        """Create consistent hash for cache key."""
        return hashlib.sha256(key.encode()).hexdigest()[:16]

    def get(self, key: str) -> Optional[Any]:
        """Get value from cache."""
        hashed = self._hash_key(key)
        with self._lock:
            if hashed not in self._cache:
                self._total_misses += 1
                return None

            entry = self._cache[hashed]

            # Check TTL
            if entry.ttl and (time.time() - entry.created_at) > entry.ttl:
                del self._cache[hashed]
                self._total_misses += 1
                return None

            # Move to end (most recently used)
            self._cache.move_to_end(hashed)
            entry.hits += 1
            self._total_hits += 1
            return entry.value

    def set(self, key: str, value: Any, ttl: Optional[float] = None):
        """Set value in cache."""
        hashed = self._hash_key(key)
        with self._lock:
            if hashed in self._cache:
                del self._cache[hashed]
            elif len(self._cache) >= self.maxsize:
                # Remove least recently used
                self._cache.popitem(last=False)

            self._cache[hashed] = CacheEntry(
                value=value,
                created_at=time.time(),
                ttl=ttl or self.default_ttl
            )

    def clear(self):
        """Clear all entries."""
        with self._lock:
            self._cache.clear()

    def stats(self) -> dict:
        """Get cache statistics."""
        with self._lock:
            entry_hits = sum(e.hits for e in self._cache.values())
            return {
                "size": len(self._cache),
                "maxsize": self.maxsize,
                "total_hits": self._total_hits,
                "total_misses": self._total_misses,
                "hit_rate": self._total_hits / max(self._total_hits + self._total_misses, 1),
            }


class ResponseCacheService:
    """
    Multi-layer caching for Quran AI responses.

    Cache Layers:
    1. embedding_cache: Query text -> embedding vector (most impactful)
    2. search_cache: Query hash + filters -> search results
    3. response_cache: Full query -> complete response (for exact matches)
    """

    def __init__(self):
        # Embedding cache (most impactful - saves OpenAI API calls)
        # TTL: 24 hours (embeddings don't change)
        self.embedding_cache = LRUCache(maxsize=10000, default_ttl=86400)

        # Search results cache
        # TTL: 1 hour (vector store content changes less frequently)
        self.search_cache = LRUCache(maxsize=5000, default_ttl=3600)

        # Full response cache (for exact query matches)
        # TTL: 30 minutes (balance freshness vs speed)
        self.response_cache = LRUCache(maxsize=2000, default_ttl=1800)

        logger.info("Response cache service initialized")

    def _normalize_query(self, query: str) -> str:
        """Normalize query for consistent caching."""
        return query.lower().strip()

    def _search_key(self, query: str, source: str, top_k: int) -> str:
        """Generate cache key for search results."""
        return f"{self._normalize_query(query)}|{source}|{top_k}"

    # Embedding cache methods
    def get_embedding(self, text: str) -> Optional[list[float]]:
        """Get cached embedding."""
        return self.embedding_cache.get(self._normalize_query(text))

    def set_embedding(self, text: str, embedding: list[float]):
        """Cache embedding."""
        self.embedding_cache.set(self._normalize_query(text), embedding)

    # Search cache methods
    def get_search_results(self, query: str, source: str, top_k: int) -> Optional[list[dict]]:
        """Get cached search results."""
        key = self._search_key(query, source, top_k)
        return self.search_cache.get(key)

    def set_search_results(self, query: str, source: str, top_k: int, results: list[dict]):
        """Cache search results."""
        key = self._search_key(query, source, top_k)
        self.search_cache.set(key, results)

    # Full response cache methods
    def get_response(self, query: str, include_web: bool) -> Optional[dict]:
        """Get cached full response."""
        key = f"{self._normalize_query(query)}|web={include_web}"
        result = self.response_cache.get(key)
        if result:
            logger.info(f"Response cache hit for: {query[:50]}...")
        return result

    def set_response(self, query: str, include_web: bool, response: dict):
        """Cache full response."""
        key = f"{self._normalize_query(query)}|web={include_web}"
        self.response_cache.set(key, response)
        logger.debug(f"Cached response for: {query[:50]}...")

    def get_stats(self) -> dict:
        """Get all cache statistics."""
        return {
            "embedding_cache": self.embedding_cache.stats(),
            "search_cache": self.search_cache.stats(),
            "response_cache": self.response_cache.stats(),
        }

    def clear_all(self):
        """Clear all caches."""
        self.embedding_cache.clear()
        self.search_cache.clear()
        self.response_cache.clear()
        logger.info("All caches cleared")


# Singleton instance
response_cache = ResponseCacheService()
