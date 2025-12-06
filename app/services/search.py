"""Search service - semantic search over documents.

Why a separate search service?
- Encapsulates search logic (embedding + vector search)
- Easy to add keyword search later (hybrid search)
- Clean interface for API layer
"""

import structlog
from dataclasses import dataclass

from app.services.embeddings import generate_query_embedding, generate_mock_embeddings
from app.services.vector_store import search_vectors, ensure_collection_exists
from app.config import get_settings

logger = structlog.get_logger(__name__)


@dataclass
class SearchResult:
    """A single search result."""
    
    chunk_id: str           # Original chunk ID
    document_id: str        # Parent document
    filename: str           # Original filename
    text: str               # Chunk text content
    score: float            # Similarity score (0-1 for cosine)
    chunk_index: int        # Position in document


async def semantic_search(
    query: str,
    limit: int = 5,
    document_id: str | None = None,
) -> list[SearchResult]:
    """Search documents using semantic similarity.
    
    Args:
        query: Natural language search query
        limit: Maximum results to return
        document_id: Optional filter to search within specific document
    
    Returns:
        List of SearchResult objects ordered by relevance
    """
    log = logger.bind(query=query[:50], limit=limit)
    log.info("Starting semantic search")

    settings = get_settings()

    # Ensure collection exists (creates empty if not)
    await ensure_collection_exists()

    # Generate query embedding
    if settings.cohere_api_key:
        query_embedding = await generate_query_embedding(query)
    else:
        log.warning("COHERE_API_KEY not set, using mock embeddings")
        embeddings = await generate_mock_embeddings([query])
        query_embedding = embeddings[0]
    
    # Search vector store
    raw_results = await search_vectors(
        query_embedding=query_embedding,
        limit=limit,
        document_id=document_id,
    )
    
    # Convert to SearchResult objects
    results = []
    for hit in raw_results:
        payload = hit["payload"]
        results.append(SearchResult(
            chunk_id=payload.get("chunk_id", hit["id"]),
            document_id=payload["document_id"],
            filename=payload.get("filename", "unknown"),
            text=payload["text"],
            score=hit["score"],
            chunk_index=payload.get("chunk_index", 0),
        ))
    
    log.info("Search completed", num_results=len(results))
    return results

