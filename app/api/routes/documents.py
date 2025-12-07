"""Document upload and management endpoints."""

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.document import Document, DocumentStatus
from app.services.database import get_db
from app.storage.r2 import upload_to_r2

router = APIRouter()

# Allowed file types and max size
ALLOWED_MIME_TYPES = {
    "application/pdf": ".pdf",
    "text/plain": ".txt",
}
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB

# Cost protection limits (to stay within free tier)
# R2 Free Tier: 10GB storage, 1M Class A ops/month, 10M Class B ops/month
MAX_TOTAL_STORAGE_GB = 5  # Stay well under 10GB free tier
MAX_DOCUMENTS = 50  # Limit total documents to prevent cost overrun


class DocumentUploadResponse(BaseModel):
    """Response model for document upload."""
    
    document_id: str
    filename: str
    status: str
    message: str


class DocumentStatusResponse(BaseModel):
    """Response model for document processing status."""
    
    document_id: str
    filename: str
    status: str
    chunks_processed: int | None = None
    error: str | None = None


@router.post(
    "/documents/upload",
    response_model=DocumentUploadResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Upload a document",
    description="Upload a PDF or TXT file for processing. Returns immediately with document ID.",
)
async def upload_document(
    file: UploadFile = File(..., description="PDF or TXT file to upload"),
    db: AsyncSession = Depends(get_db),
) -> DocumentUploadResponse:
    """
    Upload a document for processing.

    Flow:
    1. Validate file type and size
    2. Upload to R2 storage
    3. Create document record in database (status: pending)
    4. Background worker will process it (chunking, embedding)
    """
    settings = get_settings()

    # COST PROTECTION: Check document count limit before upload
    from sqlalchemy import func
    doc_count_result = await db.execute(
        select(func.count(Document.id))
    )
    doc_count = doc_count_result.scalar() or 0

    if doc_count >= MAX_DOCUMENTS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Document limit reached ({MAX_DOCUMENTS}). Delete some documents before uploading new ones. This limit protects against unexpected cloud costs.",
        )

    # COST PROTECTION: Check total storage usage
    storage_result = await db.execute(
        select(func.sum(Document.file_size))
    )
    total_storage = storage_result.scalar() or 0
    max_storage_bytes = MAX_TOTAL_STORAGE_GB * 1024 * 1024 * 1024

    if total_storage >= max_storage_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Storage limit reached ({MAX_TOTAL_STORAGE_GB}GB). Delete some documents before uploading new ones. This limit protects against unexpected cloud costs.",
        )

    # Step 1: Validate file type
    content_type = file.content_type or "application/octet-stream"
    if content_type not in ALLOWED_MIME_TYPES:
        allowed = list(ALLOWED_MIME_TYPES.keys())
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File type '{content_type}' not allowed. Allowed: {allowed}",
        )

    # Step 2: Read file content and validate size
    file_content = await file.read()
    file_size = len(file_content)

    if file_size > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File too large. Maximum size: {MAX_FILE_SIZE // (1024*1024)} MB",
        )

    if file_size == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File is empty",
        )

    # Step 3: Upload to R2
    # Skip if R2 not configured (for local testing)
    r2_key = ""
    if settings.r2_account_id:
        r2_key = await upload_to_r2(
            file_content=file_content,
            filename=file.filename or "unnamed",
            content_type=content_type,
        )
    else:
        # Local dev mode - generate a fake key
        import uuid
        r2_key = f"local/{uuid.uuid4()}/{file.filename or 'unnamed'}"

    # Step 4: Create document record
    document = Document(
        filename=file.filename or "unnamed",
        file_type=content_type,
        file_size=file_size,
        r2_key=r2_key,
        status=DocumentStatus.PENDING,
    )
    db.add(document)
    await db.flush()  # Get the generated ID

    # TODO: In Day 3, we'll add background processing here

    return DocumentUploadResponse(
        document_id=document.id,
        filename=document.filename,
        status=document.status.value,
        message="Document uploaded. Processing will begin shortly.",
    )


@router.get(
    "/documents/{document_id}/status",
    response_model=DocumentStatusResponse,
    summary="Get document processing status",
    description="Check the processing status of an uploaded document.",
)
async def get_document_status(
    document_id: str,
    db: AsyncSession = Depends(get_db),
) -> DocumentStatusResponse:
    """Get the processing status of a document."""
    result = await db.execute(
        select(Document).where(Document.id == document_id)
    )
    document = result.scalar_one_or_none()

    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document {document_id} not found",
        )

    return DocumentStatusResponse(
        document_id=document.id,
        filename=document.filename,
        status=document.status.value,
        chunks_processed=document.chunk_count,
        error=document.error_message,
    )


@router.get(
    "/documents",
    summary="List all documents",
    description="Get a list of all uploaded documents.",
)
async def list_documents(
    db: AsyncSession = Depends(get_db),
) -> list[DocumentStatusResponse]:
    """List all documents, ordered by creation date (newest first)."""
    result = await db.execute(
        select(Document).order_by(Document.created_at.desc())
    )
    documents = result.scalars().all()

    return [
        DocumentStatusResponse(
            document_id=doc.id,
            filename=doc.filename,
            status=doc.status.value,
            chunks_processed=doc.chunk_count,
            error=doc.error_message,
        )
        for doc in documents
    ]


@router.delete(
    "/documents/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a document",
    description="Delete a document and all its associated chunks.",
)
async def delete_document(
    document_id: str,
    db: AsyncSession = Depends(get_db),
) -> None:
    """Delete a document and its chunks.

    Note: R2 and Qdrant cleanup will be added later.
    For now, just deletes from database.
    """
    result = await db.execute(
        select(Document).where(Document.id == document_id)
    )
    document = result.scalar_one_or_none()

    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document {document_id} not found",
        )

    # TODO: Delete from R2 (settings.r2_bucket_name, document.r2_key)
    # TODO: Delete vectors from Qdrant

    await db.delete(document)
    # Commit happens automatically via get_db dependency


@router.post(
    "/documents/{document_id}/process",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Process a pending document",
    description="Trigger processing for a pending document (extract, chunk, embed, store).",
)
async def process_document_endpoint(
    document_id: str,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Trigger document processing.

    This endpoint triggers background processing for a pending document.
    The document must be in 'pending' status.
    """
    from app.worker.processor import process_pending_document
    from app.services.database import get_session_factory

    result = await db.execute(
        select(Document).where(Document.id == document_id)
    )
    document = result.scalar_one_or_none()

    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document {document_id} not found",
        )

    if document.status != DocumentStatus.PENDING:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Document is not pending (status: {document.status.value})",
        )

    # Process in background
    async def process_in_background():
        session_factory = get_session_factory()
        async with session_factory() as session:
            result = await session.execute(
                select(Document).where(Document.id == document_id)
            )
            doc = result.scalar_one_or_none()
            if doc:
                await process_pending_document(session, doc)

    background_tasks.add_task(process_in_background)

    return {
        "document_id": document_id,
        "status": "processing",
        "message": "Document processing started",
    }
