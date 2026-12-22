"""Генерация кандидатов-подсказок через LLM (акцент на объединение 2-4 слов)."""
import random
import re

import support.llm as llm
from .board import Board
from .vectors import norm

STOP = set(
    "подсказка ассоциация слово ответ пример вариант действие действия "
    "предмет предметы вещь вещи явление тема часть вид тип".split()
)


def targets(text, ours):
    """Разобрать целевые карточки из ответа генератора (если есть чужая карта — отклонить)."""
    mapping = {}
    for card in ours:
        key = norm(card)
        mapping[key] = card if key not in mapping else None
    result = []
    for part in text.split(","):
        value = part.strip()
        if not value:
            continue
        card = next((c for c in ours if c.lower() == value.lower()), None) or mapping.get(norm(value))
        if card is None:
            return []
        if card not in result:
            result.append(card)
    return result


def _parse_response(text, ours):
    parsed = []
    for line in text.splitlines():
        match = re.fullmatch(r"\s*(?:\d+[.)]\s*)?([А-Яа-яЁё]+)\s*:\s*(.+)", line)
        if match:
            word = match[1].lower()
            cards = targets(match[2], ours)
            if word not in STOP and cards:
                parsed.append((word, cards))
    return parsed


def _sample_bundles(ours: list[str], count: int = 8) -> list[list[str]]:
    if len(ours) <= 2:
        return [list(ours)]
    bundles = []
    pool = list(ours)
    for i in range(count):
        size = 3 if (len(pool) >= 4 and i % 2 == 0) else 2
        bundles.append(random.sample(pool, size))
    return bundles


def generate_candidates(board: Board, ask=None, *, retry=False, exclude=(), focus=()):
    ours = board["ours"]
    if not ours:
        return []

    ask_fn = ask or llm.ask
    forbidden = list(board["all"]) + list(exclude)

    if len(ours) <= 2:
        task = (
            "Придумай 6 разных русских существительных в единственном числе, "
            "объединяющих эти карточки: " + ", ".join(ours)
        )
    else:
        bundles = _sample_bundles(list(focus or ours), count=6)
        bundles_text = "\n".join(f"- {', '.join(b)}" for b in bundles)
        mode = "новых " if retry else ""
        task = (
            f"Найди 6 самых очевидных {mode}общих понятий (категорий, тем, профессий, предметов), "
            f"каждое из которых прямо связывает 2 или 3 слова из списка: {', '.join(ours)}.\n"
            f"Для подсказки можешь также проверить эти комбинации:\n{bundles_text}"
        )

    prompt = (
        "Ты опытный капитан в игре Codenames.\n"
        f"{task}\n\n"
        f"ЧЁРНОЕ СЛОВО-УБИЙЦА (категорически нельзя ассоциировать с ним!): {', '.join(board['assassin'])}\n"
        f"ЗАПРЕЩЕНЫ эти слова и однокоренные: {', '.join(forbidden)}\n\n"
        "ПРАВИЛА:\n"
        "1. Подсказка — строго ОДНО русское существительное в именительном падеже и единственном числе.\n"
        "2. ЗАПРЕЩЕНЫ прилагательные, глаголы и однокоренные слова.\n"
        "3. Каждая строка должна объединять от 2 до 4 НАШИХ карточек (не пиши 1 слово справа!).\n\n"
        "Примеры хорошего формата:\n"
        "профессия: УЧИТЕЛЬ, ДОКТОР\n"
        "космос: ЛУНА, РАКЕТА, ЗВЕЗДА\n"
        "Пиши строго по образцу, без скобок, нумерации и пояснений:"
    )
    return _parse_response(ask_fn(prompt), ours)
