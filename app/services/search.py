"""Search service - semantic search over documents.

Why a separate search service?
- Encapsulates search logic (embedding + vector search)
- Easy to add reranking for better relevance
- Clean interface for API layer
"""

import structlog

from app.services.embeddings import generate_query_embedding, generate_mock_embeddings
from app.services.vector_store import search_vectors, ensure_collection_exists
from app.services.reranker import rerank
from app.models.search import SearchResult  # Shared model to avoid circular import
from app.config import get_settings

logger = structlog.get_logger(__name__)


# Re-export for backward compatibility
__all__ = ["SearchResult", "semantic_search"]


async def semantic_search(
    query: str,
    limit: int = 5,
    document_id: str | None = None,
    use_rerank: bool = True,
) -> list[SearchResult]:
    """Search documents using semantic similarity + reranking.

    Args:
        query: Natural language search query
        limit: Maximum results to return
        document_id: Optional filter to search within specific document
        use_rerank: Whether to rerank results (improves relevance)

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

    # Fetch more candidates if reranking (reranker will narrow down)
    fetch_limit = limit * 4 if use_rerank else limit

    # Search vector store
    raw_results = await search_vectors(
        query_embedding=query_embedding,
        limit=fetch_limit,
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

    # Rerank for better relevance
    if use_rerank and results:
        log.info("Reranking results", candidates=len(results))
        results = rerank(query, results, top_n=limit)

    log.info("Search completed", num_results=len(results))
    return results

