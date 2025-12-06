"""RAG (Retrieval Augmented Generation) service.

Why RAG?
- LLMs don't know your documents
- Search retrieves relevant context
- LLM generates answer grounded in your data
- Reduces hallucinations with source attribution

Flow:
1. User asks a question
2. Search for relevant chunks (semantic + keyword)
3. Build prompt with context
4. Generate answer with LLM
5. Return answer with sources
"""

import structlog
from dataclasses import dataclass
from typing import AsyncIterator

from app.services.search import semantic_search, SearchResult
from app.services.llm.router import generate, stream, RoutingDecision, LLMProvider
from app.services.llm.groq import LLMResponse

logger = structlog.get_logger(__name__)


# System prompt for RAG
RAG_SYSTEM_PROMPT = """You are a helpful assistant that answers questions based on the provided context.

Rules:
1. Only use information from the context to answer
2. If the context doesn't contain the answer, say "I don't have enough information to answer that"
3. Be concise and direct
4. Cite which document(s) your answer comes from when relevant

Context from documents:
{context}
"""


@dataclass
class RAGResponse:
    """Response from RAG query."""
    
    answer: str
    sources: list[SearchResult]  # Chunks used as context
    model_used: str
    provider: str  # "groq" or "gemini"
    routing_reason: str
    prompt_tokens: int
    completion_tokens: int


def build_context(sources: list[SearchResult], max_chars: int = 8000) -> str:
    """Build context string from search results.
    
    Limits total context to max_chars to stay within LLM limits.
    """
    context_parts = []
    total_chars = 0
    
    for i, source in enumerate(sources):
        chunk_text = f"[{source.filename}]: {source.text}"
        
        if total_chars + len(chunk_text) > max_chars:
            # Stop adding if we'd exceed limit
            break
        
        context_parts.append(chunk_text)
        total_chars += len(chunk_text)
    
    return "\n\n".join(context_parts)


async def query_rag(
    question: str,
    document_ids: list[str] | None = None,
    num_chunks: int = 5,
    model_preference: str | None = None,
) -> RAGResponse:
    """Answer a question using RAG.
    
    Args:
        question: User's question
        document_ids: Optional filter to specific documents
        num_chunks: Number of chunks to retrieve
        model_preference: Force "groq" or "gemini"
    
    Returns:
        RAGResponse with answer and sources
    """
    log = logger.bind(question=question[:50])
    log.info("Starting RAG query")
    
    # Step 1: Search for relevant chunks
    # For now just semantic search. TODO: Add hybrid search
    doc_id = document_ids[0] if document_ids and len(document_ids) == 1 else None
    sources = await semantic_search(
        query=question,
        limit=num_chunks,
        document_id=doc_id,
    )
    log.info("Retrieved context", num_sources=len(sources))
    
    # Step 2: Build context
    context = build_context(sources)
    
    if not context:
        # No context found - still try to answer
        context = "(No relevant documents found)"
    
    # Step 3: Build messages
    messages = [
        {"role": "system", "content": RAG_SYSTEM_PROMPT.format(context=context)},
        {"role": "user", "content": question},
    ]
    
    # Step 4: Generate answer
    llm_response, decision = await generate(
        messages=messages,
        preference=model_preference,
    )
    
    log.info(
        "RAG query complete",
        provider=decision.provider.value,
        tokens=llm_response.total_tokens,
    )
    
    return RAGResponse(
        answer=llm_response.content,
        sources=sources,
        model_used=llm_response.model,
        provider=decision.provider.value,
        routing_reason=decision.reason,
        prompt_tokens=llm_response.prompt_tokens,
        completion_tokens=llm_response.completion_tokens,
    )


async def stream_rag(
    question: str,
    document_ids: list[str] | None = None,
    num_chunks: int = 5,
    model_preference: str | None = None,
) -> tuple[AsyncIterator[str], list[SearchResult], RoutingDecision]:
    """Stream RAG answer.
    
    Returns:
        (content_iterator, sources, routing_decision)
    
    Usage:
        iterator, sources, decision = await stream_rag("What is...?")
        async for chunk in iterator:
            print(chunk, end="")
    """
    log = logger.bind(question=question[:50])
    log.info("Starting RAG stream")
    
    # Search
    doc_id = document_ids[0] if document_ids and len(document_ids) == 1 else None
    sources = await semantic_search(
        query=question,
        limit=num_chunks,
        document_id=doc_id,
    )
    
    # Build prompt
    context = build_context(sources) or "(No relevant documents found)"
    messages = [
        {"role": "system", "content": RAG_SYSTEM_PROMPT.format(context=context)},
        {"role": "user", "content": question},
    ]
    
    # Stream answer
    iterator, decision = await stream(
        messages=messages,
        preference=model_preference,
    )
    
    return iterator, sources, decision

