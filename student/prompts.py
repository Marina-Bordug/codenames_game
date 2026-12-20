"""Generate once per request. Strategy decides whether another request is useful."""
import re

import support.llm as llm
from .board import Board
from .vectors import norm

STOP = set("подсказка ассоциация слово ответ пример вариант действие действия предмет предметы вещь вещи явление тема часть вид тип".split())


def targets(text, ours):
    mapping = {}
    for card in ours:
        key = norm(card)
        mapping[key] = card if key not in mapping else None
    result = []
    for part in text.split(","):
        value = part.strip()
        card = next((c for c in ours if c.lower() == value.lower()), None) or mapping.get(norm(value))
        if card and card not in result:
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


def generate_candidates(board: Board, ask=None, *, retry=False, exclude=(), focus=()):
    ours = board["ours"]
    if not ours:
        return []
    task = ("Дай 5 разных ассоциаций к одной карточке." if len(ours) == 1 else
            "Дай 5 ассоциаций к паре и к каждой карточке отдельно." if len(ours) == 2 else
            "Дай 8 ассоциаций, каждая к двум или трём своим карточкам.")
    if retry:
        task = "Дай 5 новых простых ассоциаций к одной или двум карточкам. В приоритете " + ", ".join(focus or ours)
    prompt = (
        "Ты капитан Codenames. " + task +
        "\nНаши: " + ", ".join(ours) +
        "\nУбийца: " + ", ".join(board["assassin"]) +
        "\nЧужие: " + ", ".join(board["opponents"]) +
        "\nНейтральные: " + ", ".join(board["neutral"]) +
        "\nИзбегай ассоциаций с убийцей, чужими и нейтральными."
        "\nЗапрещены следующие слова и однокоренные: " + ", ".join(board["all"] + list(exclude)) +
        "\nПодсказка — одно русское существительное в именительном падеже единственного числа."
        "\nПример формата для других карт (не копировать): космос: ЛУНА, РАКЕТА"
        "\nСлева от двоеточия пиши новое слово, справа только точные названия подходящих наших карт. Без пояснений.")
    return _parse_response((ask or llm.ask)(prompt), ours)
