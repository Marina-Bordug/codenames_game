"""Кнопка «Предложить шифр» вызывает get_clue(board) на ноутбуке капитана."""

from .board import Board
from .clue_rules import allowed_words, validate_clue
from .prompts import generate_candidates
from .scorer import pick_best_clue
from .vectors import MODEL, closest_match


def _fallback_clue(board: Board) -> str:
    """Запасной вариант на случай, если LLM не выдала ни одного допустимого слова."""
    related = [word for word in MODEL if closest_match(word, board["ours"]) > 0]
    candidates = allowed_words(related, board)
    if not candidates:
        raise ValueError("Не удалось подобрать ни одной допустимой подсказки.")
    best = max(
        candidates,
        key=lambda w: closest_match(w, board["ours"])
        - max(closest_match(w, board["opponents"] + board["neutral"]), 1.25 * closest_match(w, board["assassin"])),
    )
    return f"{best} 1"


def get_clue(board: Board) -> str:
    """Главная функция стратегии: генерация через LLM -> фильтр правил -> скоринг -> валидация."""
    raw_candidates = generate_candidates(board)  # делает Участник 2

    # Оставляем только слова, разрешённые правилами игры
    valid_words = set(allowed_words([word for word, _ in raw_candidates], board))
    filtered = [(word, targets) for word, targets in raw_candidates if word in valid_words]

    if filtered:
        clue = pick_best_clue(filtered, board)  # делает Участник 3
    else:
        clue = _fallback_clue(board)

    return validate_clue(clue, board)
