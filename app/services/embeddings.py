"""Embedding service using Cohere API.

Why Cohere?
- Free tier: 1000 API calls/month
- High quality embeddings (embed-english-v3.0)
- 1024 dimensions, good balance of quality and storage
- Supports input_type for optimized search embeddings

Alternative: Could use OpenAI, but Cohere free tier is more generous.
"""

import cohere
import structlog

from app.config import get_settings

logger = structlog.get_logger(__name__)

# Cohere client singleton
_cohere_client: cohere.Client | None = None


def get_cohere_client() -> cohere.Client:
    """Get or create Cohere client."""
    global _cohere_client
    
    if _cohere_client is None:
        settings = get_settings()
        if not settings.cohere_api_key:
            raise ValueError("COHERE_API_KEY not configured")
        _cohere_client = cohere.Client(api_key=settings.cohere_api_key)
    
    return _cohere_client


async def generate_embeddings(
    texts: list[str],
    input_type: str = "search_document",
) -> list[list[float]]:
    """Generate embeddings for a list of texts.
    
    Args:
        texts: List of text strings to embed
        input_type: "search_document" for indexing, "search_query" for queries
    
    Returns:
        List of embedding vectors (each is a list of floats)
    
    Why input_type matters:
        - "search_document": Optimized for documents being indexed
        - "search_query": Optimized for search queries
        Using the right type improves retrieval quality.
    """
    if not texts:
        return []
    
    log = logger.bind(num_texts=len(texts), input_type=input_type)
    log.info("Generating embeddings")
    
    try:
        client = get_cohere_client()
        
        # Cohere embed API call
        response = client.embed(
            texts=texts,
            model="embed-english-v3.0",
            input_type=input_type,
        )
        
        embeddings = response.embeddings
        log.info("Embeddings generated", num_embeddings=len(embeddings))
        
        return embeddings
        
    except Exception as e:
        log.error("Embedding generation failed", error=str(e))
        raise


async def generate_query_embedding(query: str) -> list[float]:
    """Generate embedding for a search query.
    
    Args:
        query: The search query text
    
    Returns:
        Single embedding vector
    """
    embeddings = await generate_embeddings([query], input_type="search_query")
    return embeddings[0]


# For testing without API key
async def generate_mock_embeddings(
    texts: list[str],
    dimensions: int = 1024,
) -> list[list[float]]:
    """Generate mock embeddings for testing.
    
    Creates deterministic fake embeddings based on text hash.
    NOT for production - only for testing without API key.
    """
    import hashlib
    
    embeddings = []
    for text in texts:
        # Create deterministic "embedding" from text hash
        text_hash = hashlib.sha256(text.encode()).hexdigest()
        # Convert hash to list of floats
        embedding = []
        for i in range(dimensions):
            # Use different parts of hash for each dimension
            byte_idx = i % 32
            val = int(text_hash[byte_idx * 2:(byte_idx * 2) + 2], 16) / 255.0
            # Normalize to [-1, 1] range
            embedding.append((val * 2) - 1)
        embeddings.append(embedding)
    
    return embeddings

