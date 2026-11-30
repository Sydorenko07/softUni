"""Multimodal homework analysis using Google's Gemini API."""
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

    def solve(self, data: bytes, mime_type: str) -> str:
        response = self.client.models.generate_content(
            model=self.model,
            contents=[types.Part.from_bytes(data=data, mime_type=mime_type), PROMPT],
            config=types.GenerateContentConfig(temperature=0.2),
        )
        if not response.text:
            raise RuntimeError("Gemini повернув порожню відповідь.")
        return response.text

    def solve_text(self, task: str) -> str:
        response = self.client.models.generate_content(
            model=self.model,
            contents=[f"{PROMPT}\n\nТекст завдання користувача:\n{task}"],
            config=types.GenerateContentConfig(temperature=0.2),
        )
        if not response.text:
            raise RuntimeError("Gemini повернув порожню відповідь.")
        return response.text
