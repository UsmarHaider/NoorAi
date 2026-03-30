# NoorAI — Illuminating Islamic Knowledge Through AI

A conversational AI assistant that answers Islamic questions in **Roman Urdu** with verified citations from Quran, Hadith, and Tafseer — combining RAG-powered semantic search with scholarly accuracy.

---

## Problem Statement

Over **200 million** Urdu-speaking Muslims lack a reliable, instant way to get sourced Islamic answers in their language. The current landscape forces them to:

- **Manually search** Arabic databases they often cannot read
- **Rely on unverified** social media posts and WhatsApp forwards
- **Consult scholars** who are not always accessible or affordable
- **Use generic AI chatbots** that hallucinate Islamic rulings without sources

There is no single tool that lets a user **ask a question in the way they naturally speak** (Roman Urdu) and receive an **authentic, source-cited answer** instantly.

## Solution

NoorAI bridges this gap with a **Retrieval-Augmented Generation (RAG)** pipeline that:

1. **Understands natural Roman Urdu** — "namaz ka tarika batao" is understood as a query about Salah methodology
2. **Searches across 22,000+ authenticated sources** — Quran, Hadith, and Tafseer from 4 renowned scholars
3. **Cites every claim** — every statement links back to a specific Surah:Ayah, Hadith number, or Tafseer reference
4. **Shows its work** — real-time streaming reveals the AI's thinking process, search strategy, and confidence score

---

## Data Sources

### Quran — 6,236 Verses
| Field | Detail |
|-------|--------|
| Arabic Text | Original Quranic text |
| English Translation | Mustafa Khattab (The Clear Quran) |
| Urdu Translation | Standard Urdu translation |
| Embedding Strategy | English + Urdu + Tafseer text, prefixed with `"Surah {name} verse {number}"` |

### Ahadith — 15,000+ Narrations
| Collection | Author | Language |
|------------|--------|----------|
| **Sahih Bukhari** | Imam Muhammad al-Bukhari | English + Urdu |
| **Sahih Muslim** | Imam Muslim ibn al-Hajjaj | English |

Source: [fawazahmed0/hadith-api](https://github.com/fawazahmed0/hadith-api)

### Tafseer — 770+ Segments from 4 Scholars
| Scholar | Tafseer | Language | Notes |
|---------|---------|----------|-------|
| **Mufti Muhammad Shafi** | Ma'ariful Quran | English | Per-ayah commentary |
| **Ibn Kathir** | Tafsir Ibn Kathir | English | Via [spa5k/tafsir_api](https://github.com/spa5k/tafsir_api) CDN |
| **Dr. Israr Ahmed** | Bayan-ul-Quran | Urdu | Per-ayah commentary (default scholar) |
| **Shaykh Abdur-Rahman as-Sa'di** | Tafsir As-Sa'di | Urdu | Grouped by ayah ranges |

### Vector Database
| Index | Content | Vectors |
|-------|---------|---------|
| `quran-tafseer` | Quran ayahs + Tafseer chunks | ~92,905 |
| `ahadees` | Hadith narrations | ~15,000+ |

All vectors use **text-embedding-3-small** (1024 dimensions) via OpenAI.

---

## Architecture

### High-Level System Design

```
┌─────────────────────────────────────────────────────────┐
│                     Frontend (Next.js 14)                │
│  ┌──────────┐ ┌────────────┐ ┌───────────┐ ┌─────────┐ │
│  │   Chat   │ │   Agent    │ │ Analysis  │ │Bookmarks│ │
│  │Interface │ │  Panel     │ │  Panel    │ │& History│ │
│  └────┬─────┘ └────────────┘ └───────────┘ └─────────┘ │
│       │  SSE Stream                                      │
└───────┼─────────────────────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────────────────────────────┐
│                   Backend (FastAPI)                       │
│  ┌──────────────────────────────────────────────────┐   │
│  │              LangGraph State Machine              │   │
│  │                                                    │   │
│  │  ┌──────────┐   ┌──────────┐   ┌──────────────┐  │   │
│  │  │ Analyze  │──▶│  Search  │──▶│   Filter     │  │   │
│  │  │& Discuss │   │(42 parallel)  │ (Relevance)  │  │   │
│  │  │  [LLM]   │   │ [No LLM] │   │   [LLM]     │  │   │
│  │  └──────────┘   └────┬─────┘   └──────┬───────┘  │   │
│  │                      │                 │          │   │
│  │                 ┌────▼─────┐    ┌──────▼───────┐  │   │
│  │                 │Web Search│    │  Synthesize  │  │   │
│  │                 │(optional)│    │    [LLM]     │  │   │
│  │                 └──────────┘    └──────────────┘  │   │
│  └──────────────────────────────────────────────────┘   │
│                          │                               │
│  ┌───────────┐  ┌───────▼───────┐  ┌─────────────────┐ │
│  │  SQLite   │  │   Pinecone    │  │    OpenAI API   │ │
│  │(Users/    │  │ (Vector DB)   │  │  GPT-4o-mini    │ │
│  │Bookmarks) │  │ 2 indexes     │  │  Embeddings     │ │
│  └───────────┘  └───────────────┘  └─────────────────┘ │
└─────────────────────────────────────────────────────────┘
```

### RAG Pipeline — Only 3 LLM Calls

The pipeline is designed to minimize LLM usage while maximizing retrieval quality:

```
User Query (Roman Urdu)
        │
        ▼
┌─────────────────────────────────────────┐
│  Stage 1: ANALYZE & DISCUSS  [LLM #1]  │
│                                         │
│  • Extract intent & topic               │
│  • Generate keywords (EN + UR + AR)     │
│  • Create 6+ semantic search queries    │
│  • Identify specific surahs/references  │
└──────────────┬──────────────────────────┘
               │
               ▼
┌─────────────────────────────────────────┐
│  Stage 2: INTELLIGENT SEARCH [No LLM]  │
│                                         │
│  • 42 parallel Pinecone queries         │
│  • Cross-reference extraction           │
│  • Authority boosting & deduplication   │
│  • Threshold filtering:                 │
│    - Quran/Hadith ≥ 0.30               │
│    - Tafseer ≥ 0.28                    │
│    - Cross-ref gating ≥ 0.40          │
└──────────────┬──────────────────────────┘
               │
               ▼  (optional: Web Search)
┌─────────────────────────────────────────┐
│  Stage 3: RELEVANCE FILTER  [LLM #2]   │
│                                         │
│  • Inverted logic: asks "which are      │
│    IRRELEVANT?" (not "which relevant?") │
│  • Temperature = 0 for consistency      │
│  • Removes off-topic results            │
└──────────────┬──────────────────────────┘
               │
               ▼
┌─────────────────────────────────────────┐
│  Stage 4: SYNTHESIZE         [LLM #3]  │
│                                         │
│  • Code builds source sections from DB  │
│  • LLM writes explanation only          │
│  • Response in Roman Urdu with citations│
│  • Confidence score generation          │
└─────────────────────────────────────────┘
```

### LangGraph State Machine

```
discuss ──▶ search ──▶ [conditional: web_search] ──▶ filter ──▶ synthesize ──▶ END
```

The state machine carries **40+ fields** across stages including query analysis, search results, evaluation metrics, and conversation memory.

---

## Project Structure

```
quran/
├── backend/
│   ├── app/
│   │   ├── agents/
│   │   │   ├── fast_agents.py       # Core pipeline (analyze, search, filter, synthesize)
│   │   │   ├── streaming.py         # SSE streaming with real-time agent updates
│   │   │   ├── graph.py             # LangGraph state machine
│   │   │   ├── state.py             # QuranAgentState (40+ fields)
│   │   │   ├── conversation.py      # Multi-turn memory & pronoun resolution
│   │   │   └── web_search.py        # Optional web search integration
│   │   ├── api/
│   │   │   ├── routes.py            # REST + SSE endpoints (25+ routes)
│   │   │   └── admin.py             # Admin dashboard endpoints
│   │   ├── core/
│   │   │   ├── config.py            # Pydantic settings (env vars)
│   │   │   ├── prompts.py           # System prompts (Roman Urdu)
│   │   │   └── logging.py           # Structured logging
│   │   ├── models/
│   │   │   ├── database.py          # SQLite setup
│   │   │   └── user.py              # User/Bookmark/History models
│   │   ├── schemas/
│   │   │   └── chat.py              # Request/Response schemas
│   │   └── services/
│   │       ├── vector_store.py      # Pinecone integration
│   │       ├── hybrid_search.py     # Authority boosting, dedup, filtering
│   │       ├── multi_vector_store.py # Multi-index search (quran-tafseer + ahadees)
│   │       ├── translator.py        # Roman Urdu ↔ Urdu script
│   │       ├── scholar_comparison.py # Multi-scholar tafseer comparison
│   │       ├── conversation_memory.py # Session-based conversation context
│   │       ├── confidence.py        # Confidence score calculation
│   │       ├── embeddings.py        # OpenAI embedding wrapper
│   │       ├── response_cache.py    # Response caching
│   │       └── user_service.py      # Bookmarks & history
│   ├── data/
│   │   └── scripts/
│   │       ├── ingest_quran.py      # Quran → Pinecone
│   │       ├── ingest_hadith.py     # Hadith → Pinecone
│   │       ├── ingest_english_tafseer.py  # Ibn Kathir → Pinecone
│   │       ├── ingest_quran_tafseer.py    # All tafseers → Pinecone
│   │       └── ingest_all.py        # Batch ingest all sources
│   └── requirements.txt
├── frontend/
│   └── src/
│       ├── app/
│       │   ├── layout.tsx           # Root layout
│       │   ├── page.tsx             # Home page
│       │   └── admin/page.tsx       # Admin dashboard
│       ├── components/
│       │   ├── ChatInterface.tsx     # Main chat UI & streaming
│       │   ├── AgentPanel.tsx        # Real-time AI thinking visualization
│       │   ├── AnalysisPanel.tsx     # Search results breakdown
│       │   ├── ConfidenceDisplay.tsx  # Score visualization
│       │   ├── BookmarksPanel.tsx    # Saved answers
│       │   └── HistoryPanel.tsx      # Past searches
│       ├── lib/
│       │   └── api.ts               # API client + SSE streaming + types
│       └── styles/
│           └── globals.css          # Design system (3200+ lines)
├── .env                             # API keys (not committed)
├── CLAUDE.md                        # AI assistant instructions
└── README.md
```

---

## Tech Stack

| Layer | Technology | Purpose |
|-------|-----------|---------|
| **Frontend** | Next.js 14.1.0 (App Router) | Server-side rendering, routing |
| | React 18 + TypeScript | UI components |
| | Custom CSS Design System | Sacred geometry aesthetic, dark/light themes |
| **Backend** | FastAPI + Python 3.13 | REST API + SSE streaming |
| | LangGraph | State machine for RAG pipeline |
| | SQLAlchemy + SQLite | User data (bookmarks, history) |
| **AI/ML** | OpenAI GPT-4o-mini | LLM for analysis, filtering, synthesis |
| | text-embedding-3-small | 1024-dim vector embeddings |
| **Search** | Pinecone | Vector similarity search (2 indexes) |
| | ThreadPoolExecutor (20 workers) | Parallel search execution |
| **Data** | fawazahmed0/hadith-api | Hadith collections |
| | spa5k/tafsir_api | Ibn Kathir English tafseer |

### Design System
- **Fonts**: Cormorant Garamond (display), DM Sans (body), Noto Naskh Arabic (Arabic text), IBM Plex Mono (code)
- **Colors**: Deep forest green `#1a3a2a`, warm brass accent `#c9a84c`, warm gray neutrals
- **Icons**: All inline SVG — no emoji in UI
- **Themes**: Dark/Light mode via `data-theme` attribute

---

## API Endpoints

### Chat
| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/chat` | Synchronous Q&A |
| `POST` | `/api/chat/stream` | SSE streaming Q&A with real-time updates |

### Islamic Data
| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/scholars` | List available tafseer scholars |
| `GET` | `/api/tafseer/compare/{verse_key}` | Multi-scholar tafseer comparison |
| `GET` | `/api/tafseer/topic/{topic}` | Topic-based tafseer search |
| `GET` | `/api/reciters` | List Quran audio reciters |
| `GET` | `/api/audio/verse/{surah}/{ayah}` | Single verse audio |
| `GET` | `/api/audio/surah/{surah}` | Full surah audio |

### User Data
| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/user/{user_id}/bookmarks` | Save a bookmark |
| `GET` | `/api/user/{user_id}/bookmarks` | List bookmarks |
| `PATCH` | `/api/user/{user_id}/bookmarks/{id}` | Update bookmark |
| `DELETE` | `/api/user/{user_id}/bookmarks/{id}` | Delete bookmark |
| `GET` | `/api/user/{user_id}/history` | Search history |
| `GET` | `/api/user/{user_id}/stats` | User statistics |

### Session
| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/session/{session_id}/context` | Get conversation context |
| `DELETE` | `/api/session/{session_id}` | Clear session |

### Admin
| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/admin/stats` | Pinecone/DB statistics |
| `GET` | `/api/admin/status` | System health check |
| `POST` | `/api/admin/upload` | Upload data files |
| `POST` | `/api/admin/download` | Download from external sources |

---

## SSE Streaming Events

The `/api/chat/stream` endpoint emits the following Server-Sent Events:

| Event | Description |
|-------|-------------|
| `agent_start` | Agent pipeline initiated |
| `agent_thinking` | Real-time thinking/analysis updates |
| `agent_message` | Agent discussion messages |
| `search_start` | Search phase begins |
| `search_result` | Individual search results arriving |
| `synthesis_start` | Answer generation begins |
| `synthesis_chunk` | Streamed answer chunks |
| `complete` | Full response with sources & confidence |
| `error` | Error with details |

---

## Setup & Running

### Prerequisites
- Python 3.13+
- Node.js 18+
- Pinecone account (free tier works)
- OpenAI API key

### 1. Environment Variables

Create `.env` in the project root:
```env
OPENAI_APIKEY=sk-...
PINECONE_API_KEY=pcsk_...
PINECONE_INDEX=quran-ai
model=gpt-4o-mini
OPENAI_EMBEDDER=text-embedding-3-small
```

### 2. Backend
```bash
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### 3. Frontend
```bash
cd frontend
npm install
npm run dev
```

Visit **http://localhost:3000**

### 4. Data Ingestion

Load Islamic sources into Pinecone:
```bash
cd backend

# Ingest everything
python data/scripts/ingest_all.py

# Or individually
python data/scripts/ingest_quran.py
python data/scripts/ingest_hadith.py
python data/scripts/ingest_english_tafseer.py
python data/scripts/ingest_quran_tafseer.py
```

---

## What Makes NoorAI Different

| Feature | Generic AI Chatbots | NoorAI |
|---------|-------------------|--------|
| Language | English/Arabic only | **Roman Urdu native** — type how you speak |
| Sources | None — hallucinated answers | **Every claim traced** to Surah:Ayah or Hadith number |
| Coverage | Single source | **Cross-references** Quran + Hadith + 4 Tafseer scholars |
| Search | Keyword matching | **Semantic understanding** across 3 languages |
| Transparency | Black box | **Shows thinking**, search strategy, confidence score |
| Scholarly Depth | Surface-level | **4 renowned scholars'** tafseer with comparison view |

---

## Known Limitations

- **Surah Luqman (31)** is not indexed in the Quran vector DB (known data gap)
- Hadith collection currently limited to **Sahih Bukhari** and **Sahih Muslim** (other Sihah Sitta planned)
- Roman Urdu NLP is approximate — spelling variations may affect search quality
- SQLite limits concurrent users (suitable for single-server deployment)

---

## Disclaimer

> Yeh platform sirf **taleemi maqsad** ke liye hai. Shar'i faislay ke liye qualified Islamic scholar se rabta karein.
>
> This platform is for **educational purposes only**. For religious rulings, please consult a qualified Islamic scholar.
