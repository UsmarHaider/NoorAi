from app.services.vector_store import vector_store
from app.services.llm import llm_service


class RAGService:
    """
    Retrieval Augmented Generation service for Qur'an Q&A.
    """

    def __init__(self):
        self.vector_store = vector_store
        self.llm = llm_service

    def query(
        self,
        question: str,
        top_k: int = 5,
        source_filter: str = None
    ) -> dict:
        """
        Process a user question using RAG pipeline.

        Args:
            question: User's question in Roman Urdu
            top_k: Number of documents to retrieve
            source_filter: Optional filter for source type (quran, hadith, tafseer)

        Returns:
            Dictionary with answer and sources
        """
        # Build filter if source specified
        filter_dict = None
        if source_filter:
            filter_dict = {"source": source_filter}

        # Retrieve relevant documents
        retrieved_docs = self.vector_store.search(
            query=question,
            top_k=top_k,
            filter_dict=filter_dict
        )

        # Generate response using LLM
        answer = self.llm.generate_response(
            query=question,
            context_docs=retrieved_docs
        )

        # Format sources for response
        sources = []
        for doc in retrieved_docs:
            meta = doc.get("metadata", {})
            source_info = {
                "source": meta.get("source", "Unknown"),
                "surah_name": meta.get("surah_name", ""),
                "surah_number": meta.get("surah_number", ""),
                "ayah_number": meta.get("ayah_number", ""),
                "relevance_score": round(doc.get("score", 0), 3)
            }
            sources.append(source_info)

        return {
            "answer": answer,
            "sources": sources,
            "query": question
        }


rag_service = RAGService()
