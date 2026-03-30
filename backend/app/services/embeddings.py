from openai import OpenAI
from app.core.config import get_settings


class EmbeddingService:
    def __init__(self):
        settings = get_settings()
        self.client = OpenAI(api_key=settings.openai_api_key)
        self.model = settings.openai_embedder
        # Pinecone index dimension (text-embedding-3-small supports dimension reduction)
        self.dimensions = 1024
        self._cache = None  # Lazy import to avoid circular dependency

    def _get_cache(self):
        """Get cache service (lazy import)."""
        if self._cache is None:
            from app.services.response_cache import response_cache
            self._cache = response_cache
        return self._cache

    def create_embedding(self, text: str) -> list[float]:
        """Create embedding for a single text with caching."""
        cache = self._get_cache()

        # Check cache first
        cached = cache.get_embedding(text)
        if cached is not None:
            return cached

        # Generate embedding via API
        response = self.client.embeddings.create(
            model=self.model,
            input=text,
            dimensions=self.dimensions
        )
        embedding = response.data[0].embedding

        # Cache for future use
        cache.set_embedding(text, embedding)

        return embedding

    def create_embeddings_batch(self, texts: list[str]) -> list[list[float]]:
        """Create embeddings for multiple texts with per-item caching."""
        cache = self._get_cache()
        results = [None] * len(texts)
        uncached_indices = []
        uncached_texts = []

        # Check cache for each text
        for i, text in enumerate(texts):
            cached = cache.get_embedding(text)
            if cached is not None:
                results[i] = cached
            else:
                uncached_indices.append(i)
                uncached_texts.append(text)

        # Batch-embed only uncached texts
        if uncached_texts:
            response = self.client.embeddings.create(
                model=self.model,
                input=uncached_texts,
                dimensions=self.dimensions
            )
            for j, item in enumerate(response.data):
                idx = uncached_indices[j]
                results[idx] = item.embedding
                cache.set_embedding(uncached_texts[j], item.embedding)

        return results


embedding_service = EmbeddingService()
