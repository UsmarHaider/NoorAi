from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.routes import router
from app.api.admin import router as admin_router
from app.core.config import get_settings
from app.models.database import init_db

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler for startup/shutdown events."""
    # Startup
    init_db()  # Initialize database tables
    yield
    # Shutdown (nothing needed currently)

app = FastAPI(
    title="Qur'an AI Assistant",
    lifespan=lifespan,
    description="""
    ## Qur'an AI Assistant API

    A RAG-based Q&A system that answers questions from:
    - Qur'an (Arabic + Urdu Translation)
    - Tafseer (Ibn Kathir, Tafheem-ul-Qur'an)
    - Sahih Hadith (Bukhari, Muslim)

    ### Features
    - Roman Urdu input support
    - Citation-first answers
    - No hallucination (only answers from verified sources)

    ### Disclaimer
    Yeh platform sirf taleemi maqsad ke liye hai.
    Shar'i faislay ke liye qualified Islamic scholar se rabta karein.
    """,
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# CORS middleware for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API routes
app.include_router(router, prefix="/api")
app.include_router(admin_router, prefix="/api")


@app.get("/")
async def root():
    return {
        "message": "Qur'an AI Assistant API",
        "docs": "/docs",
        "health": "/api/health"
    }
