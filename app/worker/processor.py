"""Background document processor.

Why background processing?
- PDF extraction and embedding can take seconds
- User gets immediate response (document_id)
- Worker processes asynchronously
- Scalable: can run multiple workers

For MVP, we use a simple polling approach.
Later, this can be replaced with Redis queue or Supabase triggers.
"""

import asyncio
import structlog

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.document import Document, DocumentChunk, DocumentStatus
from app.services.database import get_session_factory
from app.services.document_processor import process_document
from app.services.embeddings import generate_embeddings, generate_mock_embeddings
from app.services.vector_store import upsert_vectors
from app.storage.r2 import download_from_r2
from app.config import get_settings

logger = structlog.get_logger(__name__)


async def process_pending_document(
    session: AsyncSession,
    document: Document,
) -> bool:
    """Process a single pending document.
    
    Args:
        session: Database session
        document: Document to process
    
    Returns:
        True if successful, False if failed
    """
    log = logger.bind(document_id=document.id, filename=document.filename)
    log.info("Starting document processing")
    
    # Update status to processing
    document.status = DocumentStatus.PROCESSING
    await session.commit()
    
    try:
        # Step 1: Download file from R2
        settings = get_settings()
        if settings.r2_account_id:
            log.info("Downloading from R2", r2_key=document.r2_key)
            file_bytes = await download_from_r2(document.r2_key)
        else:
            # Local dev mode - skip R2
            log.warning("R2 not configured, using mock data")
            file_bytes = b"Mock document content for testing."
            if document.file_type == "application/pdf":
                # Can't mock PDF easily, mark as failed
                raise ValueError("R2 not configured - cannot download PDF")
        
        # Step 2: Process document (extract + chunk)
        result = await process_document(
            file_bytes=file_bytes,
            file_type=document.file_type,
            document_id=document.id,
        )
        
        if not result.success:
            raise ValueError(result.error)
        
        # Step 3: Generate embeddings
        log.info("Generating embeddings", num_chunks=len(result.chunks))
        chunk_texts = [chunk.text for chunk in result.chunks]

        if settings.cohere_api_key:
            embeddings = await generate_embeddings(chunk_texts)
        else:
            log.warning("COHERE_API_KEY not set, using mock embeddings")
            embeddings = await generate_mock_embeddings(chunk_texts)

        # Step 4: Save chunks to database and vector store
        log.info("Saving chunks to database")
        chunk_ids = []
        metadata_list = []

        for chunk in result.chunks:
            # Generate chunk ID
            chunk_id = f"{document.id}_{chunk.index}"
            chunk_ids.append(chunk_id)

            # Prepare metadata for Qdrant
            metadata_list.append({
                "document_id": document.id,
                "chunk_index": chunk.index,
                "filename": document.filename,
                "text": chunk.text,  # Store text for retrieval
            })

            # Save to database
            db_chunk = DocumentChunk(
                id=chunk_id,
                document_id=document.id,
                chunk_index=chunk.index,
                text=chunk.text,
                char_start=chunk.start_char,
                char_end=chunk.end_char,
            )
            session.add(db_chunk)

        # Step 5: Store embeddings in Qdrant
        log.info("Storing embeddings in Qdrant")
        await upsert_vectors(
            chunk_ids=chunk_ids,
            embeddings=embeddings,
            metadata=metadata_list,
        )

        # Step 6: Update document status
        document.status = DocumentStatus.COMPLETED
        document.chunk_count = len(result.chunks)
        document.error_message = None
        await session.commit()
        
        log.info("Document processing completed", chunk_count=len(result.chunks))
        return True
        
    except Exception as e:
        log.error("Document processing failed", error=str(e))
        document.status = DocumentStatus.FAILED
        document.error_message = str(e)
        await session.commit()
        return False


async def run_worker_loop(poll_interval: float = 5.0, max_iterations: int | None = None):
    """Run the worker loop, processing pending documents.
    
    Args:
        poll_interval: Seconds between polling for new documents
        max_iterations: Maximum iterations (None = run forever)
    """
    logger.info("Worker starting", poll_interval=poll_interval)
    
    session_factory = get_session_factory()
    iterations = 0
    
    while max_iterations is None or iterations < max_iterations:
        iterations += 1
        
        async with session_factory() as session:
            # Find pending documents
            result = await session.execute(
                select(Document)
                .where(Document.status == DocumentStatus.PENDING)
                .order_by(Document.created_at)
                .limit(1)  # Process one at a time
            )
            document = result.scalar_one_or_none()
            
            if document:
                await process_pending_document(session, document)
            else:
                # No pending documents, wait before polling again
                await asyncio.sleep(poll_interval)
    
    logger.info("Worker stopped", iterations=iterations)

