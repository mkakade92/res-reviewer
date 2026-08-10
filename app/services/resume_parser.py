import re
from io import BytesIO
from pathlib import Path


def _normalize_extracted_text(text: str) -> str:
    """Collapse repeated whitespace and force line breaks between blocks of text."""
    if not text:
        return ""

    normalized = re.sub(r"[\t\f\v]+", " ", text)
    normalized = re.sub(r"[ \t]{2,}", " ", normalized)
    normalized = re.sub(r"\s*\n\s*", "\n", normalized)
    normalized = re.sub(r"(?:\n\s*){3,}", "\n\n", normalized)
    normalized = re.sub(r"(?<!\n)\s{2,}(?!\n)", " ", normalized)
    return normalized.strip()


def extract_text_from_resume_bytes(content: bytes, filename: str) -> str:
    """Extract text from a PDF, DOCX, or markdown file provided as bytes.

    Uses pypdf for PDF, python-docx for .docx files, and plain text decoding for markdown files.
    Raises ValueError for unsupported file types.
    """
    suffix = Path(filename).suffix.lower()
    if suffix == ".pdf":
        try:
            from pypdf import PdfReader

            reader = PdfReader(BytesIO(content), strict=False)
            pages = []
            for page in reader.pages:
                try:
                    txt = page.extract_text() or ""
                except Exception:
                    txt = ""
                pages.append(txt)
            text = "\n".join(page for page in pages if page).strip()
            if text:
                return _normalize_extracted_text(text)
            raise ValueError("No extractable text was found in the PDF.")
        except Exception as e:
            raise ValueError(f"Failed to extract PDF text: {e}")
    elif suffix == ".docx":
        try:
            from docx import Document

            doc = Document(BytesIO(content))
            paragraphs = [p.text for p in doc.paragraphs if p.text]
            return _normalize_extracted_text("\n".join(paragraphs).strip())
        except Exception as e:
            raise ValueError(f"Failed to extract DOCX text: {e}")
    elif suffix in {".md", ".markdown", ".mdown", ".mkd"}:
        try:
            return _normalize_extracted_text(content.decode("utf-8").strip())
        except UnicodeDecodeError:
            return _normalize_extracted_text(content.decode("utf-8", errors="ignore").strip())
    elif suffix in {".txt", ".text", ".rtf"}:
        try:
            return _normalize_extracted_text(content.decode("utf-8").strip())
        except UnicodeDecodeError:
            return _normalize_extracted_text(content.decode("utf-8", errors="ignore").strip())
    else:
        raise ValueError("Unsupported file extension. Only .pdf, .docx, markdown, and plain text files are accepted.")
