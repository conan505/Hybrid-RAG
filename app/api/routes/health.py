"""Health check endpoints."""

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, status
from pydantic import BaseModel

from app.config import get_settings


router = APIRouter()


class HealthResponse(BaseModel):
    """Health check response model."""
    
    status: str
    timestamp: str
    version: str
    environment: str


class DetailedHealthResponse(HealthResponse):
    """Detailed health check with service status."""
    
    services: dict[str, Any]


@router.get(
    "/health",
    response_model=HealthResponse,
    status_code=status.HTTP_200_OK,
    summary="Basic health check",
    description="Returns the basic health status of the API.",
)
async def health_check() -> HealthResponse:
    """Basic health check endpoint."""
    settings = get_settings()
    
    return HealthResponse(
        status="healthy",
        timestamp=datetime.now(timezone.utc).isoformat(),
        version="0.1.0",
        environment=settings.env,
    )


@router.get(
    "/health/detailed",
    response_model=DetailedHealthResponse,
    status_code=status.HTTP_200_OK,
    summary="Detailed health check",
    description="Returns detailed health status including all service connections.",
)
async def detailed_health_check() -> DetailedHealthResponse:
    """Detailed health check with service status."""
    settings = get_settings()
    
    # TODO: Add actual service health checks
    services = {
        "database": {
            "status": "unconfigured" if not settings.database_url else "pending",
            "latency_ms": None,
        },
        "qdrant": {
            "status": "unconfigured" if not settings.qdrant_url else "pending",
            "latency_ms": None,
        },
        "r2": {
            "status": "unconfigured" if not settings.r2_account_id else "pending",
            "latency_ms": None,
        },
        "cohere": {
            "status": "unconfigured" if not settings.cohere_api_key else "pending",
        },
        "groq": {
            "status": "unconfigured" if not settings.groq_api_key else "pending",
        },
        "gemini": {
            "status": "unconfigured" if not settings.gemini_api_key else "pending",
        },
    }
    
    return DetailedHealthResponse(
        status="healthy",
        timestamp=datetime.now(timezone.utc).isoformat(),
        version="0.1.0",
        environment=settings.env,
        services=services,
    )

