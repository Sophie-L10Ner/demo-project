import os
import structlog
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from dotenv import load_dotenv
from openai import AsyncOpenAI

from db.database import init_db
from routes.generate import router as generate_router, set_openai_client
from routes.session import router as session_router, set_openai_status
from services.tts_service import load_voice

load_dotenv()

structlog.configure(
    processors=[
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.add_log_level,
        structlog.processors.JSONRenderer(),
    ],
)

logger = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    init_db()
    logger.info("database.initialized")

    api_key = os.getenv("OPENAI_API_KEY", "")
    client = AsyncOpenAI(api_key=api_key)

    # Quick connectivity check
    openai_ok = False
    if api_key and api_key != "your-openai-api-key-here":
        try:
            await client.models.list()
            openai_ok = True
            logger.info("openai.connected")
        except Exception as e:
            logger.error("openai.connection_failed", error=str(e))
    else:
        logger.warning("openai.no_api_key")

    set_openai_client(client)
    set_openai_status(openai_ok)

    # Load Piper TTS model and warm up ONNX Runtime (eliminates JIT delay on first request)
    load_voice()
    from services.tts_service import _synthesize_blocking
    _synthesize_blocking("Warming up.")
    logger.info("piper.ready")

    yield

    # Shutdown
    logger.info("server.shutdown")


app = FastAPI(
    title="StoryQuest API",
    version="1.0.0",
    lifespan=lifespan,
)

allowed_origins = os.getenv(
    "ALLOWED_ORIGINS",
    "http://localhost:5500,http://127.0.0.1:5500,http://localhost:3000,http://127.0.0.1:3000,http://localhost:8080,http://127.0.0.1:8080"
).split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],   # Open for local dev — restrict in production
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["X-Session-Id", "X-Story-Word-Count", "X-Generation-Ms", "X-Tts-Ms", "X-Total-Ms"],
)

app.include_router(generate_router, prefix="/api/v1")
app.include_router(session_router, prefix="/api/v1")

# Serve frontend as static files — must be mounted LAST so API routes take priority
frontend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "frontend"))
if os.path.exists(frontend_dir):
    app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="frontend")
