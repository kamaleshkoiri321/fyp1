from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
from loguru import logger

from app.api.routes import router
from app.services.embedding_service import EmbeddingService

BASE_DIR = Path(__file__).resolve().parent.parent


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup: ensure FAISS index is ready."""
    logger.info("Starting AI Interview Feedback Service...")
    try:
        embedding_service = EmbeddingService()
        embedding_service.ensure_index()
        logger.info("FAISS index ready")
    except Exception as e:
        logger.warning(f"FAISS index initialization skipped: {e}")
    yield
    logger.info("Shutting down...")


app = FastAPI(
    title="AI Interview Feedback System",
    description="AI-powered interview evaluation with transcription, structured feedback, and PDF reports.",
    version="1.0.0",
    lifespan=lifespan,
)

# ── CORS ──
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── API Routes ──
app.include_router(router)

# ── Static Files ──
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")

# ── Frontend ──
@app.get("/")
async def read_root():
    html = (BASE_DIR / "index.html").read_text(encoding='utf-8')
    # Add cache-busting to script tags
    import time
    cache_buster = int(time.time())
    html = html.replace('/static/js/app.js', f'/static/js/app.js?v={cache_buster}')
    return HTMLResponse(content=html, status_code=200)


# ── Serve Frontend ──
@app.get("/", response_class=HTMLResponse)
async def serve_frontend():
    index_file = BASE_DIR / "index.html"
    return HTMLResponse(content=index_file.read_text(encoding="utf-8"))


# ── Health Check ──
@app.get("/health")
async def health_check():
    """Health check endpoint for monitoring and load balancers."""
    return {
        "status": "healthy",
        "service": "AI Interview Feedback System",
        "version": "1.0.0"
    }
