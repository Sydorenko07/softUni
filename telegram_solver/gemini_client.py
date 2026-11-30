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

CPP_RULES = """Якщо завдання стосується C++:
- завжди додавай `using namespace std;`;
- використовуй лише заголовки `<iostream>` (для введення/виведення) та, за потреби, `<cmath>`; жодних інших бібліотек або заголовків;
- за потреби можна використовувати структури (`struct`), класи, звичайні масиви та функції з `<cmath>`;
- не використовуй `vector`, `algorithm`, `bits/stdc++.h` чи інші бібліотеки."""
PROMPT = f"{PROMPT}\n\n{CPP_RULES}"


class GeminiSolver:
    def __init__(self, api_key: str, model: str, fallback_model: str = "gemini-3.6-flash"):
        self.client = genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=90000))
        self.model = model
        self.fallback_model = fallback_model.strip()

    def _generate(self, contents: list) -> str:
        retryable = {429, 500, 502, 503, 504}
        delays = (2, 5, 10, 20)
        models = [self.model]
        if self.fallback_model and self.fallback_model != self.model:
            models.append(self.fallback_model)
        for model_index, model in enumerate(models):
            for attempt in range(len(delays) + 1):
                try:
                    response = self.client.models.generate_content(
                        model=model,
                        contents=contents,
                        config=types.GenerateContentConfig(temperature=0.2),
                    )
                    if not response.text:
                        raise RuntimeError("Gemini повернув порожню відповідь.")
                    if model != self.model:
                        logging.getLogger(__name__).info("Завдання успішно оброблено резервною моделлю %s", model)
                    return response.text
                except Exception as exc:
                    status = getattr(exc, "code", getattr(exc, "status_code", None))
                    try:
                        status = int(status)
                    except (TypeError, ValueError):
                        status = None
                    if status not in retryable:
                        raise
                    if attempt < len(delays):
                        delay = delays[attempt]
                        logging.getLogger(__name__).warning(
                            "Gemini тимчасово недоступний (HTTP %s); повторна спроба через %s с, спроба %s/%s",
                            status, delay, attempt + 1, len(delays),
                        )
                        time.sleep(delay)
                        continue
                    if status == 503 and model_index + 1 < len(models):
                        logging.getLogger(__name__).warning(
                            "Модель %s продовжує повертати 503; перемикаюся на резервну %s",
                            model, models[model_index + 1],
                        )
                        break
                    raise

    def solve(self, data: bytes, mime_type: str) -> str:
        return self._generate([types.Part.from_bytes(data=data, mime_type=mime_type), PROMPT])

    def solve_text(self, task: str) -> str:
        return self._generate([f"{PROMPT}\n\nТекст завдання користувача:\n{task}"])
