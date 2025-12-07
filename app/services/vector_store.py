"""Vector store service using Qdrant.

Why Qdrant?
- 1GB free tier on Qdrant Cloud
- Built-in support for metadata filtering
- Fast similarity search with HNSW index
- Easy to use Python client
"""

import uuid
import structlog
from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    PointStruct,
    VectorParams,
    Filter,
    FieldCondition,
    MatchValue,
    PayloadSchemaType,
)

from app.config import get_settings

logger = structlog.get_logger(__name__)

# Qdrant client singleton
_qdrant_client: QdrantClient | None = None

# Embedding dimensions (Cohere embed-english-v3.0)
EMBEDDING_DIMENSIONS = 1024


def get_qdrant_client() -> QdrantClient:
    """Get or create Qdrant client."""
    global _qdrant_client
    
    if _qdrant_client is None:
        settings = get_settings()
        
        if settings.qdrant_url:
            _qdrant_client = QdrantClient(
                url=settings.qdrant_url,
                api_key=settings.qdrant_api_key or None,
            )
        else:
            # Use in-memory Qdrant for local development
            logger.warning("QDRANT_URL not configured, using in-memory storage")
            _qdrant_client = QdrantClient(":memory:")
    
    return _qdrant_client


async def ensure_collection_exists(collection_name: str | None = None) -> None:
    """Create collection if it doesn't exist.
    
    Args:
        collection_name: Optional custom name, defaults to config value
    """
    settings = get_settings()
    name = collection_name or settings.qdrant_collection
    
    client = get_qdrant_client()
    
    # Check if collection exists
    collections = client.get_collections().collections
    exists = any(c.name == name for c in collections)
    
    if not exists:
        logger.info("Creating Qdrant collection", collection=name)
        client.create_collection(
            collection_name=name,
            vectors_config=VectorParams(
                size=EMBEDDING_DIMENSIONS,
                distance=Distance.COSINE,  # Cosine similarity for text
            ),
        )
        # Create index on document_id for efficient filtering/deletion
        client.create_payload_index(
            collection_name=name,
            field_name="document_id",
            field_schema=PayloadSchemaType.KEYWORD,
        )
        logger.info("Collection created with document_id index", collection=name)
    else:
        logger.debug("Collection already exists", collection=name)


async def upsert_vectors(
    chunk_ids: list[str],
    embeddings: list[list[float]],
    metadata: list[dict],
    collection_name: str | None = None,
) -> None:
    """Insert or update vectors in Qdrant.
    
    Args:
        chunk_ids: Unique IDs for each chunk
        embeddings: Vector embeddings
        metadata: Metadata dict for each chunk (document_id, chunk_index, etc.)
        collection_name: Optional custom collection name
    """
    settings = get_settings()
    name = collection_name or settings.qdrant_collection
    log = logger.bind(collection=name, num_vectors=len(chunk_ids))
    
    await ensure_collection_exists(name)
    
    client = get_qdrant_client()
    
    # Create points - use UUID for Qdrant compatibility
    # Store original chunk_id in payload for reference
    points = []
    for chunk_id, embedding, meta in zip(chunk_ids, embeddings, metadata):
        # Generate UUID from chunk_id for Qdrant (deterministic)
        point_uuid = str(uuid.uuid5(uuid.NAMESPACE_DNS, chunk_id))
        # Store original chunk_id in payload
        payload = {**meta, "chunk_id": chunk_id}
        points.append(PointStruct(
            id=point_uuid,
            vector=embedding,
            payload=payload,
        ))
    
    log.info("Upserting vectors")
    client.upsert(collection_name=name, points=points)
    log.info("Vectors upserted successfully")


async def search_vectors(
    query_embedding: list[float],
    limit: int = 5,
    document_id: str | None = None,
    collection_name: str | None = None,
) -> list[dict]:
    """Search for similar vectors.
    
    Args:
        query_embedding: Query vector
        limit: Maximum results to return
        document_id: Optional filter to search within specific document
        collection_name: Optional custom collection name
    
    Returns:
        List of results with id, score, and payload
    """
    settings = get_settings()
    name = collection_name or settings.qdrant_collection
    
    client = get_qdrant_client()
    
    # Build filter if document_id provided
    query_filter = None
    if document_id:
        query_filter = Filter(
            must=[
                FieldCondition(
                    key="document_id",
                    match=MatchValue(value=document_id),
                )
            ]
        )
    
    # Use query_points (newer API) instead of deprecated search
    results = client.query_points(
        collection_name=name,
        query=query_embedding,
        limit=limit,
        query_filter=query_filter,
    )

    return [
        {
            "id": str(point.id),
            "score": point.score,
            "payload": point.payload,
        }
        for point in results.points
    ]


async def delete_document_vectors(
    document_id: str,
    collection_name: str | None = None,
) -> int:
    """Delete all vectors for a document.

    Args:
        document_id: Document ID to delete vectors for
        collection_name: Optional custom collection name

    Returns:
        Number of vectors deleted (approximate)
    """
    settings = get_settings()
    name = collection_name or settings.qdrant_collection
    log = logger.bind(collection=name, document_id=document_id)

    client = get_qdrant_client()

    # Check if collection exists
    if not client.collection_exists(name):
        log.warning("Collection does not exist, nothing to delete")
        return 0

    # Delete by filter (all chunks with this document_id)
    log.info("Deleting vectors for document")

    result = client.delete(
        collection_name=name,
        points_selector=Filter(
            must=[
                FieldCondition(
                    key="document_id",
                    match=MatchValue(value=document_id),
                )
            ]
        ),
    )

    log.info("Vectors deleted", status=result.status)
    return 1  # Qdrant doesn't return count, just success status

