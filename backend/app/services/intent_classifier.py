"""
Query Intent Classification Service

Classifies user queries into intents to optimize search strategy.

Intents:
- verse_lookup: Direct verse reference (e.g., "Show me Surah Baqarah ayah 255")
- hadith_lookup: Direct hadith reference (e.g., "Bukhari hadith 1")
- ruling_question: Halal/haram questions (e.g., "Is X halal?")
- explanation: Meaning questions (e.g., "What does sabr mean?")
- general_question: Broad topics (e.g., "Tell me about patience")
- comparison: Comparing concepts (e.g., "Difference between X and Y")
"""

import re
from typing import Optional
from dataclasses import dataclass
from enum import Enum
from app.core.logging import agent_logger as logger


class QueryIntent(str, Enum):
    VERSE_LOOKUP = "verse_lookup"
    HADITH_LOOKUP = "hadith_lookup"
    RULING_QUESTION = "ruling_question"
    EXPLANATION = "explanation"
    GENERAL_QUESTION = "general_question"
    COMPARISON = "comparison"


@dataclass
class IntentResult:
    """Result of intent classification."""
    intent: QueryIntent
    confidence: float
    extracted_refs: dict  # Extracted references (surah, ayah, hadith number, etc.)
    search_strategy: dict  # Recommended search configuration


class IntentClassifier:
    """
    Classifies Islamic queries into intents for optimized search routing.
    """

    # Patterns for verse lookup
    VERSE_PATTERNS = [
        r'surah\s+(\w+)\s*(?:ayah?|ayat|verse)?\s*(\d+)',
        r'(\d+):(\d+)',  # 2:255 format
        r'ayat?\s+(?:al[- ])?(\w+)\s*(?:\d+)?',  # Ayatul Kursi
        r'surat?\s+(?:al[- ])?(\w+)',  # Surah Al-Baqarah
    ]

    # Patterns for hadith lookup
    HADITH_PATTERNS = [
        r'bukhari\s*(?:#|hadith|number)?\s*(\d+)',
        r'muslim\s*(?:#|hadith|number)?\s*(\d+)',
        r'tirmidhi\s*(?:#|hadith|number)?\s*(\d+)',
        r'abu\s*dawud\s*(?:#|hadith|number)?\s*(\d+)',
        r'nasa[\'i]?\s*(?:#|hadith|number)?\s*(\d+)',
        r'ibn\s*majah\s*(?:#|hadith|number)?\s*(\d+)',
        r'hadith\s*(?:#|number)?\s*(\d+)',
    ]

    # Ruling-related keywords
    RULING_KEYWORDS = {
        'halal', 'haram', 'jaiz', 'najaaiz', 'makrooh', 'mubah', 'mustahab',
        'farz', 'wajib', 'sunnat', 'allowed', 'forbidden', 'permissible',
        'is it', 'can i', 'can we', 'should i', 'kya yeh', 'kya main',
        'gunah', 'sawab', 'sin', 'reward', 'حرام', 'حلال', 'جائز', 'ناجائز',
    }

    # Explanation keywords
    EXPLANATION_KEYWORDS = {
        'what is', 'what does', 'meaning of', 'kya hai', 'matlab', 'tafseer',
        'explain', 'definition', 'mana', 'معنی', 'تفسیر', 'وضاحت',
        'significance', 'importance', 'ahmiyat', 'اہمیت',
    }

    # Comparison keywords
    COMPARISON_KEYWORDS = {
        'difference', 'farq', 'between', 'vs', 'versus', 'compare', 'comparison',
        'better', 'best', 'bht', 'behtar', 'فرق', 'موازنہ',
    }

    # Common surah name mappings (for verse lookup)
    SURAH_NAMES = {
        "fatiha": 1, "baqarah": 2, "imran": 3, "nisa": 4, "maidah": 5,
        "anam": 6, "araf": 7, "anfal": 8, "taubah": 9, "yunus": 10,
        "hud": 11, "yusuf": 12, "raad": 13, "ibrahim": 14, "hijr": 15,
        "nahl": 16, "isra": 17, "kahf": 18, "maryam": 19, "taha": 20,
        "anbiya": 21, "hajj": 22, "muminun": 23, "nur": 24, "furqan": 25,
        "shuara": 26, "naml": 27, "qasas": 28, "ankabut": 29, "rum": 30,
        "luqman": 31, "sajdah": 32, "ahzab": 33, "saba": 34, "fatir": 35,
        "yaseen": 36, "yasin": 36, "saffat": 37, "sad": 38, "zumar": 39,
        "ghafir": 40, "fussilat": 41, "shura": 42, "zukhruf": 43,
        "dukhan": 44, "jathiya": 45, "ahqaf": 46, "muhammad": 47,
        "fath": 48, "hujurat": 49, "qaf": 50, "dhariyat": 51, "tur": 52,
        "najm": 53, "qamar": 54, "rahman": 55, "waqiah": 56, "hadid": 57,
        "mujadila": 58, "hashr": 59, "mumtahina": 60, "saff": 61,
        "jumua": 62, "munafiqun": 63, "taghabun": 64, "talaq": 65,
        "tahrim": 66, "mulk": 67, "qalam": 68, "haqqah": 69, "maarij": 70,
        "nuh": 71, "jinn": 72, "muzammil": 73, "muddathir": 74,
        "qiyamah": 75, "insan": 76, "mursalat": 77, "naba": 78,
        "naziat": 79, "abasa": 80, "takwir": 81, "infitar": 82,
        "mutaffifin": 83, "inshiqaq": 84, "buruj": 85, "tariq": 86,
        "ala": 87, "ghashiyah": 88, "fajr": 89, "balad": 90, "shams": 91,
        "layl": 92, "duha": 93, "sharh": 94, "tin": 95, "alaq": 96,
        "qadr": 97, "bayyinah": 98, "zilzal": 99, "adiyat": 100,
        "qariah": 101, "takathur": 102, "asr": 103, "humazah": 104,
        "fil": 105, "quraish": 106, "maun": 107, "kausar": 108,
        "kafirun": 109, "nasr": 110, "masad": 111, "lahab": 111,
        "ikhlas": 112, "falaq": 113, "nas": 114,
        # Famous verse names
        "kursi": (2, 255), "ayatul kursi": (2, 255),
    }

    def classify(self, query: str) -> IntentResult:
        """
        Classify query intent and extract relevant information.

        Args:
            query: User's query string

        Returns:
            IntentResult with classified intent and search strategy
        """
        query_lower = query.lower().strip()
        extracted_refs = {}

        # Check for verse lookup
        verse_refs = self._extract_verse_references(query_lower)
        if verse_refs:
            extracted_refs["verses"] = verse_refs
            return IntentResult(
                intent=QueryIntent.VERSE_LOOKUP,
                confidence=0.95,
                extracted_refs=extracted_refs,
                search_strategy=self._get_verse_lookup_strategy(verse_refs)
            )

        # Check for hadith lookup
        hadith_refs = self._extract_hadith_references(query_lower)
        if hadith_refs:
            extracted_refs["hadiths"] = hadith_refs
            return IntentResult(
                intent=QueryIntent.HADITH_LOOKUP,
                confidence=0.95,
                extracted_refs=extracted_refs,
                search_strategy=self._get_hadith_lookup_strategy(hadith_refs)
            )

        # Check for ruling question
        if self._is_ruling_question(query_lower):
            return IntentResult(
                intent=QueryIntent.RULING_QUESTION,
                confidence=0.85,
                extracted_refs={},
                search_strategy=self._get_ruling_strategy()
            )

        # Check for comparison
        if self._is_comparison_question(query_lower):
            topics = self._extract_comparison_topics(query_lower)
            extracted_refs["topics"] = topics
            return IntentResult(
                intent=QueryIntent.COMPARISON,
                confidence=0.80,
                extracted_refs=extracted_refs,
                search_strategy=self._get_comparison_strategy(topics)
            )

        # Check for explanation request
        if self._is_explanation_request(query_lower):
            return IntentResult(
                intent=QueryIntent.EXPLANATION,
                confidence=0.80,
                extracted_refs={},
                search_strategy=self._get_explanation_strategy()
            )

        # Default to general question
        return IntentResult(
            intent=QueryIntent.GENERAL_QUESTION,
            confidence=0.70,
            extracted_refs={},
            search_strategy=self._get_general_strategy()
        )

    def _extract_verse_references(self, query: str) -> list[tuple[int, int]]:
        """Extract Surah:Ayah references from query."""
        references = []

        # Check for X:Y format
        pattern = r'(\d+):(\d+)'
        for match in re.finditer(pattern, query):
            surah = int(match.group(1))
            ayah = int(match.group(2))
            if 1 <= surah <= 114:
                references.append((surah, ayah))

        # Check for "Surah Name Ayah X" format
        for name, value in self.SURAH_NAMES.items():
            if name in query:
                if isinstance(value, tuple):
                    # Famous verse like "Ayatul Kursi"
                    references.append(value)
                else:
                    # Surah name - look for ayah number
                    ayah_match = re.search(rf'{name}\s*(?:ayah?|ayat|verse)?\s*(\d+)', query)
                    if ayah_match:
                        references.append((value, int(ayah_match.group(1))))

        return list(set(references))

    def _extract_hadith_references(self, query: str) -> list[dict]:
        """Extract hadith references from query."""
        references = []

        book_patterns = {
            r'bukhari\s*(?:#|hadith|number)?\s*(\d+)': "Sahih Bukhari",
            r'muslim\s*(?:#|hadith|number)?\s*(\d+)': "Sahih Muslim",
            r'tirmidhi\s*(?:#|hadith|number)?\s*(\d+)': "Jami at-Tirmidhi",
            r'abu\s*dawud\s*(?:#|hadith|number)?\s*(\d+)': "Sunan Abu Dawud",
        }

        for pattern, book in book_patterns.items():
            for match in re.finditer(pattern, query):
                references.append({
                    "book": book,
                    "number": int(match.group(1))
                })

        return references

    def _is_ruling_question(self, query: str) -> bool:
        """Check if query is asking about Islamic rulings."""
        return any(kw in query for kw in self.RULING_KEYWORDS)

    def _is_explanation_request(self, query: str) -> bool:
        """Check if query is asking for explanation/meaning."""
        return any(kw in query for kw in self.EXPLANATION_KEYWORDS)

    def _is_comparison_question(self, query: str) -> bool:
        """Check if query is comparing concepts."""
        return any(kw in query for kw in self.COMPARISON_KEYWORDS)

    def _extract_comparison_topics(self, query: str) -> list[str]:
        """Extract topics being compared."""
        # Simple extraction - look for "X and Y" or "X vs Y"
        patterns = [
            r'between\s+(\w+)\s+and\s+(\w+)',
            r'(\w+)\s+vs\.?\s+(\w+)',
            r'(\w+)\s+aur\s+(\w+)',  # Urdu "and"
        ]

        for pattern in patterns:
            match = re.search(pattern, query)
            if match:
                return [match.group(1), match.group(2)]

        return []

    def _get_verse_lookup_strategy(self, verses: list) -> dict:
        """Get search strategy for verse lookup."""
        return {
            "primary_source": "quran",
            "secondary_sources": ["tafseer"],
            "skip_sources": ["hadith"],
            "direct_lookup": True,
            "top_k": {"quran": 3, "tafseer": 8, "hadith": 0},
        }

    def _get_hadith_lookup_strategy(self, hadiths: list) -> dict:
        """Get search strategy for hadith lookup."""
        return {
            "primary_source": "hadith",
            "secondary_sources": ["quran", "tafseer"],
            "direct_lookup": True,
            "top_k": {"quran": 3, "tafseer": 3, "hadith": 5},
        }

    def _get_ruling_strategy(self) -> dict:
        """Get search strategy for ruling questions."""
        return {
            "primary_source": "tafseer",
            "secondary_sources": ["hadith", "quran"],
            "direct_lookup": False,
            "top_k": {"quran": 4, "tafseer": 6, "hadith": 6},
            "prefer_scholars": ["Ibn Kathir", "Maulana Maududi"],
        }

    def _get_explanation_strategy(self) -> dict:
        """Get search strategy for explanation requests."""
        return {
            "primary_source": "tafseer",
            "secondary_sources": ["quran", "hadith"],
            "direct_lookup": False,
            "top_k": {"quran": 5, "tafseer": 6, "hadith": 4},
        }

    def _get_comparison_strategy(self, topics: list) -> dict:
        """Get search strategy for comparison questions."""
        return {
            "primary_source": "all",
            "secondary_sources": [],
            "direct_lookup": False,
            "multi_topic": True,
            "topics": topics,
            "top_k": {"quran": 6, "tafseer": 4, "hadith": 6},
        }

    def _get_general_strategy(self) -> dict:
        """Get search strategy for general questions."""
        return {
            "primary_source": "all",
            "secondary_sources": [],
            "direct_lookup": False,
            "top_k": {"quran": 5, "tafseer": 5, "hadith": 5},
        }


# Singleton instance
intent_classifier = IntentClassifier()


def classify_query_intent(query: str) -> IntentResult:
    """
    Convenience function to classify query intent.

    Args:
        query: User's query string

    Returns:
        IntentResult with classified intent and search strategy
    """
    result = intent_classifier.classify(query)
    logger.debug(f"Query intent: {result.intent.value} (confidence: {result.confidence})")
    return result
