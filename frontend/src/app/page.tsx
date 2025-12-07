"use client";

/**
 * Main page - HybridRAG interface.
 *
 * Layout:
 * - Left sidebar: Document upload and list
 * - Right main area: Chat interface
 */

import { useState, useEffect, useCallback } from "react";
import FileUpload from "@/components/FileUpload";
import DocumentList from "@/components/DocumentList";
import Chat from "@/components/Chat";
import { Document, listDocuments } from "@/lib/api";

export default function Home() {
  const [documents, setDocuments] = useState<Document[]>([]);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [isLoading, setIsLoading] = useState(true);

  // Load documents on mount
  const loadDocuments = useCallback(async () => {
    try {
      const docs = await listDocuments();
      setDocuments(docs);
    } catch (err) {
      console.error("Failed to load documents:", err);
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDocuments();
  }, [loadDocuments]);

  // Handle new upload
  const handleUploadComplete = (doc: Document) => {
    setDocuments((prev) => [doc, ...prev]);
  };

  // Handle document selection
  const handleSelect = (id: string) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  };

  // Handle document deletion
  const handleDelete = (id: string) => {
    setDocuments((prev) => prev.filter((doc) => doc.id !== id));
    setSelectedIds((prev) => prev.filter((x) => x !== id));
  };

  return (
    <div className="flex h-screen bg-white dark:bg-gray-900">
      {/* Left Sidebar - Documents */}
      <aside className="w-80 border-r dark:border-gray-700 flex flex-col">
        <div className="p-4 border-b dark:border-gray-700">
          <h1 className="text-xl font-bold text-gray-800 dark:text-white">
            HybridRAG
          </h1>
          <p className="text-sm text-gray-500 mt-1">
            Chat with your documents
          </p>
        </div>

        {/* Upload */}
        <div className="p-4 border-b dark:border-gray-700">
          <FileUpload onUploadComplete={handleUploadComplete} />
        </div>

        {/* Document list */}
        <div className="flex-1 overflow-y-auto p-4">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-sm font-semibold text-gray-600 dark:text-gray-300">
              Documents
            </h2>
            {selectedIds.length > 0 && (
              <button
                onClick={() => setSelectedIds([])}
                className="text-xs text-blue-500 hover:underline"
              >
                Clear selection
              </button>
            )}
          </div>

          {isLoading ? (
            <div className="text-center py-8 text-gray-400">Loading...</div>
          ) : (
            <DocumentList
              documents={documents}
              selectedIds={selectedIds}
              onSelect={handleSelect}
              onDelete={handleDelete}
            />
          )}
        </div>
      </aside>

      {/* Main Chat Area */}
      <main className="flex-1 flex flex-col">
        <Chat documentIds={selectedIds.length > 0 ? selectedIds : undefined} />
      </main>
    </div>
  );
}
