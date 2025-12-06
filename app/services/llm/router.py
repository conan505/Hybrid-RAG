"""Cost-aware LLM router.

Why a router?
- Groq is fast and free but less capable
- Gemini is smarter but has daily limits (1500 req/day)
- Route simple queries to Groq, complex to Gemini
- Fallback if one service is unavailable

Complexity heuristics:
- Short queries with simple keywords → Groq
- Long queries, multi-step reasoning → Gemini
- Keywords like "analyze", "compare", "explain why" → Gemini
"""

import re
import structlog
from enum import Enum
from dataclasses import dataclass
from typing import AsyncIterator

from app.config import get_settings
from app.services.llm.groq import generate_groq, stream_groq, LLMResponse
from app.services.llm.gemini import generate_gemini, stream_gemini

logger = structlog.get_logger(__name__)


class LLMProvider(str, Enum):
    """Available LLM providers."""
    GROQ = "groq"
    GEMINI = "gemini"


# Keywords that suggest complex reasoning
COMPLEX_KEYWORDS = [
    r"\banalyze\b", r"\bcompare\b", r"\bcontrast\b",
    r"\bexplain\s+why\b", r"\bexplain\s+how\b",
    r"\bstep.by.step\b", r"\breason\b", r"\bsummarize\b",
    r"\bpros\s+and\s+cons\b", r"\badvantages\b", r"\bdisadvantages\b",
    r"\bcritically\b", r"\bevaluate\b", r"\bsynthesize\b",
]


@dataclass
class RoutingDecision:
    """Result of routing decision."""
    
    provider: LLMProvider
    reason: str
    complexity_score: float  # 0-1 scale


def calculate_complexity(query: str) -> float:
    """Calculate query complexity score (0-1).
    
    Factors:
    - Query length
    - Presence of complex keywords
    - Question depth (multiple questions)
    """
    score = 0.0
    query_lower = query.lower()
    
    # Factor 1: Length (longer = more complex)
    # Normalize to 0-0.3 based on length
    words = len(query.split())
    length_score = min(words / 100, 0.3)
    score += length_score
    
    # Factor 2: Complex keywords (0.1 per keyword, max 0.4)
    keyword_count = 0
    for pattern in COMPLEX_KEYWORDS:
        if re.search(pattern, query_lower):
            keyword_count += 1
    keyword_score = min(keyword_count * 0.1, 0.4)
    score += keyword_score
    
    # Factor 3: Multiple questions (0.15 per question mark, max 0.3)
    question_count = query.count("?")
    question_score = min((question_count - 1) * 0.15, 0.3) if question_count > 1 else 0
    score += question_score
    
    return min(score, 1.0)


def route_query(query: str, preference: str | None = None) -> RoutingDecision:
    """Decide which LLM to use for a query.
    
    Args:
        query: The user's query
        preference: Force a specific provider ("groq" or "gemini")
    
    Returns:
        RoutingDecision with provider and reason
    """
    settings = get_settings()
    
    # Handle explicit preference
    if preference:
        provider = LLMProvider(preference.lower())
        return RoutingDecision(
            provider=provider,
            reason=f"User requested {provider.value}",
            complexity_score=0.0,
        )
    
    # Calculate complexity
    complexity = calculate_complexity(query)
    
    # Check API key availability
    has_groq = bool(settings.groq_api_key)
    has_gemini = bool(settings.gemini_api_key)
    
    # Decision logic
    if complexity >= settings.complexity_threshold:
        # Complex query - prefer Gemini
        if has_gemini:
            return RoutingDecision(
                provider=LLMProvider.GEMINI,
                reason=f"Complex query (score={complexity:.2f})",
                complexity_score=complexity,
            )
        elif has_groq:
            return RoutingDecision(
                provider=LLMProvider.GROQ,
                reason="Complex but Gemini unavailable, falling back to Groq",
                complexity_score=complexity,
            )
    else:
        # Simple query - prefer Groq
        if has_groq:
            return RoutingDecision(
                provider=LLMProvider.GROQ,
                reason=f"Simple query (score={complexity:.2f})",
                complexity_score=complexity,
            )
        elif has_gemini:
            return RoutingDecision(
                provider=LLMProvider.GEMINI,
                reason="Simple but Groq unavailable, falling back to Gemini",
                complexity_score=complexity,
            )
    
    raise ValueError("No LLM provider configured (need GROQ_API_KEY or GEMINI_API_KEY)")


async def generate(
    messages: list[dict],
    preference: str | None = None,
    max_tokens: int = 1024,
    temperature: float = 0.1,
) -> tuple[LLMResponse, RoutingDecision]:
    """Generate completion using the best available LLM.
    
    Returns:
        (LLMResponse, RoutingDecision)
    """
    query = messages[-1]["content"] if messages else ""
    decision = route_query(query, preference)
    
    logger.info(
        "Routing LLM request",
        provider=decision.provider.value,
        reason=decision.reason,
    )
    
    if decision.provider == LLMProvider.GROQ:
        response = await generate_groq(messages, max_tokens=max_tokens, temperature=temperature)
    else:
        response = await generate_gemini(messages, max_tokens=max_tokens, temperature=temperature)
    
    return response, decision


async def stream(
    messages: list[dict],
    preference: str | None = None,
    max_tokens: int = 1024,
    temperature: float = 0.1,
) -> tuple[AsyncIterator[str], RoutingDecision]:
    """Stream completion using the best available LLM.
    
    Returns:
        (AsyncIterator[str], RoutingDecision)
    """
    query = messages[-1]["content"] if messages else ""
    decision = route_query(query, preference)
    
    logger.info(
        "Routing LLM stream",
        provider=decision.provider.value,
        reason=decision.reason,
    )
    
    if decision.provider == LLMProvider.GROQ:
        iterator = stream_groq(messages, max_tokens=max_tokens, temperature=temperature)
    else:
        iterator = stream_gemini(messages, max_tokens=max_tokens, temperature=temperature)
    
    return iterator, decision

