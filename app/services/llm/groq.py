"""Groq LLM service - fast inference for simple queries.

Why Groq?
- Extremely fast inference (~500 tokens/sec)
- Free tier available
- Llama-3-8b good for factual QA
- Use for simple, straightforward queries
"""

import structlog
from dataclasses import dataclass
from typing import AsyncIterator

from groq import Groq, AsyncGroq
from app.config import get_settings

logger = structlog.get_logger(__name__)

# Default model - Llama 3 8B (fast, good for simple QA)
DEFAULT_MODEL = "llama-3.1-8b-instant"


@dataclass
class LLMResponse:
    """Response from LLM."""
    
    content: str
    model: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int


def get_groq_client() -> AsyncGroq:
    """Get async Groq client."""
    settings = get_settings()
    if not settings.groq_api_key:
        raise ValueError("GROQ_API_KEY not configured")
    return AsyncGroq(api_key=settings.groq_api_key)


async def generate_groq(
    messages: list[dict],
    model: str = DEFAULT_MODEL,
    max_tokens: int = 1024,
    temperature: float = 0.1,
) -> LLMResponse:
    """Generate completion using Groq.
    
    Args:
        messages: Chat messages [{"role": "user", "content": "..."}]
        model: Model to use
        max_tokens: Maximum tokens in response
        temperature: Sampling temperature (0=deterministic)
    
    Returns:
        LLMResponse with content and usage stats
    """
    log = logger.bind(model=model, num_messages=len(messages))
    log.info("Generating with Groq")
    
    client = get_groq_client()
    
    response = await client.chat.completions.create(
        model=model,
        messages=messages,
        max_tokens=max_tokens,
        temperature=temperature,
    )
    
    result = LLMResponse(
        content=response.choices[0].message.content,
        model=response.model,
        prompt_tokens=response.usage.prompt_tokens,
        completion_tokens=response.usage.completion_tokens,
        total_tokens=response.usage.total_tokens,
    )
    
    log.info(
        "Groq generation complete",
        prompt_tokens=result.prompt_tokens,
        completion_tokens=result.completion_tokens,
    )
    
    return result


async def stream_groq(
    messages: list[dict],
    model: str = DEFAULT_MODEL,
    max_tokens: int = 1024,
    temperature: float = 0.1,
) -> AsyncIterator[str]:
    """Stream completion from Groq.
    
    Args:
        messages: Chat messages
        model: Model to use
        max_tokens: Maximum tokens
        temperature: Sampling temperature
    
    Yields:
        Content chunks as they arrive
    """
    log = logger.bind(model=model, num_messages=len(messages))
    log.info("Streaming with Groq")
    
    client = get_groq_client()
    
    stream = await client.chat.completions.create(
        model=model,
        messages=messages,
        max_tokens=max_tokens,
        temperature=temperature,
        stream=True,
    )
    
    async for chunk in stream:
        if chunk.choices[0].delta.content:
            yield chunk.choices[0].delta.content
    
    log.info("Groq streaming complete")

