"""LLM client abstraction for ABHEDYA.

Supports (auto-detected in order):
- Groq Cloud (Llama 3.3 70B — free tier: 14,400 RPD, 30 RPM)
- Google Gemini API (Gemini 2.5 Flash)
- Ollama (sovereign local inference)
- Fallback to rule-based analysis
"""

from __future__ import annotations
import os
import time
from typing import Optional


class LLMClient:
    """Unified LLM client supporting multiple backends."""

    def __init__(self, provider: str = "auto"):
        self.provider = provider
        self._client = None
        self._model_name = None
        self._initialize()

    def _initialize(self):
        """Auto-detect and initialize available LLM backend."""
        if self.provider in ("auto", "groq"):
            if self._try_groq():
                return

        if self.provider in ("auto", "gemini"):
            if self._try_gemini():
                return

        if self.provider in ("auto", "ollama"):
            if self._try_ollama():
                return

        self.provider = "none"

    def _try_groq(self) -> bool:
        """Try to initialize Groq Cloud (Llama 3.3 70B)."""
        api_key = os.environ.get("GROQ_API_KEY")
        if not api_key:
            return False
        try:
            import requests
            # Quick validation — check that the key works
            resp = requests.get(
                "https://api.groq.com/openai/v1/models",
                headers={"Authorization": f"Bearer {api_key}"},
                timeout=5,
            )
            if resp.status_code == 200:
                self._client = api_key
                self._model_name = os.environ.get(
                    "GROQ_MODEL", "llama-3.3-70b-versatile"
                )
                self.provider = "groq"
                return True
        except Exception:
            pass
        return False

    def _try_gemini(self) -> bool:
        """Try to initialize Google Gemini."""
        api_key = os.environ.get("GOOGLE_API_KEY")
        if not api_key:
            return False
        try:
            import google.generativeai as genai
            genai.configure(api_key=api_key)
            self._client = genai.GenerativeModel("gemini-2.5-flash")
            self._model_name = "gemini-2.5-flash"
            self.provider = "gemini"
            return True
        except Exception:
            return False

    def _try_ollama(self) -> bool:
        """Try to connect to local Ollama instance."""
        try:
            import requests
            base_url = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434")
            resp = requests.get(f"{base_url}/api/tags", timeout=2)
            if resp.status_code == 200:
                models = resp.json().get("models", [])
                if models:
                    self._model_name = os.environ.get(
                        "OLLAMA_MODEL",
                        models[0].get("name", "llama3"),
                    )
                    self._client = base_url
                    self.provider = "ollama"
                    return True
        except Exception:
            pass
        return False

    def generate(self, prompt: str, max_tokens: int = 16384) -> str:
        """Generate text from the LLM, with retry for rate limits."""
        if self.provider not in ("groq", "gemini", "ollama"):
            return ""

        result = ""
        for attempt in range(3):
            if self.provider == "groq":
                result = self._generate_groq(prompt, max_tokens)
            elif self.provider == "gemini":
                result = self._generate_gemini(prompt, max_tokens)
            else:
                result = self._generate_ollama(prompt, max_tokens)

            # Retry on rate limit (429) with exponential backoff
            if "429" in result and "quota" in result.lower() and attempt < 2:
                wait = (attempt + 1) * 15  # 15s, 30s
                time.sleep(wait)
                continue

            return result
        return result  # Return last result even if still rate-limited

    def _generate_groq(self, prompt: str, max_tokens: int) -> str:
        """Generate via Groq Cloud API (OpenAI-compatible)."""
        try:
            import requests
            resp = requests.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {self._client}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self._model_name,
                    "messages": [{"role": "user", "content": prompt}],
                    "max_tokens": min(max_tokens, 8192),  # Groq limit
                    "temperature": 0.3,
                },
                timeout=120,
            )
            if resp.status_code == 200:
                return resp.json()["choices"][0]["message"]["content"]
            elif resp.status_code == 429:
                return f"[Groq Error: 429 quota rate limit exceeded]"
            else:
                return f"[Groq Error: {resp.status_code} {resp.text[:200]}]"
        except Exception as e:
            return f"[Groq Error: {e}]"

    def _generate_gemini(self, prompt: str, max_tokens: int) -> str:
        try:
            response = self._client.generate_content(
                prompt,
                generation_config={"max_output_tokens": max_tokens, "temperature": 0.3},
            )
            # Extract text, filtering out thinking parts (Gemini 2.5 Flash)
            try:
                return response.text
            except (ValueError, AttributeError):
                if response.candidates:
                    parts = response.candidates[0].content.parts
                    if parts:
                        # Filter out thinking parts — only keep non-thought text
                        text_parts = [
                            p.text for p in parts
                            if hasattr(p, "text") and not getattr(p, "thought", False)
                        ]
                        if text_parts:
                            return "".join(text_parts)
                        # Fallback: use all parts if no non-thought parts found
                        return "".join(
                            p.text for p in parts if hasattr(p, "text")
                        )
                if hasattr(response, "prompt_feedback") and response.prompt_feedback:
                    return f"[Gemini blocked: {response.prompt_feedback}]"
                return "[Gemini Error: Empty response]"
        except Exception as e:
            return f"[Gemini Error: {e}]"

    def _generate_ollama(self, prompt: str, max_tokens: int) -> str:
        try:
            import requests
            resp = requests.post(
                f"{self._client}/api/generate",
                json={
                    "model": self._model_name,
                    "prompt": prompt,
                    "stream": False,
                    "options": {"num_predict": max_tokens, "temperature": 0.3},
                },
                timeout=120,
            )
            return resp.json().get("response", "")
        except Exception as e:
            return f"[Ollama Error: {e}]"

    @property
    def is_available(self) -> bool:
        return self.provider != "none"

    @property
    def model_info(self) -> str:
        if self.provider == "none":
            return "No LLM (rule-based mode)"
        return f"{self.provider}: {self._model_name}"
