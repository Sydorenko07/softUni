"""Multimodal homework analysis using Google's Gemini API."""
import logging
import time

from google import genai
from google.genai import types

PROMPT = """Ти — уважний викладач. Розглянь зображення та дай відповідь українською.
Структура:
1. Розпізнана умова (якщо текст нерозбірливий — вкажи це).
2. Пояснення потрібних понять або перевірка наведеного коду/обчислень.
3. Покрокове розв'язання з обґрунтуванням.
4. Коротка підсумкова відповідь.
Не вигадуй нерозбірливі дані; зазначай припущення і перевір результат."""


class GeminiSolver:
    def __init__(self, api_key: str, model: str):
        self.client = genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=90000))
        self.model = model

    def _generate(self, contents: list) -> str:
        retryable = {429, 500, 502, 503, 504}
        delays = (2, 5, 10, 20)
        for attempt in range(len(delays) + 1):
            try:
                response = self.client.models.generate_content(
                    model=self.model,
                    contents=contents,
                    config=types.GenerateContentConfig(temperature=0.2),
                )
                if not response.text:
                    raise RuntimeError("Gemini повернув порожню відповідь.")
                return response.text
            except Exception as exc:
                status = getattr(exc, "code", getattr(exc, "status_code", None))
                try:
                    status = int(status)
                except (TypeError, ValueError):
                    status = None
                if status not in retryable or attempt >= len(delays):
                    raise
                delay = delays[attempt]
                logging.getLogger(__name__).warning(
                    "Gemini тимчасово недоступний (HTTP %s); повторна спроба через %s с, спроба %s/%s",
                    status, delay, attempt + 1, len(delays),
                )
                time.sleep(delay)

    def solve(self, data: bytes, mime_type: str) -> str:
        return self._generate([types.Part.from_bytes(data=data, mime_type=mime_type), PROMPT])

    def solve_text(self, task: str) -> str:
        return self._generate([f"{PROMPT}\n\nТекст завдання користувача:\n{task}"])
