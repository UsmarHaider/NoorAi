"""
Multi-Index Vector Store Service

Connects to both Pinecone indexes:
- quran-tafseer: Quran ayahs + tafseer chunks (92,905 vectors)
- ahadees: Hadith collections (14,940 vectors)

Provides data completion: given a match, fetch the COMPLETE data
(full ayah + all selected scholars' tafseers reassembled from chunks).
"""

import asyncio
from concurrent.futures import ThreadPoolExecutor
from pinecone import Pinecone
from app.core.config import get_settings
from app.services.embeddings import embedding_service
from app.core.logging import agent_logger as logger


# Scholar slug → display name mapping (shared constant)
SCHOLAR_MAP = {
    "bayan_ul_quran": {"name": "Dr. Israr Ahmed", "language": "urdu"},
    "maariful_quran": {"name": "Mufti Muhammad Shafi", "language": "english"},
    "tafsir_as_sadi": {"name": "Shaykh Abdur-Rahman as-Sa'di", "language": "urdu"},
    "fi_zilal_quran": {"name": "Syed Qutb", "language": "urdu"},
    "ibn_kathir": {"name": "Ibn Kathir", "language": "english"},
}

DEFAULT_SCHOLARS = ["bayan_ul_quran"]


class MultiVectorStore:
    def __init__(self):
        settings = get_settings()
        pc = Pinecone(api_key=settings.pinecone_api_key)
        self.quran_tafseer = pc.Index("quran-tafseer")
        self.ahadees = pc.Index("ahadees")
        self._executor = ThreadPoolExecutor(max_workers=20)

    # ─── Search Methods ───

    def search_quran(self, query: str, top_k: int = 5) -> list[dict]:
        """Search quran-tafseer index for ayah vectors (source=quran)."""
        embedding = embedding_service.create_embedding(query)
        results = self.quran_tafseer.query(
            vector=embedding,
            top_k=top_k,
            include_metadata=True,
            filter={"source": "quran"},
        )
        return [
            {"id": m.id, "score": m.score, "metadata": m.metadata}
            for m in results.matches
        ]

    def search_tafseer(self, query: str, top_k: int = 5) -> list[dict]:
        """Search quran-tafseer index for tafseer chunks (source=tafseer)."""
        embedding = embedding_service.create_embedding(query)
        results = self.quran_tafseer.query(
            vector=embedding,
            top_k=top_k,
            include_metadata=True,
            filter={"source": "tafseer"},
        )
        return [
            {"id": m.id, "score": m.score, "metadata": m.metadata}
            for m in results.matches
        ]

    def search_hadith(self, query: str, top_k: int = 5) -> list[dict]:
        """Search ahadees index."""
        embedding = embedding_service.create_embedding(query)
        results = self.ahadees.query(
            vector=embedding,
            top_k=top_k,
            include_metadata=True,
        )
        return [
            {"id": m.id, "score": m.score, "metadata": m.metadata}
            for m in results.matches
        ]

    # ─── Direct Fetch ───

    def fetch_ayah(self, surah: int, ayah: int) -> dict | None:
        """Fetch a single ayah by exact ID from quran-tafseer index."""
        doc_id = f"ayah_{surah}_{ayah}"
        try:
            response = self.quran_tafseer.fetch(ids=[doc_id])
            vec = response.vectors.get(doc_id)
            if vec:
                return {"id": doc_id, "score": 0.35, "metadata": vec.metadata}
        except Exception as e:
            logger.debug(f"Failed to fetch ayah {doc_id}: {e}")
        return None

    def fetch_hadith(self, book_slug: str, number: int) -> dict | None:
        """Fetch a single hadith by exact ID from ahadees index."""
        doc_id = f"hadith_{book_slug}_{number}"
        try:
            response = self.ahadees.fetch(ids=[doc_id])
            vec = response.vectors.get(doc_id)
            if vec:
                return {"id": doc_id, "score": 0.35, "metadata": vec.metadata}
        except Exception as e:
            logger.debug(f"Failed to fetch hadith {doc_id}: {e}")
        return None

    # ─── Data Completion ───

    def complete_ayah_data(self, surah: int, ayah: int, scholar_slugs: list[str]) -> dict:
        """
        Given a (surah, ayah), fetch:
        1. The ayah itself: ayah_{s}_{a}
        2. First chunk of each selected scholar: tafseer_{s}_{a}_{slug}_0
        3. From total_chunks metadata, fetch remaining chunks
        4. Combine chunks into full tafseer text per scholar

        Returns: {ayah: {...}, tafseers: {slug: full_text, ...}}
        """
        # Step 1: Batch fetch ayah + first chunks
        first_chunk_ids = [f"tafseer_{surah}_{ayah}_{slug}_0" for slug in scholar_slugs]
        ayah_id = f"ayah_{surah}_{ayah}"
        all_ids = [ayah_id] + first_chunk_ids

        try:
            response = self.quran_tafseer.fetch(ids=all_ids)
        except Exception as e:
            logger.warning(f"complete_ayah_data fetch failed for {surah}:{ayah}: {e}")
            return {"ayah": None, "tafseers": {}}

        vectors = response.vectors
        ayah_data = None
        ayah_vec = vectors.get(ayah_id)
        if ayah_vec:
            ayah_data = ayah_vec.metadata

        # Step 2: Read total_chunks from each first chunk, build remaining IDs
        remaining_ids = []
        chunk_info = {}  # slug -> total_chunks
        for slug in scholar_slugs:
            first_id = f"tafseer_{surah}_{ayah}_{slug}_0"
            vec = vectors.get(first_id)
            if vec:
                total = vec.metadata.get("total_chunks", 1)
                chunk_info[slug] = {"total": total, "first_meta": vec.metadata}
                for ci in range(1, total):
                    remaining_ids.append(f"tafseer_{surah}_{ayah}_{slug}_{ci}")

        # Step 3: Batch fetch remaining chunks
        remaining_vectors = {}
        if remaining_ids:
            try:
                resp2 = self.quran_tafseer.fetch(ids=remaining_ids)
                remaining_vectors = resp2.vectors
            except Exception as e:
                logger.warning(f"complete_ayah_data remaining chunks fetch failed: {e}")

        # Step 4: Combine chunks per scholar
        tafseers = {}
        for slug in scholar_slugs:
            if slug not in chunk_info:
                continue
            total = chunk_info[slug]["total"]
            chunks = []
            for ci in range(total):
                cid = f"tafseer_{surah}_{ayah}_{slug}_{ci}"
                vec = vectors.get(cid) or remaining_vectors.get(cid)
                if vec:
                    meta = vec.metadata if hasattr(vec, 'metadata') else vec
                    text = meta.get("text", "") if isinstance(meta, dict) else meta.metadata.get("text", "")
                    chunks.append((ci, text))
            if chunks:
                chunks.sort(key=lambda x: x[0])
                tafseers[slug] = " ".join(t for _, t in chunks)

        return {"ayah": ayah_data, "tafseers": tafseers}

    def complete_hadith_data(self, book_slug: str, number: int) -> dict | None:
        """Fetch hadith by ID — already complete (no chunks)."""
        return self.fetch_hadith(book_slug, number)

    # ─── Batch Operations ───

    def fetch_batch(self, index_name: str, ids: list[str]) -> dict:
        """Fetch multiple vectors by ID from the specified index."""
        if not ids:
            return {}
        idx = self.quran_tafseer if index_name == "quran-tafseer" else self.ahadees
        try:
            response = idx.fetch(ids=ids)
            return {
                vid: {"id": vid, "score": 0.35, "metadata": vec.metadata}
                for vid, vec in response.vectors.items()
            }
        except Exception as e:
            logger.warning(f"fetch_batch failed for {index_name}: {e}")
            return {}

    async def search_batch_async(self, searches: list[dict]) -> list[list[dict]]:
        """
        Execute multiple searches in parallel.
        Each item: {query, top_k, index, filter_dict?}
        index is "quran-tafseer" or "ahadees"
        """
        loop = asyncio.get_event_loop()
        tasks = []
        for s in searches:
            idx = s.get("index", "quran-tafseer")
            query = s.get("query", "")
            top_k = s.get("top_k", 5)
            filter_dict = s.get("filter_dict")

            if idx == "ahadees":
                tasks.append(loop.run_in_executor(
                    self._executor,
                    lambda q=query, k=top_k: self.search_hadith(q, k)
                ))
            else:
                # quran-tafseer with optional filter
                if filter_dict and filter_dict.get("source") == "quran":
                    tasks.append(loop.run_in_executor(
                        self._executor,
                        lambda q=query, k=top_k: self.search_quran(q, k)
                    ))
                elif filter_dict and filter_dict.get("source") == "tafseer":
                    tasks.append(loop.run_in_executor(
                        self._executor,
                        lambda q=query, k=top_k: self.search_tafseer(q, k)
                    ))
                else:
                    # Search both quran and tafseer
                    tasks.append(loop.run_in_executor(
                        self._executor,
                        lambda q=query, k=top_k: self.search_quran(q, k)
                    ))

        return await asyncio.gather(*tasks, return_exceptions=True)


# Singleton
_multi_store: MultiVectorStore | None = None


def get_multi_vector_store() -> MultiVectorStore:
    global _multi_store
    if _multi_store is None:
        _multi_store = MultiVectorStore()
    return _multi_store
