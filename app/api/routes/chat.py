"""Chat and completion endpoints."""

import json
from fastapi import APIRouter, HTTPException, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.services.rag import query_rag, stream_rag


router = APIRouter()


class ChatMessage(BaseModel):
    """Chat message model."""
    
    role: str = Field(..., pattern="^(user|assistant|system)$")
    content: str


class ChatRequest(BaseModel):
    """Request model for chat completions."""
    
    messages: list[ChatMessage]
    document_ids: list[str] | None = Field(
        default=None, description="Limit context to specific documents"
    )
    stream: bool = Field(default=True, description="Stream the response")
    model_preference: str | None = Field(
        default=None, description="Force a specific model (groq/gemini)"
    )


class ChatResponse(BaseModel):
    """Response model for chat completions (non-streaming)."""
    
    message: ChatMessage
    model_used: str
    context_chunks: list[str]
    usage: dict


class QueryRequest(BaseModel):
    """Simple query request (single question)."""
    
    question: str = Field(..., min_length=1, max_length=2000)
    document_ids: list[str] | None = None
    stream: bool = True


@router.post(
    "/chat",
    summary="Chat with documents",
    description="Have a conversation with your documents using RAG.",
    response_model=None,
)
async def chat(request: ChatRequest) -> ChatResponse | StreamingResponse:
    """
    Chat with documents using RAG.

    Flow:
    1. Extract query from latest message
    2. Semantic search for relevant chunks
    3. Route to appropriate LLM (cost-aware)
    4. Generate response with context
    """
    # Get the latest user message as the query
    user_messages = [m for m in request.messages if m.role == "user"]
    if not user_messages:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No user message found",
        )

    question = user_messages[-1].content

    try:
        if request.stream:
            # Streaming response
            iterator, sources, decision = await stream_rag(
                question=question,
                document_ids=request.document_ids,
                model_preference=request.model_preference,
            )

            async def generate_stream():
                """Generate SSE stream."""
                # First send sources as metadata
                yield f"data: {json.dumps({'type': 'sources', 'sources': [s.chunk_id for s in sources]})}\n\n"
                yield f"data: {json.dumps({'type': 'model', 'provider': decision.provider.value})}\n\n"

                # Stream content
                async for chunk in iterator:
                    yield f"data: {json.dumps({'type': 'content', 'text': chunk})}\n\n"

                yield "data: [DONE]\n\n"

            return StreamingResponse(
                generate_stream(),
                media_type="text/event-stream",
            )
        else:
            # Non-streaming response
            result = await query_rag(
                question=question,
                document_ids=request.document_ids,
                model_preference=request.model_preference,
            )

            return ChatResponse(
                message=ChatMessage(role="assistant", content=result.answer),
                model_used=result.model_used,
                context_chunks=[s.chunk_id for s in result.sources],
                usage={
                    "prompt_tokens": result.prompt_tokens,
                    "completion_tokens": result.completion_tokens,
                    "provider": result.provider,
                    "routing_reason": result.routing_reason,
                },
            )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(e),
        )


@router.post(
    "/query",
    summary="Simple question answering",
    description="Ask a single question about your documents.",
    response_model=None,
)
async def query(request: QueryRequest) -> ChatResponse | StreamingResponse:
    """
    Simple question answering interface.
    
    Simpler than chat - just a single question/answer.
    """
    # Convert to chat format
    chat_request = ChatRequest(
        messages=[ChatMessage(role="user", content=request.question)],
        document_ids=request.document_ids,
        stream=request.stream,
    )
    
    return await chat(chat_request)

