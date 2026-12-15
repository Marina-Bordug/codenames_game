"""Кнопка «Предложить шифр» вызывает get_clue(board) на ноутбуке капитана."""

from .board import Board
from .clue_rules import allowed_words
from .vectors import MODEL, closest_match


def get_clue(board: Board) -> str:
    """Выбрать допустимую подсказку для одной своей карточки."""
    related = [word for word in MODEL if closest_match(word, board["ours"]) > 0]
    candidates = allowed_words(related, board)
    if not candidates:
        raise ValueError(
            "Добавьте в слова_для_подсказок.txt строку со своей карточкой и подсказкой. "
            "Затем перезапустите бота."
        )
    best = max(candidates, key=lambda word: score_clue(word, board))
    return f"{best} 1"


def score_clue(word: str, board: Board) -> float:
    """Связь со своими даёт очки. Связь с остальными их отнимает, особенно с чёрной."""
    own = closest_match(word, board["ours"])
    other = closest_match(word, board["opponents"] + board["neutral"])
    black = closest_match(word, board["assassin"])
    return own - max(other, 1.25 * black)
