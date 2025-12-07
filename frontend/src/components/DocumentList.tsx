"use client";

/**
 * Document list component.
 * 
 * Why this component?
 * - Shows all uploaded documents
 * - Displays processing status (pending/processing/completed/failed)
 * - Allows selecting documents for chat
 * - Allows deleting documents
 */

import { Document, deleteDocument } from "@/lib/api";

interface DocumentListProps {
  documents: Document[];
  selectedIds: string[];
  onSelect: (id: string) => void;
  onDelete: (id: string) => void;
}

const statusColors = {
  pending: "bg-yellow-100 text-yellow-800 dark:bg-yellow-900 dark:text-yellow-200",
  processing: "bg-blue-100 text-blue-800 dark:bg-blue-900 dark:text-blue-200",
  completed: "bg-green-100 text-green-800 dark:bg-green-900 dark:text-green-200",
  failed: "bg-red-100 text-red-800 dark:bg-red-900 dark:text-red-200",
};

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export default function DocumentList({ 
  documents, 
  selectedIds, 
  onSelect, 
  onDelete 
}: DocumentListProps) {
  const handleDelete = async (id: string, e: React.MouseEvent) => {
    e.stopPropagation();
    if (!confirm("Delete this document?")) return;
    
    try {
      await deleteDocument(id);
      onDelete(id);
    } catch (err) {
      alert(err instanceof Error ? err.message : "Delete failed");
    }
  };

  if (documents.length === 0) {
    return (
      <div className="text-center py-8 text-gray-500">
        <p>No documents uploaded yet.</p>
        <p className="text-sm mt-1">Upload a PDF or TXT file to get started.</p>
      </div>
    );
  }

  return (
    <div className="space-y-2">
      {documents.map((doc) => (
        <div
          key={doc.id}
          onClick={() => doc.status === "completed" && onSelect(doc.id)}
          className={`
            p-3 rounded-lg border transition-colors
            ${doc.status === "completed" 
              ? "cursor-pointer hover:border-blue-300" 
              : "cursor-not-allowed opacity-60"
            }
            ${selectedIds.includes(doc.id) 
              ? "border-blue-500 bg-blue-50 dark:bg-blue-900/20" 
              : "border-gray-200 dark:border-gray-700"
            }
          `}
        >
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3 min-w-0">
              {/* Checkbox for selection */}
              <input
                type="checkbox"
                checked={selectedIds.includes(doc.id)}
                onChange={() => onSelect(doc.id)}
                disabled={doc.status !== "completed"}
                className="h-4 w-4 rounded border-gray-300"
                onClick={(e) => e.stopPropagation()}
              />
              
              {/* Document icon */}
              <svg className="w-5 h-5 text-gray-400 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
              </svg>
              
              {/* Filename */}
              <span className="truncate font-medium">{doc.filename}</span>
            </div>

            <div className="flex items-center gap-2 flex-shrink-0">
              {/* Size */}
              <span className="text-xs text-gray-400">{formatBytes(doc.size_bytes)}</span>
              
              {/* Status badge */}
              <span className={`text-xs px-2 py-0.5 rounded-full ${statusColors[doc.status]}`}>
                {doc.status}
              </span>
              
              {/* Chunk count */}
              {doc.status === "completed" && (
                <span className="text-xs text-gray-400">{doc.chunk_count} chunks</span>
              )}
              
              {/* Delete button */}
              <button
                onClick={(e) => handleDelete(doc.id, e)}
                className="p-1 text-gray-400 hover:text-red-500 transition-colors"
                title="Delete document"
              >
                <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                </svg>
              </button>
            </div>
          </div>
          
          {/* Error message for failed documents */}
          {doc.status === "failed" && doc.error_message && (
            <p className="mt-2 text-xs text-red-500">{doc.error_message}</p>
          )}
        </div>
      ))}
    </div>
  );
}

