"""Правила одни для всех стратегий. allowed_words отбирает кандидатов,
а validate_clue проверяет готовый ответ перед подстановкой в поле капитана.
"""

import re

from .board import Board
from .russian import dictionary_entries, russian_words, word_families


def board_families(board: Board) -> dict[str, str]:
    """Запомнить для каждой запрещённой группы карточку, из-за которой она запрещена."""
    blocked = {}
    # all содержит и открытые карточки. Их слова тоже нельзя произносить.
    for card in board["all"]:
        for word in russian_words(card):
            for family in word_families(word):
                blocked[family] = card
    return blocked


def word_problem(word: str, blocked: dict[str, str]) -> str | None:
    """Вернуть причину отказа или None, если слово подходит."""
    if not re.fullmatch(r"[А-Яа-яЁё][а-яё]+", word):
        return "Нужно одно русское слово без дефиса, точек и сокращений."
    entries = dictionary_entries(word)
    if not entries:
        return f"Слова «{word}» нет в словаре."

    # Abbr означает сокращение, Orgn — организацию, Init — инициал.
    if any("Abbr" in entry.tag for entry in entries):
        return f"«{word}» — сокращение."
    if all("Orgn" in entry.tag or "Init" in entry.tag for entry in entries):
        return f"«{word}» — название организации или инициал."

    for family in word_families(word):
        if family in blocked:
            return f"«{word}» совпадает со словом на карточке «{blocked[family]}» или родственно ему."
    return None


def allowed_words(words: list[str], board: Board) -> list[str]:
    """Проверить весь список кандидатов. Запрещённые группы собираются один раз на доску."""
    blocked = board_families(board)
    return [word for word in words if word_problem(word, blocked) is None]


def validate_clue(clue: str, board: Board) -> str:
    """Принять строку «слово число» или вернуть игроку понятную причину отказа."""
    if not isinstance(clue, str):
        raise ValueError("Стратегия должна вернуть строку с подсказкой.")
    match = re.fullmatch(r"(\S+) +([1-9][0-9]?)", clue.strip())
    if not match:
        raise ValueError("Нужны одно русское слово и число через пробел.")
    word, count = match.groups()
    if int(count) > len(board["ours"]):
        raise ValueError("Число больше количества оставшихся своих карточек.")
    problem = word_problem(word, board_families(board))
    if problem:
        raise ValueError(problem)
    return f"{word} {count}"
