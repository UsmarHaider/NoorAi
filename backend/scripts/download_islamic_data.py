"""
Download Islamic Data for Quran AI System

Sources:
1. Quran with multiple Urdu translations
2. Sahih Bukhari (complete with Urdu)
3. Sahih Muslim (complete with Urdu)
4. Tafaseer (Ibn Kathir, Tafheem ul Quran)
"""

import json
import httpx
import asyncio
from pathlib import Path

DATA_DIR = Path(__file__).parent.parent / "data"
DATA_DIR.mkdir(exist_ok=True)


async def download_quran_translations():
    """Download Quran with multiple Urdu translations."""
    print("\n📖 Downloading Quran translations...")

    translations = {
        "jalandhry": "ur.jalandhry",      # Fateh Muhammad Jalandhry
        "junagarhi": "ur.junagarhi",       # Muhammad Junagarhi
        "maududi": "ur.maududi",           # Maulana Maududi
        "ahmedali": "ur.ahmedali",         # Ahmed Ali
    }

    all_ayat = []

    async with httpx.AsyncClient(timeout=60.0) as client:
        for name, edition in translations.items():
            try:
                print(f"  Downloading {name}...")
                url = f"https://api.alquran.cloud/v1/quran/{edition}"
                response = await client.get(url)
                data = response.json()

                if data.get("status") == "OK":
                    for surah in data["data"]["surahs"]:
                        for ayah in surah["ayahs"]:
                            all_ayat.append({
                                "surah_number": surah["number"],
                                "surah_name": surah["englishName"],
                                "surah_name_arabic": surah["name"],
                                "ayah_number": ayah["numberInSurah"],
                                "text": ayah["text"],
                                "translator": name,
                                "type": "quran_translation"
                            })
                    print(f"    ✓ {name}: {len(data['data']['surahs'])} surahs")
            except Exception as e:
                print(f"    ✗ {name}: {e}")

    # Save
    output_file = DATA_DIR / "quran_translations.json"
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(all_ayat, f, ensure_ascii=False, indent=2)
    print(f"  💾 Saved {len(all_ayat)} translations to {output_file}")

    return all_ayat


async def download_hadith_collection(collection: str, book_name: str):
    """Download complete hadith collection."""
    print(f"\n📜 Downloading {book_name}...")

    hadiths = []
    base_url = f"https://cdn.jsdelivr.net/gh/fawazahmed0/hadith-api@1/editions/{collection}"

    async with httpx.AsyncClient(timeout=60.0) as client:
        try:
            # Get index
            index_url = f"{base_url}.json"
            response = await client.get(index_url)
            data = response.json()

            collection_data = data.get("hadiths", data.get(collection, []))

            if isinstance(collection_data, list):
                for h in collection_data:
                    hadiths.append({
                        "book": book_name,
                        "hadith_number": h.get("hadithnumber", h.get("number", 0)),
                        "arabic": h.get("arab", h.get("arabic", "")),
                        "text": h.get("text", h.get("urdu", h.get("english", ""))),
                        "chapter": h.get("chapter", ""),
                        "type": "hadith"
                    })

            print(f"  ✓ Downloaded {len(hadiths)} hadiths")

        except Exception as e:
            print(f"  ✗ Error: {e}")

    return hadiths


async def download_sahih_bukhari():
    """Download Sahih Bukhari with Urdu."""
    hadiths = []

    print("\n📜 Downloading Sahih Bukhari (Urdu)...")

    # Try multiple sources
    sources = [
        "https://cdn.jsdelivr.net/gh/fawazahmed0/hadith-api@1/editions/urd-bukhari.json",
        "https://cdn.jsdelivr.net/gh/fawazahmed0/hadith-api@1/editions/eng-bukhari.json",
    ]

    async with httpx.AsyncClient(timeout=120.0) as client:
        for url in sources:
            try:
                print(f"  Trying {url.split('/')[-1]}...")
                response = await client.get(url)
                data = response.json()

                hadith_list = data.get("hadiths", [])
                lang = "urdu" if "urd" in url else "english"

                for h in hadith_list:
                    hadiths.append({
                        "book": "Sahih Bukhari",
                        "hadith_number": h.get("hadithnumber", 0),
                        "arabic": h.get("arab", ""),
                        "text": h.get("text", ""),
                        "chapter": h.get("chapter", {}).get("english", "") if isinstance(h.get("chapter"), dict) else str(h.get("chapter", "")),
                        "reference": h.get("reference", {}),
                        "language": lang,
                        "type": "hadith"
                    })

                print(f"    ✓ Got {len(hadith_list)} hadiths ({lang})")
                break

            except Exception as e:
                print(f"    ✗ {e}")

    # Save
    output_file = DATA_DIR / "sahih_bukhari_full.json"
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(hadiths, f, ensure_ascii=False, indent=2)
    print(f"  💾 Saved {len(hadiths)} hadiths to {output_file}")

    return hadiths


async def download_sahih_muslim():
    """Download Sahih Muslim with Urdu."""
    hadiths = []

    print("\n📜 Downloading Sahih Muslim (Urdu)...")

    sources = [
        "https://cdn.jsdelivr.net/gh/fawazahmed0/hadith-api@1/editions/urd-muslim.json",
        "https://cdn.jsdelivr.net/gh/fawazahmed0/hadith-api@1/editions/eng-muslim.json",
    ]

    async with httpx.AsyncClient(timeout=120.0) as client:
        for url in sources:
            try:
                print(f"  Trying {url.split('/')[-1]}...")
                response = await client.get(url)
                data = response.json()

                hadith_list = data.get("hadiths", [])
                lang = "urdu" if "urd" in url else "english"

                for h in hadith_list:
                    hadiths.append({
                        "book": "Sahih Muslim",
                        "hadith_number": h.get("hadithnumber", 0),
                        "arabic": h.get("arab", ""),
                        "text": h.get("text", ""),
                        "chapter": h.get("chapter", {}).get("english", "") if isinstance(h.get("chapter"), dict) else str(h.get("chapter", "")),
                        "reference": h.get("reference", {}),
                        "language": lang,
                        "type": "hadith"
                    })

                print(f"    ✓ Got {len(hadith_list)} hadiths ({lang})")
                break

            except Exception as e:
                print(f"    ✗ {e}")

    # Save
    output_file = DATA_DIR / "sahih_muslim_full.json"
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(hadiths, f, ensure_ascii=False, indent=2)
    print(f"  💾 Saved {len(hadiths)} hadiths to {output_file}")

    return hadiths


async def download_tafseer(tafseer_id: int, tafseer_name: str, scholar: str, output_filename: str):
    """Download tafseer from quran.com API."""
    print(f"\n📚 Downloading {tafseer_name} ({scholar})...")

    tafseer_data = []

    async with httpx.AsyncClient(timeout=60.0) as client:
        for surah in range(1, 115):
            try:
                url = f"https://api.quran.com/api/v4/quran/tafsirs/{tafseer_id}?chapter_number={surah}"
                response = await client.get(url)
                data = response.json()

                tafsirs = data.get("tafsirs", [])
                for t in tafsirs:
                    text = t.get("text", "")
                    if text:
                        tafseer_data.append({
                            "surah": surah,
                            "verse_key": t.get("verse_key", f"{surah}:1"),
                            "ayah": int(t.get("verse_key", "1:1").split(":")[1]) if ":" in t.get("verse_key", "") else 1,
                            "text": text,
                            "scholar": scholar,
                            "tafseer_name": tafseer_name,
                            "type": "tafseer"
                        })

                if surah % 20 == 0:
                    print(f"  Progress: {surah}/114 surahs")

            except Exception as e:
                print(f"  ✗ Surah {surah}: {e}")

    # Save
    output_file = DATA_DIR / output_filename
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(tafseer_data, f, ensure_ascii=False, indent=2)
    print(f"  💾 Saved {len(tafseer_data)} tafseer entries to {output_file}")

    return tafseer_data


async def download_bayan_ul_quran():
    """Download Bayan ul Quran (Dr. Israr Ahmed's Tafseer)."""
    return await download_tafseer(
        tafseer_id=159,
        tafseer_name="Bayan ul Quran",
        scholar="Dr. Israr Ahmed",
        output_filename="bayan_ul_quran.json"
    )


async def download_ibn_kathir_urdu():
    """Download Ibn Kathir Tafseer (Urdu)."""
    return await download_tafseer(
        tafseer_id=160,
        tafseer_name="Tafsir Ibn Kathir",
        scholar="Ibn Kathir",
        output_filename="ibn_kathir_urdu.json"
    )


async def download_fi_zilal_quran():
    """Download Fi Zilal al-Quran (Syed Qutb)."""
    return await download_tafseer(
        tafseer_id=157,
        tafseer_name="Fi Zilal al-Quran",
        scholar="Syed Qutb",
        output_filename="fi_zilal_quran.json"
    )


async def download_all():
    """Download all Islamic data."""
    print("="*60)
    print("🕌 Islamic Data Downloader")
    print("="*60)

    # Download in sequence to avoid rate limits
    await download_sahih_bukhari()
    await asyncio.sleep(2)

    await download_sahih_muslim()
    await asyncio.sleep(2)

    # Download Urdu Tafsirs
    await download_bayan_ul_quran()  # Dr. Israr Ahmed
    await asyncio.sleep(2)

    await download_ibn_kathir_urdu()  # Ibn Kathir Urdu
    await asyncio.sleep(2)

    await download_fi_zilal_quran()  # Syed Qutb

    print("\n" + "="*60)
    print("✅ Download complete!")
    print("="*60)
    print("\nFiles saved in:", DATA_DIR)
    print("\nNext step: Run ingest script to add to Pinecone")


if __name__ == "__main__":
    asyncio.run(download_all())
