"""
Optimized Conversational Multi-Agent System

Agents discuss with each other but with minimal LLM calls for speed.
Uses a single LLM call for discussion instead of multiple.
"""

import json
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
from app.agents.state import QuranAgentState, AgentMessage
from app.services.vector_store import vector_store
from app.services.translator import get_search_queries, translate_roman_to_urdu
from app.core.config import get_settings

settings = get_settings()
llm = ChatOpenAI(model=settings.model, api_key=settings.openai_api_key, temperature=0.2)


def agent_discussion(state: QuranAgentState) -> dict:
    """
    OPTIMIZED: Single LLM call simulates full agent discussion.
    Agents discuss query and create search plan together.
    """

    query = state["query"]
    topic = state.get("topic", "")
    urdu_query = translate_roman_to_urdu(query)

    # Single LLM call that simulates entire discussion
    discussion_prompt = f"""You are a panel of Islamic scholars discussing a user's question.

User Question (Roman Urdu): {query}
Urdu Script: {urdu_query}
Topic: {topic}

Simulate a brief discussion between these scholars:
- 🎯 Coordinator: Analyzes the question, identifies key aspects
- 📖 QuranScholar: Suggests relevant Quranic topics to search
- 📜 HadithScholar: Suggests relevant Hadith topics to search
- 📚 TafseerScholar: Suggests tafseer perspectives
- 🔬 Researcher: Suggests additional angles and related concepts

Then provide search queries in JSON format.

FORMAT YOUR RESPONSE EXACTLY LIKE THIS:

**DISCUSSION:**

🎯 Coordinator: [Brief analysis of the question - 1-2 sentences]

📖 QuranScholar: [What Quran topics to search - 1-2 sentences]

📜 HadithScholar: [What Hadith to search - 1-2 sentences]

📚 TafseerScholar: [What tafseer insights needed - 1-2 sentences]

🔬 Researcher: [Additional perspectives to consider - 1-2 sentences]

**SEARCH_PLAN:**
```json
{{
    "quran_queries": ["صبر", "patience in Quran", "sabar"],
    "hadith_queries": ["patience hadith", "صبر حدیث"],
    "tafseer_queries": ["sabr tafseer"],
    "key_concepts": ["patience", "perseverance", "trust in Allah"]
}}
```

Keep discussion brief but insightful. Include Urdu/Arabic search terms."""

    response = llm.invoke([HumanMessage(content=discussion_prompt)])
    content = response.content

    # Parse the response
    messages = []
    search_plan = {
        "quran_queries": [query, urdu_query],
        "hadith_queries": [query, urdu_query],
        "tafseer_queries": [query],
        "key_concepts": [topic] if topic else []
    }

    # Extract discussion parts
    try:
        if "**DISCUSSION:**" in content:
            discussion_part = content.split("**SEARCH_PLAN:**")[0].replace("**DISCUSSION:**", "").strip()

            # Parse each scholar's contribution
            scholars = [
                ("Coordinator", "🎯"),
                ("QuranScholar", "📖"),
                ("HadithScholar", "📜"),
                ("TafseerScholar", "📚"),
                ("Researcher", "🔬")
            ]

            for scholar, icon in scholars:
                if f"{icon} {scholar}:" in discussion_part:
                    start = discussion_part.find(f"{icon} {scholar}:")
                    # Find the end (next scholar or end of text)
                    end = len(discussion_part)
                    for next_scholar, next_icon in scholars:
                        next_pos = discussion_part.find(f"{next_icon} {next_scholar}:", start + 1)
                        if next_pos > start:
                            end = min(end, next_pos)

                    scholar_text = discussion_part[start:end].replace(f"{icon} {scholar}:", "").strip()
                    if scholar_text:
                        messages.append(AgentMessage(
                            agent=scholar,
                            content=scholar_text[:300],
                            data={"role": "discussion"}
                        ))

        # Extract JSON search plan
        if "```json" in content:
            json_start = content.find("```json") + 7
            json_end = content.find("```", json_start)
            json_str = content[json_start:json_end].strip()
            search_plan = json.loads(json_str)
    except Exception as e:
        print(f"Parse error: {e}")

    # Ensure we have at least one message
    if not messages:
        messages.append(AgentMessage(
            agent="Coordinator",
            content=f"Analyzing question about '{topic or query}' - searching Quran, Hadith and Tafseer for comprehensive answer.",
            data={"role": "discussion"}
        ))

    return {
        "search_plan": search_plan,
        "discussion_complete": True,
        "messages": messages
    }


def collaborative_search(state: QuranAgentState) -> dict:
    """
    Execute searches based on agent discussion.
    No LLM calls - just vector searches.
    """

    search_plan = state.get("search_plan", {})
    query = state["query"]

    # Get all query variations
    quran_queries = search_plan.get("quran_queries", [query])
    hadith_queries = search_plan.get("hadith_queries", [query])
    tafseer_queries = search_plan.get("tafseer_queries", [query])

    # Add original query variations
    base_queries = get_search_queries(query)
    quran_queries = list(set(quran_queries + base_queries))[:5]
    hadith_queries = list(set(hadith_queries + base_queries))[:5]
    tafseer_queries = list(set(tafseer_queries + base_queries))[:3]

    # Search Quran
    all_quran = []
    quran_best_score = 0.0
    seen_quran = set()

    for q in quran_queries:
        try:
            results = vector_store.search(q, top_k=3, filter_dict={"source": "quran"})
            for r in results:
                key = f"{r['metadata'].get('surah_number')}_{r['metadata'].get('ayah_number')}"
                if key not in seen_quran:
                    seen_quran.add(key)
                    if r["score"] > quran_best_score:
                        quran_best_score = r["score"]
                    all_quran.append(r)
        except:
            pass

    all_quran = sorted(all_quran, key=lambda x: x["score"], reverse=True)[:5]
    quran_results = [{
        "type": "quran",
        "surah_name": r["metadata"].get("surah_name", ""),
        "surah_number": r["metadata"].get("surah_number", ""),
        "ayah_number": r["metadata"].get("ayah_number", ""),
        "arabic_text": r["metadata"].get("arabic_text", ""),
        "urdu_translation": r["metadata"].get("urdu_translation", ""),
        "score": r.get("score", 0)
    } for r in all_quran]

    # Search Hadith
    all_hadith = []
    hadith_best_score = 0.0
    seen_hadith = set()

    for q in hadith_queries:
        try:
            results = vector_store.search(q, top_k=3, filter_dict={"source": "hadith"})
            for r in results:
                key = f"{r['metadata'].get('book')}_{r['metadata'].get('hadith_number')}"
                if key not in seen_hadith:
                    seen_hadith.add(key)
                    if r["score"] > hadith_best_score:
                        hadith_best_score = r["score"]
                    all_hadith.append(r)
        except:
            pass

    all_hadith = sorted(all_hadith, key=lambda x: x["score"], reverse=True)[:5]
    hadith_results = [{
        "type": "hadith",
        "book": r["metadata"].get("book", ""),
        "hadith_number": r["metadata"].get("hadith_number", ""),
        "text": r["metadata"].get("text", ""),
        "arabic_text": r["metadata"].get("arabic_text", ""),
        "score": r.get("score", 0)
    } for r in all_hadith]

    # Search Tafseer with complete retrieval
    tafseer_results = []
    tafseer_best_score = 0.0
    matched_verses = set()

    for q in tafseer_queries:
        try:
            results = vector_store.search(q, top_k=2, filter_dict={"source": "tafseer"})
            for r in results:
                if r["score"] > tafseer_best_score:
                    tafseer_best_score = r["score"]
                verse_key = r.get("metadata", {}).get("verse_key")
                if verse_key:
                    matched_verses.add(verse_key)
        except:
            pass

    # Fetch complete tafseer for matched verses
    for verse_key in list(matched_verses)[:2]:
        try:
            surah, ayah = verse_key.split(":")
            chunks = vector_store.search(
                query,
                top_k=15,
                filter_dict={"source": "tafseer", "verse_key": verse_key}
            )
            if chunks:
                sorted_chunks = sorted(chunks, key=lambda x: x.get("metadata", {}).get("chunk_index", 0))
                full_text = " ".join([c.get("metadata", {}).get("text", "") for c in sorted_chunks])
                tafseer_results.append({
                    "type": "tafseer",
                    "verse_key": verse_key,
                    "surah": int(surah),
                    "ayah": int(ayah),
                    "scholar": "Ibn Kathir",
                    "text": full_text,
                    "chunks_count": len(sorted_chunks),
                    "score": tafseer_best_score
                })
        except:
            pass

    message = AgentMessage(
        agent="SearchCoordinator",
        content=f"Found {len(quran_results)} Quran verses, {len(hadith_results)} Hadith, {len(tafseer_results)} Tafseer",
        data={"quran": len(quran_results), "hadith": len(hadith_results), "tafseer": len(tafseer_results)}
    )

    return {
        "quran_results": quran_results,
        "quran_best_score": quran_best_score,
        "hadith_results": hadith_results,
        "hadith_best_score": hadith_best_score,
        "tafseer_results": tafseer_results,
        "tafseer_best_score": tafseer_best_score,
        "messages": [message]
    }


def quick_evaluate(state: QuranAgentState) -> dict:
    """
    Quick evaluation without LLM call.
    """
    quran_results = state.get("quran_results", [])
    hadith_results = state.get("hadith_results", [])
    tafseer_results = state.get("tafseer_results", [])

    quran_score = state.get("quran_best_score", 0)
    hadith_score = state.get("hadith_best_score", 0)
    tafseer_score = state.get("tafseer_best_score", 0)

    best_score = max(quran_score, hadith_score, tafseer_score)
    total = len(quran_results) + len(hadith_results) + len(tafseer_results)

    if best_score >= 0.5 or total >= 6:
        quality = "good"
    elif best_score >= 0.35 or total >= 3:
        quality = "adequate"
    else:
        quality = "limited"

    needs_web = state.get("needs_web_search", False) and quality != "good"

    message = AgentMessage(
        agent="ReviewPanel",
        content=f"Coverage: {total} sources (Quran: {len(quran_results)}, Hadith: {len(hadith_results)}, Tafseer: {len(tafseer_results)}). Quality: {quality}",
        data={"quality": quality, "total": total}
    )

    return {
        "search_quality": quality,
        "needs_web_search": needs_web,
        "messages": [message]
    }


def collaborative_synthesize(state: QuranAgentState) -> dict:
    """
    Single LLM call to create comprehensive answer.
    """

    query = state["query"]
    topic = state.get("topic", "")
    quran_results = state.get("quran_results", [])
    hadith_results = state.get("hadith_results", [])
    tafseer_results = state.get("tafseer_results", [])
    web_results = state.get("web_results", [])
    messages = state.get("messages", [])

    # Build context
    context_parts = []

    for i, r in enumerate(quran_results[:4], 1):
        context_parts.append(f"""📖 QURAN [{i}] - Surah {r['surah_name']} ({r['surah_number']}), Ayah {r['ayah_number']}
Arabic: {r['arabic_text']}
Urdu: {r['urdu_translation']}""")

    for i, r in enumerate(hadith_results[:4], 1):
        context_parts.append(f"""📜 HADITH [{i}] - {r['book']}, #{r['hadith_number']}
{r['text'][:400]}""")

    for i, r in enumerate(tafseer_results[:2], 1):
        tafseer_text = r['text'][:1200] if len(r['text']) > 1200 else r['text']
        context_parts.append(f"""📚 TAFSEER [{i}] - {r['scholar']} on Verse {r['verse_key']}
{tafseer_text}""")

    for i, r in enumerate(web_results[:2], 1):
        context_parts.append(f"""🌐 WEB [{i}] - {r['title']}
{r['body'][:250]}""")

    context = "\n\n---\n\n".join(context_parts) if context_parts else "Limited sources found."

    # Discussion summary
    discussion = "\n".join([f"• {m['agent']}: {m['content'][:150]}" for m in messages[-5:]])

    synthesis_prompt = f"""You are Islamic scholars creating a comprehensive answer.

## Scholar Discussion:
{discussion}

## Sources:
{context}

## Question (Roman Urdu): {query}
Topic: {topic}

Create a comprehensive answer in ROMAN URDU with this format:

📖 **Qur'an ki Roshni mein**:
[Relevant verses with Arabic + Urdu tarjuma + brief explanation]

📜 **Hadith ki Roshni mein**:
[Relevant hadith with explanation]

📚 **Tafseer se**:
[Scholarly insights if available]

💡 **Mukammal Samajh**:
[Clear explanation addressing the question]

⚠️ **Tawajjah**: Yeh sirf taleemi maqsad ke liye hai. Shar'i faislay ke liye qualified Islamic scholar se mashwara karein."""

    response = llm.invoke([HumanMessage(content=synthesis_prompt)])

    # Collect sources
    sources_used = []
    for r in quran_results[:4]:
        sources_used.append({
            "type": "quran",
            "reference": f"Surah {r['surah_name']} {r['ayah_number']}",
            "score": r['score']
        })
    for r in hadith_results[:4]:
        sources_used.append({
            "type": "hadith",
            "reference": f"{r['book']} #{r['hadith_number']}",
            "score": r['score']
        })
    for r in tafseer_results[:2]:
        sources_used.append({
            "type": "tafseer",
            "reference": f"{r['scholar']} - {r['verse_key']}",
            "score": r['score']
        })
    for r in web_results[:2]:
        sources_used.append({
            "type": "web",
            "reference": r['title'][:50],
            "score": 0.0
        })

    message = AgentMessage(
        agent="CollaborativeSynthesis",
        content=f"Answer created from {len(quran_results)} Quran + {len(hadith_results)} Hadith + {len(tafseer_results)} Tafseer sources",
        data={"total_sources": len(sources_used)}
    )

    return {
        "final_answer": response.content,
        "sources_used": sources_used,
        "is_complete": True,
        "messages": [message]
    }
