from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.api.v1.router import api_router
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

app = FastAPI(
    title=settings.APP_NAME,
    description="Central Context Management System for Microservices",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.BACKEND_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API router
app.include_router(api_router, prefix=settings.API_V1_STR)


@app.on_event("startup")
async def log_startup_configuration():
    backend_root = Path(__file__).resolve().parents[1]
    env_path = backend_root / ".env"
    logger.info(
        "Startup config: env_file=%s exists=%s debug=%s repo_cache_dir=%s github_org=%s broker_url=%s result_backend=%s",
        str(env_path),
        env_path.exists(),
        settings.DEBUG,
        settings.REPO_CACHE_DIR,
        settings.GITHUB_ORG,
        settings.CELERY_BROKER_URL,
        settings.CELERY_RESULT_BACKEND,
    )
    logger.info(
        "Secrets loaded: github_token_set=%s anthropic_key_set=%s secret_key_set=%s",
        bool(settings.GITHUB_TOKEN),
        bool(settings.ANTHROPIC_API_KEY),
        bool(settings.SECRET_KEY),
    )


@app.get("/")
async def root():
    return {
        "message": "Central Context Management System",
        "version": "1.0.0",
        "docs": "/docs",
    }


@app.get("/health")
async def health_check():
    return {"status": "healthy"}
