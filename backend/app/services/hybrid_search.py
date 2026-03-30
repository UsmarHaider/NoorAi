"""
Hybrid Search Service

Combines:
1. Semantic vector search (meaning)
2. Keyword matching (exact terms)
3. Metadata filtering (source, scholar, etc.)
4. Reranking with cross-encoder
"""

import re
import time
from typing import Optional
from app.services.vector_store import vector_store
from app.services.embeddings import embedding_service
from app.core.logging import (
    search_logger as logger,
    log_search_error,
    log_search_success,
    metrics,
)


class HybridSearchService:
    """
    Advanced search combining multiple retrieval strategies.
    """

    # Minimum relevance score thresholds
    SCORE_THRESHOLDS = {
        "quran": 0.45,
        "hadith": 0.40,
        "tafseer": 0.35,  # Lower threshold for explanatory text
    }

    # Authority weights for result boosting
    AUTHORITY_WEIGHTS = {
        # Hadith books (higher = more authoritative)
        "Sahih Bukhari": 1.3,
        "Sahih Muslim": 1.3,
        "Sunan Abu Dawud": 1.1,
        "Jami at-Tirmidhi": 1.1,
        "Sunan Ibn Majah": 1.0,
        "Sunan an-Nasa'i": 1.0,

        # Tafseer scholars
        "Ibn Kathir": 1.2,
        "Dr. Israr Ahmed": 1.15,
        "Syed Qutb": 1.1,
        "Maulana Maududi": 1.1,
    }

    # Arabic diacritics pattern for normalization
    ARABIC_DIACRITICS = re.compile(r'[\u064B-\u065F\u0670]')

    def normalize_arabic(self, text: str) -> str:
        """Remove Arabic diacritics for better matching."""
        return self.ARABIC_DIACRITICS.sub('', text)

    def extract_verse_references(self, query: str) -> list[tuple[int, int]]:
        """
        Extract Surah:Ayah references from query.
        E.g., "surah baqarah ayat 255" -> [(2, 255)]
        """
        references = []

        # Pattern: surah X ayah Y
        pattern1 = r'surah\s*(\d+)\s*(?:ayah?|ayat|verse)?\s*(\d+)'
        for match in re.finditer(pattern1, query.lower()):
            references.append((int(match.group(1)), int(match.group(2))))

        # Pattern: X:Y format
        pattern2 = r'(\d+):(\d+)'
        for match in re.finditer(pattern2, query):
            references.append((int(match.group(1)), int(match.group(2))))

        # Common Surah name mappings
        surah_names = {
            "fatiha": 1, "baqarah": 2, "al-baqarah": 2, "imran": 3,
            "nisa": 4, "maidah": 5, "anam": 6, "araf": 7,
            "anfal": 8, "taubah": 9, "yunus": 10, "hud": 11,
            "yusuf": 12, "raad": 13, "ibrahim": 14, "hijr": 15,
            "nahl": 16, "isra": 17, "kahf": 18, "maryam": 19,
            "taha": 20, "yaseen": 36, "yasin": 36, "rahman": 55,
            "waqiah": 56, "mulk": 67, "qalam": 68, "jinn": 72,
            "muzammil": 73, "muddathir": 74, "qiyamah": 75,
            "insan": 76, "naba": 78, "naziat": 79, "abasa": 80,
            "takwir": 81, "infitar": 82, "mutaffifin": 83,
            "inshiqaq": 84, "buruj": 85, "tariq": 86, "ala": 87,
            "ghashiyah": 88, "fajr": 89, "balad": 90, "shams": 91,
            "layl": 92, "duha": 93, "sharh": 94, "tin": 95,
            "alaq": 96, "qadr": 97, "bayyinah": 98, "zilzal": 99,
            "adiyat": 100, "qariah": 101, "takathur": 102,
            "asr": 103, "humazah": 104, "fil": 105, "quraish": 106,
            "maun": 107, "kausar": 108, "kafirun": 109, "nasr": 110,
            "masad": 111, "lahab": 111, "ikhlas": 112, "falaq": 113, "nas": 114,
        }

        # Pattern: Surah Name + Ayah
        for name, num in surah_names.items():
            pattern = rf'{name}\s*(?:ayah?|ayat|verse)?\s*(\d+)'
            for match in re.finditer(pattern, query.lower()):
                references.append((num, int(match.group(1))))

        return list(set(references))

    def extract_hadith_references(self, query: str) -> list[dict]:
        """
        Extract Hadith references from query.
        E.g., "bukhari hadith 1" -> [{"book": "Sahih Bukhari", "number": 1}]
        """
        references = []

        book_patterns = {
            r'bukhari\s*(?:#|hadith|number)?\s*(\d+)': "Sahih Bukhari",
            r'muslim\s*(?:#|hadith|number)?\s*(\d+)': "Sahih Muslim",
            r'tirmidhi\s*(?:#|hadith|number)?\s*(\d+)': "Jami at-Tirmidhi",
            r'abu\s*dawud\s*(?:#|hadith|number)?\s*(\d+)': "Sunan Abu Dawud",
        }

        for pattern, book in book_patterns.items():
            for match in re.finditer(pattern, query.lower()):
                references.append({
                    "book": book,
                    "number": int(match.group(1))
                })

        return references

    def boost_by_authority(self, results: list[dict], source_type: str) -> list[dict]:
        """Apply authority-based score boosting."""
        for r in results:
            if source_type == "hadith":
                book = r.get("book", "")
                weight = self.AUTHORITY_WEIGHTS.get(book, 1.0)
                r["score"] *= weight
                r["authority_boost"] = weight
            elif source_type == "tafseer":
                scholar = r.get("scholar", "")
                weight = self.AUTHORITY_WEIGHTS.get(scholar, 1.0)
                r["score"] *= weight
                r["authority_boost"] = weight

        return sorted(results, key=lambda x: x["score"], reverse=True)

    def filter_by_score(self, results: list[dict], source_type: str) -> list[dict]:
        """Remove results below relevance threshold."""
        threshold = self.SCORE_THRESHOLDS.get(source_type, 0.3)
        return [r for r in results if r.get("score", 0) >= threshold]

    def deduplicate_by_similarity(self, results: list[dict], similarity_threshold: float = 0.9) -> list[dict]:
        """
        Remove near-duplicate results based on text similarity.
        Uses simple word overlap for efficiency.
        """
        if not results:
            return results

        unique_results = [results[0]]

        for r in results[1:]:
            r_text = r.get("text", "").lower().split()
            is_duplicate = False

            for existing in unique_results:
                existing_text = existing.get("text", "").lower().split()
                if not r_text or not existing_text:
                    continue

                # Calculate Jaccard similarity
                intersection = len(set(r_text) & set(existing_text))
                union = len(set(r_text) | set(existing_text))
                similarity = intersection / union if union > 0 else 0

                if similarity >= similarity_threshold:
                    is_duplicate = True
                    break

            if not is_duplicate:
                unique_results.append(r)

        return unique_results

    def search_with_direct_reference(
        self,
        query: str,
        verse_refs: list[tuple[int, int]],
        hadith_refs: list[dict]
    ) -> dict:
        """
        Search for directly referenced verses/hadith.
        Returns exact matches when user specifies Surah:Ayah or Hadith number.
        """
        direct_results = {
            "quran": [],
            "hadith": [],
            "tafseer": []
        }

        # Fetch specific verses
        for surah, ayah in verse_refs[:5]:  # Limit to 5 direct refs
            verse_key = f"{surah}:{ayah}"
            try:
                # Search for exact verse
                results = vector_store.search(
                    f"surah {surah} ayah {ayah}",
                    top_k=3,
                    filter_dict={"source": "quran"}
                )
                for r in results:
                    r_surah = r["metadata"].get("surah_number")
                    r_ayah = r["metadata"].get("ayah_number")
                    if r_surah == surah and r_ayah == ayah:
                        direct_results["quran"].append({
                            "type": "quran",
                            "surah_name": r["metadata"].get("surah_name", ""),
                            "surah_number": surah,
                            "ayah_number": ayah,
                            "arabic_text": r["metadata"].get("arabic_text", ""),
                            "urdu_translation": r["metadata"].get("urdu_translation", ""),
                            "verse_key": verse_key,
                            "score": 1.0,  # Perfect match
                            "direct_reference": True
                        })

                # Also fetch tafseer for this verse
                tafseer_results = vector_store.search(
                    verse_key,
                    top_k=5,
                    filter_dict={"source": "tafseer", "verse_key": verse_key}
                )
                for r in tafseer_results:
                    direct_results["tafseer"].append({
                        "type": "tafseer",
                        "verse_key": verse_key,
                        "scholar": r["metadata"].get("scholar", "Unknown"),
                        "text": r["metadata"].get("text", "")[:2000],
                        "score": 0.95,
                        "direct_reference": True
                    })
            except Exception as e:
                log_search_error("quran_direct", f"{surah}:{ayah}", e, {"type": "direct_reference"})

        # Fetch specific hadith
        for ref in hadith_refs[:5]:
            try:
                results = vector_store.search(
                    f"{ref['book']} hadith {ref['number']}",
                    top_k=3,
                    filter_dict={"source": "hadith"}
                )
                for r in results:
                    r_book = r["metadata"].get("book", "")
                    r_num = r["metadata"].get("hadith_number")
                    if ref["book"] in r_book and str(r_num) == str(ref["number"]):
                        direct_results["hadith"].append({
                            "type": "hadith",
                            "book": r_book,
                            "hadith_number": ref["number"],
                            "text": r["metadata"].get("text", ""),
                            "arabic_text": r["metadata"].get("arabic_text", ""),
                            "score": 1.0,
                            "direct_reference": True
                        })
            except Exception as e:
                log_search_error("hadith_direct", f"{ref['book']}:{ref['number']}", e, {"type": "direct_reference"})

        return direct_results

    async def hybrid_search(
        self,
        query: str,
        query_variations: list[str],
        top_k: int = 8,
        include_direct_refs: bool = True
    ) -> dict:
        """
        Perform hybrid search combining multiple strategies.

        Args:
            query: Original user query
            query_variations: List of query reformulations (Urdu, Arabic, etc.)
            top_k: Number of results per source
            include_direct_refs: Whether to include directly referenced verses

        Returns:
            Dict with quran_results, hadith_results, tafseer_results
        """
        results = {
            "quran": [],
            "hadith": [],
            "tafseer": []
        }

        seen = {
            "quran": set(),
            "hadith": set(),
            "tafseer": set()
        }

        # 1. Extract and fetch direct references first
        if include_direct_refs:
            verse_refs = self.extract_verse_references(query)
            hadith_refs = self.extract_hadith_references(query)

            if verse_refs or hadith_refs:
                direct = self.search_with_direct_reference(query, verse_refs, hadith_refs)
                for source in ["quran", "hadith", "tafseer"]:
                    for r in direct[source]:
                        key = self._get_result_key(r, source)
                        if key not in seen[source]:
                            seen[source].add(key)
                            results[source].append(r)

        # 2. Semantic search with all query variations
        for q in query_variations[:8]:  # Limit variations
            for source in ["quran", "hadith", "tafseer"]:
                try:
                    search_results = vector_store.search(
                        q,
                        top_k=top_k // 2,  # Fewer per query, more queries
                        filter_dict={"source": source}
                    )

                    for r in search_results:
                        key = self._get_result_key(r["metadata"], source)
                        if key not in seen[source]:
                            seen[source].add(key)
                            results[source].append(
                                self._format_result(r, source)
                            )
                except Exception as e:
                    log_search_error(source, q, e, {"type": "hybrid_search"})

        # 3. Post-process results
        for source in ["quran", "hadith", "tafseer"]:
            # Filter by relevance score
            results[source] = self.filter_by_score(results[source], source)

            # Apply authority boosting
            if source in ["hadith", "tafseer"]:
                results[source] = self.boost_by_authority(results[source], source)

            # Deduplicate similar results
            results[source] = self.deduplicate_by_similarity(results[source])

            # Sort by score and limit
            results[source] = sorted(
                results[source],
                key=lambda x: x.get("score", 0),
                reverse=True
            )[:top_k]

        return results

    def _get_result_key(self, data: dict, source: str) -> str:
        """Generate unique key for deduplication."""
        if source == "quran":
            return f"{data.get('surah_number')}_{data.get('ayah_number')}"
        elif source == "hadith":
            return f"{data.get('book')}_{data.get('hadith_number')}"
        elif source == "tafseer":
            return f"{data.get('verse_key')}_{data.get('scholar')}"
        return str(data)

    def _format_result(self, result: dict, source: str) -> dict:
        """Format search result to standard structure."""
        metadata = result.get("metadata", result)
        score = result.get("score", 0)

        if source == "quran":
            return {
                "type": "quran",
                "surah_name": metadata.get("surah_name", ""),
                "surah_number": metadata.get("surah_number", ""),
                "ayah_number": metadata.get("ayah_number", ""),
                "arabic_text": metadata.get("arabic_text", ""),
                "urdu_translation": metadata.get("urdu_translation", ""),
                "verse_key": f"{metadata.get('surah_number')}:{metadata.get('ayah_number')}",
                "score": score
            }
        elif source == "hadith":
            return {
                "type": "hadith",
                "book": metadata.get("book", ""),
                "hadith_number": metadata.get("hadith_number", ""),
                "chapter": metadata.get("chapter", ""),
                "text": metadata.get("text", ""),
                "arabic_text": metadata.get("arabic_text", ""),
                "score": score
            }
        elif source == "tafseer":
            return {
                "type": "tafseer",
                "verse_key": metadata.get("verse_key", ""),
                "surah": metadata.get("surah", 0),
                "ayah": metadata.get("ayah", 0),
                "scholar": metadata.get("scholar", "Unknown"),
                "text": metadata.get("text", "")[:2500],
                "score": score
            }

        return metadata


# Singleton instance
hybrid_search_service = HybridSearchService()
