import asyncio
import unittest
from unittest.mock import patch

from app.services.ollama_client import OllamaClient


class OllamaClientTests(unittest.TestCase):
    def test_falls_back_to_thinking_when_response_is_empty(self) -> None:
        class FakeResponse:
            def __init__(self, payload: dict) -> None:
                self._payload = payload

            def raise_for_status(self) -> None:
                return None

            def json(self) -> dict:
                return self._payload

        class FakeClient:
            def __init__(self, *args, **kwargs) -> None:
                self.args = args
                self.kwargs = kwargs

            async def __aenter__(self) -> "FakeClient":
                return self

            async def __aexit__(self, exc_type, exc, tb) -> None:
                return None

            async def post(self, *args, **kwargs) -> FakeResponse:
                payload = kwargs["json"]
                if payload["model"] == "qwen3:4b":
                    return FakeResponse({"response": "", "thinking": '{"summary": "Improved resume"}'})
                return FakeResponse({"response": '{"summary": "Improved resume"}'})

        with patch("app.services.ollama_client.httpx.AsyncClient", FakeClient):
            client = OllamaClient(model_name="qwen3:4b")
            result = asyncio.run(client.generate("prompt"))
            self.assertIn("summary", result)

    def test_falls_back_to_llama_when_qwen_fails(self) -> None:
        class FakeResponse:
            def __init__(self, payload: dict) -> None:
                self._payload = payload

            def raise_for_status(self) -> None:
                return None

            def json(self) -> dict:
                return self._payload

        class FakeClient:
            def __init__(self, *args, **kwargs) -> None:
                self.args = args
                self.kwargs = kwargs

            async def __aenter__(self) -> "FakeClient":
                return self

            async def __aexit__(self, exc_type, exc, tb) -> None:
                return None

            async def post(self, *args, **kwargs) -> FakeResponse:
                payload = kwargs["json"]
                if payload["model"] == "qwen3:4b":
                    raise RuntimeError("qwen failed")
                return FakeResponse({"response": '{"summary": "Fallback worked"}'})

        with patch("app.services.ollama_client.httpx.AsyncClient", FakeClient):
            client = OllamaClient(model_name="qwen3:4b")
            result = asyncio.run(client.generate("prompt"))
            self.assertIn("Fallback worked", result)


if __name__ == "__main__":
    unittest.main()
