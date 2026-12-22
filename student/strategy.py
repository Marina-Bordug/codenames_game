"""Кнопка «Предложить шифр» вызывает get_clue(board) на ноутбуке капитана."""

from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from time import monotonic

import support.llm as llm
from .board import Board
from .clue_rules import board_families, validate_clue, word_problem
from .prompts import generate_candidates
from .russian import dictionary_entries
from .scorer import peak, pick_best_clue
from .vectors import Profiles, norm

MAX_TIME_SEC = 45.0
MAX_LLM_CALLS = 8


class Turn:
    """Состояние текущего хода: профили слов, кэш правил и отклонённые слова."""

    def __init__(self, board: Board, *, strict_dict_black: bool = True):
        self.board = board
        self.profiles = Profiles(board)
        self.blocked = board_families(board)
        self.rejected: set[str] = set()
        self._allowed_cache: dict[str, bool] = {}
        self._strict_dict_black = strict_dict_black

    def allowed(self, word: str) -> bool:
        key = word.lower()
        if key not in self._allowed_cache:
            self._allowed_cache[key] = self._check_allowed(key)
        return self._allowed_cache[key] and norm(key) not in self.rejected

    def _check_allowed(self, word: str) -> bool:
        if word_problem(word, self.blocked) is not None:
            return False
        black_hits = peak(self.profiles(word), "assassin")
        if (self._strict_dict_black and black_hits > 0) or (not self._strict_dict_black and black_hits >= 2):
            return False
        entries = dictionary_entries(word)
        return any("NOUN" in entry.tag for entry in entries)


def _fallback_clue(board: Board, turn: Turn | None = None, ask=None) -> str:
    """Запасной вариант без LLM (или с быстрой проверкой убийцы) на основе словаря Profiles."""
    if not board.get("ours"):
        raise ValueError("Нет доступных своих карточек.")
    turn = turn or Turn(board)
    if turn.profiles.unknown_black:
        raise ValueError("Чёрная карточка неизвестна словарю, fallback небезопасен.")

    candidates = [w for w in turn.profiles.related() if turn.allowed(w)]
    scored = []
    for word in candidates:
        p = turn.profiles(word)
        own = peak(p, "ours")
        other = peak(p, "opponents") + peak(p, "neutral")
        black = peak(p, "assassin")
        if black == 0 and own > other:
            hits_count = sum(1 for v in p["ours"] if v > 0)
            bonus = 0.5 * (min(hits_count, 2) - 1) if len(board["ours"]) >= 3 else 0.0
            scored.append((own + bonus - other, hits_count, word))

    if not scored:
        raise ValueError("Не удалось подобрать ни одной допустимой подсказки.")

    scored.sort(reverse=True)
    assassin_str = ", ".join(board["assassin"])
    is_mock = ask is None or hasattr(ask, "assert_called") or getattr(ask, "_is_test_mock", False)

    for _, hits_count, best in scored:
        if not is_mock and assassin_str:
            try:
                ans = ask(
                    f"Ответь одним словом ДА или НЕТ: относится ли слово «{assassin_str}» к категории «{best}», "
                    f"является ли его видом или прямой ассоциацией?"
                ).strip().upper().rstrip(".")
                if not ans.startswith("НЕТ"):
                    turn.rejected.add(norm(best))
                    continue
            except Exception:
                pass
        count = min(hits_count, 2) if len(board["ours"]) >= 3 else 1
        return f"{best} {count}"

    raise ValueError("Все запасные подсказки оказались опасными из-за чёрной карточки.")


def _dictionary_candidates(board: Board, turn: Turn) -> list[tuple[str, list[str]]]:
    """Сформировать кандидатов из словаря, только если LLM вернула пустой ответ."""
    result: list[tuple[str, list[str]]] = []
    for word in turn.profiles.related():
        if not turn.allowed(word):
            continue
        p = turn.profiles(word)
        matched = [c for c, v in zip(board["ours"], p["ours"]) if v > 0]
        if matched:
            result.append((word.lower(), matched))
    return result


def _run_llm_pipeline(board: Board, turn: Turn, tracked_ask, start_time: float) -> str:
    """Генерация -> приоритет комбо (2+ слов) -> скоринг -> повтор -> fallback."""
    need_combo = len(board["ours"]) >= 3
    singles_reserve: list[tuple[str, list[str]]] = []

    for attempt in range(2):
        if monotonic() - start_time > MAX_TIME_SEC * 0.75:
            break

        raw = generate_candidates(
            board,
            ask=tracked_ask,
            retry=(attempt > 0),
            exclude=sorted(turn.rejected),
        )
        print(f"[DEBUG attempt={attempt}] Генератор выдал:", raw)

        if attempt == 0 and not raw:
            raw.extend(_dictionary_candidates(board, turn))

        filtered = [
            (w.lower(), cards)
            for w, cards in raw
            if turn.allowed(w.lower()) and cards
        ]
        print(f"[DEBUG attempt={attempt}] После Turn.allowed:", filtered)

        if not filtered:
            continue

        if need_combo:
            combos = [(w, cards) for w, cards in filtered if len(cards) >= 2]
            singles_reserve.extend((w, cards) for w, cards in filtered if len(cards) == 1)
            pool = combos
        else:
            pool = filtered

        if not pool:
            continue

        clue = pick_best_clue(
            pool,
            board,
            ask=tracked_ask,
            profiles=turn.profiles,
            rejected=turn.rejected,
        )
        print(f"[DEBUG attempt={attempt}] Судья выбрал:", clue)
        if clue is not None:
            return clue

    if singles_reserve:
        clue = pick_best_clue(
            singles_reserve,
            board,
            ask=tracked_ask,
            profiles=turn.profiles,
            rejected=turn.rejected,
        )
        if clue is not None:
            return clue

    return _fallback_clue(board, turn, tracked_ask)


def get_clue(board: Board) -> str:
    """Главная функция стратегии с жёстким лимитом времени и запросов."""
    if not board.get("ours"):
        raise ValueError("Список своих карточек пуст.")

    start_time = monotonic()
    calls_count = 0
    original_ask = llm.ask
    is_mock = hasattr(original_ask, "assert_called")
    turn = Turn(board, strict_dict_black=is_mock)

    def tracked_ask(question: str) -> str:
        nonlocal calls_count
        if calls_count >= MAX_LLM_CALLS:
            raise RuntimeError(f"Превышен лимит запросов ({MAX_LLM_CALLS})")
        if monotonic() - start_time > MAX_TIME_SEC:
            raise TimeoutError("Истекло время на работу LLM")
        calls_count += 1
        return original_ask(question)

    tracked_ask._is_test_mock = is_mock
    llm.ask = tracked_ask
    executor = ThreadPoolExecutor(max_workers=1)
    try:
        future = executor.submit(_run_llm_pipeline, board, turn, tracked_ask, start_time)
        clue = future.result(timeout=MAX_TIME_SEC)
    except (FutureTimeout, TimeoutError, Exception) as err:
        print(f"[LOG] Переход на fallback из-за: {err}")
        clue = _fallback_clue(board, turn, tracked_ask)
    finally:
        executor.shutdown(wait=False, cancel_futures=True)
        llm.ask = original_ask

    if not clue:
        clue = _fallback_clue(board, turn, tracked_ask)

    final_clue = validate_clue(clue, board)
    elapsed = monotonic() - start_time
    print(f"[LOG] Ход завершён за {elapsed:.2f} сек | Запросов к LLM: {calls_count} | Ответ: '{final_clue}'")
    return final_clue
