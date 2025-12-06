"""Document processing orchestrator.

Combines: PDF extraction → Chunking → (later) Embedding → (later) Vector storage
"""

import structlog

from app.services.pdf_extractor import extract_text
from app.services.chunker import chunk_text, Chunk

logger = structlog.get_logger(__name__)


class ProcessingResult:
    """Result of document processing."""
    
    def __init__(
        self,
        success: bool,
        chunks: list[Chunk] | None = None,
        error: str | None = None,
        total_chars: int = 0,
    ):
        self.success = success
        self.chunks = chunks or []
        self.error = error
        self.total_chars = total_chars


async def process_document(
    file_bytes: bytes,
    file_type: str,
    document_id: str,
    chunk_size: int = 500,
    chunk_overlap: int = 50,
) -> ProcessingResult:
    """Process a document: extract text, chunk it.
    
    Args:
        file_bytes: Raw file content
        file_type: MIME type (application/pdf or text/plain)
        document_id: For logging
        chunk_size: Target chunk size in characters
        chunk_overlap: Overlap between chunks
    
    Returns:
        ProcessingResult with chunks or error
    
    Note: This is async to allow future integration with async embedding.
    Currently the actual work is synchronous (PyMuPDF is sync).
    """
    log = logger.bind(document_id=document_id, file_type=file_type)
    
    # Step 1: Extract text
    log.info("Extracting text from document")
    try:
        text = extract_text(file_bytes, file_type)
    except ValueError as e:
        log.error("Text extraction failed", error=str(e))
        return ProcessingResult(success=False, error=f"Extraction failed: {e}")
    
    log.info("Text extracted", chars=len(text))
    
    # Step 2: Chunk text
    log.info("Chunking text")
    try:
        chunks = chunk_text(
            text,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
        )
    except Exception as e:
        log.error("Chunking failed", error=str(e))
        return ProcessingResult(success=False, error=f"Chunking failed: {e}")
    
    log.info("Chunking complete", num_chunks=len(chunks))
    
    # Step 3: Embedding will be added later
    # For now, we just return the chunks
    
    return ProcessingResult(
        success=True,
        chunks=chunks,
        total_chars=len(text),
    )

