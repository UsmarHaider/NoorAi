"""
Citation Verification Service

Verifies that citations in LLM responses match retrieved sources.
Helps prevent hallucinated verse/hadith references.
"""

import re
from typing import Optional
from dataclasses import dataclass
from app.core.logging import agent_logger as logger


@dataclass
class VerificationResult:
    """Result of citation verification."""
    verified_citations: list[dict]
    unverified_citations: list[dict]
    verification_rate: float
    warnings: list[str]


class CitationVerifier:
    """
    Verifies citations in LLM responses against retrieved sources.
    """

    # Patterns to extract Quran citations
    QURAN_CITATION_PATTERNS = [
        r'(?:surah|surat|سورہ|سورۃ)\s*(?:al[- ])?(\w+)?\s*[:\(]?\s*(\d+)[:\)]?\s*(\d+)',  # Surah Name:X:Y or Surah Name (X:Y)
        r'(\d+):(\d+)',  # Simple X:Y format
        r'(?:ayah?|ayat|آیت)\s*(?:number|#)?\s*(\d+)\s*(?:of|from|ka)\s*(?:surah|surat)?\s*(\d+)',  # Ayah X of Surah Y
    ]

    # Patterns to extract Hadith citations
    HADITH_CITATION_PATTERNS = [
        r'(?:sahih\s+)?bukhari\s*(?:#|hadith|number|:)?\s*(\d+)',
        r'(?:sahih\s+)?muslim\s*(?:#|hadith|number|:)?\s*(\d+)',
        r'tirmidhi\s*(?:#|hadith|number|:)?\s*(\d+)',
        r'abu\s*dawud\s*(?:#|hadith|number|:)?\s*(\d+)',
        r'nasa[\'i]?\s*(?:#|hadith|number|:)?\s*(\d+)',
        r'ibn\s*majah\s*(?:#|hadith|number|:)?\s*(\d+)',
    ]

    # Surah name to number mapping
    SURAH_NAMES = {
        "fatiha": 1, "al-fatiha": 1, "fatihah": 1,
        "baqarah": 2, "al-baqarah": 2, "baqara": 2,
        "imran": 3, "al-imran": 3, "aal-imran": 3,
        "nisa": 4, "an-nisa": 4, "nisaa": 4,
        "maidah": 5, "al-maidah": 5, "maida": 5,
        "anam": 6, "al-anam": 6, "anaam": 6,
        "araf": 7, "al-araf": 7, "araaf": 7,
        "anfal": 8, "al-anfal": 8,
        "taubah": 9, "at-taubah": 9, "tauba": 9, "tawbah": 9,
        "yunus": 10, "yoonus": 10,
        "hud": 11, "hood": 11,
        "yusuf": 12, "yoosuf": 12, "joseph": 12,
        "raad": 13, "ar-raad": 13,
        "ibrahim": 14, "ibraheem": 14, "abraham": 14,
        "hijr": 15, "al-hijr": 15,
        "nahl": 16, "an-nahl": 16,
        "isra": 17, "al-isra": 17, "israa": 17, "bani-israil": 17,
        "kahf": 18, "al-kahf": 18,
        "maryam": 19, "mary": 19,
        "taha": 20, "ta-ha": 20,
        "yaseen": 36, "yasin": 36, "ya-sin": 36,
        "rahman": 55, "ar-rahman": 55,
        "waqiah": 56, "al-waqiah": 56, "waqia": 56,
        "mulk": 67, "al-mulk": 67,
        "qalam": 68, "al-qalam": 68,
        "jinn": 72, "al-jinn": 72,
        "muzammil": 73, "al-muzammil": 73,
        "muddathir": 74, "al-muddathir": 74,
        "qiyamah": 75, "al-qiyamah": 75,
        "insan": 76, "al-insan": 76, "dahr": 76,
        "naba": 78, "an-naba": 78,
        "naziat": 79, "an-naziat": 79,
        "abasa": 80,
        "takwir": 81, "at-takwir": 81,
        "infitar": 82, "al-infitar": 82,
        "mutaffifin": 83, "al-mutaffifin": 83,
        "inshiqaq": 84, "al-inshiqaq": 84,
        "buruj": 85, "al-buruj": 85,
        "tariq": 86, "at-tariq": 86,
        "ala": 87, "al-ala": 87,
        "ghashiyah": 88, "al-ghashiyah": 88,
        "fajr": 89, "al-fajr": 89,
        "balad": 90, "al-balad": 90,
        "shams": 91, "ash-shams": 91,
        "layl": 92, "al-layl": 92,
        "duha": 93, "ad-duha": 93,
        "sharh": 94, "ash-sharh": 94, "inshirah": 94,
        "tin": 95, "at-tin": 95,
        "alaq": 96, "al-alaq": 96,
        "qadr": 97, "al-qadr": 97,
        "bayyinah": 98, "al-bayyinah": 98,
        "zilzal": 99, "az-zilzal": 99,
        "adiyat": 100, "al-adiyat": 100,
        "qariah": 101, "al-qariah": 101,
        "takathur": 102, "at-takathur": 102,
        "asr": 103, "al-asr": 103,
        "humazah": 104, "al-humazah": 104,
        "fil": 105, "al-fil": 105,
        "quraish": 106, "quraysh": 106,
        "maun": 107, "al-maun": 107,
        "kausar": 108, "al-kausar": 108, "kawthar": 108,
        "kafirun": 109, "al-kafirun": 109, "kafiroon": 109,
        "nasr": 110, "an-nasr": 110,
        "masad": 111, "al-masad": 111, "lahab": 111,
        "ikhlas": 112, "al-ikhlas": 112,
        "falaq": 113, "al-falaq": 113,
        "nas": 114, "an-nas": 114,
    }

    def extract_quran_citations(self, text: str) -> list[tuple[int, int]]:
        """
        Extract Quran verse citations from text.

        Args:
            text: Text to search for citations

        Returns:
            List of (surah_number, ayah_number) tuples
        """
        citations = []
        text_lower = text.lower()

        # Pattern 1: X:Y format (most common)
        for match in re.finditer(r'(\d{1,3}):(\d{1,3})', text):
            surah = int(match.group(1))
            ayah = int(match.group(2))
            if 1 <= surah <= 114 and 1 <= ayah <= 300:  # Valid ranges
                citations.append((surah, ayah))

        # Pattern 2: Surah Name with ayah number
        for name, surah_num in self.SURAH_NAMES.items():
            # Look for "Surah Name X:Y" or "Surah Name ayah Y"
            patterns = [
                rf'{name}\s*[:\(]?\s*(\d+)[:\)]?\s*(\d+)?',
                rf'{name}\s*(?:ayah?|ayat|verse)\s*(\d+)',
            ]
            for pattern in patterns:
                for match in re.finditer(pattern, text_lower):
                    try:
                        if match.lastindex >= 2 and match.group(2):
                            # X:Y format within surah context
                            ayah = int(match.group(2)) if match.group(2) else int(match.group(1))
                        else:
                            ayah = int(match.group(1))
                        if 1 <= ayah <= 300:
                            citations.append((surah_num, ayah))
                    except (ValueError, IndexError):
                        pass

        return list(set(citations))

    def extract_hadith_citations(self, text: str) -> list[dict]:
        """
        Extract Hadith citations from text.

        Args:
            text: Text to search for citations

        Returns:
            List of {"book": str, "number": int} dicts
        """
        citations = []
        text_lower = text.lower()

        book_patterns = {
            r'(?:sahih\s+)?bukhari\s*(?:#|hadith|number|:)?\s*(\d+)': "Sahih Bukhari",
            r'(?:sahih\s+)?muslim\s*(?:#|hadith|number|:)?\s*(\d+)': "Sahih Muslim",
            r'tirmidhi\s*(?:#|hadith|number|:)?\s*(\d+)': "Jami at-Tirmidhi",
            r'abu\s*dawud\s*(?:#|hadith|number|:)?\s*(\d+)': "Sunan Abu Dawud",
            r'nasa[\'i]?\s*(?:#|hadith|number|:)?\s*(\d+)': "Sunan an-Nasa'i",
            r'ibn\s*majah\s*(?:#|hadith|number|:)?\s*(\d+)': "Sunan Ibn Majah",
        }

        for pattern, book in book_patterns.items():
            for match in re.finditer(pattern, text_lower):
                try:
                    number = int(match.group(1))
                    citations.append({"book": book, "number": number})
                except (ValueError, IndexError):
                    pass

        return citations

    def verify_citations(
        self,
        response: str,
        quran_sources: list[dict],
        hadith_sources: list[dict]
    ) -> VerificationResult:
        """
        Verify citations in response against retrieved sources.

        Args:
            response: LLM response text
            quran_sources: List of retrieved Quran results
            hadith_sources: List of retrieved Hadith results

        Returns:
            VerificationResult with verified and unverified citations
        """
        verified = []
        unverified = []
        warnings = []

        # Build set of retrieved references
        retrieved_quran = set()
        for r in quran_sources:
            surah = r.get("surah_number")
            ayah = r.get("ayah_number")
            if surah and ayah:
                retrieved_quran.add((int(surah), int(ayah)))

        retrieved_hadith = set()
        for r in hadith_sources:
            book = r.get("book", "")
            number = r.get("hadith_number")
            if book and number:
                retrieved_hadith.add((book, str(number)))

        # Extract and verify Quran citations
        quran_citations = self.extract_quran_citations(response)
        for surah, ayah in quran_citations:
            citation = {"type": "quran", "surah": surah, "ayah": ayah, "reference": f"{surah}:{ayah}"}
            if (surah, ayah) in retrieved_quran:
                citation["status"] = "verified"
                verified.append(citation)
            else:
                citation["status"] = "unverified"
                unverified.append(citation)
                warnings.append(f"Unverified Quran citation: {surah}:{ayah}")

        # Extract and verify Hadith citations
        hadith_citations = self.extract_hadith_citations(response)
        for h in hadith_citations:
            citation = {"type": "hadith", "book": h["book"], "number": h["number"], "reference": f"{h['book']} #{h['number']}"}

            # Check if this hadith was in retrieved sources
            is_verified = False
            for book, number in retrieved_hadith:
                if h["book"] in book or book in h["book"]:
                    if str(h["number"]) == number:
                        is_verified = True
                        break

            if is_verified:
                citation["status"] = "verified"
                verified.append(citation)
            else:
                citation["status"] = "unverified"
                unverified.append(citation)
                warnings.append(f"Unverified Hadith citation: {h['book']} #{h['number']}")

        # Calculate verification rate
        total = len(verified) + len(unverified)
        rate = len(verified) / total if total > 0 else 1.0

        if rate < 0.8 and unverified:
            logger.warning(f"Low citation verification rate: {rate:.2%}. Unverified: {unverified}")

        return VerificationResult(
            verified_citations=verified,
            unverified_citations=unverified,
            verification_rate=rate,
            warnings=warnings
        )

    def add_verification_disclaimer(
        self,
        response: str,
        verification_result: VerificationResult
    ) -> str:
        """
        Add verification disclaimer to response if needed.

        Args:
            response: Original response
            verification_result: Verification result

        Returns:
            Response with disclaimer if needed
        """
        if verification_result.unverified_citations and verification_result.verification_rate < 0.9:
            unverified_refs = [c["reference"] for c in verification_result.unverified_citations[:3]]
            disclaimer = f"\n\n⚠️ **Note:** Some references ({', '.join(unverified_refs)}) could not be verified against the retrieved sources. Please verify independently."
            return response + disclaimer
        return response


# Singleton instance
citation_verifier = CitationVerifier()


def verify_response_citations(
    response: str,
    quran_results: list[dict],
    hadith_results: list[dict]
) -> VerificationResult:
    """
    Convenience function to verify citations.

    Args:
        response: LLM response
        quran_results: Retrieved Quran results
        hadith_results: Retrieved Hadith results

    Returns:
        VerificationResult
    """
    return citation_verifier.verify_citations(response, quran_results, hadith_results)
