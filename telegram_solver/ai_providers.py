"""Provider adapters for Gemini, OpenAI, and DeepSeek."""
from __future__ import annotations

import base64
import json
import logging
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from config import Config
from gemini_client import GeminiSolver, PROMPT

log = logging.getLogger(__name__)


class ProviderError(RuntimeError):
    """A sanitized provider request failure, safe to show in the console or bot."""


class OpenAICompatibleSolver:
    def __init__(self, provider: str, api_key: str, model: str, endpoint: str):
        self.provider = provider
        self.api_key = api_key
        self.model = model
        self.endpoint = endpoint

    def solve(self, data: bytes, mime_type: str) -> str:
        encoded = base64.b64encode(data).decode("ascii")
        image_url = f"data:{mime_type};base64,{encoded}"
        if self.provider == "openai":
            user_content = [
                {"type": "input_text", "text": PROMPT},
                {"type": "input_image", "image_url": image_url, "detail": "auto"},
            ]
        else:
            user_content = [
                {"type": "text", "text": PROMPT},
                {"type": "image_url", "image_url": {"url": image_url}},
            ]
        return self._request(user_content)

    def solve_text(self, task: str) -> str:
        prompt = f"{PROMPT}\n\nТекст завдання користувача:\n{task}"
        if self.provider == "openai":
            content = [{"type": "input_text", "text": prompt}]
        else:
            content = prompt
        return self._request(content)

    def _request(self, user_content) -> str:
        if self.provider == "openai":
            payload = {
                "model": self.model,
                "input": [{"role": "user", "content": user_content}],
            }
        else:
            payload = {
                "model": self.model,
                "messages": [{"role": "user", "content": user_content}],
                "stream": False,
            }
        request = Request(
            self.endpoint,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urlopen(request, timeout=120) as response:
                body = json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            # Never include the request, headers, or API key in error messages.
            try:
                details = json.loads(exc.read().decode("utf-8"))
                message = details.get("error", {}).get("message", "")
            except Exception:
                message = ""
            raise ProviderError(f"{self.provider} API HTTP {exc.code}: {message or 'запит відхилено'}") from None
        except (URLError, TimeoutError, OSError) as exc:
            raise ProviderError(f"Не вдалося зʼєднатися з {self.provider} API: {exc}") from None
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ProviderError(f"{self.provider} API повернув некоректну відповідь: {exc}") from None

        try:
            if self.provider == "openai":
                chunks = [
                    part["text"]
                    for item in body.get("output", [])
                    for part in item.get("content", [])
                    if part.get("type") == "output_text" and part.get("text")
                ]
                result = "\n".join(chunks)
            else:
                content = body["choices"][0]["message"]["content"]
                if isinstance(content, str):
                    result = content
                else:
                    result = "\n".join(part.get("text", "") for part in content if part.get("type") == "text")
        except (KeyError, IndexError, TypeError, AttributeError):
            result = ""
        if not result.strip():
            raise ProviderError(f"{self.provider} API повернув порожню відповідь.")
        return result.strip()


def create_solver(config: Config):
    """Build only the selected provider; other providers' keys are not required."""
    if config.ai_provider == "gemini":
        return GeminiSolver(config.gemini_api_key, config.gemini_model, config.gemini_fallback_model)
    if config.ai_provider == "openai":
        return OpenAICompatibleSolver(
            "openai", config.openai_api_key, config.openai_model,
            "https://api.openai.com/v1/responses",
        )
    if config.ai_provider == "deepseek":
        return OpenAICompatibleSolver(
            "deepseek", config.deepseek_api_key, config.deepseek_model,
            "https://api.deepseek.com/chat/completions",
        )
    raise ValueError(f"Невідомий провайдер AI: {config.ai_provider}")
