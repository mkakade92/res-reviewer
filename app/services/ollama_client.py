import httpx


class OllamaClient:
    def __init__(self, model_name: str = "qwen3:4b", base_url: str = "http://localhost:11434") -> None:
        self.model_name = model_name
        self.base_url = base_url

    async def _request_generation(self, client: httpx.AsyncClient, prompt: str, model_name: str, max_tokens: int, timeout: float) -> str:
        payload = {
            "model": model_name,
            "prompt": prompt,
            "stream": False,
            "format": "json",
            "options": {"num_predict": max_tokens},
        }
        resp = await client.post(f"{self.base_url}/api/generate", json=payload)
        resp.raise_for_status()
        try:
            j = resp.json()
            if isinstance(j, dict):
                if "response" in j and isinstance(j["response"], str) and j["response"].strip():
                    return j["response"]
                if "result" in j and isinstance(j["result"], str) and j["result"].strip():
                    return j["result"]
                if "thinking" in j and isinstance(j["thinking"], str) and j["thinking"].strip():
                    return j["thinking"]
                if "choices" in j and isinstance(j["choices"], list) and j["choices"]:
                    c0 = j["choices"][0]
                    if isinstance(c0, dict):
                        if "message" in c0 and isinstance(c0["message"], dict) and "content" in c0["message"]:
                            return c0["message"]["content"]
                        if "text" in c0:
                            return c0["text"]
        except Exception:
            pass

        return resp.text

    async def generate(self, prompt: str, max_tokens: int = 1024, timeout: float | None = None) -> str:
        """Call the local Ollama HTTP API to generate text for the given prompt.

        The local Ollama server is expected at base_url and expose /api/generate.
        The response shape can vary between Ollama versions; this method attempts
        to extract a useful text response robustly and falls back to raw text.
        If the primary model fails or returns an empty response, it retries with llama3.2:3b.
        """
        async with httpx.AsyncClient(timeout=timeout) as client:
            try:
                return await self._request_generation(client, prompt, self.model_name, max_tokens, timeout)
            except Exception:
                fallback_model = "llama3.2:3b"
                return await self._request_generation(client, prompt, fallback_model, max_tokens, timeout)

    def generate_response(self, prompt: str) -> str:
        # Placeholder for actual implementation to interact with the Ollama API
        # This method should send the prompt to the Ollama API and return the generated response
        return f"Generated response for prompt: {prompt}"
