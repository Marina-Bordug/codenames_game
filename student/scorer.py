"""Оценка безопасности кандидатов и выбор финальной подсказки (задача Участника 3)."""

import re
import support.llm as llm
from .board import Board
from .vectors import closest_match


def pick_best_clue(
    candidates: list[tuple[str, list[str]]], board: Board
) -> str:
    """Выбрать самую безопасную и точную подсказку и вернуть строку 'слово число'."""
    # Убираем дубликаты кандидатов, оставляя вариант с наибольшим числом целевых слов
    unique: dict[str, list[str]] = {}
    for word, targets in candidates:
        if word not in unique or len(targets) > len(unique[word]):
            unique[word] = targets

    items = list(unique.items())[:6]  # ограничиваем до 6 штук для быстрого ответа LLM
    if len(items) == 1:
        word, targets = items[0]
        return f"{word} {min(len(targets), len(board['ours']))}"

    candidates_text = "\n".join(
        f"- {word} (для слов: {', '.join(targets)})" for word, targets in items
    )
    assassin = ", ".join(board["assassin"])
    opponents = ", ".join(board["opponents"])

    prompt = (
        "Оцени кандидаты-подсказки для игры Codenames по 10-балльной шкале.\n"
        f"ЧЁРНОЕ СЛОВО-УБИЙЦА (опасность №1): {assassin}\n"
        f"ЧУЖИЕ СЛОВА (опасность №2): {opponents}\n\n"
        f"КАНДИДАТЫ:\n{candidates_text}\n\n"
        "КРИТЕРИИ:\n"
        "1. Если подсказка хоть немного ассоциируется с ЧЁРНЫМ словом — ставь 0 баллов.\n"
        "2. Если подсказка подходит к ЧУЖИМ словам — снижай оценку.\n"
        "3. Чем очевиднее и точнее связь со своими словами (особенно если их 2 или 3) — тем выше балл.\n\n"
        "Выведи оценку для каждого слова строго в формате:\n"
        "слово: балл\n"
        "Например:\n"
        "космос: 9\n"
        "полёт: 6"
    )

    response = llm.ask(prompt)
    llm_scores = _parse_scores(response)

    def total_score(item: tuple[str, list[str]]) -> float:
        word, targets = item
        base = llm_scores.get(word, 5.0)
        # Бонус за объединение 2-3 слов, чтобы бот не играл по 1 слову
        combo_bonus = 1.5 * (len(targets) - 1)
        # Дополнительная страховка по словарю vectors.py против чёрного слова
        black_penalty = 5.0 * closest_match(word, board["assassin"])
        return base + combo_bonus - black_penalty

    best_word, best_targets = max(items, key=total_score)
    count = max(1, min(len(best_targets), len(board["ours"])))
    return f"{best_word} {count}"


def _parse_scores(text: str) -> dict[str, float]:
    """Разобрать строки вида 'слово: 8' в словарь оценок."""
    scores: dict[str, float] = {}
    for line in text.splitlines():
        match = re.search(r"([А-Яа-яЁё]+)\s*:\s*([0-9]+(?:[.,][0-9]+)?)", line)
        if match:
            word = match.group(1).lower()
            val = float(match.group(2).replace(",", "."))
            scores[word] = val
    return scores
