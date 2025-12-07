"""Cohere reranking service.

Why reranking?
- Semantic search (bi-encoder) is fast but approximate
- Reranking (cross-encoder) is slower but more accurate
- Cross-encoder sees query AND document together
- Significantly improves relevance for top results

Flow:
1. Semantic search returns top 20 candidates
2. Reranker scores each candidate against query
3. Return top 5 reranked results

Cost: Cohere free tier includes reranking (1000 calls/month)
"""

import structlog
import cohere
from dataclasses import dataclass

from app.config import get_settings
from app.models.search import SearchResult  # Shared model to avoid circular import

logger = structlog.get_logger(__name__)

# Cohere rerank model
RERANK_MODEL = "rerank-english-v3.0"


@dataclass
class RerankResult:
    """Result from reranking."""
    
    original: SearchResult
    rerank_score: float  # Cohere relevance score (0-1)


def get_cohere_client() -> cohere.Client:
    """Get Cohere client for reranking."""
    settings = get_settings()
    if not settings.cohere_api_key:
        raise ValueError("COHERE_API_KEY not configured")
    return cohere.Client(api_key=settings.cohere_api_key)


def rerank(
    query: str,
    results: list[SearchResult],
    top_n: int = 5,
) -> list[SearchResult]:
    """Rerank search results using Cohere.
    
    Args:
        query: The user's query
        results: Initial search results to rerank
        top_n: Number of top results to return
    
    Returns:
        Reranked list of SearchResult (with updated scores)
    """
    if not results:
        return []
    
    log = logger.bind(query=query[:50], num_results=len(results))
    
    settings = get_settings()
    if not settings.cohere_api_key:
        log.warning("COHERE_API_KEY not set, skipping rerank")
        return results[:top_n]
    
    log.info("Reranking with Cohere")
    
    client = get_cohere_client()
    
    # Extract texts for reranking
    documents = [r.text for r in results]
    
    # Call Cohere rerank
    response = client.rerank(
        model=RERANK_MODEL,
        query=query,
        documents=documents,
        top_n=top_n,
        return_documents=False,  # We just need indices
    )
    
    # Map back to SearchResult with new scores
    reranked = []
    for item in response.results:
        original = results[item.index]
        # Create new SearchResult with rerank score
        reranked.append(SearchResult(
            chunk_id=original.chunk_id,
            document_id=original.document_id,
            filename=original.filename,
            text=original.text,
            score=item.relevance_score,  # Use rerank score
            chunk_index=original.chunk_index,
        ))
    
    log.info("Reranking complete", top_score=reranked[0].score if reranked else 0)
    
    return reranked


def mock_rerank(
    query: str,
    results: list[SearchResult],
    top_n: int = 5,
) -> list[SearchResult]:
    """Mock reranking for testing without API key.
    
    Uses simple keyword matching as a proxy for relevance.
    """
    if not results:
        return []
    
    query_words = set(query.lower().split())
    
    scored = []
    for r in results:
        # Count query word matches in text
        text_words = set(r.text.lower().split())
        matches = len(query_words & text_words)
        # Combine with original score
        mock_score = (matches * 0.1) + (r.score * 0.5)
        scored.append((r, mock_score))
    
    # Sort by mock score descending
    scored.sort(key=lambda x: x[1], reverse=True)
    
    # Return with updated scores
    return [
        SearchResult(
            chunk_id=r.chunk_id,
            document_id=r.document_id,
            filename=r.filename,
            text=r.text,
            score=score,
            chunk_index=r.chunk_index,
        )
        for r, score in scored[:top_n]
    ]

