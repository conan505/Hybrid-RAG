"""Database connection and session management.

Uses SQLAlchemy async with asyncpg driver for Postgres.
Supabase provides a standard Postgres connection string.
"""

from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import get_settings
from app.models.document import Base

# Global engine - created once at startup
_engine = None
_session_factory = None


def get_engine():
    """Get or create the async database engine.
    
    Why async? FastAPI is async, so we use async database operations
    to avoid blocking the event loop during database queries.
    """
    global _engine
    
    if _engine is None:
        settings = get_settings()
        
        if not settings.database_url:
            raise RuntimeError("DATABASE_URL not configured")

        # Convert postgres:// to postgresql+asyncpg://
        # Supabase gives postgres://, but SQLAlchemy async needs postgresql+asyncpg://
        db_url = settings.database_url
        if db_url.startswith("postgres://"):
            db_url = db_url.replace("postgres://", "postgresql+asyncpg://", 1)
        elif db_url.startswith("postgresql://"):
            db_url = db_url.replace("postgresql://", "postgresql+asyncpg://", 1)
        
        _engine = create_async_engine(
            db_url,
            echo=settings.debug,  # Log SQL in debug mode
            pool_size=5,          # Connection pool size
            max_overflow=10,      # Extra connections allowed
            pool_pre_ping=True,   # Check connection health before use
            pool_recycle=300,     # Recycle connections after 5 minutes (Supabase timeout)
        )
    
    return _engine


def get_session_factory():
    """Get or create the session factory.
    
    Session factory creates new database sessions.
    Each API request should get its own session.
    """
    global _session_factory
    
    if _session_factory is None:
        engine = get_engine()
        _session_factory = async_sessionmaker(
            engine,
            class_=AsyncSession,
            expire_on_commit=False,  # Don't expire objects after commit
        )
    
    return _session_factory


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency that provides a database session.
    
    Usage in routes:
        @router.post("/documents")
        async def upload(db: AsyncSession = Depends(get_db)):
            ...
    
    The session is automatically closed after the request.
    """
    session_factory = get_session_factory()
    async with session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def init_db():
    """Create all database tables.
    
    Called at application startup.
    In production, use Alembic migrations instead.
    """
    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def close_db():
    """Close database connections.
    
    Called at application shutdown.
    """
    global _engine, _session_factory
    
    if _engine is not None:
        await _engine.dispose()
        _engine = None
        _session_factory = None

