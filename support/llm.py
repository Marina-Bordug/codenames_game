"""Подключение к языковой модели Qwen через локальное приложение Ollama.

Для работы с моделью установите Ollama с https://ollama.com/download и откройте приложение.
В стратегии функцию можно импортировать через `from support.llm import ask`.
Обычный вызов ask(question) возвращает готовый текст. Интернет нужен для загрузки модели.
"""

import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

MODEL = "qwen2.5:1.5b"


def _request(endpoint: str, **payload: str) -> dict[str, object]:
    """Отправить запрос приложению Ollama на этом компьютере и прочитать ответ целиком."""
    request = Request(
        f"http://127.0.0.1:11434/api/{endpoint}",
        data=json.dumps({"model": MODEL, "stream": False, **payload}).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urlopen(request, timeout=1800) as response:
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


def ask(question: str) -> str:
    """Принять вопрос строкой, дождаться ответа Qwen и вернуть его тоже строкой.

    При первом обращении Ollama загрузит модель, если её ещё нет на ноутбуке.
    Последующие вопросы обрабатываются локально с уже скачанной моделью.
    """
    try:
        result = _request("generate", prompt=question)
    except FileNotFoundError:
        print("Скачиваю модель. Это нужно только в первый раз.", flush=True)
        _request("pull")
        result = _request("generate", prompt=question)
    text = result.get("response")
    if not isinstance(text, str):
        raise RuntimeError("В ответе Ollama нет текста.")
    return text.strip()
