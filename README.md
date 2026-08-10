# Resume Reviewer

Resume Reviewer is a FastAPI-based web application that helps users improve their resumes by uploading a PDF or DOCX file, extracting the text, and sending it to a local Ollama model for AI-powered analysis. The app returns structured feedback for the resume summary, skills, experience, and education sections.

## What the app does

The app provides a simple workflow:

1. A user uploads a resume file through the web interface.
2. The server extracts readable text from the uploaded PDF or DOCX document.
3. The extracted text is sent to a local LLM via Ollama.
4. The model returns structured feedback with:
   - a short summary of the section,
   - practical suggestions,
   - reflective Socratic questions to help the user improve the resume further.

## Features

- Upload PDF or DOCX resumes from the browser
- Extract text from common resume document formats
- Analyze resumes with a local Ollama model
- Return structured review sections for:
  - summary
  - skills
  - experience
  - education
- Provide a lightweight, browser-based UI for quick use

## Tech stack

- FastAPI for the web API
- Jinja2 templates for the frontend UI
- python-multipart for file uploads
- httpx for Ollama API requests
- PyPDF2 for PDF text extraction
- python-docx for DOCX text extraction
- Ollama for local large-language-model inference

## Project structure

- app/main.py: application entrypoint and FastAPI setup
- app/api/routes.py: routes for the home page and resume analysis endpoint
- app/services/resume_parser.py: resume text extraction logic
- app/services/ollama_client.py: communication with the local Ollama API
- app/templates/index.html: the browser-based upload and results UI
- tests/: basic route tests

## Prerequisites

Before running the app, make sure you have:

- Python 3.10 or newer
- Ollama installed and running locally
- A downloaded Ollama model (the app defaults to llama3.2:3b)

### Install and start Ollama

If Ollama is not installed yet, install it from the official Ollama website and then run:

```bash
ollama pull llama3.2:3b
ollama serve
```

The default client expects Ollama to be available at:

```text
http://localhost:11434
```

## Setup

From the project root, create and activate a virtual environment and install dependencies:

### Windows

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Run the app

Start the FastAPI server:

```bash
uvicorn app.main:app --reload
```

Then open your browser at:

```text
http://127.0.0.1:8000/
```

You can upload a PDF or DOCX resume from the homepage and wait for the analysis results.

## API usage

### Home page

- Method: GET
- Path: /
- Description: returns the HTML upload interface

### Analyze resume

- Method: POST
- Path: /analyze
- Description: accepts a multipart file upload named file
- Supported formats: PDF and DOCX

Example with curl:

```bash
curl -X POST "http://127.0.0.1:8000/analyze" \
  -F "file=@/path/to/resume.pdf"
```

## Configuration notes

The app uses the following defaults:

- Ollama base URL: http://localhost:11434
- Default model: llama3.2:3b

If you want to change the model, update the constructor in app/services/ollama_client.py.

## Troubleshooting

- If the upload fails, make sure the file is a PDF or DOCX document.
- If analysis fails, confirm that Ollama is running and the selected model is available.
- If the app reports that the response could not be parsed, the model may have returned output that was not valid JSON; the app will still surface the raw model output for inspection.

## Testing

You can run the included tests with:

```bash
python -m unittest discover -s tests
```
