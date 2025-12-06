"""Chat and completion endpoints."""

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field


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
    2. Hybrid search for relevant chunks
    3. Route to appropriate LLM (cost-aware)
    4. Generate response with context
    """
    # TODO: Implement search
    # TODO: Implement cost-aware routing
    # TODO: Implement LLM call
    # TODO: Implement streaming
    
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Chat not yet implemented",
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

