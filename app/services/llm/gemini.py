"""Gemini LLM service - smart model for complex queries.

Why Gemini?
- 1500 free requests/day
- Large context window (1M tokens)
- Good reasoning for complex queries
- Use for multi-step reasoning, analysis
"""

import structlog
from typing import AsyncIterator

import google.generativeai as genai
from app.config import get_settings
from app.services.llm.groq import LLMResponse  # Reuse dataclass

logger = structlog.get_logger(__name__)

# Default model - Gemini 1.5 Flash (fast, good balance)
DEFAULT_MODEL = "gemini-1.5-flash"


def configure_gemini() -> None:
    """Configure Gemini API with key."""
    settings = get_settings()
    if not settings.gemini_api_key:
        raise ValueError("GEMINI_API_KEY not configured")
    genai.configure(api_key=settings.gemini_api_key)


def convert_messages_to_gemini(messages: list[dict]) -> tuple[str | None, list[dict]]:
    """Convert OpenAI-style messages to Gemini format.
    
    Gemini uses "user" and "model" roles (not "assistant").
    System message is handled separately.
    
    Returns:
        (system_instruction, history)
    """
    system_instruction = None
    history = []
    
    for msg in messages:
        role = msg["role"]
        content = msg["content"]
        
        if role == "system":
            system_instruction = content
        elif role == "user":
            history.append({"role": "user", "parts": [content]})
        elif role == "assistant":
            history.append({"role": "model", "parts": [content]})
    
    return system_instruction, history


async def generate_gemini(
    messages: list[dict],
    model: str = DEFAULT_MODEL,
    max_tokens: int = 1024,
    temperature: float = 0.1,
) -> LLMResponse:
    """Generate completion using Gemini.
    
    Args:
        messages: Chat messages [{"role": "user", "content": "..."}]
        model: Model to use
        max_tokens: Maximum tokens in response
        temperature: Sampling temperature
    
    Returns:
        LLMResponse with content and usage stats
    """
    log = logger.bind(model=model, num_messages=len(messages))
    log.info("Generating with Gemini")
    
    configure_gemini()
    
    system_instruction, history = convert_messages_to_gemini(messages)
    
    # Create model with system instruction
    gemini_model = genai.GenerativeModel(
        model_name=model,
        system_instruction=system_instruction,
        generation_config=genai.GenerationConfig(
            max_output_tokens=max_tokens,
            temperature=temperature,
        ),
    )
    
    # Get the last user message for the prompt
    # History should contain all previous messages
    if history and history[-1]["role"] == "user":
        prompt = history[-1]["parts"][0]
        chat_history = history[:-1]
    else:
        prompt = ""
        chat_history = history
    
    # Start chat and send message
    chat = gemini_model.start_chat(history=chat_history)
    response = await chat.send_message_async(prompt)
    
    # Extract usage - Gemini provides this differently
    usage = response.usage_metadata
    
    result = LLMResponse(
        content=response.text,
        model=model,
        prompt_tokens=usage.prompt_token_count if usage else 0,
        completion_tokens=usage.candidates_token_count if usage else 0,
        total_tokens=usage.total_token_count if usage else 0,
    )
    
    log.info(
        "Gemini generation complete",
        prompt_tokens=result.prompt_tokens,
        completion_tokens=result.completion_tokens,
    )
    
    return result


async def stream_gemini(
    messages: list[dict],
    model: str = DEFAULT_MODEL,
    max_tokens: int = 1024,
    temperature: float = 0.1,
) -> AsyncIterator[str]:
    """Stream completion from Gemini.
    
    Args:
        messages: Chat messages
        model: Model to use
        max_tokens: Maximum tokens
        temperature: Sampling temperature
    
    Yields:
        Content chunks as they arrive
    """
    log = logger.bind(model=model, num_messages=len(messages))
    log.info("Streaming with Gemini")
    
    configure_gemini()
    
    system_instruction, history = convert_messages_to_gemini(messages)
    
    gemini_model = genai.GenerativeModel(
        model_name=model,
        system_instruction=system_instruction,
        generation_config=genai.GenerationConfig(
            max_output_tokens=max_tokens,
            temperature=temperature,
        ),
    )
    
    if history and history[-1]["role"] == "user":
        prompt = history[-1]["parts"][0]
        chat_history = history[:-1]
    else:
        prompt = ""
        chat_history = history
    
    chat = gemini_model.start_chat(history=chat_history)
    response = await chat.send_message_async(prompt, stream=True)
    
    async for chunk in response:
        if chunk.text:
            yield chunk.text
    
    log.info("Gemini streaming complete")

