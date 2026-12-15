"""Генерация кандидатов-подсказок через локальную LLM (задача Участника 2)."""

import re
from support.llm import ask
from .board import Board


def generate_candidates(board: Board) -> list[tuple[str, list[str]]]:
    """Спросить у LLM 6-8 ассоциаций, каждая из которых объединяет 2-3 наших слова."""
    ours = ", ".join(board["ours"])
    forbidden = ", ".join(board["all"])
    assassin = ", ".join(board["assassin"])

    prompt = (
        "Ты опытный капитан в настольной игре Codenames.\n"
        f"НАШИ СЛОВА (нужно объединить по 2-3 штуки): {ours}\n"
        f"ЧЁРНОЕ СЛОВО-УБИЙЦА (категорически нельзя ассоциировать с ним!): {assassin}\n"
        f"ЗАПРЕЩЁННЫЕ СЛОВА (нельзя использовать их и однокоренные к ним): {forbidden}\n\n"
        "ПРАВИЛА:\n"
        "1. Подсказка — строго ОДНО русское существительное в именительном падеже единственного числа.\n"
        "2. Запрещены прилагательные, глаголы, дефисы и однокоренные слова к словам на столе.\n"
        "3. Каждая подсказка должна связывать 2 или 3 наших слова по смыслу.\n\n"
        "ПРИМЕР ХОРОШЕГО ОТВЕТА:\n"
        "КОСМОС: ЛУНА, РАКЕТА, ЗВЕЗДА\n"
        "ПОЛЁТ: РАКЕТА, ПТИЦА\n\n"
        "Напиши 7 лучших вариантов строго в формате:\n"
        "ПОДСКАЗКА: СЛОВО1, СЛОВО2\n"
        "Никаких пояснений, нумерации и лишнего текста."
    )

    response = ask(prompt)
    return _parse_response(response, board["ours"])


def _parse_response(text: str, ours: list[str]) -> list[tuple[str, list[str]]]:
    """Разобрать строки вида 'ПОДСКАЗКА: СЛОВО1, СЛОВО2' в список кортежей."""
    ours_upper = {w.upper(): w for w in ours}
    results: list[tuple[str, list[str]]] = []

    for line in text.splitlines():
        if ":" not in line:
            continue
        clue_part, targets_part = line.split(":", 1)
        # Очищаем слово-подсказку от лишних символов и приводим к нижнему регистру
        clue_words = re.findall(r"[А-Яа-яЁё]+", clue_part)
        if not clue_words:
            continue
        clue = clue_words[0].lower()

        # Проверяем, какие из указанных слов реально есть в наших карточках
        raw_targets = re.findall(r"[А-Яа-яЁё]+", targets_part)
        matched_targets = [
            ours_upper[t.upper()] for t in raw_targets if t.upper() in ours_upper
        ]

        if matched_targets:
            results.append((clue, matched_targets))

    return results
