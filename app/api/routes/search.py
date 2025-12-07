"""Search and retrieval endpoints."""

from fastapi import APIRouter, HTTPException, Query, status
from pydantic import BaseModel, Field

from app.services.search import semantic_search as do_semantic_search


router = APIRouter()


class SearchResult(BaseModel):
    """Individual search result."""
    
    chunk_id: str
    document_id: str
    content: str
    score: float
    metadata: dict | None = None


class SearchResponse(BaseModel):
    """Response model for search queries."""
    
    query: str
    results: list[SearchResult]
    total_results: int
    search_type: str  # "semantic", "keyword", or "hybrid"


class HybridSearchRequest(BaseModel):
    """Request model for hybrid search."""
    
    query: str = Field(..., min_length=1, max_length=1000)
    top_k: int = Field(default=5, ge=1, le=20)
    semantic_weight: float = Field(default=0.7, ge=0.0, le=1.0)
    rerank: bool = Field(default=True, description="Apply reranking to results")
    document_ids: list[str] | None = Field(default=None, description="Filter by specific documents")


@router.post(
    "/search",
    response_model=SearchResponse,
    summary="Hybrid search",
    description="Search using hybrid (semantic + keyword) search with reranking.",
)
async def hybrid_search(request: HybridSearchRequest) -> SearchResponse:
    """
    Perform hybrid search across documents.

    Currently uses semantic search with reranking.
    Keyword search will be added in a future update.
    """
    try:
        # Use semantic search (reranking is built-in)
        results = await do_semantic_search(
            query=request.query,
            limit=request.top_k,
            document_id=request.document_ids[0] if request.document_ids else None,
        )

        return SearchResponse(
            query=request.query,
            results=[
                SearchResult(
                    chunk_id=r.chunk_id,
                    document_id=r.document_id,
                    content=r.text,
                    score=r.score,
                    metadata={
                        "filename": r.filename,
                        "chunk_index": r.chunk_index,
                    },
                )
                for r in results
            ],
            total_results=len(results),
            search_type="semantic",  # Will be "hybrid" when keyword search is added
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Search failed: {e}",
        )


@router.get(
    "/search/semantic",
    response_model=SearchResponse,
    summary="Semantic search only",
    description="Search documents using vector similarity (semantic) search only.",
)
async def semantic_search(
    query: str = Query(..., min_length=1, max_length=1000),
    top_k: int = Query(default=5, ge=1, le=20),
    document_id: str | None = Query(default=None, description="Filter by document"),
) -> SearchResponse:
    """Perform semantic-only search."""
    try:
        results = await do_semantic_search(
            query=query,
            limit=top_k,
            document_id=document_id,
        )

        return SearchResponse(
            query=query,
            results=[
                SearchResult(
                    chunk_id=r.chunk_id,
                    document_id=r.document_id,
                    content=r.text,
                    score=r.score,
                    metadata={
                        "filename": r.filename,
                        "chunk_index": r.chunk_index,
                    },
                )
                for r in results
            ],
            total_results=len(results),
            search_type="semantic",
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Search failed: {e}",
        )


@router.get(
    "/search/keyword",
    response_model=SearchResponse,
    summary="Keyword search only",
    description="Search documents using keyword (full-text) search only.",
)
async def keyword_search(
    query: str = Query(..., min_length=1, max_length=1000),
    top_k: int = Query(default=5, ge=1, le=20),
) -> SearchResponse:
    """Perform keyword-only search."""
    # TODO: Implement keyword search
    
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Keyword search not yet implemented",
    )

