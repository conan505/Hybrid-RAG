"""Text chunking service for RAG.

Why chunking?
- Embedding models have token limits (usually ~512 tokens)
- Smaller chunks = more precise retrieval
- Overlapping chunks = context continuity at boundaries

Strategy: Recursive character splitting with overlap
"""

from dataclasses import dataclass


@dataclass
class Chunk:
    """A chunk of text with metadata."""
    
    text: str           # The chunk content
    index: int          # Position in document (0, 1, 2...)
    start_char: int     # Character offset in original text
    end_char: int       # End character offset


def chunk_text(
    text: str,
    chunk_size: int = 500,
    chunk_overlap: int = 50,
    min_chunk_size: int = 50,
) -> list[Chunk]:
    """Split text into overlapping chunks.
    
    Args:
        text: The full document text
        chunk_size: Target size of each chunk in characters (~100 chars = ~25 tokens)
        chunk_overlap: Overlap between consecutive chunks
        min_chunk_size: Minimum chunk size (skip tiny trailing chunks)
    
    Returns:
        List of Chunk objects with text and position info
    
    Why these defaults?
        - 500 chars ≈ 125 tokens (well under embedding model limits)
        - 50 char overlap ≈ 1-2 sentences of context
        - Smaller chunks = better precision, larger = better context
    """
    if not text or not text.strip():
        return []
    
    text = text.strip()
    
    # If text is small enough, return as single chunk
    if len(text) <= chunk_size:
        return [Chunk(text=text, index=0, start_char=0, end_char=len(text))]
    
    chunks = []
    start = 0
    index = 0
    
    while start < len(text):
        # Calculate end position
        end = min(start + chunk_size, len(text))
        
        # Try to break at sentence or word boundary (look back up to 100 chars)
        if end < len(text):
            # Look for sentence end (. ! ?)
            search_start = max(end - 100, start)
            best_break = None
            
            for i in range(end - 1, search_start, -1):
                if text[i] in ".!?" and (i + 1 >= len(text) or text[i + 1].isspace()):
                    best_break = i + 1
                    break
            
            # If no sentence break, try word boundary (space)
            if best_break is None:
                for i in range(end - 1, search_start, -1):
                    if text[i].isspace():
                        best_break = i + 1
                        break
            
            if best_break:
                end = best_break
        
        chunk_text_content = text[start:end].strip()
        
        # Only add if meets minimum size
        if len(chunk_text_content) >= min_chunk_size:
            chunks.append(Chunk(
                text=chunk_text_content,
                index=index,
                start_char=start,
                end_char=end,
            ))
            index += 1
        
        # Move start position (subtract overlap for continuity)
        start = end - chunk_overlap
        
        # Prevent infinite loop
        if start >= len(text) - min_chunk_size:
            break
    
    return chunks

