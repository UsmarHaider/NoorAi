"""
Agent Nodes for LangGraph - Enhanced with Translation & Web Search
"""

import json
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage
from app.agents.state import QuranAgentState, AgentMessage
from app.services.vector_store import vector_store
from app.services.translator import get_search_queries, translate_roman_to_urdu
from app.core.config import get_settings

settings = get_settings()
llm = ChatOpenAI(model=settings.model, api_key=settings.openai_api_key, temperature=0.1)


# ============== 1. QUERY ANALYZER ==============

def query_analyzer(state: QuranAgentState) -> dict:
    """Analyzes user query and translates to Urdu for better search."""
    query = state["query"]

    # Translate to Urdu script
    urdu_query = translate_roman_to_urdu(query)

    prompt = f"""Analyze this Islamic question and extract search information.

Original (Roman Urdu): {query}
Urdu Script: {urdu_query}

Return JSON:
{{
    "intent": "brief description of what user wants",
    "sources_to_search": ["quran", "hadith"],
    "keywords_urdu": ["keyword1 in urdu script", "keyword2"],
    "keywords_english": ["keyword1", "keyword2"],
    "keywords_arabic": ["keyword1 in arabic"],
    "topic": "main topic like namaz, roza, zakat",
    "needs_web_search": true or false (true if topic needs scholarly context)
}}

Return ONLY valid JSON."""

    response = llm.invoke([HumanMessage(content=prompt)])

    try:
        result = json.loads(response.content)
    except:
        result = {
            "intent": query,
            "sources_to_search": ["quran", "hadith"],
            "keywords_urdu": [urdu_query] if urdu_query else [],
            "keywords_english": query.split(),
            "keywords_arabic": [],
            "topic": "general",
            "needs_web_search": True
        }

    message = AgentMessage(
        agent="QueryAnalyzer",
        content=f"Query: '{query}' → Urdu: '{urdu_query}'. Intent: {result['intent']}. Topic: {result['topic']}",
        data=result
    )

    return {
        "intent": result.get("intent", ""),
        "keywords_urdu": result.get("keywords_urdu", []),
        "keywords_english": result.get("keywords_english", []),
        "keywords_arabic": result.get("keywords_arabic", []),
        "topic": result.get("topic", ""),
        "sources_to_search": result.get("sources_to_search", ["quran", "hadith"]),
        "needs_web_search": result.get("needs_web_search", False),
        "messages": [message]
    }


# ============== 2. QURAN SEARCH (Enhanced) ==============

def quran_search(state: QuranAgentState) -> dict:
    """Searches Qur'an with translated queries for better matching."""

    query = state["query"]
    keywords_urdu = state.get("keywords_urdu", [])
    keywords_english = state.get("keywords_english", [])

    # Get multiple search query variations
    all_queries = get_search_queries(query)

    # Add keyword variations
    if keywords_urdu:
        all_queries.extend(keywords_urdu)
    if keywords_english:
        all_queries.append(" ".join(keywords_english))

    # Remove duplicates while preserving order
    seen = set()
    queries = []
    for q in all_queries:
        if q and q not in seen:
            seen.add(q)
            queries.append(q)

    best_results = []
    best_score = 0.0
    best_query = ""

    for q in queries[:5]:  # Limit to 5 variations
        try:
            results = vector_store.search(
                query=q,
                top_k=5,
                filter_dict={"source": "quran"}
            )
            if results and results[0]["score"] > best_score:
                best_score = results[0]["score"]
                best_results = results
                best_query = q
        except Exception as e:
            print(f"Quran search error: {e}")

    formatted = []
    for r in best_results:
        meta = r.get("metadata", {})
        formatted.append({
            "type": "quran",
            "surah_name": meta.get("surah_name", ""),
            "surah_number": meta.get("surah_number", ""),
            "ayah_number": meta.get("ayah_number", ""),
            "arabic_text": meta.get("arabic_text", ""),
            "urdu_translation": meta.get("urdu_translation", ""),
            "score": r.get("score", 0)
        })

    quality = "good" if best_score > 0.55 else "medium" if best_score > 0.4 else "poor"
    top_ref = f"{formatted[0]['surah_name']} {formatted[0]['ayah_number']}" if formatted else "none"

    message = AgentMessage(
        agent="QuranAgent",
        content=f"Searched {len(queries)} query variations. Best: '{best_query}' → Score: {best_score:.3f} ({quality}). Found: {top_ref}",
        data={"count": len(formatted), "best_score": best_score, "best_query": best_query}
    )

    return {
        "quran_results": formatted,
        "quran_best_score": best_score,
        "messages": [message]
    }


# ============== 3. HADITH SEARCH (Enhanced) ==============

def hadith_search(state: QuranAgentState) -> dict:
    """Searches Hadith with translated queries."""

    query = state["query"]
    keywords_english = state.get("keywords_english", [])
    keywords_arabic = state.get("keywords_arabic", [])

    # Get query variations
    all_queries = get_search_queries(query)

    if keywords_english:
        all_queries.append(" ".join(keywords_english))
    if keywords_arabic:
        all_queries.extend(keywords_arabic)

    seen = set()
    queries = [q for q in all_queries if q and q not in seen and not seen.add(q)]

    best_results = []
    best_score = 0.0
    best_query = ""

    for q in queries[:5]:
        try:
            results = vector_store.search(
                query=q,
                top_k=5,
                filter_dict={"source": "hadith"}
            )
            if results and results[0]["score"] > best_score:
                best_score = results[0]["score"]
                best_results = results
                best_query = q
        except Exception as e:
            print(f"Hadith search error: {e}")

    formatted = []
    for r in best_results:
        meta = r.get("metadata", {})
        formatted.append({
            "type": "hadith",
            "book": meta.get("book", ""),
            "hadith_number": meta.get("hadith_number", ""),
            "text": meta.get("text", ""),
            "arabic_text": meta.get("arabic_text", ""),
            "score": r.get("score", 0)
        })

    quality = "good" if best_score > 0.55 else "medium" if best_score > 0.4 else "poor"
    top_book = formatted[0]['book'] if formatted else "none"

    message = AgentMessage(
        agent="HadithAgent",
        content=f"Searched {len(queries)} variations. Best score: {best_score:.3f} ({quality}). Top: {top_book}",
        data={"count": len(formatted), "best_score": best_score}
    )

    return {
        "hadith_results": formatted,
        "hadith_best_score": best_score,
        "messages": [message]
    }


# ============== 4. TAFSEER SEARCH (Fetches Complete Tafseer) ==============

def tafseer_search(state: QuranAgentState) -> dict:
    """
    Searches Tafseer with smart chunk retrieval.
    When one chunk matches, fetches ALL chunks for that verse to get complete tafseer.
    """

    query = state["query"]
    keywords_urdu = state.get("keywords_urdu", [])
    keywords_english = state.get("keywords_english", [])

    # Get query variations
    all_queries = get_search_queries(query)
    if keywords_urdu:
        all_queries.extend(keywords_urdu)
    if keywords_english:
        all_queries.append(" ".join(keywords_english))

    seen = set()
    queries = [q for q in all_queries if q and q not in seen and not seen.add(q)]

    best_results = []
    best_score = 0.0
    best_query = ""

    # Search for matching tafseer chunks
    for q in queries[:5]:
        try:
            results = vector_store.search(
                query=q,
                top_k=3,
                filter_dict={"source": "tafseer"}
            )
            if results and results[0]["score"] > best_score:
                best_score = results[0]["score"]
                best_results = results
                best_query = q
        except Exception as e:
            print(f"Tafseer search error: {e}")

    if not best_results:
        return {
            "tafseer_results": [],
            "tafseer_best_score": 0.0,
            "messages": [AgentMessage(
                agent="TafseerAgent",
                content="No tafseer found for this query",
                data={"count": 0}
            )]
        }

    # Extract unique verse_keys from matched chunks
    matched_verse_keys = set()
    for r in best_results:
        verse_key = r.get("metadata", {}).get("verse_key")
        if verse_key:
            matched_verse_keys.add(verse_key)

    # Fetch ALL chunks for each matched verse_key to get complete tafseer
    complete_tafseers = []

    for verse_key in list(matched_verse_keys)[:2]:  # Limit to 2 tafseers
        try:
            # Fetch all chunks for this verse
            surah, ayah = verse_key.split(":")
            all_chunks = vector_store.search(
                query=query,  # Use original query
                top_k=20,  # Get enough to cover all chunks
                filter_dict={
                    "source": "tafseer",
                    "verse_key": verse_key
                }
            )

            if all_chunks:
                # Sort chunks by chunk_index to maintain order
                sorted_chunks = sorted(
                    all_chunks,
                    key=lambda x: x.get("metadata", {}).get("chunk_index", 0)
                )

                # Combine all chunk texts
                full_text = " ".join([
                    c.get("metadata", {}).get("text", "")
                    for c in sorted_chunks
                ])

                complete_tafseers.append({
                    "type": "tafseer",
                    "verse_key": verse_key,
                    "surah": int(surah),
                    "ayah": int(ayah),
                    "scholar": "Ibn Kathir",
                    "text": full_text,
                    "chunks_count": len(sorted_chunks),
                    "score": best_score
                })
        except Exception as e:
            print(f"Error fetching complete tafseer for {verse_key}: {e}")

    message = AgentMessage(
        agent="TafseerAgent",
        content=f"Found {len(complete_tafseers)} complete tafseer(s). Verses: {list(matched_verse_keys)[:2]}. Best score: {best_score:.3f}",
        data={"count": len(complete_tafseers), "verse_keys": list(matched_verse_keys)[:2]}
    )

    return {
        "tafseer_results": complete_tafseers,
        "tafseer_best_score": best_score,
        "messages": [message]
    }


# ============== 5. WEB SEARCH (Now Connected) ==============

def web_search(state: QuranAgentState) -> dict:
    """Searches web for scholarly Islamic context."""

    if not state.get("needs_web_search", False):
        return {
            "web_results": [],
            "messages": [AgentMessage(
                agent="WebSearchAgent",
                content="Web search skipped (not needed based on query analysis)",
                data={}
            )]
        }

    try:
        from ddgs import DDGS
    except ImportError:
        try:
            from duckduckgo_search import DDGS
        except ImportError:
            return {
                "web_results": [],
                "messages": [AgentMessage(
                    agent="WebSearchAgent",
                    content="Web search unavailable (library not installed)",
                    data={}
                )]
            }

    query = state["query"]
    topic = state.get("topic", "")
    keywords = state.get("keywords_english", [])

    # Build Islamic-focused search query
    search_terms = keywords[:3] if keywords else query.split()[:3]
    search_query = f"{' '.join(search_terms)} {topic} Islam Quran Hadith scholarly explanation"

    try:
        results = []
        with DDGS() as ddgs:
            for r in ddgs.text(search_query, max_results=4):
                results.append({
                    "title": r.get("title", ""),
                    "body": r.get("body", ""),
                    "url": r.get("href", "")
                })

        message = AgentMessage(
            agent="WebSearchAgent",
            content=f"Found {len(results)} scholarly web results for '{topic}'",
            data={"count": len(results), "query": search_query}
        )

        return {"web_results": results, "messages": [message]}

    except Exception as e:
        return {
            "web_results": [],
            "messages": [AgentMessage(
                agent="WebSearchAgent",
                content=f"Web search error: {str(e)}",
                data={"error": str(e)}
            )]
        }


# ============== 6. EVALUATOR ==============

def evaluator(state: QuranAgentState) -> dict:
    """Evaluates search results and decides next steps."""

    quran_score = state.get("quran_best_score", 0)
    hadith_score = state.get("hadith_best_score", 0)
    tafseer_score = state.get("tafseer_best_score", 0)
    quran_results = state.get("quran_results", [])
    hadith_results = state.get("hadith_results", [])
    tafseer_results = state.get("tafseer_results", [])
    web_results = state.get("web_results", [])
    reformulation_attempts = state.get("reformulation_attempts", 0)
    needs_web = state.get("needs_web_search", False)

    best_score = max(quran_score, hadith_score, tafseer_score)
    total_results = len(quran_results) + len(hadith_results) + len(tafseer_results)

    # Decision logic
    if best_score >= 0.5 or total_results >= 4:
        quality = "good"
        needs_reformulation = False
        next_step = "web_search" if needs_web and not web_results else "synthesize"
    elif best_score >= 0.35 and reformulation_attempts < 2:
        quality = "medium"
        needs_reformulation = True
        next_step = "reformulate"
    elif best_score >= 0.35:
        quality = "medium"
        needs_reformulation = False
        next_step = "web_search" if needs_web and not web_results else "synthesize"
    else:
        quality = "poor"
        needs_reformulation = reformulation_attempts < 1
        next_step = "reformulate" if needs_reformulation else "synthesize"

    analysis = f"Quran({len(quran_results)}, {quran_score:.3f}) + Hadith({len(hadith_results)}, {hadith_score:.3f}) + Tafseer({len(tafseer_results)}, {tafseer_score:.3f}) + Web({len(web_results)}). Quality: {quality}. Next: {next_step}"

    return {
        "search_quality": quality,
        "needs_reformulation": needs_reformulation,
        "next_agent": next_step,
        "messages": [AgentMessage(
            agent="Evaluator",
            content=analysis,
            data={"quality": quality, "next_step": next_step}
        )]
    }


# ============== 7. REFORMULATOR ==============

def reformulator(state: QuranAgentState) -> dict:
    """Reformulates query using LLM for better search results."""

    query = state["query"]
    topic = state.get("topic", "")
    attempts = state.get("reformulation_attempts", 0)

    prompt = f"""Search results for this Islamic question were weak. Generate better search queries.

Original: {query}
Topic: {topic}

Generate 4 alternative queries:
1. Pure Urdu script version
2. Arabic Islamic terminology
3. English Islamic terms
4. More specific phrasing

Return JSON: {{"queries": ["query1", "query2", "query3", "query4"]}}"""

    response = llm.invoke([HumanMessage(content=prompt)])

    try:
        result = json.loads(response.content)
        new_queries = result.get("queries", [])
    except:
        new_queries = [translate_roman_to_urdu(query)]

    # Try new queries for both Quran and Hadith
    best_quran = state.get("quran_results", [])
    best_quran_score = state.get("quran_best_score", 0)
    best_hadith = state.get("hadith_results", [])
    best_hadith_score = state.get("hadith_best_score", 0)

    for q in new_queries:
        # Quran
        try:
            results = vector_store.search(q, top_k=4, filter_dict={"source": "quran"})
            if results and results[0]["score"] > best_quran_score:
                best_quran_score = results[0]["score"]
                best_quran = [{
                    "type": "quran",
                    "surah_name": r["metadata"].get("surah_name", ""),
                    "surah_number": r["metadata"].get("surah_number", ""),
                    "ayah_number": r["metadata"].get("ayah_number", ""),
                    "arabic_text": r["metadata"].get("arabic_text", ""),
                    "urdu_translation": r["metadata"].get("urdu_translation", ""),
                    "score": r["score"]
                } for r in results]
        except:
            pass

        # Hadith
        try:
            results = vector_store.search(q, top_k=4, filter_dict={"source": "hadith"})
            if results and results[0]["score"] > best_hadith_score:
                best_hadith_score = results[0]["score"]
                best_hadith = [{
                    "type": "hadith",
                    "book": r["metadata"].get("book", ""),
                    "hadith_number": r["metadata"].get("hadith_number", ""),
                    "text": r["metadata"].get("text", ""),
                    "arabic_text": r["metadata"].get("arabic_text", ""),
                    "score": r["score"]
                } for r in results]
        except:
            pass

    improved_quran = best_quran_score > state.get("quran_best_score", 0)
    improved_hadith = best_hadith_score > state.get("hadith_best_score", 0)

    return {
        "quran_results": best_quran,
        "quran_best_score": best_quran_score,
        "hadith_results": best_hadith,
        "hadith_best_score": best_hadith_score,
        "reformulation_attempts": attempts + 1,
        "next_agent": "evaluate",
        "messages": [AgentMessage(
            agent="Reformulator",
            content=f"Tried {len(new_queries)} new queries. Quran: {'✓ improved' if improved_quran else 'no change'} ({best_quran_score:.3f}). Hadith: {'✓ improved' if improved_hadith else 'no change'} ({best_hadith_score:.3f})",
            data={"queries": new_queries, "improved": improved_quran or improved_hadith}
        )]
    }


# ============== 8. SYNTHESIZER ==============

def synthesizer(state: QuranAgentState) -> dict:
    """Combines all sources into comprehensive answer."""

    query = state["query"]
    quran_results = state.get("quran_results", [])
    hadith_results = state.get("hadith_results", [])
    tafseer_results = state.get("tafseer_results", [])
    web_results = state.get("web_results", [])
    messages = state.get("messages", [])
    topic = state.get("topic", "")

    # Agent conversation summary
    conversation = "\n".join([f"• {m['agent']}: {m['content']}" for m in messages])

    # Build rich context
    context_parts = []

    for i, r in enumerate(quran_results[:4], 1):
        context_parts.append(f"""📖 QUR'AN [{i}] - Surah {r['surah_name']} ({r['surah_number']}), Ayah {r['ayah_number']}
Arabic: {r['arabic_text']}
Urdu Translation: {r['urdu_translation']}
Relevance: {r['score']:.2f}""")

    for i, r in enumerate(hadith_results[:4], 1):
        context_parts.append(f"""📜 HADITH [{i}] - {r['book']}, #{r['hadith_number']}
{r['text'][:600]}
Relevance: {r['score']:.2f}""")

    # Add complete tafseer (fetched all chunks when one matched)
    for i, r in enumerate(tafseer_results[:2], 1):
        # Truncate if very long but include substantial content
        tafseer_text = r['text'][:2000] if len(r['text']) > 2000 else r['text']
        context_parts.append(f"""📚 TAFSEER [{i}] - {r['scholar']} on Surah {r['surah']}, Ayah {r['ayah']} (Verse {r['verse_key']})
{tafseer_text}
[Complete tafseer: {r['chunks_count']} parts combined]
Relevance: {r['score']:.2f}""")

    for i, r in enumerate(web_results[:2], 1):
        context_parts.append(f"""🌐 WEB [{i}] - {r['title']}
{r['body'][:400]}
Source: {r['url']}""")

    context = "\n\n---\n\n".join(context_parts) if context_parts else "Limited sources found."

    prompt = f"""You are a Qur'an AI Assistant providing scholarly answers.

## Agent Research Summary:
{conversation}

## Retrieved Sources:
{context}

## User Question (Roman Urdu):
{query}
Topic: {topic}

## Your Task:
Create a comprehensive, well-referenced answer in ROMAN URDU.

## Format:
📖 **Qur'an Reference**:
Surah [Name], Ayah [Number]
Arabic: [text]
Tarjuma: [Urdu meaning in Roman Urdu script]

📜 **Hadith Reference**:
[Book Name], Hadith #[Number]
[Hadith text in Roman Urdu]

📚 **Tafseer** (if available):
[Scholar name] ki tafseer - key insights in Roman Urdu

🌐 **Scholarly Context** (if web sources available):
[Brief scholarly insight]

💡 **Samajh (Explanation)**:
[Clear, comprehensive explanation in simple Roman Urdu addressing the user's question directly]

⚠️ **Tawajjah**: Yeh sirf taleemi maqsad ke liye hai. Shar'i faislay ke liye kisi qualified Islamic scholar se zaroor mashwara karein."""

    response = llm.invoke([HumanMessage(content=prompt)])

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

    return {
        "final_answer": response.content,
        "sources_used": sources_used,
        "is_complete": True,
        "messages": [AgentMessage(
            agent="Synthesizer",
            content=f"Answer synthesized from {len(quran_results)} Qur'an + {len(hadith_results)} Hadith + {len(tafseer_results)} Tafseer + {len(web_results)} Web sources",
            data={"total_sources": len(sources_used)}
        )]
    }
