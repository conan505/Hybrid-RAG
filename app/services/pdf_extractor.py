"""PDF text extraction service.

Uses PyMuPDF (fitz) for reliable PDF text extraction.
Why PyMuPDF? Fast, accurate, handles complex layouts.
"""

import fitz  # PyMuPDF


def extract_text_from_pdf(pdf_bytes: bytes) -> str:
    """Extract all text from a PDF file.
    
    Args:
        pdf_bytes: Raw PDF file content
    
    Returns:
        Extracted text as a single string, pages separated by newlines
    
    Raises:
        ValueError: If PDF is empty or cannot be parsed
    """
    try:
        # Open PDF from bytes (no temp file needed)
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    except Exception as e:
        raise ValueError(f"Failed to open PDF: {e}")
    
    if doc.page_count == 0:
        doc.close()
        raise ValueError("PDF has no pages")
    
    text_parts = []
    
    for page_num in range(doc.page_count):
        page = doc[page_num]
        # Extract text with layout preservation
        page_text = page.get_text("text")
        
        if page_text.strip():
            text_parts.append(page_text.strip())
    
    doc.close()
    
    if not text_parts:
        raise ValueError("PDF contains no extractable text (might be scanned/image-only)")
    
    # Join pages with double newline for clear separation
    return "\n\n".join(text_parts)


def extract_text_from_txt(txt_bytes: bytes) -> str:
    """Extract text from a plain text file.
    
    Args:
        txt_bytes: Raw text file content
    
    Returns:
        Decoded text content
    
    Raises:
        ValueError: If file is empty or cannot be decoded
    """
    # Try common encodings
    for encoding in ["utf-8", "latin-1", "cp1252"]:
        try:
            text = txt_bytes.decode(encoding)
            if text.strip():
                return text.strip()
        except UnicodeDecodeError:
            continue
    
    raise ValueError("Could not decode text file (unsupported encoding)")


def extract_text(file_bytes: bytes, file_type: str) -> str:
    """Extract text based on file type.
    
    Args:
        file_bytes: Raw file content
        file_type: MIME type (application/pdf or text/plain)
    
    Returns:
        Extracted text content
    """
    if file_type == "application/pdf":
        return extract_text_from_pdf(file_bytes)
    elif file_type == "text/plain":
        return extract_text_from_txt(file_bytes)
    else:
        raise ValueError(f"Unsupported file type: {file_type}")

