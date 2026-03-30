"""
Enhanced Multi-Agent System with Intelligent Retrieval

Features:
1. Multiple references - Include all relevant ayat/hadith
2. Linked retrieval - Cross-reference related content
3. Topic expansion - Search related Islamic concepts
4. Multi-hop search - When finding tafseer, also get related hadith
"""

import json
import re
import time
from concurrent.futures import as_completed
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage
from app.agents.state import QuranAgentState, AgentMessage
from app.services.vector_store import vector_store
from app.services.translator import get_search_queries, translate_roman_to_urdu
from app.core.config import get_settings
from app.core.logging import (
    agent_logger as logger,
    search_logger,
    metrics,
    log_search_error,
    log_search_success,
    SearchException,
)
from app.services.hybrid_search import hybrid_search_service
from app.services.intent_classifier import classify_query_intent, QueryIntent
from app.services.citation_verifier import verify_response_citations
from app.services.confidence import calculate_confidence
from app.services.multi_vector_store import get_multi_vector_store, SCHOLAR_MAP, DEFAULT_SCHOLARS

settings = get_settings()
llm = ChatOpenAI(model=settings.model, api_key=settings.openai_api_key, temperature=0)

# ── Language Configuration ──
LANGUAGE_CONFIG = {
    "roman_urdu": {
        "quran_header": "📖 **QURAN KI ROSHNI MEIN:**\n",
        "hadith_header": "📜 **HADITH KI ROSHNI MEIN:**\n",
        "tafseer_header": "📚 **ULAMA KI TASHREEH:**\n",
        "answer_label": "💡 **MUKAMMAL JAWAB:**",
        "disclaimer": "⚠️ **TAWAJJAH:** Yeh sirf taleemi maqsad ke liye hai. Kisi bhi masle ke liye apne maqami aalim se rujoo karein.",
        "prompt_lang": "ROMAN URDU",
        "no_sources_disclaimer": "⚠️ **TAWAJJAH:** Yeh sirf taleemi maqsad ke liye hai. Is masle par mukhtalif ulama ki alag alag raye hai. Baraaye meherbani apne maqami aalim se rujoo karein.",
        "verification_note": "⚠️ **Note:** Kuch references ({refs}) verify nahi ho sake. Baraaye meherbani khud tasdeek karein.",
    },
    "urdu": {
        "quran_header": "📖 **قرآن کی روشنی میں:**\n",
        "hadith_header": "📜 **حدیث کی روشنی میں:**\n",
        "tafseer_header": "📚 **علماء کی تشریح:**\n",
        "answer_label": "💡 **مکمل جواب:**",
        "disclaimer": "⚠️ **توجہ:** یہ صرف تعلیمی مقصد کے لیے ہے۔ کسی بھی مسئلے کے لیے اپنے مقامی عالم سے رجوع کریں۔",
        "prompt_lang": "URDU SCRIPT (اردو)",
        "no_sources_disclaimer": "⚠️ **توجہ:** یہ صرف تعلیمی مقصد کے لیے ہے۔ اس مسئلے پر مختلف علماء کی الگ الگ رائے ہے۔ برائے مہربانی اپنے مقامی عالم سے رجوع کریں۔",
        "verification_note": "⚠️ **نوٹ:** کچھ حوالہ جات ({refs}) تصدیق نہیں ہو سکے۔ برائے مہربانی خود تصدیق کریں۔",
    },
    "english": {
        "quran_header": "📖 **QURAN REFERENCES:**\n",
        "hadith_header": "📜 **HADITH REFERENCES:**\n",
        "tafseer_header": "📚 **SCHOLARLY COMMENTARY:**\n",
        "answer_label": "💡 **COMPLETE ANSWER:**",
        "disclaimer": "⚠️ **DISCLAIMER:** This is for educational purposes only. Please consult a qualified scholar for specific rulings.",
        "prompt_lang": "ENGLISH",
        "no_sources_disclaimer": "⚠️ **DISCLAIMER:** This is for educational purposes only. Different scholars may hold different opinions on this matter. Please consult a qualified scholar.",
        "verification_note": "⚠️ **Note:** Some references ({refs}) could not be verified. Please verify independently.",
    },
}
DEFAULT_RESPONSE_LANGUAGE = "roman_urdu"


def extract_references_from_text(text: str) -> dict:
    """
    Extract Quran verse and Hadith references mentioned in tafseer/hadith text.
    Returns {"quran": [(surah, ayah), ...], "hadith": [(book, number), ...]}
    """
    quran_refs = set()
    hadith_refs = set()

    if not text:
        return {"quran": [], "hadith": []}

    # Quran verse patterns
    # Matches: "2:255", "31:6", "(2:255)", "Surah 2 Ayah 255", "verse 255 of surah 2"
    # Also: "Al-Baqarah 2:255", "Surah Al-Baqarah, Ayah 255"
    verse_patterns = [
        r'(\d{1,3})\s*:\s*(\d{1,3})',                          # 2:255, 31:6
        r'[Ss]urah\s+(\d{1,3})\s*[,:]?\s*[Aa]yah\s+(\d{1,3})',  # Surah 2, Ayah 255
        r'[Vv]erse\s+(\d{1,3})\s+of\s+[Ss]urah\s+(\d{1,3})',    # verse 255 of surah 2 (reversed)
        r'[Aa]yah\s+(\d{1,3})\s+of\s+[Ss]urah\s+(\d{1,3})',     # Ayah 6 of Surah 31 (reversed)
    ]

    for pattern in verse_patterns[:2]:
        for match in re.finditer(pattern, text):
            surah, ayah = int(match.group(1)), int(match.group(2))
            if 1 <= surah <= 114 and 1 <= ayah <= 286:
                quran_refs.add((surah, ayah))

    # Reversed patterns (ayah first, surah second)
    for pattern in verse_patterns[2:]:
        for match in re.finditer(pattern, text):
            ayah, surah = int(match.group(1)), int(match.group(2))
            if 1 <= surah <= 114 and 1 <= ayah <= 286:
                quran_refs.add((surah, ayah))

    # Hadith patterns
    # Matches: "Bukhari #952", "Muslim 1234", "Sahih Bukhari, Hadith 952"
    hadith_patterns = [
        r'(?:Sahih\s+)?(?:Bukhari|بخاری)\s*[#:]\s*(\d+)',
        r'(?:Sahih\s+)?(?:Muslim|مسلم)\s*[#:]\s*(\d+)',
        r'(?:Abu\s+)?(?:Dawud|داؤد)\s*[#:]\s*(\d+)',
        r'(?:Sunan\s+)?(?:Tirmidhi|ترمذی)\s*[#:]\s*(\d+)',
        r'(?:Sunan\s+)?(?:Nasai|نسائی)\s*[#:]\s*(\d+)',
        r'(?:Sunan\s+)?(?:Ibn\s+Majah|ابن ماجہ)\s*[#:]\s*(\d+)',
        r'[Hh]adith\s*(?:no\.?|number|#)\s*(\d+)',
    ]

    book_names = [
        "Sahih Bukhari", "Sahih Muslim", "Abu Dawud",
        "Tirmidhi", "Nasai", "Ibn Majah", "Hadith"
    ]

    for pattern, book in zip(hadith_patterns, book_names):
        for match in re.finditer(pattern, text):
            number = match.group(1)
            hadith_refs.add((book, number))

    return {
        "quran": list(quran_refs),
        "hadith": list(hadith_refs),
    }


def fetch_referenced_content(
    quran_refs: list,
    hadith_refs: list,
    seen_quran: set,
    seen_hadith: set,
    quran_results: list,
    hadith_results: list,
):
    """
    Fetch Quran verses and Hadith that were referenced in tafseer/hadith text.
    Modifies quran_results and hadith_results in place.
    Returns count of new items fetched.
    """
    fetched = 0

    # Fetch referenced Quran verses by exact ID
    quran_ids_to_fetch = []
    for surah, ayah in quran_refs:
        key = f"{surah}_{ayah}"
        if key not in seen_quran:
            quran_ids_to_fetch.append((f"quran_{surah}_{ayah}", key, surah, ayah))

    if quran_ids_to_fetch:
        ids = [v[0] for v in quran_ids_to_fetch]
        fetched_docs = vector_store.fetch_by_ids(ids)
        fetched_by_id = {r["id"]: r for r in fetched_docs}

        for doc_id, key, surah, ayah in quran_ids_to_fetch:
            r = fetched_by_id.get(doc_id)
            if r and key not in seen_quran:
                seen_quran.add(key)
                fetched += 1
                quran_results.append({
                    "type": "quran",
                    "surah_name": r["metadata"].get("surah_name", ""),
                    "surah_number": r["metadata"].get("surah_number", ""),
                    "ayah_number": r["metadata"].get("ayah_number", ""),
                    "arabic_text": r["metadata"].get("arabic_text", ""),
                    "urdu_translation": r["metadata"].get("urdu_translation", ""),
                    "english_translation": r["metadata"].get("english_translation", ""),
                    "verse_key": f"{surah}:{ayah}",
                    "score": r["score"],
                    "cross_referenced": True
                })

    # Fetch referenced Hadith
    for book, number in hadith_refs:
        key = f"{book}_{number}"
        if key not in seen_hadith:
            try:
                results = vector_store.search(
                    f"{book} hadith {number}",
                    top_k=3, filter_dict={"source": "hadith"}
                )
                for r in results:
                    r_book = r["metadata"].get("book", "")
                    r_number = str(r["metadata"].get("hadith_number", ""))
                    r_key = f"{r_book}_{r_number}"
                    if r_number == str(number) and r_key not in seen_hadith:
                        seen_hadith.add(r_key)
                        fetched += 1
                        hadith_results.append({
                            "type": "hadith",
                            "book": r_book,
                            "hadith_number": r_number,
                            "chapter": r["metadata"].get("chapter_number", r["metadata"].get("chapter", "")),
                            "text": r["metadata"].get("english_text", r["metadata"].get("text", "")),
                            "urdu_text": r["metadata"].get("urdu_text", ""),
                            "arabic_text": r["metadata"].get("arabic_text", ""),
                            "score": r["score"],
                            "cross_referenced": True
                        })
            except Exception as e:
                logger.debug(f"Failed to fetch referenced hadith {book} #{number}: {e}")

    return fetched


# ─── Bilingual Fallback Constants ───

ROMAN_URDU_STOPWORDS = {
    # Question words / structural
    "kya", "kaise", "kyun", "kab", "kon", "kitna", "kitne", "kitni", "kaun", "kahan",
    # Postpositions / connectors
    "mein", "ke", "ki", "ka", "ko", "se", "ne", "par", "tak", "liye", "wala", "wali", "wale",
    # Verbs / auxiliaries
    "hai", "hain", "tha", "thi", "the", "ho", "hota", "hoti", "hote",
    "gaya", "gayi", "gaye", "kaha", "kahi",
    "karo", "kare", "karein", "karna", "diya", "diye", "dena",
    "bata", "batao", "bataye", "batayein", "bataiye",
    # Common filler words
    "aur", "ya", "bhi", "nahi", "na", "to", "toh", "hi", "he",
    "yeh", "woh", "is", "us", "in", "un", "jo", "jis", "ek", "dono",
    "kuch", "sab", "bahut", "zyada", "kam", "sirf",
    # Structural phrases
    "baare", "bare", "mutalliq", "hawale", "detail", "explain",
    # Source words — these are NEVER the topic
    "quran", "hadith", "hadees", "tafseer", "islam", "quraan", "qurani", "islami",
    "bukhari", "muslim", "sahih", "surah", "ayat", "ayaat", "ayah",
}

ROMAN_TO_BILINGUAL_TOPIC = {
    "sabr": {
        "topic": "sabr/patience",
        "english": ["patience", "patient", "endure patiently", "steadfast", "persevere"],
        "urdu": ["صبر", "صبر کرنے والے", "صابرین", "صبر اور نماز"],
    },
    "riba": {
        "topic": "riba/usury",
        "english": ["usury", "interest", "forbidden interest", "consume interest", "trade and forbidden usury"],
        "urdu": ["سود", "ربا", "سود کھانے والے", "ربا حرام"],
    },
    "sood": {
        "topic": "riba/usury",
        "english": ["usury", "interest", "forbidden interest", "consume interest"],
        "urdu": ["سود", "ربا", "سود کھانے والے"],
    },
    "namaz": {
        "topic": "namaz/prayer",
        "english": ["prayer", "establish prayer", "salah", "prostrate", "bow down"],
        "urdu": ["نماز", "صلاۃ", "نماز قائم کرو", "سجدہ"],
    },
    "salah": {
        "topic": "namaz/prayer",
        "english": ["prayer", "establish prayer", "salah", "prostrate"],
        "urdu": ["نماز", "صلاۃ", "نماز قائم کرو"],
    },
    "roza": {
        "topic": "roza/fasting",
        "english": ["fasting", "fast", "month of Ramadan", "prescribed fasting"],
        "urdu": ["روزہ", "رمضان", "صیام", "روزے فرض"],
    },
    "zakat": {
        "topic": "zakat/charity",
        "english": ["charity", "alms", "spend in the way of Allah", "obligatory charity", "zakat"],
        "urdu": ["زکوٰۃ", "صدقہ", "خیرات", "اللہ کی راہ میں خرچ"],
    },
    "hajj": {
        "topic": "hajj/pilgrimage",
        "english": ["pilgrimage", "Hajj", "sacred house", "Kaaba"],
        "urdu": ["حج", "بیت اللہ", "کعبہ"],
    },
    "taqwa": {
        "topic": "taqwa/God-consciousness",
        "english": ["God-consciousness", "fear Allah", "piety", "righteousness", "mindful of Allah"],
        "urdu": ["تقوی", "اللہ سے ڈرو", "پرہیزگاری"],
    },
    "taubah": {
        "topic": "taubah/repentance",
        "english": ["repentance", "repent", "turn to Allah", "seek forgiveness"],
        "urdu": ["توبہ", "استغفار", "اللہ کی طرف رجوع"],
    },
    "shirk": {
        "topic": "shirk/polytheism",
        "english": ["associating partners with Allah", "polytheism", "idolatry", "worship others besides Allah"],
        "urdu": ["شرک", "بت پرستی", "اللہ کے ساتھ شریک"],
    },
    "tauheed": {
        "topic": "tauheed/monotheism",
        "english": ["oneness of Allah", "no god but Allah", "monotheism", "He is One"],
        "urdu": ["توحید", "اللہ ایک ہے", "لا الہ الا اللہ"],
    },
    "qayamat": {
        "topic": "qayamat/Day of Judgment",
        "english": ["Day of Judgment", "the Hour", "Resurrection", "Last Day", "Day of Rising"],
        "urdu": ["قیامت", "روز قیامت", "حشر", "آخرت"],
    },
    "qiyamat": {
        "topic": "qayamat/Day of Judgment",
        "english": ["Day of Judgment", "the Hour", "Resurrection", "Last Day"],
        "urdu": ["قیامت", "روز قیامت", "حشر"],
    },
    "jannat": {
        "topic": "jannat/Paradise",
        "english": ["Paradise", "Garden", "Gardens of Eden", "eternal gardens"],
        "urdu": ["جنت", "باغات", "جنت الفردوس"],
    },
    "jahannam": {
        "topic": "jahannam/Hell",
        "english": ["Hell", "Hellfire", "Fire", "punishment of Fire"],
        "urdu": ["جہنم", "دوزخ", "آگ کا عذاب"],
    },
    "maut": {
        "topic": "maut/death",
        "english": ["death", "every soul shall taste death", "when death comes", "angel of death"],
        "urdu": ["موت", "ہر نفس موت کا مزہ چکھے گا", "وفات"],
    },
    "jhoot": {
        "topic": "jhoot/falsehood",
        "english": ["falsehood", "lying", "false testimony", "those who lie"],
        "urdu": ["جھوٹ", "جھوٹی گواہی", "کذب"],
    },
    "gheebat": {
        "topic": "gheebat/backbiting",
        "english": ["backbiting", "slander", "spy on one another", "gossip"],
        "urdu": ["غیبت", "بہتان", "چغلی"],
    },
    "shukr": {
        "topic": "shukr/gratitude",
        "english": ["gratitude", "grateful", "thankful", "give thanks", "remember Me"],
        "urdu": ["شکر", "شکر گزار", "احسان مانو"],
    },
    "hidayat": {
        "topic": "hidayat/guidance",
        "english": ["guidance", "guided", "straight path", "right path", "guide us"],
        "urdu": ["ہدایت", "سیدھا راستہ", "صراط مستقیم"],
    },
    "iman": {
        "topic": "iman/faith",
        "english": ["faith", "belief", "believers", "those who believe"],
        "urdu": ["ایمان", "ایمان والے", "مومنین"],
    },
    "tawakkul": {
        "topic": "tawakkul/trust in Allah",
        "english": ["trust in Allah", "rely on Allah", "put your trust", "depend on Allah"],
        "urdu": ["توکل", "اللہ پر بھروسہ", "اللہ پر توکل"],
    },
    "halal": {
        "topic": "halal/lawful",
        "english": ["lawful", "permitted", "good things made lawful", "eat of what is lawful"],
        "urdu": ["حلال", "جائز", "پاک چیزیں"],
    },
    "haram": {
        "topic": "haram/forbidden",
        "english": ["forbidden", "prohibited", "unlawful", "do not approach"],
        "urdu": ["حرام", "ممنوع", "ناجائز"],
    },
    "nikah": {
        "topic": "nikah/marriage",
        "english": ["marriage", "marry", "wives", "spouse", "wedding"],
        "urdu": ["نکاح", "شادی", "بیوی", "ازدواج"],
    },
    "talaq": {
        "topic": "talaq/divorce",
        "english": ["divorce", "divorced women", "separation", "waiting period"],
        "urdu": ["طلاق", "عدت", "علیحدگی"],
    },
    "walidain": {
        "topic": "walidain/parents",
        "english": ["parents", "mother", "father", "kindness to parents", "dutiful to parents"],
        "urdu": ["والدین", "ماں باپ", "والدین سے حسن سلوک"],
    },
    "yateem": {
        "topic": "yateem/orphan",
        "english": ["orphan", "orphans", "care for orphans", "wealth of orphans"],
        "urdu": ["یتیم", "یتیموں کا مال", "یتیموں کی کفالت"],
    },
    "dua": {
        "topic": "dua/supplication",
        "english": ["supplication", "prayer", "call upon Me", "invoke Allah", "ask of Me"],
        "urdu": ["دعا", "مناجات", "اللہ سے مانگو"],
    },
    "zulm": {
        "topic": "zulm/oppression",
        "english": ["oppression", "injustice", "wrongdoers", "transgress", "do not wrong"],
        "urdu": ["ظلم", "ظالم", "زیادتی", "ناانصافی"],
    },
    "ilm": {
        "topic": "ilm/knowledge",
        "english": ["knowledge", "learned", "those who know", "wisdom", "understanding"],
        "urdu": ["علم", "علم والے", "حکمت", "سمجھ"],
    },
    "rizq": {
        "topic": "rizq/sustenance",
        "english": ["sustenance", "provision", "provide", "rizq", "livelihood"],
        "urdu": ["رزق", "روزی", "رزق دینے والا"],
    },
    "jihad": {
        "topic": "jihad/striving",
        "english": ["striving", "strive in the way of Allah", "struggle", "fight in the cause of Allah"],
        "urdu": ["جہاد", "اللہ کی راہ میں جدوجہد", "قتال"],
    },
    "parda": {
        "topic": "parda/modesty",
        "english": ["modesty", "covering", "hijab", "lower their gaze", "draw their veils"],
        "urdu": ["پردہ", "حجاب", "نگاہیں نیچی رکھو"],
    },
    "taraweeh": {
        "topic": "taraweeh/night prayer",
        "english": ["night prayer", "qiyam", "prayer at night", "stand in prayer at night"],
        "urdu": ["تراویح", "قیام اللیل", "رات کی نماز"],
    },
    "sadqa": {
        "topic": "sadqa/charity",
        "english": ["charity", "spend in the way of Allah", "give", "generous"],
        "urdu": ["صدقہ", "خیرات", "اللہ کی راہ میں خرچ"],
    },
}


def extract_fallback_topic_and_queries(query: str, urdu_query: str) -> dict:
    """Smart fallback when JSON parsing fails. Extracts meaningful topic and generates bilingual queries."""
    words = query.lower().split()
    meaningful = [w.strip("?,.'\"!") for w in words
                  if w.strip("?,.'\"!") not in ROMAN_URDU_STOPWORDS and len(w) > 1]

    # Find first meaningful word that maps to a known bilingual topic
    topic_data = None
    for word in meaningful:
        if word in ROMAN_TO_BILINGUAL_TOPIC:
            topic_data = ROMAN_TO_BILINGUAL_TOPIC[word]
            break

    if topic_data:
        topic = topic_data["topic"]
        english_terms = topic_data["english"]
        urdu_terms = topic_data["urdu"]
    else:
        # No mapping found — use meaningful words as-is
        topic = " ".join(meaningful[:3]) if meaningful else query
        english_terms = meaningful[:3]
        urdu_terms = []

    # Build diverse bilingual search queries
    search_queries = []
    for eq in english_terms:
        search_queries.append(eq)
    for uq in urdu_terms:
        search_queries.append(uq)
    search_queries.append(query)
    if urdu_query and urdu_query != query.lower():
        search_queries.append(urdu_query)
    # Deduplicate preserving order
    search_queries = list(dict.fromkeys(search_queries))

    return {
        "intent": query,
        "topic": topic,
        "related_topics": [],
        "keywords_urdu": urdu_terms[:4] if urdu_terms else ([urdu_query] if urdu_query else []),
        "keywords_english": english_terms[:4] if english_terms else meaningful[:3],
        "keywords_arabic": [],
        "specific_surahs": [],
        "related_search_terms": (english_terms[:4] + urdu_terms[:3]) if topic_data else [],
        "discussion": {
            "Coordinator": f"User asks about: {query}",
            "QuranScholar": "Searching relevant Quranic verses",
            "HadithScholar": "Finding related Hadith",
            "TafseerScholar": "Looking for scholarly explanations"
        },
        "search_queries": search_queries,
        "direct_references": {"ayahs": [], "hadith": []}
    }


def enforce_query_topic_focus(queries: list[str], topic: str) -> list[str]:
    """
    Remove search queries that don't relate to the main topic.
    Prevents keyword drift (e.g., 'patience' queries for a 'prayer' question).
    """
    if not topic or not queries:
        return queries

    # Extract topic terms from "roman_urdu/english" format
    topic_terms = set()
    for part in topic.lower().replace("/", " ").replace("_", " ").split():
        part = part.strip()
        if len(part) > 2:
            topic_terms.add(part)

    focused = []
    removed = []
    for q in queries:
        q_lower = q.lower()
        # Keep Urdu script queries (hard to validate with ASCII topic terms)
        is_urdu = any(ord(c) > 0x0600 for c in q)
        if is_urdu:
            focused.append(q)
            continue
        # English query: must contain at least one topic term
        if any(t in q_lower for t in topic_terms):
            focused.append(q)
        else:
            removed.append(q)

    # Ensure we keep at least 4 queries (fallback to original if too aggressive)
    if len(focused) < 4:
        focused = queries
    elif removed:
        logger.info(f"Query focus: removed {len(removed)} off-topic queries: {removed[:3]}")

    return focused


def apply_topic_coherence(results: list[dict], topic: str, source_type: str,
                          keywords_english: list[str] = None,
                          keywords_urdu: list[str] = None) -> list[dict]:
    """
    Penalize search results whose text doesn't mention the topic at all.
    Uses topic terms + top keywords as synonyms — no LLM needed.
    Only penalizes moderate-score results; high-confidence results pass through.
    """
    if not topic or not results:
        return results

    # Build match terms: topic parts + top keywords as synonyms
    match_terms = set()
    for part in topic.lower().replace("/", " ").replace("_", " ").split():
        part = part.strip()
        if len(part) > 2:
            match_terms.add(part)
    # Add top English keywords as synonyms (e.g., "falsehood" for "lying", "parents" for "walidain")
    if keywords_english:
        for kw in keywords_english[:4]:
            kw_lower = kw.lower().strip()
            if len(kw_lower) > 2:
                match_terms.add(kw_lower)
    # Add Urdu keywords
    if keywords_urdu:
        for kw in keywords_urdu[:3]:
            kw = kw.strip()
            if len(kw) > 1:
                match_terms.add(kw)
    if not match_terms:
        return results

    penalized = 0
    for r in results:
        # Skip direct references and high-confidence results
        if r.get("direct_reference") or r.get("score", 0) >= 0.65:
            continue

        # Build searchable text from result fields
        text_parts = []
        if source_type == "quran":
            text_parts = [
                r.get("english_translation", ""),
                r.get("urdu_translation", ""),
                r.get("surah_name", ""),
            ]
        elif source_type == "hadith":
            text_parts = [
                r.get("text", ""),
                r.get("urdu_text", ""),
            ]
        elif source_type == "tafseer":
            text_parts = [
                r.get("text", ""),
                r.get("verse_key", ""),
            ]

        full_text = " ".join(text_parts).lower()

        # Check if ANY match term appears in result text
        has_topic_match = any(term in full_text for term in match_terms)

        if not has_topic_match:
            r["score"] = r.get("score", 0) * 0.7
            r["topic_penalized"] = True
            penalized += 1

    if penalized > 0:
        logger.info(f"Topic coherence ({source_type}): penalized {penalized}/{len(results)} off-topic results (terms: {list(match_terms)[:5]})")

    return results


def analyze_and_discuss(state: QuranAgentState) -> dict:
    """
    Combined analysis + discussion in ONE LLM call.
    Enhanced to extract more search terms and related concepts.
    Includes intent classification for optimized search routing.
    """
    query = state["query"]
    urdu_query = translate_roman_to_urdu(query)
    conversation_context = state.get("conversation_context", "")

    # Classify query intent first
    intent_result = classify_query_intent(query)
    logger.info(f"Classified intent: {intent_result.intent.value} (confidence: {intent_result.confidence})")

    # Build conversation history section for multi-turn awareness
    context_section = ""
    if conversation_context:
        context_section = f"""
=== CONVERSATION HISTORY ===
{conversation_context}
Use this context to understand follow-up questions and resolve references to previous topics.

"""

    prompt = f"""You are an expert at converting Islamic questions (often in Roman Urdu) into highly effective BILINGUAL search queries for a vector database.

QUESTION: {query}
URDU TRANSLATION: {urdu_query}
{context_section}
=== HOW THE DATABASE WORKS ===
Each Quran verse is stored as COMBINED text: English translation (Mustafa Khattab) + Urdu translation concatenated together.
Example stored text for verse 2:153:
  "Surah Al-Baqara verse 153. O believers! Seek comfort in patience and prayer. Allah is truly with those who are patient. اے ایمان والو! صبر اور نماز سے مدد لو۔ بے شک اللہ صبر کرنے والوں کے ساتھ ہے"

Hadith are stored as: English text + Urdu text combined.
Your search queries MUST match BOTH the English AND Urdu portions. Generate queries in BOTH languages.

=== TOPIC EXTRACTION (CRITICAL — READ CAREFULLY) ===
The topic MUST be the MAIN SUBJECT the user is asking about.

RULE 1: Sources are NOT topics.
- "Quran", "Hadith", "Tafseer", "Islam" are SOURCES — NEVER the topic.
- "Quran mein sabr ke baare mein" → topic = "sabr/patience"
- "hadith mein roza ke fazail" → topic = "roza/fasting"

RULE 2: If user mentions a SPECIFIC SURAH by name, that Surah IS the topic.
- "Surah Fatiha ki tafseer" → topic = "fatiha/Al-Fatiha" (NOT "tafseer")
- "Surah Baqarah mein kya hai" → topic = "baqarah/Al-Baqarah"
- "Ayatul Kursi ka matlab" → topic = "ayatul_kursi/Verse of the Throne"
- The method (tafseer, translation, meaning) is NOT the topic when a specific surah/ayah is mentioned.

RULE 3: Use the SPECIFIC subject, not a generic category.
- "maa baap ke huqooq" → topic = "walidain/parents_rights" (NOT "huqooq/rights")
- "biwi ke haq" → topic = "biwi/wife_rights" (NOT "huqooq/rights")
- "yateem ki parwarish" → topic = "yateem/orphan_care" (NOT "parwarish/upbringing")
- Always include WHO or WHAT the question is specifically about.

RULE 4: Express topic as "roman_urdu/english" (e.g., "sabr/patience", "namaz/prayer", "fatiha/Al-Fatiha").

=== QUERY FOCUS (CRITICAL — PREVENTS BAD RESULTS) ===
EVERY search query you generate MUST be directly about the topic. Do NOT include queries about related but different topics.

BAD example for "namaz ki ahmiyat":
  ✗ "patience and steadfastness" ← This is about SABR, not NAMAZ. NEVER do this.
  ✗ "supplication and dua" ← This is about DUA, not NAMAZ.
  ✓ "establish prayer and worship" ← Directly about NAMAZ.

BAD example for "Surah Fatiha ki tafseer":
  ✗ "interpretation of Quran meaning" ← Too generic. Not about Fatiha.
  ✓ "Surah Al-Fatiha praise be to Allah Lord of the worlds" ← Directly about Fatiha content.

RULE: Before adding a query, ask yourself: "Is this query SPECIFICALLY about the main topic?" If not, remove it.

=== KEYWORDS RULE ===
keywords_english and keywords_urdu MUST only contain words directly related to the topic.
- For "namaz/prayer": ✓ prayer, worship, salah, prostration | ✗ patience, fasting, charity
- For "sabr/patience": ✓ patience, endurance, steadfast | ✗ prayer, zakat, fasting
Do NOT add keywords from neighboring Islamic concepts. Stay focused on the EXACT topic.

=== BILINGUAL QUERY GENERATION ===
For each concept, generate queries that match BOTH the English and Urdu text in the database:

Example for "namaz/prayer":
  English: "establish prayer and worship Allah", "bow down and prostrate in prayer", "guard your prayers especially the middle prayer"
  Urdu: "نماز قائم کرو", "رکوع اور سجدہ", "نمازوں کی حفاظت کرو"

Example for "sabr/patience":
  English: "patience and prayer Allah is with those who are patient", "endure patiently reward without measure"
  Urdu: "صبر کرنے والے", "صبر اور نماز", "صابرین کا اجر"

Example for "fatiha/Al-Fatiha":
  English: "Surah Al-Fatiha praise be to Allah Lord of the worlds", "guide us to the straight path", "the merciful the compassionate"
  Urdu: "الحمد للہ رب العالمین", "صراط مستقیم", "سورۃ فاتحہ"

=== RULES ===
1. Generate at least 8 search queries total (4+ English, 3+ Urdu script).
2. EVERY query must be specifically about the topic. No tangential queries.
3. English queries should use Quranic vocabulary from Mustafa Khattab's translation.
4. Urdu queries should use proper Urdu theological vocabulary (not Roman Urdu).
5. Include 1-2 queries with Surah name prefix: e.g., "Surah Al-Baqara establish prayer"
6. If user asks about a specific Surah, ALL queries must reference that Surah or its content.
7. "related_search_terms": 6-10 terms ONLY about this topic, mix English + Urdu.
8. "direct_references": Only CERTAIN references. Max 5 each. Hadith slugs: bukhari, muslim, abu_dawud, tirmidhi, nasai, ibn_majah.

Return JSON:
{{"intent":"what user wants","topic":"roman_urdu/english (e.g. sabr/patience)","related_topics":["topic1","topic2"],"keywords_urdu":["ONLY topic-related Urdu terms"],"keywords_english":["ONLY topic-related English terms"],"keywords_arabic":["Arabic terms"],"related_search_terms":["topic term 1","topic term 2"],"specific_surahs":["surah names if known"],"discussion":{{"Coordinator":"analysis","QuranScholar":"which surahs/verses","HadithScholar":"which hadith collections","TafseerScholar":"scholarly perspective"}},"search_queries":["English query 1","English query 2","English query 3","Urdu query 1","Urdu query 2","Urdu query 3","English query 4","Surah prefix query"],"direct_references":{{"ayahs":[{{"surah":2,"ayah":153,"reason":"directly relevant"}}],"hadith":[{{"book":"bukhari","number":1,"reason":"relevant hadith"}}]}}}}

JSON only:"""

    response = llm.invoke([HumanMessage(content=prompt)])

    try:
        content = response.content.strip()
        if content.startswith("```"):
            content = content.split("```")[1]
            if content.startswith("json"):
                content = content[4:]
        result = json.loads(content)
    except json.JSONDecodeError as e:
        logger.warning(f"JSON parse error in analyze_and_discuss: {e}", extra={
            "extra_data": {"query": query[:100], "response": content[:200] if content else None}
        })
        result = extract_fallback_topic_and_queries(query, urdu_query)

    topic = result.get("topic", "")
    related_search_terms = result.get("related_search_terms", [])

    # Fallback: if keywords are empty, derive from topic
    if not result.get("keywords_english") and topic:
        result["keywords_english"] = [part for part in topic.replace("/", " ").replace("_", " ").split() if len(part) > 2]
        logger.info(f"Keywords fallback from topic: {result['keywords_english']}")
    if not result.get("keywords_urdu") and topic:
        result["keywords_urdu"] = [part for part in topic.split("/") if len(part) > 1]

    # Combine all keywords
    all_keywords = (
        result.get("keywords_urdu", []) +
        result.get("keywords_english", []) +
        result.get("keywords_arabic", []) +
        related_search_terms
    )

    messages = []
    discussion = result.get("discussion", {})
    for agent in ["Coordinator", "QuranScholar", "HadithScholar", "TafseerScholar"]:
        comment = discussion.get(agent, "")
        if comment:
            messages.append(AgentMessage(
                agent=agent,
                content=comment,
                data={"role": "discussion"}
            ))

    # Parse direct_references from LLM output
    direct_references = result.get("direct_references", {"ayahs": [], "hadith": []})
    # Validate structure
    if not isinstance(direct_references, dict):
        direct_references = {"ayahs": [], "hadith": []}
    if "ayahs" not in direct_references:
        direct_references["ayahs"] = []
    if "hadith" not in direct_references:
        direct_references["hadith"] = []
    # Limit to 5 each
    direct_references["ayahs"] = direct_references["ayahs"][:5]
    direct_references["hadith"] = direct_references["hadith"][:5]

    # Add intent classification to search plan
    search_plan = {
        "queries": result.get("search_queries", [query]),
        "intent": intent_result.intent.value,
        "intent_confidence": intent_result.confidence,
        "search_strategy": intent_result.search_strategy,
        "extracted_refs": intent_result.extracted_refs,
    }

    return {
        "intent": result.get("intent", "") or intent_result.intent.value,
        "query_intent": intent_result.intent.value,
        "topic": topic,
        "related_topics": result.get("related_topics", []),
        "related_search_terms": related_search_terms,
        "keywords_urdu": result.get("keywords_urdu", []),
        "keywords_english": result.get("keywords_english", []),
        "keywords_arabic": result.get("keywords_arabic", []),
        "all_keywords": all_keywords,
        "specific_surahs": result.get("specific_surahs", []),
        "search_plan": search_plan,
        "direct_references": direct_references,
        "messages": messages
    }


def dual_path_search(state: QuranAgentState) -> dict:
    """
    Dual-path retrieval with scholar selection:
    MAP 1: Vector search across quran-tafseer + ahadees indexes (parallel)
    MAP 2: Knowledge fetch — direct ID lookup from LLM-provided references
    Then: data completion, combine, dedup, scholar filter
    """
    query = state["query"]
    search_plan = state.get("search_plan", {})
    selected_scholars = state.get("selected_scholars", DEFAULT_SCHOLARS)
    direct_refs = state.get("direct_references", {"ayahs": [], "hadith": []})

    multi_store = get_multi_vector_store()

    # Gather search queries (same logic as before)
    queries = search_plan.get("queries", [])
    keywords_urdu = state.get("keywords_urdu", [])
    keywords_arabic = state.get("keywords_arabic", [])
    topic = state.get("topic", "")
    base_queries = get_search_queries(query)

    keywords_english = state.get("keywords_english", [])
    related_search_terms = state.get("related_search_terms", [])
    english_standalone = [t for t in related_search_terms if t.isascii() and len(t) > 2][:3]

    contextual_keyword_queries = []
    if topic:
        for kw in (keywords_english + keywords_urdu + keywords_arabic)[:4]:
            if kw and kw != topic and len(kw) > 1:
                contextual_keyword_queries.append(f"{topic} {kw}")

    primary_queries = queries + base_queries
    all_queries = list(dict.fromkeys(
        primary_queries + english_standalone + contextual_keyword_queries
    ))[:14]

    # ─── Query focus enforcement: remove off-topic queries ───
    all_queries = enforce_query_topic_focus(all_queries, topic)

    # Results storage
    quran_results = []
    hadith_results = []
    tafseer_results = []
    quran_best = hadith_best = tafseer_best = 0.0

    seen_quran = set()  # "surah_ayah"
    seen_hadith = set()  # "book_number"
    seen_tafseer = set()  # "surah:ayah_scholar"

    metrics.increment("total_searches")
    search_start = time.time()

    # ─── Intent-based search strategy ───
    search_strategy = search_plan.get("search_strategy", {})
    strategy_top_k = search_strategy.get("top_k", {})
    quran_top_k = strategy_top_k.get("quran", 4)
    tafseer_top_k = strategy_top_k.get("tafseer", 5)
    hadith_top_k = strategy_top_k.get("hadith", 4)

    # ─── MAP 1: Vector Search (parallel across both indexes) ───
    executor = multi_store._executor
    futures = {}
    for q in all_queries:
        if quran_top_k > 0:
            future_q = executor.submit(multi_store.search_quran, q, quran_top_k)
            futures[future_q] = (q, "quran")
        if tafseer_top_k > 0:
            future_t = executor.submit(multi_store.search_tafseer, q, tafseer_top_k)
            futures[future_t] = (q, "tafseer")
        if hadith_top_k > 0:
            future_h = executor.submit(multi_store.search_hadith, q, hadith_top_k)
            futures[future_h] = (q, "hadith")

    for future in as_completed(futures):
        q, source = futures[future]
        try:
            results = future.result()
        except Exception as e:
            log_search_error(source, q, e, {"phase": "dual_map1"})
            continue

        if source == "quran":
            for r in results:
                meta = r["metadata"]
                s_num = str(meta.get("surah_number", meta.get("surah", "")))
                a_num = str(meta.get("ayah_number", meta.get("ayah", "")))
                key = f"{s_num}_{a_num}"
                if key not in seen_quran:
                    seen_quran.add(key)
                    quran_best = max(quran_best, r["score"])
                    quran_results.append({
                        "type": "quran",
                        "surah_name": meta.get("surah_name", ""),
                        "surah_number": s_num,
                        "ayah_number": a_num,
                        "arabic_text": meta.get("arabic_text", ""),
                        "urdu_translation": meta.get("urdu_translation", ""),
                        "english_translation": meta.get("english_translation", ""),
                        "verse_key": f"{s_num}:{a_num}",
                        "score": r["score"]
                    })

        elif source == "hadith":
            for r in results:
                meta = r["metadata"]
                book = meta.get("book", meta.get("book_slug", ""))
                h_num = str(meta.get("hadith_number", meta.get("number", "")))
                key = f"{book}_{h_num}"
                if key not in seen_hadith:
                    seen_hadith.add(key)
                    hadith_best = max(hadith_best, r["score"])
                    hadith_results.append({
                        "type": "hadith",
                        "book": book,
                        "hadith_number": h_num,
                        "chapter": meta.get("chapter_number", meta.get("chapter", "")),
                        "text": meta.get("english_text", meta.get("text", "")),
                        "urdu_text": meta.get("urdu_text", ""),
                        "arabic_text": meta.get("arabic_text", ""),
                        "score": r["score"]
                    })

        elif source == "tafseer":
            for r in results:
                meta = r["metadata"]
                verse_key = meta.get("verse_key", "")
                scholar_slug = meta.get("scholar_slug", "")
                scholar_display = meta.get("scholar", SCHOLAR_MAP.get(scholar_slug, {}).get("name", scholar_slug))
                tafseer_key = f"{verse_key}_{scholar_slug}"

                if verse_key and tafseer_key not in seen_tafseer:
                    seen_tafseer.add(tafseer_key)
                    tafseer_best = max(tafseer_best, r["score"])
                    # Store minimal info; data completion will fetch full text
                    try:
                        surah, ayah = verse_key.split(":")
                        tafseer_results.append({
                            "type": "tafseer",
                            "verse_key": verse_key,
                            "surah": int(surah),
                            "ayah": int(ayah),
                            "scholar": scholar_display,
                            "scholar_slug": scholar_slug,
                            "text": meta.get("text", "")[:3000],
                            "chunks_count": meta.get("total_chunks", 1),
                            "score": r["score"]
                        })
                    except (ValueError, TypeError):
                        logger.warning(f"Invalid verse_key format: {verse_key}")

    logger.debug(f"MAP 1 vector search completed in {time.time() - search_start:.3f}s")

    # ─── MAP 2: Knowledge Fetch (direct ID lookup) ───
    knowledge_start = time.time()
    knowledge_count = 0

    # Fetch ayahs from direct_references
    for ref in direct_refs.get("ayahs", []):
        try:
            surah = int(ref.get("surah", 0))
            ayah = int(ref.get("ayah", 0))
            if surah < 1 or surah > 114 or ayah < 1:
                continue
            key = f"{surah}_{ayah}"
            if key not in seen_quran:
                result = multi_store.fetch_ayah(surah, ayah)
                if result:
                    meta = result["metadata"]
                    seen_quran.add(key)
                    knowledge_count += 1
                    quran_results.append({
                        "type": "quran",
                        "surah_name": meta.get("surah_name", ""),
                        "surah_number": str(surah),
                        "ayah_number": str(ayah),
                        "arabic_text": meta.get("arabic_text", ""),
                        "urdu_translation": meta.get("urdu_translation", ""),
                        "english_translation": meta.get("english_translation", ""),
                        "verse_key": f"{surah}:{ayah}",
                        "score": 0.60,
                        "direct_reference": True
                    })
        except (TypeError, ValueError) as e:
            logger.debug(f"Invalid ayah reference: {ref}: {e}")

    # Fetch hadith from direct_references
    for ref in direct_refs.get("hadith", []):
        try:
            book = ref.get("book", "")
            number = int(ref.get("number", 0))
            if not book or number < 1:
                continue
            key = f"{book}_{number}"
            if key not in seen_hadith:
                result = multi_store.fetch_hadith(book, number)
                if result:
                    meta = result["metadata"]
                    seen_hadith.add(key)
                    knowledge_count += 1
                    hadith_results.append({
                        "type": "hadith",
                        "book": meta.get("book", meta.get("book_slug", book)),
                        "hadith_number": str(number),
                        "chapter": meta.get("chapter_number", meta.get("chapter", "")),
                        "text": meta.get("english_text", meta.get("text", "")),
                        "urdu_text": meta.get("urdu_text", ""),
                        "arabic_text": meta.get("arabic_text", ""),
                        "score": 0.60,
                        "direct_reference": True
                    })
        except (TypeError, ValueError) as e:
            logger.debug(f"Invalid hadith reference: {ref}: {e}")

    logger.debug(f"MAP 2 knowledge fetch: {knowledge_count} items in {time.time() - knowledge_start:.3f}s")

    # ─── Data Completion: fetch full tafseers for found ayahs ───
    completion_start = time.time()
    completed_tafseers = {}  # verse_key -> {slug: full_text}

    # Collect all unique (surah, ayah) from quran results + tafseer results
    ayahs_to_complete = set()
    for r in quran_results:
        try:
            s, a = int(r["surah_number"]), int(r["ayah_number"])
            ayahs_to_complete.add((s, a))
        except (ValueError, TypeError):
            pass
    for r in tafseer_results:
        ayahs_to_complete.add((r["surah"], r["ayah"]))

    # Only complete data for top ayahs (limit to avoid too many Pinecone calls)
    # Prioritize by score
    scored_ayahs = []
    for s, a in ayahs_to_complete:
        vk = f"{s}:{a}"
        best_score = 0
        for r in quran_results:
            if r.get("verse_key") == vk:
                best_score = max(best_score, r["score"])
        for r in tafseer_results:
            if r.get("verse_key") == vk:
                best_score = max(best_score, r["score"])
        scored_ayahs.append((s, a, best_score))
    scored_ayahs.sort(key=lambda x: x[2], reverse=True)

    # Complete data for top 6 ayahs
    completion_futures = {}
    for s, a, _ in scored_ayahs[:6]:
        future = executor.submit(multi_store.complete_ayah_data, s, a, selected_scholars)
        completion_futures[future] = (s, a)

    for future in as_completed(completion_futures):
        s, a = completion_futures[future]
        try:
            completed = future.result()
            vk = f"{s}:{a}"

            # If we got ayah data but didn't have it in quran_results, add it
            if completed["ayah"] and f"{s}_{a}" not in seen_quran:
                meta = completed["ayah"]
                seen_quran.add(f"{s}_{a}")
                quran_results.append({
                    "type": "quran",
                    "surah_name": meta.get("surah_name", ""),
                    "surah_number": str(s),
                    "ayah_number": str(a),
                    "arabic_text": meta.get("arabic_text", ""),
                    "urdu_translation": meta.get("urdu_translation", ""),
                    "english_translation": meta.get("english_translation", ""),
                    "verse_key": vk,
                    "score": 0.35,
                    "cross_referenced": True
                })

            # Add completed tafseers (only for selected scholars)
            for slug, full_text in completed["tafseers"].items():
                if slug not in selected_scholars:
                    continue
                tafseer_key = f"{vk}_{slug}"
                if tafseer_key not in seen_tafseer and full_text.strip():
                    seen_tafseer.add(tafseer_key)
                    scholar_name = SCHOLAR_MAP.get(slug, {}).get("name", slug)
                    # Find existing score if tafseer was found via vector search
                    existing_score = 0.35
                    for t in tafseer_results:
                        if t.get("verse_key") == vk and t.get("scholar") == slug:
                            existing_score = t["score"]
                            break
                    tafseer_results.append({
                        "type": "tafseer",
                        "verse_key": vk,
                        "surah": s,
                        "ayah": a,
                        "scholar": scholar_name,
                        "scholar_slug": slug,
                        "text": full_text[:3000],
                        "chunks_count": -1,  # from completion
                        "score": existing_score,
                        "data_completed": True
                    })
        except Exception as e:
            logger.warning(f"Data completion failed for {s}:{a}: {e}")

    logger.debug(f"Data completion in {time.time() - completion_start:.3f}s")

    # ─── Scholar Filter ───
    # Remove tafseers not in selected_scholars
    # Map scholar display names to slugs for filtering
    slug_to_name = {slug: info["name"] for slug, info in SCHOLAR_MAP.items()}
    name_to_slug = {info["name"]: slug for slug, info in SCHOLAR_MAP.items()}

    filtered_tafseer = []
    for t in tafseer_results:
        scholar = t.get("scholar", "")
        slug = t.get("scholar_slug", "")
        # Check by slug first, then by name
        if slug and slug in selected_scholars:
            filtered_tafseer.append(t)
        elif scholar in name_to_slug and name_to_slug[scholar] in selected_scholars:
            t["scholar_slug"] = name_to_slug[scholar]
            filtered_tafseer.append(t)
        elif not slug and scholar not in name_to_slug:
            # Unknown scholar from old index — keep it
            filtered_tafseer.append(t)
    tafseer_results = filtered_tafseer

    # ─── Topic coherence: penalize off-topic results ───
    quran_results = apply_topic_coherence(quran_results, topic, "quran", keywords_english, keywords_urdu)
    hadith_results = apply_topic_coherence(hadith_results, topic, "hadith", keywords_english, keywords_urdu)
    tafseer_results = apply_topic_coherence(tafseer_results, topic, "tafseer", keywords_english, keywords_urdu)

    # ─── Score thresholding ───
    quran_results = [r for r in quran_results if r.get("cross_referenced") or r.get("direct_reference") or r.get("score", 0) >= 0.30]
    hadith_results = [r for r in hadith_results if r.get("cross_referenced") or r.get("direct_reference") or r.get("score", 0) >= 0.30]
    tafseer_results = [r for r in tafseer_results if r.get("cross_referenced") or r.get("data_completed") or r.get("score", 0) >= 0.28]

    # Apply authority boosting
    hadith_results = hybrid_search_service.boost_by_authority(hadith_results, "hadith")
    tafseer_results = hybrid_search_service.boost_by_authority(tafseer_results, "tafseer")

    # Deduplicate
    quran_results = hybrid_search_service.deduplicate_by_similarity(quran_results)
    hadith_results = hybrid_search_service.deduplicate_by_similarity(hadith_results)
    tafseer_results = hybrid_search_service.deduplicate_by_similarity(tafseer_results)

    # Sort and limit
    quran_results = sorted(quran_results, key=lambda x: x["score"], reverse=True)[:12]
    hadith_results = sorted(hadith_results, key=lambda x: x["score"], reverse=True)[:10]
    tafseer_results = sorted(tafseer_results, key=lambda x: x["score"], reverse=True)[:6]

    total = len(quran_results) + len(hadith_results) + len(tafseer_results)
    best = max(quran_best, hadith_best, tafseer_best) if any([quran_best, hadith_best, tafseer_best]) else 0
    quality = "excellent" if best >= 0.65 and total >= 8 else "good" if best >= 0.5 or total >= 5 else "adequate" if total >= 3 else "limited"

    # ─── Adaptive re-search: try related_topics before falling back to web ───
    if quality in ("limited", "adequate") and best < 0.45:
        related_topics = state.get("related_topics", [])
        if related_topics:
            extra_queries = related_topics[:3]
            logger.info(f"Adaptive re-search: quality={quality}, best={best:.2f}, trying {len(extra_queries)} related topics")
            extra_futures = {}
            for eq in extra_queries:
                if quran_top_k > 0:
                    f = executor.submit(multi_store.search_quran, eq, quran_top_k)
                    extra_futures[f] = (eq, "quran")
                if hadith_top_k > 0:
                    f = executor.submit(multi_store.search_hadith, eq, hadith_top_k)
                    extra_futures[f] = (eq, "hadith")
                if tafseer_top_k > 0:
                    f = executor.submit(multi_store.search_tafseer, eq, tafseer_top_k)
                    extra_futures[f] = (eq, "tafseer")
            for future in as_completed(extra_futures):
                eq, source = extra_futures[future]
                try:
                    results = future.result(timeout=8)
                except Exception as e:
                    logger.warning(f"Adaptive re-search error ({source}): {e}")
                    continue
                if source == "quran":
                    for r in results:
                        meta = r["metadata"]
                        key = f"{meta.get('surah_number', '')}_{meta.get('ayah_number', '')}"
                        if key not in seen_quran:
                            seen_quran.add(key)
                            quran_best = max(quran_best, r["score"])
                            quran_results.append({"type": "quran", "surah_name": meta.get("surah_name", ""), "surah_number": str(meta.get("surah_number", "")), "ayah_number": str(meta.get("ayah_number", "")), "arabic_text": meta.get("arabic_text", ""), "urdu_translation": meta.get("urdu_translation", ""), "english_translation": meta.get("english_translation", ""), "verse_key": f"{meta.get('surah_number', '')}:{meta.get('ayah_number', '')}", "score": r["score"]})
                elif source == "hadith":
                    for r in results:
                        meta = r["metadata"]
                        key = f"{meta.get('book', '')}_{meta.get('hadith_number', '')}"
                        if key not in seen_hadith:
                            seen_hadith.add(key)
                            hadith_best = max(hadith_best, r["score"])
                            hadith_results.append({"type": "hadith", "book": meta.get("book", meta.get("book_slug", "")), "hadith_number": str(meta.get("hadith_number", "")), "chapter": meta.get("chapter_number", ""), "text": meta.get("english_text", meta.get("text", "")), "urdu_text": meta.get("urdu_text", ""), "arabic_text": meta.get("arabic_text", ""), "score": r["score"]})
                elif source == "tafseer":
                    for r in results:
                        meta = r["metadata"]
                        key = f"{meta.get('verse_key', '')}_{meta.get('scholar_slug', '')}"
                        if key not in seen_tafseer:
                            seen_tafseer.add(key)
                            tafseer_best = max(tafseer_best, r["score"])
                            tafseer_results.append({"type": "tafseer", "scholar": meta.get("scholar", ""), "scholar_slug": meta.get("scholar_slug", ""), "verse_key": meta.get("verse_key", ""), "text": meta.get("text", ""), "score": r["score"]})
            # Re-sort and re-limit
            quran_results = sorted(quran_results, key=lambda x: x.get("score", 0), reverse=True)[:12]
            hadith_results = sorted(hadith_results, key=lambda x: x.get("score", 0), reverse=True)[:10]
            tafseer_results = sorted(tafseer_results, key=lambda x: x.get("score", 0), reverse=True)[:6]
            # Recompute quality
            total = len(quran_results) + len(hadith_results) + len(tafseer_results)
            best = max(quran_best, hadith_best, tafseer_best) if any([quran_best, hadith_best, tafseer_best]) else 0
            quality = "excellent" if best >= 0.65 and total >= 8 else "good" if best >= 0.5 or total >= 5 else "adequate" if total >= 3 else "limited"
            logger.info(f"After adaptive re-search: {total} results (quality: {quality})")

    logger.info(f"Dual-path search complete: {total} results (quality: {quality}, knowledge: {knowledge_count})")

    scholars_found = list(set([t.get("scholar", "") for t in tafseer_results]))
    message = AgentMessage(
        agent="SearchCoordinator",
        content=f"Found {len(quran_results)} Quran verses, {len(hadith_results)} Hadith, {len(tafseer_results)} Tafseer from {len(scholars_found)} scholars. Quality: {quality}",
        data={"total": total, "quality": quality, "scholars": scholars_found}
    )

    return {
        "quran_results": quran_results,
        "quran_best_score": quran_best,
        "hadith_results": hadith_results,
        "hadith_best_score": hadith_best,
        "tafseer_results": tafseer_results,
        "tafseer_best_score": tafseer_best,
        "search_quality": quality,
        "messages": [message]
    }


# Keep old function names for compatibility
intelligent_search = dual_path_search
fast_search = dual_path_search


def relevance_filter(state: QuranAgentState) -> dict:
    """
    Post-retrieval LLM relevance filter.

    Uses a single gpt-4o-mini call to validate that search results
    actually relate to the user's specific question topic.
    This prevents irrelevant results (e.g., food halal/haram for a music query).

    Fail-open: if the LLM call fails, all results pass through unchanged.
    """
    query = state["query"]
    topic = state.get("topic", "")
    query_intent = state.get("query_intent", "")
    quran = state.get("quran_results", [])
    hadith = state.get("hadith_results", [])
    tafseer = state.get("tafseer_results", [])

    total = len(quran) + len(hadith) + len(tafseer)

    # Skip filtering for direct lookups (user asked for specific verse/hadith)
    if query_intent in ("verse_lookup", "hadith_lookup"):
        logger.info(f"Relevance filter skipped: direct {query_intent}")
        return {"relevance_filter_stats": {"skipped": True, "reason": query_intent}}

    # Skip if very few results (nothing meaningful to filter)
    if total <= 2:
        logger.info(f"Relevance filter skipped: only {total} results")
        return {"relevance_filter_stats": {"skipped": True, "reason": "too_few_results"}}

    # ALL results go through the relevance filter (including cross-referenced)
    # Cross-referenced results only bypass score thresholding, not relevance filtering

    # Build result descriptions for the LLM with enough text to judge relevance
    items = []
    for i, r in enumerate(quran):
        items.append({
            "id": f"q{i}",
            "type": "quran",
            "ref": f"Surah {r.get('surah_name', '')} ({r.get('surah_number', '')}:{r.get('ayah_number', '')})",
            "text": (r.get("english_translation", "") or r.get("urdu_translation", "") or r.get("arabic_text", ""))[:400]
        })
    for i, r in enumerate(hadith):
        chapter = r.get("chapter", "")
        items.append({
            "id": f"h{i}",
            "type": "hadith",
            "ref": f"{r.get('book', '')} #{r.get('hadith_number', '')}",
            "chapter": chapter,
            "text": (r.get("text", "") or "")[:600]
        })
    for i, r in enumerate(tafseer):
        items.append({
            "id": f"t{i}",
            "type": "tafseer",
            "ref": f"{r.get('scholar', '')} on {r.get('verse_key', '')}",
            "text": (r.get("text", "") or "")[:600]
        })

    prompt = f"""You are a VERY STRICT relevance judge for an Islamic Q&A system. Your job is to aggressively filter out anything not directly relevant.

USER QUESTION: {query}
SPECIFIC TOPIC: {topic}

For each result, ask: "Does this result SPECIFICALLY and DIRECTLY answer the user's exact question about {topic}?"

STRICT RULES — mark as IRRELEVANT if ANY of these apply:
- The text discusses the BROAD CATEGORY but not the SPECIFIC question (e.g., general "fasting" hadith for a question about "iftar timing")
- The text is about a RELATED but DIFFERENT sub-topic (e.g., "fasting rewards" for "when to break fast")
- The text only contains vague, general spiritual guidance without specific information about "{topic}"
- The text is about a completely different topic that happens to share some keywords
- Short or vague verses that don't provide specific guidance on "{topic}"
- Duplicate or near-identical content to another result (keep only the most relevant one)

Mark as RELEVANT ONLY if:
- The text DIRECTLY provides specific information, rulings, or evidence about "{topic}"
- The text would be essential to include in a focused answer about "{topic}"

AIM: Keep only the 3-6 MOST relevant results. Be aggressive — quality over quantity.

RESULTS:
{json.dumps(items, ensure_ascii=False)}

Return JSON only - list the IDs that are IRRELEVANT:
{{"irrelevant": ["q2", "h5"]}}"""

    try:
        # Use temperature=0 for deterministic, consistent filtering
        filter_llm = ChatOpenAI(model=settings.model, api_key=settings.openai_api_key, temperature=0.0)
        response = filter_llm.invoke([HumanMessage(content=prompt)])
        content = response.content.strip()
        if content.startswith("```"):
            content = content.split("```")[1]
            if content.startswith("json"):
                content = content[4:]
        result = json.loads(content)
        irrelevant_ids = set(result.get("irrelevant", []))
    except Exception as e:
        # Fail-open: on any error, pass all results through unchanged
        logger.warning(f"Relevance filter failed (passing all through): {e}")
        return {"relevance_filter_stats": {"skipped": True, "reason": "error", "error": str(e)}}

    # Filter ALL results — remove only the definitely irrelevant ones
    filtered_quran = [r for i, r in enumerate(quran) if f"q{i}" not in irrelevant_ids]
    filtered_hadith = [r for i, r in enumerate(hadith) if f"h{i}" not in irrelevant_ids]
    filtered_tafseer = [r for i, r in enumerate(tafseer) if f"t{i}" not in irrelevant_ids]

    kept = len(filtered_quran) + len(filtered_hadith) + len(filtered_tafseer)
    removed = total - kept
    logger.info(f"Relevance filter: {total} -> {kept} results ({removed} removed for query: '{query[:50]}')")

    return {
        "quran_results": filtered_quran,
        "hadith_results": filtered_hadith,
        "tafseer_results": filtered_tafseer,
        "relevance_filter_stats": {
            "total_before": total,
            "total_after": kept,
            "removed": removed,
            "quran_kept": len(filtered_quran),
            "hadith_kept": len(filtered_hadith),
            "tafseer_kept": len(filtered_tafseer),
        },
        "messages": [AgentMessage(
            agent="RelevanceFilter",
            content=f"Validated relevance: kept {kept}/{total} results for topic '{topic}'",
            data={"removed": removed, "kept": kept}
        )]
    }


def comprehensive_synthesize(state: QuranAgentState) -> dict:
    """
    Enhanced synthesis that includes ALL relevant references.
    """
    query = state["query"]
    topic = state.get("topic", "")
    quran = state.get("quran_results", [])
    hadith = state.get("hadith_results", [])
    tafseer = state.get("tafseer_results", [])
    web = state.get("web_results", [])
    messages = state.get("messages", [])

    # Per-source display thresholds (tafseer scores naturally lower)
    quran = [r for r in quran if r.get("score", 0) >= 0.45 or r.get("direct_reference")]
    hadith = [r for r in hadith if r.get("score", 0) >= 0.40 or r.get("direct_reference")]
    tafseer = [r for r in tafseer if r.get("score", 0) >= 0.35 or r.get("direct_reference")]

    # Language config
    lang = state.get("response_language", DEFAULT_RESPONSE_LANGUAGE)
    cfg = LANGUAGE_CONFIG.get(lang, LANGUAGE_CONFIG[DEFAULT_RESPONSE_LANGUAGE])

    # Build numbered source context for LLM — includes Arabic text from DB
    source_blocks = []
    src_idx = 1
    for r in quran[:4]:
        ref = f"Surah {r['surah_name']} ({r['surah_number']}:{r['ayah_number']})"
        block = f"[{src_idx}] QURAN — {ref}"
        if r.get('arabic_text'):
            block += f"\n  Arabic: {r['arabic_text']}"
        if r.get('urdu_translation'):
            block += f"\n  Urdu: {r['urdu_translation']}"
        if r.get('english_translation'):
            block += f"\n  English: {r['english_translation'][:200]}"
        source_blocks.append(block)
        src_idx += 1
    for r in hadith[:4]:
        ref = f"{r['book']} #{r['hadith_number']}"
        block = f"[{src_idx}] HADITH — {ref}"
        if r.get('text'):
            block += f"\n  Text: {r['text'][:300]}"
        source_blocks.append(block)
        src_idx += 1
    for r in tafseer[:3]:
        scholar_slug = r.get('scholar_slug', '')
        scholar_display = SCHOLAR_MAP.get(scholar_slug, {}).get("name", r.get('scholar', 'Scholar'))
        ref = f"{scholar_display} — {r['verse_key']}"
        block = f"[{src_idx}] TAFSEER — {ref}"
        if r.get('text'):
            block += f"\n  Text: {r['text'][:400]}"
        source_blocks.append(block)
        src_idx += 1

    has_relevant_sources = bool(quran or hadith or tafseer)
    sources_context = "\n\n".join(source_blocks) if source_blocks else "No sources found."

    if has_relevant_sources:
        prompt = f"""You are an Islamic scholar assistant. Write a UNIFIED, flowing answer using the database sources below.

DATABASE SOURCES (Arabic text is authentic — copy EXACTLY as provided):
{sources_context}

QUESTION: {query}

CRITICAL RULES:
1. Write ONE integrated response in {cfg['prompt_lang']} — do NOT split into separate Quran/Hadith/Tafseer sections
2. Place Arabic ayat INLINE where they support your point — copy Arabic text EXACTLY from sources above
3. After each Arabic ayat, put the translation in parentheses on the next line
4. Reference hadith naturally in your explanation (e.g., "Bukhari #1954 mein aaya hai ke...")
5. Only use sources that DIRECTLY answer "{query}" — skip any irrelevant ones completely
6. It is NOT compulsory to use every source — only include what's relevant
7. Use **bold** for key Islamic terms, rulings, and important concepts
8. Keep response CONCISE — maximum 6-8 lines of explanation. Be direct.
9. Start with the direct answer, then provide supporting evidence
10. Do NOT add any source that is not provided above — only use database sources

FORMAT EXAMPLE:
**Iftar** ka waqt **suraj ghuroob** hone par shuru hota hai. Allah Ta'ala ne farmaya:

{r'ثُمَّ أَتِمُّوا۟ ٱلصِّيَامَ إِلَى ٱلَّيْلِ' if quran else '(example)'}
(phir raat tak rozay poore karo — Al-Baqara 2:187)

**Nabi ﷺ** ne bhi farmaya ke jab raat aa jaye aur din chala jaye...

{cfg['disclaimer']}"""
    else:
        prompt = f"""You are an Islamic scholar assistant. No directly relevant Quran verses, Hadith, or Tafseer were found in the database for this specific question.

QUESTION: {query}

INSTRUCTIONS:
1. Provide a helpful answer in {cfg['prompt_lang']} based on general Islamic scholarly consensus
2. Be HONEST that specific database references were not found
3. Use **bold** for key terms
4. Keep it concise — max 6-8 lines
5. Do NOT fabricate Quran/Hadith references

{cfg['no_sources_disclaimer']}"""

    response = llm.invoke([HumanMessage(content=prompt)])
    answer_text = response.content

    # Verify citations in the response
    verification = verify_response_citations(answer_text, quran, hadith)
    logger.info(f"Citation verification: {verification.verification_rate:.2%} ({len(verification.verified_citations)} verified, {len(verification.unverified_citations)} unverified)")

    # Calculate confidence score
    authority_scores = [
        r.get("authority_boost", 1.0)
        for r in hadith + tafseer
        if r.get("authority_boost")
    ]
    confidence = calculate_confidence(
        state,
        citation_rate=verification.verification_rate,
        authority_scores=authority_scores if authority_scores else None
    )
    logger.info(f"Confidence score: {confidence.overall:.0%} ({confidence.tier})")

    # Add verification warnings to answer if needed
    if verification.unverified_citations and verification.verification_rate < 0.9:
        unverified_refs = [c["reference"] for c in verification.unverified_citations[:3]]
        answer_text += "\n\n" + cfg["verification_note"].format(refs=', '.join(unverified_refs))

    # Build comprehensive sources list with full metadata
    # All sources here passed the relevance filter and are displayed in pre-built sections
    sources = []
    for r in quran[:4]:
        ref = f"Surah {r['surah_name']} ({r['surah_number']}:{r['ayah_number']})"
        sources.append({
            "type": "quran",
            "reference": ref,
            "score": r['score'],
            "used_in_response": True,
            "arabic_text": r.get('arabic_text', ''),
            "urdu_translation": r.get('urdu_translation', ''),
            "surah_name": r.get('surah_name', ''),
            "surah_number": r.get('surah_number', ''),
            "ayah_number": r.get('ayah_number', ''),
        })
    for r in hadith[:4]:
        ref = f"{r['book']} #{r['hadith_number']}"
        sources.append({
            "type": "hadith",
            "reference": ref,
            "score": r['score'],
            "used_in_response": True,
            "text": r.get('text', ''),
            "arabic_text": r.get('arabic_text', ''),
            "book": r.get('book', ''),
            "hadith_number": r.get('hadith_number', ''),
            "chapter": r.get('chapter', ''),
        })
    for r in tafseer[:3]:
        scholar_slug = r.get('scholar_slug', '')
        scholar_display = SCHOLAR_MAP.get(scholar_slug, {}).get("name", r.get('scholar', 'Scholar'))
        ref = f"{scholar_display} - {r['verse_key']}"
        sources.append({
            "type": "tafseer",
            "reference": ref,
            "score": r['score'],
            "used_in_response": True,
            "text": r.get('text', '')[:2000],
            "scholar": scholar_display,
            "verse_key": r.get('verse_key', ''),
        })
    for r in web[:2]:
        ref = r['title'][:50]
        used = ref in answer_text
        sources.append({
            "type": "web",
            "reference": ref,
            "score": 0.0,
            "used_in_response": used,
        })

    return {
        "final_answer": answer_text,
        "sources_used": sources,
        "is_complete": True,
        "citation_verification": {
            "rate": verification.verification_rate,
            "verified": len(verification.verified_citations),
            "unverified": len(verification.unverified_citations),
            "warnings": verification.warnings
        },
        "confidence": {
            "overall": confidence.overall,
            "tier": confidence.tier,
            "breakdown": {
                "intent": confidence.intent_confidence,
                "search": confidence.search_confidence,
                "citation": confidence.citation_confidence,
                "coverage": confidence.coverage_confidence,
                "authority": confidence.authority_confidence,
            },
            "warnings": confidence.warnings,
            "explanation": confidence.explanation,
        },
        "messages": [AgentMessage(
            agent="Synthesis",
            content=f"Comprehensive answer from {len(quran)} Quran + {len(hadith)} Hadith + {len(tafseer)} Tafseer references (Confidence: {confidence.tier}, Verification: {verification.verification_rate:.0%})",
            data={"quran_count": len(quran), "hadith_count": len(hadith), "tafseer_count": len(tafseer), "verification_rate": verification.verification_rate, "confidence": confidence.overall}
        )]
    }


# Keep old function name for compatibility
fast_synthesize = comprehensive_synthesize
