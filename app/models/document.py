"""Document database model.

This model stores metadata about uploaded documents.
The actual file content is stored in R2, not in the database.
"""

import enum
import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, Enum, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Base class for all database models."""
    pass


class DocumentStatus(str, enum.Enum):
    """Document processing status.
    
    Flow: pending -> processing -> completed (or failed)
    """
    PENDING = "pending"        # Uploaded, waiting to be processed
    PROCESSING = "processing"  # Currently being chunked/embedded
    COMPLETED = "completed"    # Ready for search
    FAILED = "failed"          # Processing failed


class Document(Base):
    """Document metadata stored in Postgres.
    
    Attributes:
        id: Unique identifier (UUID as string for simplicity)
        filename: Original filename from upload
        file_type: MIME type (application/pdf, text/plain, etc.)
        file_size: Size in bytes
        r2_key: Object key in R2 storage (path to file)
        status: Processing status
        chunk_count: Number of chunks after processing (null until completed)
        error_message: Error details if status is FAILED
        created_at: Upload timestamp
        updated_at: Last modification timestamp
    """
    
    __tablename__ = "documents"
    
    # Primary key - using string UUID for cross-database compatibility
    id: Mapped[str] = mapped_column(
        String(36), 
        primary_key=True, 
        default=lambda: str(uuid.uuid4())
    )
    
    # File metadata
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    
    # Storage reference
    r2_key: Mapped[str] = mapped_column(String(500), nullable=False)
    
    # Processing status
    status: Mapped[DocumentStatus] = mapped_column(
        Enum(DocumentStatus), 
        default=DocumentStatus.PENDING,
        nullable=False
    )
    
    # Results (populated after processing)
    chunk_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    
    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False
    )
    
    def __repr__(self) -> str:
        return f"<Document {self.id[:8]}... {self.filename} ({self.status.value})>"

