"""FastAPI application entrypoint."""

import structlog
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.api.routes import documents, search, chat, health

# Configure structured logging
structlog.configure(
    processors=[
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.UnicodeDecoder(),
        (
            structlog.dev.ConsoleRenderer()
            if get_settings().is_development
            else structlog.processors.JSONRenderer()
        ),
    ],
    wrapper_class=structlog.stdlib.BoundLogger,
    context_class=dict,
    logger_factory=structlog.stdlib.LoggerFactory(),
    cache_logger_on_first_use=True,
)

logger = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan manager for startup/shutdown events."""
    settings = get_settings()
    logger.info(
        "Starting HybridRAG API",
        environment=settings.env,
        port=settings.port,
    )

    # Startup: Initialize database
    if settings.supabase_db_url:
        try:
            from app.services.database import init_db
            await init_db()
            logger.info("Database initialized")
        except Exception as e:
            logger.warning("Database init failed (will retry on first request)", error=str(e))
    else:
        logger.warning("Database not configured - running in limited mode")

    # TODO: Initialize Qdrant client
    # TODO: Initialize R2 client

    yield

    # Shutdown: Clean up resources
    logger.info("Shutting down HybridRAG API")

    if settings.supabase_db_url:
        try:
            from app.services.database import close_db
            await close_db()
            logger.info("Database connections closed")
        except Exception as e:
            logger.warning("Database close failed", error=str(e))


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()
    
    app = FastAPI(
        title="HybridRAG API",
        description="Cost-Optimized Enterprise Search Engine with Hybrid RAG",
        version="0.1.0",
        docs_url="/docs" if settings.is_development else None,
        redoc_url="/redoc" if settings.is_development else None,
        lifespan=lifespan,
    )
    
    # Configure CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"] if settings.is_development else ["https://your-frontend.vercel.app"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    # Register routers
    app.include_router(health.router, tags=["Health"])
    app.include_router(documents.router, prefix="/api/v1", tags=["Documents"])
    app.include_router(search.router, prefix="/api/v1", tags=["Search"])
    app.include_router(chat.router, prefix="/api/v1", tags=["Chat"])
    
    return app


# Create the application instance
app = create_app()


if __name__ == "__main__":
    import uvicorn
    
    settings = get_settings()
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=settings.port,
        reload=settings.is_development,
    )

