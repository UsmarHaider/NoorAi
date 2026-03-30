# Qur'an AI Assistant

## Project Overview
Islamic knowledge RAG system — users ask questions in Roman Urdu, the system retrieves from Quran (6236 verses), Hadith (15k+), and Tafseer (770+ segments) via Pinecone vector search, then synthesizes answers with citations.

## Tech Stack
- **Frontend**: Next.js 14.1.0 (App Router), React 18, TypeScript, Custom CSS (no Tailwind)
- **Backend**: FastAPI, Python 3.13+, LangGraph, Pinecone, OpenAI GPT-4o-mini
- **Vector DB**: Pinecone with text-embedding-3-small (1024 dimensions)
- **Database**: SQLite for user data (bookmarks, history)

## Running the Project

```bash
# Backend
cd backend && source venv/bin/activate
uvicorn app.main:app --reload --port 8000

# Frontend
cd frontend && npm run dev  # localhost:3000
```

## Architecture

### RAG Pipeline (3 LLM calls only)
1. `analyze_and_discuss` — LLM extracts intent, keywords (English+Urdu+Arabic), generates 6+ search queries
2. `intelligent_search` — NO LLM. 42 parallel Pinecone searches + cross-referencing + reference extraction
3. `relevance_filter` — LLM identifies IRRELEVANT items (inverted logic, temp=0)
4. `comprehensive_synthesize` — Code builds source sections from DB, LLM writes explanation only

### LangGraph Flow
```
discuss → search → [conditional: web_search] → filter → synthesize → END
```

### Frontend Component Tree
```
layout.tsx → page.tsx → ChatInterface.tsx
                          ├── AgentPanel.tsx (real-time thinking)
                          ├── AnalysisPanel.tsx (results breakdown)
                          ├── ConfidenceDisplay.tsx (scoring)
                          ├── BookmarksPanel.tsx (saved answers)
                          └── HistoryPanel.tsx (past searches)
```

## Key Files

### Backend
| File | Purpose |
|------|---------|
| `backend/app/agents/fast_agents.py` | Core pipeline: analyze, search, filter, synthesize (47KB) |
| `backend/app/agents/streaming.py` | SSE streaming with real-time agent updates (30KB) |
| `backend/app/agents/graph.py` | LangGraph state machine (5KB) |
| `backend/app/agents/state.py` | QuranAgentState TypedDict (40+ fields) |
| `backend/app/agents/conversation.py` | Multi-turn memory & pronoun resolution |
| `backend/app/api/routes.py` | All REST endpoints |
| `backend/app/api/admin.py` | Admin upload/stats endpoints |
| `backend/app/services/vector_store.py` | Pinecone integration (search, fetch_by_ids, upsert) |
| `backend/app/services/hybrid_search.py` | Authority boosting, dedup, threshold filtering |
| `backend/app/services/translator.py` | Roman Urdu ↔ Urdu script |
| `backend/app/core/config.py` | Pydantic settings (env vars) |
| `backend/app/core/prompts.py` | System prompts (Roman Urdu) |

### Frontend
| File | Purpose |
|------|---------|
| `frontend/src/components/ChatInterface.tsx` | Main chat UI, streaming, state management (745 lines) |
| `frontend/src/components/AgentPanel.tsx` | Agent thinking visualization |
| `frontend/src/lib/api.ts` | Full API client with types & SSE streaming (675 lines) |
| `frontend/src/styles/globals.css` | Design system (1500+ lines) |
| `frontend/src/app/page.tsx` | Home page with header |
| `frontend/src/app/admin/page.tsx` | Admin dashboard |

### Data Scripts
| File | Purpose |
|------|---------|
| `backend/data/scripts/ingest_quran.py` | Ingest Quran into Pinecone |
| `backend/data/scripts/ingest_hadith.py` | Ingest Hadith collections |
| `backend/data/scripts/ingest_english_tafseer.py` | Ingest Ibn Kathir English |
| `backend/data/scripts/ingest_all.py` | Batch ingest all sources |

## Critical Rules

### Search & RAG
- DB content is largely ENGLISH — always generate BOTH English AND Urdu search queries
- Never search individual keywords standalone — keep keywords in semantic context
- Relevance filter MUST use inverted logic ("which are IRRELEVANT?", not "which are relevant?")
- Cross-ref fetch_by_ids default score (0.35) must be LOWER than vector search scores
- Always include `english_translation` in Quran result dicts — relevance filter needs it
- Score thresholds: Quran/Hadith ≥ 0.30, Tafseer ≥ 0.28, Cross-ref gating ≥ 0.40
- Cross-ref results go through simple sort+limit, let relevance filter handle quality

### Frontend
- All components are `'use client'` (client-side rendering)
- All icons are inline SVG — never use emoji in UI components
- Theme via `data-theme` attribute on `<html>`, stored in localStorage as `'quran-ai-theme'`
- Design system uses CSS variables defined in globals.css — always use tokens, not raw values
- Fonts: Cormorant Garamond (display), DM Sans (body), Noto Naskh Arabic (Arabic), IBM Plex Mono (code)
- Colors: forest green primary (#1a3a2a), brass accent (#c9a84c), warm gray neutrals

### Backend
- Environment vars in `.env` at project root: OPENAI_APIKEY, PINECONE_API_KEY, PINECONE_INDEX, model, OPENAI_EMBEDDER
- Pinecone ops use ThreadPoolExecutor (20 workers) — keep thread-safe
- Streaming endpoint returns SSE events: agent_start, agent_thinking, agent_message, search_start, search_result, synthesis_start, synthesis_chunk, complete, error
- System prompts are in Roman Urdu (see `core/prompts.py`)

### Data
- Quran embeddings include: English (Mustafa Khattab) + Urdu + tafseer text, prefixed with "Surah {name} verse {number}"
- English Tafseer: Ibn Kathir from spa5k/tafsir_api CDN, IDs: `tafseer_ibn_kathir_en_{surah}_{ayah}_{chunk}`
- Known gap: Surah Luqman (31) not indexed in Quran vector DB

## API Endpoints

### Chat
- `POST /api/chat` — Sync Q&A
- `POST /api/chat/stream` — SSE streaming Q&A

### Data
- `GET /api/scholars` — List scholars
- `GET /api/tafseer/compare/{verse_key}` — Multi-scholar comparison
- `GET /api/reciters` — Audio reciters
- `GET /api/audio/verse/{surah}/{ayah}` — Verse audio

### User
- `POST/GET/PATCH/DELETE /api/user/{user_id}/bookmarks`
- `GET /api/user/{user_id}/history`

### Admin
- `GET /api/admin/stats` — Pinecone/DB statistics
- `POST /api/admin/upload` — Upload data files
- `GET /api/admin/status` — System health
