"""
Multi-Scholar Comparison and Audio Integration Service

Provides:
1. Side-by-side tafseer comparison from different scholars
2. Audio recitation URLs for Quran verses
3. Scholar information and background
"""

from typing import Optional
from dataclasses import dataclass
from app.services.vector_store import vector_store
from app.core.logging import agent_logger as logger


@dataclass
class ScholarInfo:
    """Information about an Islamic scholar."""
    name: str
    full_name: str
    era: str
    methodology: str
    specialty: str
    language: str


# Known scholars in the system
SCHOLARS = {
    "Ibn Kathir": ScholarInfo(
        name="Ibn Kathir",
        full_name="Imad ad-Din Abu al-Fida Isma'il ibn Kathir",
        era="14th century (1300-1373 CE)",
        methodology="Traditional/Athari",
        specialty="Hadith-based tafseer with historical context",
        language="Arabic (translated)"
    ),
    "Dr. Israr Ahmed": ScholarInfo(
        name="Dr. Israr Ahmed",
        full_name="Dr. Israr Ahmed",
        era="20th-21st century (1932-2010)",
        methodology="Contemporary Islamic revival",
        specialty="Quranic themes and modern application",
        language="Urdu"
    ),
    "Syed Qutb": ScholarInfo(
        name="Syed Qutb",
        full_name="Sayyid Qutb Ibrahim Husayn Shadhili",
        era="20th century (1906-1966)",
        methodology="Literary/thematic approach",
        specialty="Social and political interpretation",
        language="Arabic (translated)"
    ),
    "Maulana Maududi": ScholarInfo(
        name="Maulana Maududi",
        full_name="Abul A'la Maududi",
        era="20th century (1903-1979)",
        methodology="Contemporary/systematic",
        specialty="Islamic law and governance",
        language="Urdu"
    ),
}


# Quran reciters for audio
RECITERS = {
    "mishary": {
        "id": 7,
        "name": "Mishary Rashid Alafasy",
        "style": "Murattal",
        "origin": "Kuwait"
    },
    "sudais": {
        "id": 1,
        "name": "Abdul Rahman Al-Sudais",
        "style": "Murattal",
        "origin": "Saudi Arabia"
    },
    "minshawi": {
        "id": 8,
        "name": "Mohamed Siddiq El-Minshawi",
        "style": "Mujawwad",
        "origin": "Egypt"
    },
    "husary": {
        "id": 4,
        "name": "Mahmoud Khalil Al-Husary",
        "style": "Murattal",
        "origin": "Egypt"
    },
    "ghamdi": {
        "id": 9,
        "name": "Sa'ud ash-Shuraim",
        "style": "Murattal",
        "origin": "Saudi Arabia"
    },
}


class ScholarComparisonService:
    """
    Service for comparing tafseer from multiple scholars.
    """

    def get_scholar_info(self, scholar_name: str) -> Optional[ScholarInfo]:
        """Get information about a scholar."""
        return SCHOLARS.get(scholar_name)

    def get_available_scholars(self) -> list[str]:
        """Get list of available scholars."""
        return list(SCHOLARS.keys())

    def get_multi_scholar_tafseer(
        self,
        verse_key: str,
        scholars: Optional[list[str]] = None,
        max_per_scholar: int = 2000
    ) -> dict:
        """
        Fetch tafseer from multiple scholars for comparison.

        Args:
            verse_key: Verse reference (e.g., "2:255")
            scholars: List of scholars to include (default: all available)
            max_per_scholar: Maximum characters per scholar's tafseer

        Returns:
            Dict with verse_key, scholars comparison, and metadata
        """
        if not scholars:
            scholars = list(SCHOLARS.keys())

        comparisons = {}
        found_scholars = []

        for scholar in scholars:
            try:
                # Search for tafseer from this scholar for this verse
                results = vector_store.search(
                    verse_key,
                    top_k=10,
                    filter_dict={"source": "tafseer", "verse_key": verse_key, "scholar": scholar}
                )

                if results:
                    # Combine chunks in order
                    sorted_chunks = sorted(
                        results,
                        key=lambda x: x.get("metadata", {}).get("chunk_index", 0)
                    )
                    full_text = " ".join([
                        c.get("metadata", {}).get("text", "")
                        for c in sorted_chunks
                    ])

                    if full_text.strip():
                        comparisons[scholar] = {
                            "text": full_text[:max_per_scholar],
                            "chunks_count": len(sorted_chunks),
                            "scholar_info": SCHOLARS.get(scholar).__dict__ if scholar in SCHOLARS else None
                        }
                        found_scholars.append(scholar)

            except Exception as e:
                logger.warning(f"Error fetching tafseer from {scholar} for {verse_key}: {e}")

        return {
            "verse_key": verse_key,
            "scholars": comparisons,
            "available_count": len(found_scholars),
            "requested_count": len(scholars),
            "found_scholars": found_scholars
        }

    def compare_scholars_on_topic(
        self,
        topic: str,
        scholars: Optional[list[str]] = None,
        top_k: int = 3
    ) -> dict:
        """
        Compare what different scholars say about a topic.

        Args:
            topic: Topic to search for
            scholars: Scholars to compare
            top_k: Number of results per scholar

        Returns:
            Comparison dict with topic and scholar perspectives
        """
        if not scholars:
            scholars = list(SCHOLARS.keys())

        comparisons = {}

        for scholar in scholars:
            try:
                results = vector_store.search(
                    topic,
                    top_k=top_k,
                    filter_dict={"source": "tafseer", "scholar": scholar}
                )

                if results:
                    excerpts = []
                    for r in results:
                        verse_key = r.get("metadata", {}).get("verse_key", "")
                        text = r.get("metadata", {}).get("text", "")[:500]
                        score = r.get("score", 0)
                        if text:
                            excerpts.append({
                                "verse_key": verse_key,
                                "text": text,
                                "score": score
                            })

                    if excerpts:
                        comparisons[scholar] = {
                            "excerpts": excerpts,
                            "scholar_info": SCHOLARS.get(scholar).__dict__ if scholar in SCHOLARS else None
                        }

            except Exception as e:
                logger.warning(f"Error searching {scholar} for topic {topic}: {e}")

        return {
            "topic": topic,
            "scholars": comparisons,
            "found_count": len(comparisons)
        }


class AudioService:
    """
    Service for Quran audio recitation.
    """

    # Base URL for audio API (using Islamic network)
    AUDIO_BASE_URL = "https://cdn.islamic.network/quran/audio"

    # Alternative: Quran.com audio
    QURAN_COM_AUDIO_URL = "https://verses.quran.com"

    def get_verse_audio_url(
        self,
        surah: int,
        ayah: int,
        reciter: str = "mishary",
        quality: int = 128
    ) -> dict:
        """
        Get audio URL for a specific verse.

        Args:
            surah: Surah number (1-114)
            ayah: Ayah number
            reciter: Reciter key (mishary, sudais, minshawi, etc.)
            quality: Audio quality in kbps (64, 128, 192)

        Returns:
            Dict with audio URL and reciter info
        """
        reciter_info = RECITERS.get(reciter, RECITERS["mishary"])
        reciter_id = reciter_info["id"]

        # Format verse number (padded)
        verse_number = (surah * 1000) + ayah

        # Primary URL (Islamic Network)
        primary_url = f"{self.AUDIO_BASE_URL}/{quality}/ar.alafasy/{verse_number}.mp3"

        # Alternative URLs for different reciters
        alternative_url = f"https://cdn.islamic.network/quran/audio/{quality}/ar.alafasy/{verse_number}.mp3"

        return {
            "verse_key": f"{surah}:{ayah}",
            "primary_url": primary_url,
            "alternative_url": alternative_url,
            "reciter": reciter_info,
            "quality": quality
        }

    def get_surah_audio_url(
        self,
        surah: int,
        reciter: str = "mishary",
        quality: int = 128
    ) -> dict:
        """
        Get audio URL for entire surah.

        Args:
            surah: Surah number (1-114)
            reciter: Reciter key
            quality: Audio quality

        Returns:
            Dict with surah audio URL
        """
        reciter_info = RECITERS.get(reciter, RECITERS["mishary"])

        # Padded surah number
        surah_padded = str(surah).zfill(3)

        return {
            "surah": surah,
            "url": f"https://download.quranicaudio.com/quran/mishaari_raashid_al_3afaasee/{surah_padded}.mp3",
            "reciter": reciter_info
        }

    def get_available_reciters(self) -> list[dict]:
        """Get list of available reciters."""
        return [
            {"key": key, **info}
            for key, info in RECITERS.items()
        ]


# Singleton instances
scholar_comparison_service = ScholarComparisonService()
audio_service = AudioService()


def get_multi_scholar_view(verse_key: str) -> dict:
    """
    Convenience function to get multi-scholar tafseer comparison.

    Args:
        verse_key: Verse reference (e.g., "2:255")

    Returns:
        Comparison dict
    """
    return scholar_comparison_service.get_multi_scholar_tafseer(verse_key)


def get_verse_audio(surah: int, ayah: int, reciter: str = "mishary") -> dict:
    """
    Convenience function to get verse audio URL.

    Args:
        surah: Surah number
        ayah: Ayah number
        reciter: Reciter key

    Returns:
        Audio URL dict
    """
    return audio_service.get_verse_audio_url(surah, ayah, reciter)
