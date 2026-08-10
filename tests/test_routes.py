import unittest
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.main import app


class RoutesTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)

    def test_accepts_pdf_upload(self) -> None:
        response = self.client.post(
            "/analyze",
            files={"file": ("resume.pdf", b"%PDF-1.4\n", "application/pdf")},
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["is_supported"])
        self.assertEqual(response.json()["document_type"], "pdf")

    def test_rejects_unsupported_upload(self) -> None:
        response = self.client.post(
            "/analyze",
            files={"file": ("resume.bin", b"not a document", "application/octet-stream")},
        )

        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.json()["is_supported"])

    def test_accepts_markdown_upload_with_plain_text_content_type(self) -> None:
        response = self.client.post(
            "/analyze",
            files={"file": ("resume.md", b"# Resume\n\nName: Jane Doe", "text/plain")},
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["is_supported"])
        self.assertEqual(response.json()["document_type"], "markdown")

    def test_accepts_plain_text_upload(self) -> None:
        response = self.client.post(
            "/analyze",
            files={"file": ("resume.txt", b"Name: Jane Doe\nExperience: Software Engineer", "text/plain")},
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["is_supported"])
        self.assertEqual(response.json()["document_type"], "text")

    def test_generates_pdf_from_improved_resume_text(self) -> None:
        payload = {
            "summary": {"feedback": "Good start", "suggestions": ["Add metrics"], "socratic_questions": ["What impact did you have?"]},
            "skills": {"feedback": "Strong skills", "suggestions": ["List tools"], "socratic_questions": ["Which tools matter most?"]},
            "experience": {"feedback": "Add outcomes", "suggestions": ["Highlight achievements"], "socratic_questions": ["What changed because of your work?"]},
            "education": {"feedback": "Add credentials", "suggestions": ["Mention honors"], "socratic_questions": ["What made your education stand out?"]},
            "improved_resume_text": "Jane Doe\nSenior Software Engineer\nBuilt reliable systems.",
        }

        with patch("app.api.routes.extract_text_from_resume_bytes", return_value="Original resume text") as _mock_extract, patch(
            "app.api.routes.OllamaClient.generate",
            new=AsyncMock(return_value='{"summary": {"feedback": "Good start", "suggestions": ["Add metrics"], "socratic_questions": ["What impact did you have?"]}, "skills": {"feedback": "Strong skills", "suggestions": ["List tools"], "socratic_questions": ["Which tools matter most?"]}, "experience": {"feedback": "Add outcomes", "suggestions": ["Highlight achievements"], "socratic_questions": ["What changed because of your work?"]}, "education": {"feedback": "Add credentials", "suggestions": ["Mention honors"], "socratic_questions": ["What made your education stand out?"]}, "improved_resume_text": "Jane Doe\\nSenior Software Engineer\\nBuilt reliable systems."}')
        ):
            response = self.client.post(
                "/analyze",
                files={"file": ("resume.pdf", b"%PDF-1.4\n", "application/pdf")},
            )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["generated_pdf"])
        self.assertIn("generated_resume", response.json()["pdf_path"])


if __name__ == "__main__":
    unittest.main()
