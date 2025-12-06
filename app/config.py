"""Application configuration using Pydantic Settings."""

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # -------------------------------------------
    # Server Configuration
    # -------------------------------------------
    port: int = 8080
    env: Literal["development", "staging", "production"] = "development"
    debug: bool = True
    
    # -------------------------------------------
    # Database (Supabase)
    # -------------------------------------------
    supabase_url: str = ""
    supabase_anon_key: str = ""
    database_url: str = ""
    
    # -------------------------------------------
    # Cloudflare R2 (File Storage)
    # -------------------------------------------
    r2_account_id: str = ""
    r2_access_key_id: str = ""
    r2_secret_access_key: str = ""
    r2_bucket_name: str = "hybridrag-files"
    r2_public_url: str = ""
    
    # -------------------------------------------
    # Qdrant (Vector Database)
    # -------------------------------------------
    qdrant_url: str = ""
    qdrant_api_key: str = ""
    qdrant_collection: str = "documents"
    
    # -------------------------------------------
    # AI Services
    # -------------------------------------------
    cohere_api_key: str = ""
    groq_api_key: str = ""
    gemini_api_key: str = ""
    
    # -------------------------------------------
    # Cost Router Configuration
    # -------------------------------------------
    complexity_threshold: float = 0.5
    simple_query_max_tokens: int = 50
    
    # -------------------------------------------
    # Processing Configuration
    # -------------------------------------------
    chunk_size: int = 512
    chunk_overlap: int = 50
    max_file_size_mb: int = 50
    
    @property
    def is_development(self) -> bool:
        """Check if running in development mode."""
        return self.env == "development"
    
    @property
    def r2_endpoint_url(self) -> str:
        """Get R2 S3-compatible endpoint URL."""
        return f"https://{self.r2_account_id}.r2.cloudflarestorage.com"


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()

