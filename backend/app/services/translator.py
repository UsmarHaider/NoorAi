"""
Roman Urdu to Urdu Script Translator

Uses OpenAI to translate Roman Urdu queries to proper Urdu script
for better semantic matching with embeddings.
"""

from openai import OpenAI
from functools import lru_cache
from typing import Optional
from app.core.config import get_settings
from app.core.logging import agent_logger as logger

settings = get_settings()
client = OpenAI(api_key=settings.openai_api_key)


# Common Islamic terms mapping (fast lookup)
ROMAN_TO_URDU_MAP = {
    # Prayer
    "namaz": "نماز",
    "salah": "صلاۃ",
    "salat": "صلاۃ",
    "namazein": "نمازیں",

    # Fasting
    "roza": "روزہ",
    "rozay": "روزے",
    "saum": "صوم",
    "fasting": "روزہ",

    # Pilgrimage
    "hajj": "حج",
    "umrah": "عمرہ",
    "haj": "حج",

    # Charity
    "zakat": "زکوٰۃ",
    "zakaat": "زکوٰۃ",
    "sadqa": "صدقہ",
    "sadqah": "صدقہ",

    # Faith
    "iman": "ایمان",
    "imaan": "ایمان",
    "taqwa": "تقویٰ",
    "tauheed": "توحید",
    "shirk": "شرک",

    # Virtues
    "sabr": "صبر",
    "shukr": "شکر",
    "tawakkul": "توکل",
    "ikhlas": "اخلاص",
    "taubah": "توبہ",
    "tauba": "توبہ",

    # Quran/Hadith
    "quran": "قرآن",
    "hadith": "حدیث",
    "hadees": "حدیث",
    "surah": "سورۃ",
    "ayat": "آیت",
    "ayah": "آیت",

    # General
    "allah": "اللہ",
    "rasool": "رسول",
    "nabi": "نبی",
    "jannat": "جنت",
    "jahannam": "جہنم",
    "gunah": "گناہ",
    "sawab": "ثواب",
    "dua": "دعا",
    "ibadat": "عبادت",
    "ahmiyat": "اہمیت",
    "farz": "فرض",
    "wajib": "واجب",
    "sunnat": "سنت",
    "haram": "حرام",
    "halal": "حلال",
    "musalman": "مسلمان",
    "islam": "اسلام",
    "deen": "دین",
    "akhirat": "آخرت",
    "qiyamat": "قیامت",
    "maut": "موت",
    "zindagi": "زندگی",
    "amal": "عمل",
    "niyat": "نیت",
    "wuzu": "وضو",
    "wudu": "وضو",
    "ghusl": "غسل",
    "masjid": "مسجد",
    "kaaba": "کعبہ",
    "makkah": "مکہ",
    "madina": "مدینہ",

    # Namaz specific
    "asr": "عصر",
    "zuhr": "ظہر",
    "maghrib": "مغرب",
    "isha": "عشاء",
    "fajr": "فجر",
    "qaza": "قضا",
    "jamaat": "جماعت",
    "rakat": "رکعت",
    "sajda": "سجدہ",
    "ruku": "رکوع",
    "qiyam": "قیام",
    "tashahhud": "تشہد",
    "salam": "سلام",
    "taraweeh": "تراویح",
    "tarawih": "تراویح",
    "taraveeh": "تراویح",
    "witr": "وتر",
    "tahajjud": "تہجد",
    "qiyamulail": "قیام اللیل",
    "qiyam ul lail": "قیام اللیل",
    "nafil": "نفل",
    "nawafil": "نوافل",
    "sunnah": "سنت",
    "itikaaf": "اعتکاف",
    "itikaf": "اعتکاف",
    "laylatul qadr": "لیلۃ القدر",
    "shab e qadr": "شب قدر",
    "sehri": "سحری",
    "iftar": "افطار",

    # Music/Entertainment
    "music": "موسیقی",
    "museeqi": "موسیقی",
    "gaana": "گانا",
    "gana": "گانا",
    "naghmay": "نغمے",
    "daff": "دف",
    "duff": "دف",
    "bajana": "بجانا",
    "sunna": "سننا",
    "gaane": "گانے",
    "film": "فلم",
    "drama": "ڈرامہ",
    "song": "گانا",
    "singing": "گانا",
    "instrument": "ساز",
    "saaz": "ساز",

    # Trading/Finance
    "trading": "تجارت",
    "crypto": "کرپٹو",
    "riba": "ربا",
    "sood": "سود",
    "interest": "سود",
    "business": "کاروبار",
    "tijarat": "تجارت",
    "paisa": "پیسہ",
    "kamai": "کمائی",
    "munafa": "منافع",

    # Family/Relations
    "nikah": "نکاح",
    "talaq": "طلاق",
    "mahr": "مہر",
    "walima": "ولیمہ",
    "walidain": "والدین",
    "aulaad": "اولاد",
    "rishtay": "رشتے",

    # Food
    "khana": "کھانا",
    "gosht": "گوشت",
    "zabeeha": "ذبیحہ",
    "makrooh": "مکروہ",
    "mubah": "مباح",

    # Death/Afterlife
    "kafan": "کفن",
    "dafan": "دفن",
    "namaze janaza": "نماز جنازہ",
    "qabr": "قبر",
    "barzakh": "برزخ",

    # Common questions
    "kya": "کیا",
    "kaise": "کیسے",
    "kyun": "کیوں",
    "kab": "کب",
    "kon": "کون",
    "kitna": "کتنا",

    # Additional Islamic terms
    "ilm": "علم",
    "hikmat": "حکمت",
    "adl": "عدل",
    "insaf": "انصاف",
    "zulm": "ظلم",
    "ihsan": "احسان",
    "akhlaq": "اخلاق",
    "adab": "ادب",
    "hayaa": "حیاء",
    "khauf": "خوف",
    "rajaa": "رجاء",
    "umeed": "امید",
    "mohabbat": "محبت",
    "khuloos": "خلوص",
    "sidq": "صدق",
    "jhoot": "جھوٹ",
    "chughlkhori": "چغلخوری",
    "gheebat": "غیبت",
    "hasad": "حسد",
    "takabbur": "تکبر",
    "riyakari": "ریاکاری",
    "nafarmani": "نافرمانی",
    "itaat": "اطاعت",
    "farmanbardari": "فرمانبرداری",

    # Quranic terms
    "tilawat": "تلاوت",
    "tajweed": "تجوید",
    "hifz": "حفظ",
    "tafseer": "تفسیر",
    "mufassir": "مفسر",
    "muhaddis": "محدث",
    "faqeeh": "فقیہ",
    "mufti": "مفتی",
    "ulama": "علماء",
    "aalim": "عالم",
    "talibeilm": "طالب علم",

    # Actions/Deeds
    "zikr": "ذکر",
    "tasbeeh": "تسبیح",
    "hamd": "حمد",
    "durood": "درود",
    "istigfar": "استغفار",
    "tahleel": "تہلیل",
    "takbeer": "تکبیر",
    "tahmeed": "تحمید",

    # Social
    "huqooq": "حقوق",
    "farz": "فرض",
    "zimmedari": "ذمہ داری",
    "khidmat": "خدمت",
    "sila rahmi": "صلہ رحمی",
    "qata rahmi": "قطع رحمی",
    "mehman nawazi": "مہمان نوازی",
    "padosi": "پڑوسی",
    "yateem": "یتیم",
    "miskeen": "مسکین",
    "faqeer": "فقیر",
    "mazloom": "مظلوم",
    "zalim": "ظالم",

    # Times
    "subah": "صبح",
    "sham": "شام",
    "raat": "رات",
    "din": "دن",
    "jummah": "جمعہ",
    "ramadan": "رمضان",
    "shaban": "شعبان",
    "muharram": "محرم",
    "zilhajj": "ذوالحجہ",
    "eid": "عید",

    # Concepts
    "barkat": "برکت",
    "rehmat": "رحمت",
    "maghfirat": "مغفرت",
    "najaat": "نجات",
    "hidayat": "ہدایت",
    "gumrahi": "گمراہی",
    "fitna": "فتنہ",
    "azaab": "عذاب",
    "jaza": "جزا",
    "hisaab": "حساب",
    "aakhirat": "آخرت",
}


def quick_translate(text: str) -> str:
    """
    Quick translation using dictionary lookup.
    Replaces known Roman Urdu words with Urdu script.
    """
    words = text.lower().split()
    translated = []

    for word in words:
        # Remove common punctuation
        clean_word = word.strip("?,.")
        if clean_word in ROMAN_TO_URDU_MAP:
            translated.append(ROMAN_TO_URDU_MAP[clean_word])
        else:
            translated.append(word)

    return " ".join(translated)


@lru_cache(maxsize=5000)  # Expanded from 500 to 5000 for better hit rate
def translate_roman_to_urdu(text: str) -> str:
    """
    Translate Roman Urdu to Urdu script using OpenAI.
    Results are cached for efficiency.
    """
    # First try quick dictionary lookup
    quick_result = quick_translate(text)

    # If significant translation happened, use it
    if quick_result != text.lower():
        return quick_result

    # Use OpenAI for complex translation
    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{
                "role": "user",
                "content": f"""Translate this Roman Urdu text to Urdu script.
Only return the Urdu script translation, nothing else.

Roman Urdu: {text}

Urdu Script:"""
            }],
            temperature=0.1,
            max_tokens=200
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        logger.warning(f"Translation error: {e}")
        return quick_result


def get_translation_cache_stats() -> dict:
    """
    Get translation cache statistics.

    Returns:
        Dict with cache hits, misses, and hit rate
    """
    info = translate_roman_to_urdu.cache_info()
    total = info.hits + info.misses
    return {
        "hits": info.hits,
        "misses": info.misses,
        "size": info.currsize,
        "maxsize": info.maxsize,
        "hit_rate": info.hits / total if total > 0 else 0.0
    }


def clear_translation_cache():
    """Clear the translation cache."""
    translate_roman_to_urdu.cache_clear()
    logger.info("Translation cache cleared")


def get_search_queries(query: str) -> list[str]:
    """
    Generate multiple search query variations for better matching.

    Returns:
        List of queries in different formats for searching
    """
    queries = [query]  # Original

    # Quick dictionary translation
    quick_trans = quick_translate(query)
    if quick_trans != query.lower():
        queries.append(quick_trans)

    # Full Urdu translation
    try:
        urdu_trans = translate_roman_to_urdu(query)
        if urdu_trans and urdu_trans not in queries:
            queries.append(urdu_trans)
    except:
        pass

    return queries
