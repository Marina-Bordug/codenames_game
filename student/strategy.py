"""Orchestrate one move. Only get_clue owns the reserve transition."""
import logging
import time
from concurrent.futures import ThreadPoolExecutor
from threading import BoundedSemaphore

import support.llm as llm
from .board import Board
from .clue_rules import board_families, validate_clue, word_problem
from .prompts import STOP, generate_candidates
from .russian import dictionary_entries
from .scorer import peak, pick_best_clue
from .vectors import Profiles, norm

MAX_TIME_SEC = 45.0
MAX_LLM_CALLS = 8
_WORKERS = ThreadPoolExecutor(max_workers=2)
_SLOTS = BoundedSemaphore(2)


class Turn:
    def __init__(self, board):
        self.start = time.monotonic()
        self.deadline = self.start + MAX_TIME_SEC
        self.board = board
        self.profiles = Profiles(board)
        self.blocked = board_families(board)
        self.rejected = set()
        self.legal = {}
        self.local = None
        self.stats = dict(calls=0, generated=0, fallback=0, judged=0, confirmed=0)

    def remaining(self):
        return self.deadline - time.monotonic()

    def ask(self, question):
        timeout = min(20, self.remaining() - .25)
        if timeout <= 0:
            raise TimeoutError("Исчерпан бюджет времени")
        if self.stats["calls"] >= MAX_LLM_CALLS:
            raise RuntimeError("Исчерпан лимит запросов")
        if not _SLOTS.acquire(blocking=False):
            raise RuntimeError("Предыдущие запросы ещё выполняются")
        self.stats["calls"] += 1
        try:
            future = _WORKERS.submit(llm.ask, question, timeout=timeout)
        except Exception:
            _SLOTS.release()
            raise
        future.add_done_callback(lambda _: _SLOTS.release())
        return future.result(timeout=timeout)

    def allowed(self, word):
        if word not in self.legal:
            self.legal[word] = (
                word not in STOP and not peak(self.profiles(word), "assassin")
                and word_problem(word, self.blocked) is None
                and any({"NOUN", "nomn", "sing"} <= set(e.tag.grammemes)
                        for e in dictionary_entries(word)))
        return self.legal[word] and norm(word) not in self.rejected

    def dictionary(self):
        if self.local is None:
            self.local = []
            for w in self.profiles.related():
                if self.allowed(w):
                    hits = self.profiles(w)["ours"]
                    group = [c for c, hit in zip(self.board["ours"], hits) if hit]
                    self.local.append((w, group))
            self.stats["dictionary"] = len(self.local)
        return self.local


def _fallback_clue(board: Board, turn=None) -> str:
    turn = turn or Turn(board)
    if turn.profiles.unknown_black:
        raise ValueError("Не удалось проверить связь с неизвестным словом-убийцей.")
    best, best_score = None, 0
    for word, _ in turn.dictionary():
        if not turn.allowed(word):
            continue
        p = turn.profiles(word)
        score = peak(p, "ours") - max(2 * peak(p, "opponents"), peak(p, "neutral"))
        if score > best_score:
            best, best_score = word, score
    if not best:
        raise ValueError("Нет допустимой подсказки с достаточным отрывом от опасных карт.")
    return f"{best} 1"


def _run_llm_pipeline(board: Board, turn):
    raw = generate_candidates(board, turn.ask)
    pool = [(w, g) for w, g in raw if turn.allowed(w)]
    local = turn.dictionary()
    mixed = pool + local
    if len({norm(w) for w, _ in mixed}) < 3 and turn.remaining() > 21:
        covered = {c for _, group in mixed for c in group}
        extra = generate_candidates(board, turn.ask, retry=True,
                                    exclude=sorted({w for w, _ in raw}),
                                    focus=[c for c in board["ours"] if c not in covered])
        raw.extend(extra)
        mixed.extend((w, g) for w, g in extra if turn.allowed(w))
    turn.stats.update(generated=len(raw), unique=len({norm(w) for w, _ in raw}),
                      valid=len({norm(w) for w, _ in mixed}),
                      valid_llm=len({norm(w) for w, _ in raw if turn.allowed(w)}))
    if not mixed:
        turn.stats["reason"] = "no_legal" if raw else "empty_parse"
        return None
    result = pick_best_clue(mixed, board, ask=turn.ask, profiles=turn.profiles,
                            rejected=turn.rejected, stats=turn.stats)
    if result:
        word = result.split()[0]
        turn.stats["source"] = "generator" if any(w == word for w, _ in raw) else "dictionary+judge"
    else:
        turn.stats["reason"] = "no_confirmation"
    return result


def get_clue(board: Board) -> str:
    if not board["ours"]:
        raise ValueError("Нет закрытых своих карточек.")
    turn = Turn(board)
    try:
        try:
            clue = _run_llm_pipeline(board, turn)
        except (TimeoutError, RuntimeError, OSError) as exc:
            turn.stats["reason"] = f"{type(exc).__name__}: {exc}"
            clue = None
        except Exception:
            logging.exception("Ошибка основной стратегии")
            turn.stats["reason"] = "internal"
            clue = None
        if not clue:
            turn.stats.update(fallback=1, source="reserve")
            clue = _fallback_clue(board, turn)
        return validate_clue(clue, board)
    finally:
        turn.stats["seconds"] = round(time.monotonic() - turn.start, 4)
        print("[LOG]", turn.stats)
