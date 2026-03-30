import asyncio
from concurrent.futures import ThreadPoolExecutor
from pinecone import Pinecone
from app.core.config import get_settings
from app.services.embeddings import embedding_service


class VectorStoreService:
    def __init__(self):
        settings = get_settings()
        self.pc = Pinecone(api_key=settings.pinecone_api_key)
        self.index = self.pc.Index(settings.pinecone_index)
        # Thread pool for async operations (Pinecone SDK is sync)
        self._executor = ThreadPoolExecutor(max_workers=20)

    def search(self, query: str, top_k: int = 5, filter_dict: dict = None) -> list[dict]:
        """
        Search for similar documents in Pinecone.

        Args:
            query: The search query text
            top_k: Number of results to return
            filter_dict: Optional metadata filter

        Returns:
            List of matching documents with metadata
        """
        query_embedding = embedding_service.create_embedding(query)

        search_params = {
            "vector": query_embedding,
            "top_k": top_k,
            "include_metadata": True
        }

        if filter_dict:
            search_params["filter"] = filter_dict

        results = self.index.query(**search_params)

        documents = []
        for match in results.matches:
            doc = {
                "id": match.id,
                "score": match.score,
                "metadata": match.metadata
            }
            documents.append(doc)

        return documents

    async def search_async(self, query: str, top_k: int = 5, filter_dict: dict = None) -> list[dict]:
        """
        Async wrapper for search using thread pool executor.

        Args:
            query: The search query text
            top_k: Number of results to return
            filter_dict: Optional metadata filter

        Returns:
            List of matching documents with metadata
        """
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            self._executor,
            lambda: self.search(query, top_k, filter_dict)
        )

    async def search_batch_async(self, searches: list[dict]) -> list[list[dict]]:
        """
        Execute multiple searches in parallel.

        Args:
            searches: List of dicts with 'query', 'top_k', 'filter_dict' keys

        Returns:
            List of search results in same order as input
        """
        tasks = [
            self.search_async(
                s.get('query', ''),
                s.get('top_k', 5),
                s.get('filter_dict')
            )
            for s in searches
        ]
        return await asyncio.gather(*tasks, return_exceptions=True)

    def fetch_by_ids(self, ids: list[str], score: float = 0.35) -> list[dict]:
        """
        Fetch documents by their exact IDs from Pinecone.
        Much faster and more reliable than vector search for known IDs.
        Score defaults to 0.35 (below typical vector search results so cross-refs don't dominate).
        """
        if not ids:
            return []

        try:
            response = self.index.fetch(ids=ids)
            documents = []
            for doc_id, vector_data in response.vectors.items():
                documents.append({
                    "id": doc_id,
                    "score": score,
                    "metadata": vector_data.metadata
                })
            return documents
        except Exception:
            return []

    def upsert_documents(self, documents: list[dict]) -> dict:
        """
        Upsert documents into Pinecone.

        Args:
            documents: List of dicts with 'id', 'text', and 'metadata' keys

        Returns:
            Upsert response from Pinecone
        """
        texts = [doc["text"] for doc in documents]
        embeddings = embedding_service.create_embeddings_batch(texts)

        vectors = []
        for doc, embedding in zip(documents, embeddings):
            vectors.append({
                "id": doc["id"],
                "values": embedding,
                "metadata": {**doc["metadata"], "text": doc["text"]}
            })

        return self.index.upsert(vectors=vectors)


vector_store = VectorStoreService()
