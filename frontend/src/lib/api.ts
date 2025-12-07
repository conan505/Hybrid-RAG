/**
 * API client for HybridRAG backend.
 * 
 * Why a separate client?
 * - Centralized API calls
 * - Easy to change base URL for production
 * - Type-safe responses
 */

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

// ============ Types ============

export interface Document {
  id: string;
  filename: string;
  content_type: string;
  size_bytes: number;
  status: "pending" | "processing" | "completed" | "failed";
  error_message?: string;
  chunk_count: number;
  created_at: string;
}

export interface ChatMessage {
  role: "user" | "assistant" | "system";
  content: string;
}

export interface ChatResponse {
  message: ChatMessage;
  model_used: string;
  context_chunks: string[];
  usage: {
    prompt_tokens: number;
    completion_tokens: number;
    provider: string;
    routing_reason: string;
  };
}

// ============ Documents API ============

export async function uploadDocument(file: File): Promise<Document> {
  const formData = new FormData();
  formData.append("file", file);

  const response = await fetch(`${API_BASE}/documents/upload`, {
    method: "POST",
    body: formData,
  });

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.detail || "Upload failed");
  }

  return response.json();
}

export async function listDocuments(): Promise<Document[]> {
  const response = await fetch(`${API_BASE}/documents/`);
  
  if (!response.ok) {
    throw new Error("Failed to fetch documents");
  }

  return response.json();
}

export async function getDocument(id: string): Promise<Document> {
  const response = await fetch(`${API_BASE}/documents/${id}`);
  
  if (!response.ok) {
    throw new Error("Document not found");
  }

  return response.json();
}

export async function deleteDocument(id: string): Promise<void> {
  const response = await fetch(`${API_BASE}/documents/${id}`, {
    method: "DELETE",
  });

  if (!response.ok) {
    throw new Error("Failed to delete document");
  }
}

// ============ Chat API ============

export async function queryDocuments(
  question: string,
  documentIds?: string[],
): Promise<ChatResponse> {
  const response = await fetch(`${API_BASE}/query`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      question,
      document_ids: documentIds,
      stream: false,
    }),
  });

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.detail || "Query failed");
  }

  return response.json();
}

/**
 * Stream a chat response using Server-Sent Events.
 * 
 * Usage:
 *   for await (const chunk of streamChat(messages)) {
 *     if (chunk.type === 'content') console.log(chunk.text);
 *   }
 */
export async function* streamChat(
  messages: ChatMessage[],
  documentIds?: string[],
): AsyncGenerator<{ type: string; text?: string; sources?: string[]; provider?: string }> {
  const response = await fetch(`${API_BASE}/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      messages,
      document_ids: documentIds,
      stream: true,
    }),
  });

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.detail || "Chat failed");
  }

  const reader = response.body?.getReader();
  if (!reader) throw new Error("No response body");

  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop() || "";

    for (const line of lines) {
      if (line.startsWith("data: ")) {
        const data = line.slice(6);
        if (data === "[DONE]") return;
        try {
          yield JSON.parse(data);
        } catch {
          // Skip invalid JSON
        }
      }
    }
  }
}

