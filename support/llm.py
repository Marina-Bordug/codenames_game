"""Подключение к языковой модели Qwen через локальное приложение Ollama.

Для работы с моделью установите Ollama с https://ollama.com/download и откройте приложение.
В стратегии функцию можно импортировать через `from support.llm import ask`.
Обычный вызов ask(question) возвращает готовый текст. Интернет нужен для загрузки модели.
"""

import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

MODEL = os.getenv("CODENAMES_MODEL", "qwen2.5:7b")


def _request(endpoint: str, timeout=20, **payload) -> dict[str, object]:
    """Отправить запрос приложению Ollama на этом компьютере и прочитать ответ целиком."""
    request = Request(
        f"http://127.0.0.1:11434/api/{endpoint}",
        data=json.dumps({"model": MODEL, "stream": False, **payload}).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            result = json.load(response)
            if not isinstance(result, dict):
                raise RuntimeError("Ollama вернула неожиданный формат ответа.")
            return result
    except HTTPError as error:
        if endpoint == "generate" and error.code == 404:
            raise FileNotFoundError(MODEL) from error
        details = error.read().decode(errors="replace")
        raise RuntimeError(f"Ollama: {details or error.reason}") from error
    except URLError as error:
        raise RuntimeError(
            "Откройте приложение Ollama и снова нажмите «Предложить шифр»."
        ) from error


def ask(question: str, *, timeout=20) -> str:
    """Install the selected model before play. Never pull during a turn."""
    try:
        result = _request("generate", timeout=timeout, prompt=question)
    except FileNotFoundError as exc:
        raise RuntimeError(f"Сначала установите модель: ollama pull {MODEL}") from exc
    text = result.get("response")
    if not isinstance(text, str):
        raise RuntimeError("В ответе Ollama нет текста.")
    return text.strip()
