"""Search-related data models.

Why a separate file?
- Avoids circular imports between search.py and reranker.py
- Both modules need SearchResult
"""

from dataclasses import dataclass


@dataclass
class SearchResult:
    """A single search result."""
    
    chunk_id: str           # Original chunk ID
    document_id: str        # Parent document
    filename: str           # Original filename
    text: str               # Chunk text content
    score: float            # Similarity score (0-1 for cosine)
    chunk_index: int        # Position in document

