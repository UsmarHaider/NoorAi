"""
Ingest Islamic Data into Pinecone

Adds Hadith and Tafseer data with proper metadata for better search.
"""

import json
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.services.vector_store import vector_store
from app.services.embeddings import embedding_service

DATA_DIR = Path(__file__).parent.parent / "data"


def chunk_text(text: str, max_chars: int = 1500) -> list[str]:
    """Split text into chunks."""
    if not text or len(text) <= max_chars:
        return [text] if text else []

    chunks = []
    sentences = text.replace(". ", ".|").replace("۔ ", "۔|").split("|")
    current = ""

    for sentence in sentences:
        if len(current) + len(sentence) < max_chars:
            current += sentence
        else:
            if current:
                chunks.append(current.strip())
            current = sentence

    if current:
        chunks.append(current.strip())

    return chunks if chunks else [text[:max_chars]]


def ingest_hadith(file_path: str, source_filter: str = "hadith"):
    """Ingest hadith data into Pinecone."""
    print(f"\n📜 Ingesting {file_path}...")

    with open(file_path, "r", encoding="utf-8") as f:
        hadiths = json.load(f)

    print(f"  Found {len(hadiths)} hadiths")

    documents = []
    for h in hadiths:
        hadith_num = h.get("hadith_number", 0)
        book = h.get("book", "Unknown")
        arabic = h.get("arabic", "")
        text = h.get("text", "")
        chapter = h.get("chapter", "")

        # Combine text for embedding
        full_text = f"{arabic} {text}".strip()
        if not full_text:
            continue

        # Create document
        doc_id = f"hadith_{book.lower().replace(' ', '_')}_{hadith_num}"

        documents.append({
            "id": doc_id,
            "text": full_text[:2000],  # Limit text size
            "metadata": {
                "type": "hadith",
                "source": "hadith",
                "book": book,
                "hadith_number": hadith_num,
                "chapter": chapter[:200] if chapter else "",
                "arabic_text": arabic[:500] if arabic else "",
                "text": text[:1000] if text else "",
            }
        })

    # Ingest in batches
    batch_size = 50
    total = 0

    for i in range(0, len(documents), batch_size):
        batch = documents[i:i + batch_size]
        try:
            vector_store.upsert_documents(batch)
            total += len(batch)
            if total % 200 == 0:
                print(f"  Progress: {total}/{len(documents)}")
        except Exception as e:
            print(f"  Error at batch {i}: {e}")

    print(f"  ✓ Ingested {total} hadiths")
    return total


def ingest_tafseer(file_path: str, scholar: str):
    """Ingest tafseer data with chunking."""
    print(f"\n📚 Ingesting {file_path} ({scholar})...")

    with open(file_path, "r", encoding="utf-8") as f:
        tafseer_data = json.load(f)

    print(f"  Found {len(tafseer_data)} entries")

    documents = []

    for entry in tafseer_data:
        text = entry.get("text", "")
        if not text:
            continue

        surah = entry.get("surah", 0)
        ayah = entry.get("ayah", 0)
        verse_key = entry.get("verse_key", f"{surah}:{ayah}")

        # Chunk long tafseer
        chunks = chunk_text(text, max_chars=1500)

        for idx, chunk in enumerate(chunks):
            doc_id = f"tafseer_{scholar.lower().replace(' ', '_')}_{verse_key.replace(':', '_')}_{idx}"

            documents.append({
                "id": doc_id,
                "text": chunk,
                "metadata": {
                    "type": "tafseer",
                    "source": "tafseer",
                    "scholar": scholar,
                    "surah": surah,
                    "ayah": ayah,
                    "verse_key": verse_key,
                    "chunk_index": idx,
                    "total_chunks": len(chunks),
                }
            })

    # Ingest in batches
    batch_size = 30
    total = 0

    for i in range(0, len(documents), batch_size):
        batch = documents[i:i + batch_size]
        try:
            vector_store.upsert_documents(batch)
            total += len(batch)
            if total % 100 == 0:
                print(f"  Progress: {total}/{len(documents)}")
        except Exception as e:
            print(f"  Error at batch {i}: {e}")

    print(f"  ✓ Ingested {total} tafseer chunks")
    return total


def main():
    print("="*60)
    print("🕌 Islamic Data Ingestion")
    print("="*60)

    total_ingested = 0

    # Ingest Sahih Bukhari
    bukhari_file = DATA_DIR / "sahih_bukhari_full.json"
    if bukhari_file.exists():
        total_ingested += ingest_hadith(str(bukhari_file))

    # Ingest Sahih Muslim
    muslim_file = DATA_DIR / "sahih_muslim_full.json"
    if muslim_file.exists():
        total_ingested += ingest_hadith(str(muslim_file))

    # Ingest Bayan ul Quran (Dr. Israr Ahmed)
    bayan_file = DATA_DIR / "bayan_ul_quran.json"
    if bayan_file.exists():
        total_ingested += ingest_tafseer(str(bayan_file), "Dr. Israr Ahmed")

    # Ingest Ibn Kathir Urdu
    ibn_kathir_urdu_file = DATA_DIR / "ibn_kathir_urdu.json"
    if ibn_kathir_urdu_file.exists():
        total_ingested += ingest_tafseer(str(ibn_kathir_urdu_file), "Ibn Kathir")

    # Ingest Fi Zilal al-Quran (Syed Qutb)
    fi_zilal_file = DATA_DIR / "fi_zilal_quran.json"
    if fi_zilal_file.exists():
        total_ingested += ingest_tafseer(str(fi_zilal_file), "Syed Qutb")

    # Ingest existing tafseer sample (Ibn Kathir English)
    ibn_kathir_file = DATA_DIR / "tafseer_sample.json"
    if ibn_kathir_file.exists():
        total_ingested += ingest_tafseer(str(ibn_kathir_file), "Ibn Kathir English")

    print("\n" + "="*60)
    print(f"✅ Total ingested: {total_ingested} documents")
    print("="*60)


if __name__ == "__main__":
    main()
