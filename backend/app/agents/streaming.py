"""
Streaming Multi-Agent System

Yields events in real-time as agents think and communicate.
Uses Server-Sent Events (SSE) for live updates.
"""

import json
import asyncio
from typing import AsyncGenerator, Any, Optional
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage
from app.services.vector_store import vector_store
from app.services.translator import get_search_queries, translate_roman_to_urdu
from app.core.config import get_settings
from app.agents.fast_agents import extract_references_from_text, fetch_referenced_content, extract_fallback_topic_and_queries, apply_topic_coherence, enforce_query_topic_focus, relevance_filter, LANGUAGE_CONFIG, DEFAULT_RESPONSE_LANGUAGE
from app.services.conversation_memory import get_conversation_memory
from app.services.hybrid_search import hybrid_search_service
from app.services.multi_vector_store import get_multi_vector_store, SCHOLAR_MAP, DEFAULT_SCHOLARS
from app.core.logging import agent_logger as logger, log_search_error

settings = get_settings()
llm = ChatOpenAI(model=settings.model, api_key=settings.openai_api_key, temperature=0.2, streaming=True)


async def stream_agent_response(
    query: str,
    include_web_search: bool = False,
    session_id: Optional[str] = None,
    selected_scholars: list[str] | None = None,
    response_language: str = "roman_urdu",
) -> AsyncGenerator[str, None]:
    """
    Stream agent thinking and communication in real-time.

    Yields SSE-formatted events:
    - agent_start: Agent begins thinking
    - agent_thinking: Agent's thought process
    - agent_message: Agent's communication
    - search_start: Search begins
    - search_result: Search found something
    - synthesis_start: Final answer generation begins
    - synthesis_chunk: Chunk of final answer
    - complete: All done
    """

    # Helper to format SSE
    def sse(event: str, data: dict) -> str:
        return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"

    try:
        # ========== PHASE 1: Analysis ==========
        yield sse("agent_start", {
            "agent": "Coordinator",
            "status": "starting",
            "message": "Analyzing your question..."
        })
        await asyncio.sleep(0.1)

        urdu_query = translate_roman_to_urdu(query)

        yield sse("agent_thinking", {
            "agent": "Coordinator",
            "thought": f"Query received: '{query}'"
        })
        await asyncio.sleep(0.1)

        if urdu_query != query.lower():
            yield sse("agent_thinking", {
                "agent": "Coordinator",
                "thought": f"Urdu translation: '{urdu_query}'"
            })
            await asyncio.sleep(0.1)

        # ========== PHASE 2: Agent Discussion ==========
        yield sse("agent_start", {
            "agent": "Discussion",
            "status": "starting",
            "message": "Agents are discussing the query..."
        })

        # Resolve selected_scholars
        scholars = selected_scholars or DEFAULT_SCHOLARS
        multi_store = get_multi_vector_store()

        # Get conversation context for follow-up awareness
        conversation_context = ""
        if session_id:
            memory = get_conversation_memory(session_id)
            conversation_context = memory.get_context_prompt()
        context_section = ""
        if conversation_context:
            context_section = f"\n=== CONVERSATION HISTORY ===\n{conversation_context}\nUse this context to understand follow-up questions and resolve references like 'is topic pe', 'aur batao', etc.\n"

        # Generate analysis with streaming
        analysis_prompt = f"""You are an expert at converting Islamic questions (often in Roman Urdu) into highly effective BILINGUAL search queries for a vector database.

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

RULE 3: Use the SPECIFIC subject, not a generic category.
- "maa baap ke huqooq" → topic = "walidain/parents_rights" (NOT "huqooq/rights")
- "biwi ke haq" → topic = "biwi/wife_rights" (NOT "huqooq/rights")
- Always include WHO or WHAT the question is specifically about.

RULE 4: Express topic as "roman_urdu/english" (e.g., "sabr/patience", "namaz/prayer").

=== QUERY FOCUS (CRITICAL — PREVENTS BAD RESULTS) ===
EVERY search query MUST be directly about the topic. Do NOT include queries about related but different topics.

BAD example for "namaz ki ahmiyat":
  ✗ "patience and steadfastness" ← about SABR, not NAMAZ
  ✓ "establish prayer and worship" ← directly about NAMAZ

RULE: Before adding a query, ask: "Is this SPECIFICALLY about the topic?" If not, remove it.

=== KEYWORDS RULE ===
keywords_english and keywords_urdu MUST only contain words directly related to the topic.
- For "namaz/prayer": ✓ prayer, worship, salah, prostration | ✗ patience, fasting, charity

=== BILINGUAL QUERY GENERATION ===
Example for "namaz/prayer":
  EN: "establish prayer and worship Allah", "bow down and prostrate in prayer", "guard your prayers"
  UR: "نماز قائم کرو", "رکوع اور سجدہ", "نمازوں کی حفاظت کرو"

Example for "fatiha/Al-Fatiha":
  EN: "Surah Al-Fatiha praise be to Allah Lord of the worlds", "guide us to the straight path"
  UR: "الحمد للہ رب العالمین", "صراط مستقیم", "سورۃ فاتحہ"

=== RULES ===
1. Generate at least 8 search queries (4+ English, 3+ Urdu script).
2. EVERY query must be specifically about the topic. No tangential queries.
3. English queries should use Quranic vocabulary from Mustafa Khattab's translation.
4. Urdu queries should use proper Urdu theological vocabulary (not Roman Urdu).
5. If user asks about a specific Surah, ALL queries must reference that Surah or its content.
6. "related_search_terms": 6-10 terms ONLY about this topic, mix English + Urdu.
7. "direct_references": Only CERTAIN references. Max 5 each. Hadith slugs: bukhari, muslim, abu_dawud, tirmidhi, nasai, ibn_majah.

Return JSON:
{{"intent":"what user wants","topic":"roman_urdu/english (e.g. sabr/patience)","related_topics":["topic1","topic2"],"keywords_urdu":["ONLY topic-related Urdu terms"],"keywords_english":["ONLY topic-related English terms"],"keywords_arabic":["Arabic terms"],"related_search_terms":["topic term 1","topic term 2"],"discussion":{{"Coordinator":"analysis","QuranScholar":"which surahs","HadithScholar":"which hadith","TafseerScholar":"perspective"}},"search_queries":["English query 1","English query 2","English query 3","Urdu query 1","Urdu query 2","Urdu query 3","English query 4","Surah prefix query"],"direct_references":{{"ayahs":[{{"surah":2,"ayah":153,"reason":"directly relevant"}}],"hadith":[{{"book":"bukhari","number":1,"reason":"relevant"}}]}}}}

JSON only:"""

        # Stream the LLM thinking
        analysis_text = ""
        yield sse("agent_thinking", {
            "agent": "Analyzer",
            "thought": "Extracting topics and keywords..."
        })

        async for chunk in llm.astream([HumanMessage(content=analysis_prompt)]):
            if chunk.content:
                analysis_text += chunk.content

        # Parse analysis
        try:
            content = analysis_text.strip()
            if content.startswith("```"):
                content = content.split("```")[1]
                if content.startswith("json"):
                    content = content[4:]
            analysis = json.loads(content)
        except json.JSONDecodeError as e:
            logger.warning(f"Analysis JSON parse error: {e}")
            analysis = extract_fallback_topic_and_queries(query, urdu_query)

        # Emit agent discussion messages
        discussion = analysis.get("discussion", {})
        for agent, message in discussion.items():
            if message:
                yield sse("agent_message", {
                    "agent": agent,
                    "message": message,
                    "phase": "discussion"
                })
                await asyncio.sleep(0.2)

        topic = analysis.get("topic", "")
        related_search_terms = analysis.get("related_search_terms", [])

        yield sse("agent_thinking", {
            "agent": "Coordinator",
            "thought": f"Topic identified: {topic}"
        })
        await asyncio.sleep(0.1)

        if analysis.get("related_topics"):
            yield sse("agent_thinking", {
                "agent": "Coordinator",
                "thought": f"Related concepts: {', '.join(analysis['related_topics'][:3])}"
            })
            await asyncio.sleep(0.1)

        # Parse direct_references from analysis
        direct_refs = analysis.get("direct_references", {"ayahs": [], "hadith": []})
        if not isinstance(direct_refs, dict):
            direct_refs = {"ayahs": [], "hadith": []}

        # ========== PHASE 3: Dual-Path Search ==========
        yield sse("search_start", {
            "message": "Searching Islamic sources...",
            "sources": ["Quran", "Hadith", "Tafseer"]
        })
        await asyncio.sleep(0.1)

        # Gather search queries
        queries = analysis.get("search_queries", [])
        keywords_urdu = analysis.get("keywords_urdu", [])
        keywords_arabic = analysis.get("keywords_arabic", [])
        base_queries = get_search_queries(query)
        keywords_english = analysis.get("keywords_english", [])

        # Fallback: if keywords are empty, derive from topic
        if not keywords_english and topic:
            keywords_english = [part for part in topic.replace("/", " ").replace("_", " ").split() if len(part) > 2]
        if not keywords_urdu and topic:
            keywords_urdu = [part for part in topic.split("/") if len(part) > 1]

        primary_queries = queries + base_queries

        english_standalone = [t for t in related_search_terms if t.isascii() and len(t) > 2][:3]
        contextual_keyword_queries = []
        if topic:
            for kw in (keywords_english + keywords_urdu + keywords_arabic)[:4]:
                if kw and kw != topic and len(kw) > 1:
                    contextual_keyword_queries.append(f"{topic} {kw}")

        all_queries = list(dict.fromkeys(
            primary_queries + english_standalone + contextual_keyword_queries
        ))[:14]

        # Enforce query topic focus — remove off-topic queries
        all_queries = enforce_query_topic_focus(all_queries, topic)

        # Results storage
        quran_results = []
        hadith_results = []
        tafseer_results = []
        seen_quran = set()
        seen_hadith = set()
        seen_tafseer = set()

        yield sse("agent_thinking", {
            "agent": "SearchCoordinator",
            "thought": f"Searching {len(all_queries)} queries across quran-tafseer + ahadees indexes..."
        })

        # MAP 1: Vector search — build batch for both indexes
        batch_searches = []
        batch_meta = []
        for q in all_queries:
            # quran-tafseer index: quran source
            batch_searches.append({"query": q, "top_k": 4, "index": "quran-tafseer", "filter_dict": {"source": "quran"}})
            batch_meta.append((q, "quran"))
            # quran-tafseer index: tafseer source
            batch_searches.append({"query": q, "top_k": 5, "index": "quran-tafseer", "filter_dict": {"source": "tafseer"}})
            batch_meta.append((q, "tafseer"))
            # ahadees index
            batch_searches.append({"query": q, "top_k": 4, "index": "ahadees"})
            batch_meta.append((q, "hadith"))

        batch_results = await multi_store.search_batch_async(batch_searches)

        for (q, source), results in zip(batch_meta, batch_results):
            if isinstance(results, Exception):
                log_search_error(source, q, results, {"phase": "streaming_dual_search"})
                continue

            if source == "quran":
                for r in results:
                    meta = r["metadata"]
                    s_num = str(meta.get("surah_number", meta.get("surah", "")))
                    a_num = str(meta.get("ayah_number", meta.get("ayah", "")))
                    key = f"{s_num}_{a_num}"
                    if key not in seen_quran:
                        seen_quran.add(key)
                        verse_key = f"{s_num}:{a_num}"
                        quran_results.append({
                            "type": "quran",
                            "surah_name": meta.get("surah_name", ""),
                            "surah_number": s_num,
                            "ayah_number": a_num,
                            "arabic_text": meta.get("arabic_text", ""),
                            "urdu_translation": meta.get("urdu_translation", ""),
                            "english_translation": meta.get("english_translation", ""),
                            "verse_key": verse_key,
                            "score": r["score"]
                        })
                        if r["score"] > 0.4:
                            yield sse("search_result", {
                                "type": "quran",
                                "reference": f"Surah {meta.get('surah_name', '')} ({verse_key})",
                                "score": round(r["score"], 2)
                            })

            elif source == "hadith":
                for r in results:
                    meta = r["metadata"]
                    book = meta.get("book", meta.get("book_slug", ""))
                    h_num = str(meta.get("hadith_number", meta.get("number", "")))
                    key = f"{book}_{h_num}"
                    if key not in seen_hadith:
                        seen_hadith.add(key)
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
                        if r["score"] > 0.4:
                            yield sse("search_result", {
                                "type": "hadith",
                                "reference": f"{book} #{h_num}",
                                "score": round(r["score"], 2)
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
                            if r["score"] > 0.3:
                                yield sse("search_result", {
                                    "type": "tafseer",
                                    "reference": f"{scholar_display} on {verse_key}",
                                    "score": round(r["score"], 2)
                                })
                        except ValueError:
                            logger.warning(f"Invalid verse_key format: {verse_key}")

        # MAP 2: Knowledge fetch (direct ID lookup from LLM references)
        for ref in direct_refs.get("ayahs", [])[:5]:
            try:
                s = int(ref.get("surah", 0))
                a = int(ref.get("ayah", 0))
                if s < 1 or s > 114 or a < 1:
                    continue
                key = f"{s}_{a}"
                if key not in seen_quran:
                    result = multi_store.fetch_ayah(s, a)
                    if result:
                        meta = result["metadata"]
                        seen_quran.add(key)
                        quran_results.append({
                            "type": "quran",
                            "surah_name": meta.get("surah_name", ""),
                            "surah_number": str(s),
                            "ayah_number": str(a),
                            "arabic_text": meta.get("arabic_text", ""),
                            "urdu_translation": meta.get("urdu_translation", ""),
                            "english_translation": meta.get("english_translation", ""),
                            "verse_key": f"{s}:{a}",
                            "score": 0.35,
                            "direct_reference": True
                        })
                        yield sse("search_result", {
                            "type": "quran",
                            "reference": f"Surah {meta.get('surah_name', '')} ({s}:{a}) [knowledge]",
                            "score": 0.35
                        })
            except (TypeError, ValueError):
                pass

        for ref in direct_refs.get("hadith", [])[:5]:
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
                        hadith_results.append({
                            "type": "hadith",
                            "book": meta.get("book", meta.get("book_slug", book)),
                            "hadith_number": str(number),
                            "chapter": meta.get("chapter_number", meta.get("chapter", "")),
                            "text": meta.get("english_text", meta.get("text", "")),
                            "urdu_text": meta.get("urdu_text", ""),
                            "arabic_text": meta.get("arabic_text", ""),
                            "score": 0.35,
                            "direct_reference": True
                        })
                        yield sse("search_result", {
                            "type": "hadith",
                            "reference": f"{book} #{number} [knowledge]",
                            "score": 0.35
                        })
            except (TypeError, ValueError):
                pass

        # Data completion: fetch full tafseers for top ayahs
        ayahs_to_complete = set()
        for r in quran_results:
            try:
                ayahs_to_complete.add((int(r["surah_number"]), int(r["ayah_number"])))
            except (ValueError, TypeError):
                pass
        for r in tafseer_results:
            ayahs_to_complete.add((r["surah"], r["ayah"]))

        # Complete top 6 ayahs (run in thread pool)
        scored_ayahs = []
        for s, a in ayahs_to_complete:
            vk = f"{s}:{a}"
            best_score = max(
                [r["score"] for r in quran_results if r.get("verse_key") == vk] +
                [r["score"] for r in tafseer_results if r.get("verse_key") == vk] +
                [0]
            )
            scored_ayahs.append((s, a, best_score))
        scored_ayahs.sort(key=lambda x: x[2], reverse=True)

        loop = asyncio.get_event_loop()
        name_to_slug = {info["name"]: slug for slug, info in SCHOLAR_MAP.items()}
        for s, a, _ in scored_ayahs[:6]:
            try:
                completed = await loop.run_in_executor(
                    multi_store._executor,
                    lambda s=s, a=a: multi_store.complete_ayah_data(s, a, scholars)
                )
                vk = f"{s}:{a}"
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
                for slug, full_text in completed["tafseers"].items():
                    if slug not in scholars:
                        continue
                    tafseer_key = f"{vk}_{slug}"
                    if tafseer_key not in seen_tafseer and full_text.strip():
                        seen_tafseer.add(tafseer_key)
                        scholar_name = SCHOLAR_MAP.get(slug, {}).get("name", slug)
                        tafseer_results.append({
                            "type": "tafseer",
                            "verse_key": vk,
                            "surah": s,
                            "ayah": a,
                            "scholar": scholar_name,
                            "scholar_slug": slug,
                            "text": full_text[:3000],
                            "chunks_count": -1,
                            "score": 0.35,
                            "data_completed": True
                        })
            except Exception as e:
                logger.warning(f"Streaming data completion failed for {s}:{a}: {e}")

        # Scholar filter — remove tafseers not in selected_scholars
        filtered_tafseer = []
        for t in tafseer_results:
            scholar = t.get("scholar", "")
            slug = t.get("scholar_slug", "")
            if slug and slug in scholars:
                filtered_tafseer.append(t)
            elif scholar in name_to_slug and name_to_slug[scholar] in scholars:
                t["scholar_slug"] = name_to_slug[scholar]
                filtered_tafseer.append(t)
            elif not slug and scholar not in name_to_slug:
                filtered_tafseer.append(t)
        tafseer_results = filtered_tafseer

        # Topic coherence — penalize off-topic results
        quran_results = apply_topic_coherence(quran_results, topic, "quran", keywords_english, keywords_urdu)
        hadith_results = apply_topic_coherence(hadith_results, topic, "hadith", keywords_english, keywords_urdu)
        tafseer_results = apply_topic_coherence(tafseer_results, topic, "tafseer", keywords_english, keywords_urdu)

        # Score thresholding + authority boosting
        quran_results = [r for r in quran_results if r.get("cross_referenced") or r.get("direct_reference") or r.get("score", 0) >= 0.30]
        hadith_results = [r for r in hadith_results if r.get("cross_referenced") or r.get("direct_reference") or r.get("score", 0) >= 0.30]
        tafseer_results = [r for r in tafseer_results if r.get("cross_referenced") or r.get("data_completed") or r.get("score", 0) >= 0.28]

        hadith_results = hybrid_search_service.boost_by_authority(hadith_results, "hadith")
        tafseer_results = hybrid_search_service.boost_by_authority(tafseer_results, "tafseer")

        # Deduplicate by text similarity
        quran_results = hybrid_search_service.deduplicate_by_similarity(quran_results)
        hadith_results = hybrid_search_service.deduplicate_by_similarity(hadith_results)
        tafseer_results = hybrid_search_service.deduplicate_by_similarity(tafseer_results)

        quran_results = sorted(quran_results, key=lambda x: x["score"], reverse=True)[:12]
        hadith_results = sorted(hadith_results, key=lambda x: x["score"], reverse=True)[:10]
        tafseer_results = sorted(tafseer_results, key=lambda x: x["score"], reverse=True)[:6]

        # LLM relevance filter — remove irrelevant results using inverted logic
        yield sse("agent_thinking", {
            "agent": "RelevanceFilter",
            "thought": "Validating relevance of search results..."
        })
        filter_state = {
            "query": query,
            "topic": topic,
            "query_intent": "",
            "quran_results": quran_results,
            "hadith_results": hadith_results,
            "tafseer_results": tafseer_results,
        }
        filter_result = await asyncio.to_thread(relevance_filter, filter_state)
        if not filter_result.get("relevance_filter_stats", {}).get("skipped"):
            quran_results = filter_result.get("quran_results", quran_results)
            hadith_results = filter_result.get("hadith_results", hadith_results)
            tafseer_results = filter_result.get("tafseer_results", tafseer_results)
            stats = filter_result.get("relevance_filter_stats", {})
            yield sse("agent_thinking", {
                "agent": "RelevanceFilter",
                "thought": f"Kept {stats.get('total_after', '?')}/{stats.get('total_before', '?')} relevant results"
            })

        # Display thresholds — only show high-quality results in response
        quran_results = [r for r in quran_results if r.get("score", 0) >= 0.45 or r.get("direct_reference")]
        hadith_results = [r for r in hadith_results if r.get("score", 0) >= 0.40 or r.get("direct_reference")]
        tafseer_results = [r for r in tafseer_results if r.get("score", 0) >= 0.35 or r.get("direct_reference")]

        # Emit search summary
        yield sse("agent_message", {
            "agent": "QuranScholar",
            "message": f"Found {len(quran_results)} relevant Quran verses",
            "phase": "search"
        })
        await asyncio.sleep(0.1)

        yield sse("agent_message", {
            "agent": "HadithScholar",
            "message": f"Found {len(hadith_results)} relevant Hadith",
            "phase": "search"
        })
        await asyncio.sleep(0.1)

        scholars_found = list(set([t["scholar"] for t in tafseer_results]))
        yield sse("agent_message", {
            "agent": "TafseerScholar",
            "message": f"Found {len(tafseer_results)} tafseer from {', '.join(scholars_found[:2]) if scholars_found else 'scholars'}",
            "phase": "search"
        })
        await asyncio.sleep(0.1)

        # ========== PHASE 4: Synthesis ==========
        yield sse("synthesis_start", {
            "message": "Generating comprehensive answer..."
        })
        await asyncio.sleep(0.1)

        yield sse("agent_thinking", {
            "agent": "Synthesizer",
            "thought": "Combining all sources into coherent answer..."
        })

        # Language config
        cfg = LANGUAGE_CONFIG.get(response_language, LANGUAGE_CONFIG[DEFAULT_RESPONSE_LANGUAGE])

        # Build numbered source context for LLM — includes Arabic text from DB
        source_blocks = []
        src_idx = 1
        for r in quran_results[:4]:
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
        for r in hadith_results[:4]:
            ref = f"{r['book']} #{r['hadith_number']}"
            block = f"[{src_idx}] HADITH — {ref}"
            if r.get('text'):
                block += f"\n  Text: {r['text'][:300]}"
            source_blocks.append(block)
            src_idx += 1
        for r in tafseer_results[:3]:
            scholar_slug = r.get('scholar_slug', '')
            scholar_display = SCHOLAR_MAP.get(scholar_slug, {}).get("name", r.get('scholar', 'Scholar'))
            ref = f"{scholar_display} — {r['verse_key']}"
            block = f"[{src_idx}] TAFSEER — {ref}"
            if r.get('text'):
                block += f"\n  Text: {r['text'][:400]}"
            source_blocks.append(block)
            src_idx += 1

        has_relevant_sources = bool(quran_results or hadith_results or tafseer_results)
        sources_context = "\n\n".join(source_blocks) if source_blocks else "No sources found."

        if has_relevant_sources:
            synthesis_prompt = f"""You are an Islamic scholar assistant. Write a UNIFIED, flowing answer using the database sources below.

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

{cfg['disclaimer']}"""
        else:
            synthesis_prompt = f"""You are an Islamic scholar assistant. No directly relevant sources were found in the database.

QUESTION: {query}

Write a helpful answer in {cfg['prompt_lang']} based on scholarly consensus. Be HONEST about limited database sources. Use **bold** for key terms. Keep it concise (max 6-8 lines). Do NOT fabricate references.

{cfg['no_sources_disclaimer']}"""

        # Stream the unified LLM response
        final_answer = ""

        async for chunk in llm.astream([HumanMessage(content=synthesis_prompt)]):
            if chunk.content:
                final_answer += chunk.content
                yield sse("synthesis_chunk", {
                    "content": chunk.content
                })

        # Build sources list with full metadata
        # All sources here passed the relevance filter and are displayed in pre-built sections
        sources = []
        for r in quran_results[:4]:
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
        for r in hadith_results[:4]:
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
        for r in tafseer_results[:3]:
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

        # Store in conversation memory if session provided
        if session_id:
            try:
                memory = get_conversation_memory(session_id)
                memory.add_turn(
                    query=query,
                    response=final_answer,
                    sources=sources,
                    topics=[topic] if topic else []
                )
            except Exception as e:
                logger.warning(f"Failed to save conversation memory: {e}")

        # Complete
        yield sse("complete", {
            "answer": final_answer,
            "sources": sources,
            "search_quality": "excellent" if len(sources) >= 10 else "good" if len(sources) >= 5 else "adequate",
            "results_count": {
                "quran": len(quran_results),
                "hadith": len(hadith_results),
                "tafseer": len(tafseer_results)
            },
            "session_id": session_id
        })

    except Exception as e:
        logger.error(f"Streaming error: {str(e)}", exc_info=True)
        yield sse("error", {
            "message": str(e)
        })
