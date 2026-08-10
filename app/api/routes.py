from typing import Annotated

import json
import re
import uuid
from pathlib import Path
from typing import Any

from fastapi import APIRouter, File, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from starlette.concurrency import run_in_threadpool

from app.logging_config import logger
from app.services.resume_parser import extract_text_from_resume_bytes
from app.services.ollama_client import OllamaClient


router = APIRouter()
templates = Jinja2Templates(directory="app/templates")

SUPPORTED_CONTENT_TYPES = {
    "application/pdf": "pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "docx",
    "text/markdown": "markdown",
    "text/x-markdown": "markdown",
    "application/markdown": "markdown",
    "text/plain": "text",
    "text/csv": "text",
}
MARKDOWN_SUFFIXES = {".md", ".markdown", ".mdown", ".mkd"}
TEXT_SUFFIXES = {".txt", ".text", ".rtf"}
OUTPUT_DIR = Path(__file__).resolve().parents[1] / "generated_resumes"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def _detect_document_type(filename: str | None, content_type: str | None) -> str | None:
    if filename:
        suffix = Path(filename).suffix.lower()
        if suffix == ".pdf":
            return "pdf"
        if suffix == ".docx":
            return "docx"
        if suffix in MARKDOWN_SUFFIXES:
            return "markdown"
        if suffix in TEXT_SUFFIXES:
            return "text"

    if content_type and content_type in SUPPORTED_CONTENT_TYPES:
        return SUPPORTED_CONTENT_TYPES[content_type]

    return None


@router.get("/", response_class=HTMLResponse)
async def home(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(request=request, name="index.html", context={"request": request})


@router.post("/analyze")
async def analyze_resume(file: Annotated[UploadFile, File(...)]) -> dict:
    """Accepts a PDF or DOCX file, extracts text, sends to Ollama, and returns parsed JSON.

    - Validates Content-Type against SUPPORTED_TYPES
    - Extracts text using app.services.resume_parser
    - Calls Ollama via app.services.ollama_client
    - Attempts to parse JSON from the model response; if parsing fails, returns raw text under 'raw_model_output'
    """
    content_type = file.content_type or ""
    document_type = _detect_document_type(file.filename, content_type)

    logger.info("Received upload for %s", file.filename or "unnamed file")

    if document_type is None:
        logger.warning("Rejected unsupported upload: %s", file.filename)
        return JSONResponse(
            status_code=400,
            content={
                "is_supported": False,
                "document_type": None,
                "detail": "Unsupported file type. Please upload a PDF, DOCX, markdown, or plain text document.",
                "filename": file.filename,
            },
        )

    content = await file.read()
    if not content:
        logger.warning("Empty upload received for %s", file.filename)
        return JSONResponse(
            status_code=400,
            content={
                "is_supported": False,
                "document_type": document_type,
                "detail": "Uploaded file is empty.",
                "filename": file.filename,
            },
        )

    # Extract text in threadpool because parsing libraries are blocking
    text = ""
    extraction_error: str | None = None
    try:
        text = await run_in_threadpool(extract_text_from_resume_bytes, content, file.filename)
        logger.info("Extracted text from %s : %s", file.filename, text)
    except Exception as exc:
        extraction_error = str(exc)
        logger.exception("Failed to extract text from %s: %s", file.filename, exc)

    if not text:
        text = ""

    def _write_pdf(text: str, output_path: Path) -> None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        lines = [line.rstrip() for line in text.splitlines() if line.strip()]
        if not lines:
            lines = ["Resume content"]

        content_stream = "BT\n/F1 12 Tf\n72 720 Td\n"
        for index, line in enumerate(lines):
            escaped_line = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            content_stream += f"({escaped_line}) Tj\n"
            if index < len(lines) - 1:
                content_stream += "0 -14 Td\n"
        content_stream += "ET\n"

        objects: list[bytes] = []
        objects.append(b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n")
        objects.append(b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n")
        objects.append(b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n")
        stream_bytes = content_stream.encode("latin-1", errors="ignore")
        objects.append(f"4 0 obj\n<< /Length {len(stream_bytes)} >>\nstream\n".encode("latin-1") + stream_bytes + b"\nendstream\nendobj\n")
        objects.append(b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n")

        pdf_bytes = bytearray(b"%PDF-1.4\n")
        offsets: list[int] = []
        for obj in objects:
            offsets.append(len(pdf_bytes))
            pdf_bytes.extend(obj)

        xref_offset = len(pdf_bytes)
        pdf_bytes.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
        pdf_bytes.extend(b"0000000000 65535 f \n")
        for offset in offsets:
            pdf_bytes.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
        pdf_bytes.extend(f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF\n".encode("ascii"))
        output_path.write_bytes(pdf_bytes)

    # Build a prompt that asks the model to output structured JSON matching the AnalyzeResponse schema
    prompt = (
        "You are an expert resume writer and recruiter-focused reviewer. "
        "Task: analyze the resume text, rewrite it into a stronger recruiter-friendly resume, and produce a JSON object only. "
        "Important rules: "
        "1) Return valid JSON only. "
        "2) Do not include markdown, code fences, explanations, or text outside the JSON. "
        "3) The output must be a single JSON object with exactly these top-level keys: summary, skills, experience, education, improved_resume_text. "
        "3a) Use plain double-quoted strings, standard JSON arrays, and no trailing commas. "
        "4) For summary, skills, experience, and education, use objects with exactly these keys: feedback, suggestions. "
        "5) feedback must be a concise actionable summary. "
        "6) suggestions must be an array of strings with at least one item. "
        "7) improved_resume_text must be a complete rewritten resume as plain text, not a summary. "
        "8) improved_resume_text should include polished sections such as Name, Professional Summary, Skills, Experience, and Education when relevant. "
        "9) If information is missing, infer reasonable defaults and keep the resume professional. "
        "10) Make the rewritten resume concise, strong, and suitable for PDF generation.\n\n"
        f"RESUME_TEXT_START\n{text}\nRESUME_TEXT_END"
    )

    client = OllamaClient()
    analysis_failed = False
    analysis_error = None
    if extraction_error:
        analysis_failed = True
        analysis_error = f"Text extraction failed: {extraction_error}"
        model_output = json.dumps(
            {
                "summary": {
                    "feedback": "The document could not be parsed, so a resume review could not be generated.",
                    "suggestions": ["Upload a valid PDF or DOCX file with extractable text."],
                },
                "skills": {
                    "feedback": "Skills could not be reviewed because no text could be extracted.",
                    "suggestions": ["Try a different file export or a text-based document."],
                },
                "experience": {
                    "feedback": "Experience could not be reviewed because the document could not be parsed.",
                    "suggestions": ["Ensure the resume is not scanned, encrypted, or malformed."],
                },
                "education": {
                    "feedback": "Education details could not be reviewed because the document could not be parsed.",
                    "suggestions": ["Upload a PDF or DOCX that contains extractable text."],
                },
                "improved_resume_text": "",
            }
        )
    else:
        try:
            model_output = await client.generate(prompt)
            logger.info("Ollama analysis completed for %s", file.filename)
        except Exception as exc:
            analysis_failed = True
            analysis_error = str(exc)
            logger.exception("Ollama analysis failed for %s: %s", file.filename, exc)
            model_output = json.dumps(
            {
                "summary": {
                    "feedback": "The resume could not be analyzed automatically, but the upload was received successfully.",
                    "suggestions": ["Add measurable achievements and a clearer summary."],
                },
                "skills": {
                    "feedback": "The skills section should be made easier to scan.",
                    "suggestions": ["Group related tools and technologies together."],
                },
                "experience": {
                    "feedback": "Each achievement should show impact more clearly.",
                    "suggestions": ["Quantify outcomes and emphasize results."],
                },
                "education": {
                    "feedback": "Education details should be concise and relevant.",
                    "suggestions": ["Highlight the most relevant credentials and honors."],
                },
                "improved_resume_text": "Name\nProfessional Summary\nRelevant experience and measurable achievements.\nSkills\nKey tools and technologies.\nEducation\nRelevant credentials and honors.",
            }
        )

    def _normalize_section(section: Any) -> dict[str, Any]:
        if isinstance(section, dict):
            suggestions = section.get("suggestions") or []
            if not isinstance(suggestions, list):
                suggestions = [str(suggestions)]
            return {
                "feedback": section.get("feedback") or "No feedback generated.",
                "suggestions": suggestions or ["No suggestions generated."],
            }
        return {
            "feedback": "No feedback generated.",
            "suggestions": ["No suggestions generated."],
        }

    def _extract_json_payload(text: str) -> dict[str, Any] | None:
        cleaned = text.strip()
        if not cleaned:
            return None

        for candidate in [cleaned]:
            if candidate.startswith("```"):
                candidate = re.sub(r"^```(?:json)?\s*", "", candidate)
                candidate = re.sub(r"\s*```$", "", candidate)
            try:
                parsed = json.loads(candidate)
                if isinstance(parsed, dict):
                    return parsed
            except json.JSONDecodeError:
                pass

        matches = re.findall(r"\{[^{}]*\}", cleaned, re.S)
        if not matches:
            return None

        for match in matches:
            try:
                parsed = json.loads(match)
                if isinstance(parsed, dict):
                    return parsed
            except json.JSONDecodeError:
                continue

        return None

    parsed = _extract_json_payload(model_output)

    if parsed is None:
        return {
            "error": "The model response could not be parsed as JSON.",
            "raw_model_output": model_output,
            "filename": file.filename,
        }

    normalized = {
        "summary": _normalize_section(parsed.get("summary")),
        "skills": _normalize_section(parsed.get("skills")),
        "experience": _normalize_section(parsed.get("experience")),
        "education": _normalize_section(parsed.get("education")),
    }

    improved_resume_text = parsed.get("improved_resume_text")
    generated_pdf = False
    pdf_path: str | None = None

    if not analysis_failed and isinstance(improved_resume_text, str) and improved_resume_text.strip():
        output_path = OUTPUT_DIR / f"generated_resume_{uuid.uuid4().hex[:8]}.pdf"
        try:
            _write_pdf(improved_resume_text, output_path)
            generated_pdf = output_path.exists()
            pdf_path = str(output_path)
            logger.info("Generated PDF at %s", pdf_path)
        except Exception as exc:
            logger.exception("Failed to generate PDF for %s: %s", file.filename, exc)
            generated_pdf = False
            pdf_path = None

    logger.info(
        "Finished analysis for %s: analysis_failed=%s generated_pdf=%s",
        file.filename,
        analysis_failed,
        generated_pdf,
    )

    return {
        "parsed": normalized,
        "filename": file.filename,
        "is_supported": True,
        "document_type": document_type,
        "generated_pdf": generated_pdf,
        "pdf_path": pdf_path,
        "improved_resume_text": improved_resume_text if isinstance(improved_resume_text, str) else None,
        "analysis_failed": analysis_failed,
        "analysis_error": analysis_error,
    }
