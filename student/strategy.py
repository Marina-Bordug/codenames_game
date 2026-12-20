"""Кнопка «Предложить шифр» вызывает get_clue(board) на ноутбуке капитана."""

import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout

import support.llm as llm
from .board import Board
from .clue_rules import allowed_words, validate_clue
from .prompts import generate_candidates
from .scorer import pick_best_clue
from .vectors import MODEL, closest_match

MAX_TIME_SEC = 45.0   # Жёсткий лимит на весь ход (с запасом до 60 сек)
MAX_LLM_CALLS = 8     # Жёсткий лимит запросов (с запасом до 10 разрешённых)
USED_CLUES: set[str] = set()


def _fallback_clue(board: Board) -> str:
    """Запасной вариант без LLM: работает за 0.01 сек по словарю vectors.py."""
    related = [word for word in MODEL if closest_match(word, board["ours"]) > 0]
    candidates = [w for w in allowed_words(related, board) if w.lower() not in USED_CLUES]
    if not candidates:
        raise ValueError("Не удалось подобрать ни одной допустимой подсказки.")
    best = max(
        candidates,
        key=lambda w: closest_match(w, board["ours"])
        - max(
            closest_match(w, board["opponents"] + board["neutral"]),
            1.25 * closest_match(w, board["assassin"]),
        ),
    )
    return f"{best} 1"


def _run_llm_pipeline(board: Board) -> str:
    """Основной цикл через LLM: генерация -> фильтр правил -> скоринг."""
    raw_candidates = generate_candidates(board)

    valid_words = set(allowed_words([word for word, _ in raw_candidates], board))
    filtered = [
        (word, targets)
        for word, targets in raw_candidates
        if word in valid_words and word.lower() not in USED_CLUES
    ]

    if not filtered:
        print("[LOG] LLM не дала допустимых слов по правилам, включаю fallback.")
        return _fallback_clue(board)

    return pick_best_clue(filtered, board)


def get_clue(board: Board) -> str:
    """Главная функция стратегии с контролем времени, числа запросов и логированием."""
    if len(board["all"]) == 25:
        USED_CLUES.clear()
    start_time = time.perf_counter()
    calls_count = 0
    original_ask = llm.ask

    # Оборачиваем llm.ask, чтобы считать запросы и прерывать их при перерасходе
    def tracked_ask(question: str) -> str:
        nonlocal calls_count
        if calls_count >= MAX_LLM_CALLS:
            raise RuntimeError(f"Превышен лимит запросов ({MAX_LLM_CALLS})")
        if time.perf_counter() - start_time > MAX_TIME_SEC:
            raise TimeoutError("Истекло время на работу LLM")
        calls_count += 1
        return original_ask(question)

    llm.ask = tracked_ask
    try:
        # Запускаем LLM в отдельном потоке, чтобы жёстко отсечь ожидание по MAX_TIME_SEC
        with ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(_run_llm_pipeline, board)
            clue = future.result(timeout=MAX_TIME_SEC)
    except (FutureTimeout, TimeoutError, Exception) as err:
        print(f"[LOG] Переход на fallback из-за: {err}")
        clue = _fallback_clue(board)
    finally:
        llm.ask = original_ask  # Всегда возвращаем исходную функцию на место

    final_clue = validate_clue(clue, board)
    used_word = final_clue.split()[0].lower()
    USED_CLUES.add(used_word)
    elapsed = time.perf_counter() - start_time
    print(f"[LOG] Ход завершён за {elapsed:.2f} сек | Запросов к LLM: {calls_count} | Ответ: '{final_clue}'")
    return final_clue
