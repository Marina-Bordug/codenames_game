# """Оценка безопасности кандидатов и выбор финальной подсказки (задача Участника 3)."""
#
# import re
# import support.llm as llm
# from .board import Board
# from .vectors import closest_match
#
# 
# def pick_best_clue(
#     candidates: list[tuple[str, list[str]]], board: Board
# ) -> str:
#     """Выбрать самую безопасную и точную подсказку и вернуть строку 'слово число'."""
#     # Убираем дубликаты кандидатов, оставляя вариант с наибольшим числом целевых слов
#     unique: dict[str, list[str]] = {}
#     for word, targets in candidates:
#         if word not in unique or len(targets) > len(unique[word]):
#             unique[word] = targets
#
#     items = list(unique.items())[:6]  # ограничиваем до 6 штук для быстрого ответа LLM
#     if len(items) == 1:
#         word, targets = items[0]
#         return f"{word} {min(len(targets), len(board['ours']))}"
#
#     candidates_text = "\n".join(
#         f"- {word} (для слов: {', '.join(targets)})" for word, targets in items
#     )
#     assassin = ", ".join(board["assassin"])
#     opponents = ", ".join(board["opponents"])
#
#     prompt = (
#         "Оцени кандидаты-подсказки для игры Codenames по 10-балльной шкале.\n"
#         f"ЧЁРНОЕ СЛОВО-УБИЙЦА (опасность №1): {assassin}\n"
#         f"ЧУЖИЕ СЛОВА (опасность №2): {opponents}\n\n"
#         f"КАНДИДАТЫ:\n{candidates_text}\n\n"
#         "КРИТЕРИИ:\n"
#         "1. Если подсказка хоть немного ассоциируется с ЧЁРНЫМ словом — ставь 0 баллов.\n"
#         "2. Если подсказка подходит к ЧУЖИМ словам — снижай оценку.\n"
#         "3. Чем очевиднее и точнее связь со своими словами (особенно если их 2 или 3) — тем выше балл.\n\n"
#         "Выведи оценку для каждого слова строго в формате:\n"
#         "слово: балл\n"
#         "Например:\n"
#         "космос: 9\n"
#         "полёт: 6"
#     )
#
#     response = llm.ask(prompt)
#     llm_scores = _parse_scores(response)
#
#     def total_score(item: tuple[str, list[str]]) -> float:
#         word, targets = item
#         base = llm_scores.get(word, 5.0)
#         # Бонус за объединение 2-3 слов, чтобы бот не играл по 1 слову
#         combo_bonus = 1.5 * (len(targets) - 1)
#         # Дополнительная страховка по словарю vectors.py против чёрного слова
#         black_penalty = 5.0 * closest_match(word, board["assassin"])
#         return base + combo_bonus - black_penalty
#
#     best_word, best_targets = max(items, key=total_score)
#     count = max(1, min(len(best_targets), len(board["ours"])))
#     return f"{best_word} {count}"
#
#
# def _parse_scores(text: str) -> dict[str, float]:
#     """Разобрать строки вида 'слово: 8' в словарь оценок."""
#     scores: dict[str, float] = {}
#     for line in text.splitlines():
#         match = re.search(r"([А-Яа-яЁё]+)\s*:\s*([0-9]+(?:[.,][0-9]+)?)", line)
#         if match:
#             word = match.group(1).lower()
#             val = float(match.group(2).replace(",", "."))
#             scores[word] = val
#     return scores




# import re
# import support.llm as llm
# from .board import Board
# from .vectors import closest_match
#
#
# def pick_best_clue(
#     candidates: list[tuple[str, list[str]]], board: Board
# ) -> str:
#     """Выбрать самую безопасную и точную подсказку и вернуть строку 'слово число'."""
#     unique: dict[str, list[str]] = {}
#     for word, targets in candidates:
#         if word not in unique or len(targets) > len(unique[word]):
#             unique[word] = targets
#
#     items = list(unique.items())[:6]
#     if not items:
#         raise ValueError("Пустой список кандидатов для оценки.")
#
#     candidates_text = "\n".join(
#         f"- {word} -> {', '.join(targets)}" for word, targets in items
#     )
#     ours_str = ", ".join(board["ours"])
#     assassin_str = ", ".join(board["assassin"])
#     opponents_str = ", ".join(board["opponents"])
#     neutral_str = ", ".join(board["neutral"])
#
#     prompt = (
#         "Ты строгий судья в игре Codenames. Проверь каждый кандидат-подсказку.\n"
#         f"НАШИ СЛОВА: {ours_str}\n"
#         f"ЧЁРНОЕ СЛОВО (УБИЙЦА): {assassin_str}\n"
#         f"ЧУЖИЕ СЛОВА (СОПЕРНИК): {opponents_str}\n"
#         f"НЕЙТРАЛЬНЫЕ СЛОВА: {neutral_str}\n\n"
#         f"КАНДИДАТЫ И ЗАЯВЛЕННЫЕ ЦЕЛИ:\n{candidates_text}\n\n"
#         "ЗАДАЧА ДЛЯ КАЖДОГО КАНДИДАТА:\n"
#         "1. Выпиши ТОЛЬКО те наши слова из списка, которые 100% очевидно связаны с подсказкой (если слово притянуто за уши — не включай его!).\n"
#         "2. Поставь итоговый балл от 0 до 10:\n"
#         "   - 0 баллов, если подсказка хоть отдалённо подходит к ЧЁРНОМУ слову или к ЧУЖИМ словам.\n"
#         "   - Снижай балл до 1-3, если подсказка подходит к нейтральным словам или к чужим сильнее, чем к нашим.\n"
#         "   - 7-10 баллов, если связь с нашими 100% очевидная, а с чужими и чёрным связи нет вообще.\n\n"
#         "Формат ответа (строго по одной строке на кандидата):\n"
#         "слово | балл | реальные_наши_слова\n"
#         "Например:\n"
#         "космос | 9 | ЛУНА, РАКЕТА\n"
#         "полёт | 2 | РАКЕТА"
#     )
#
#     response = llm.ask(prompt)
#     parsed = _parse_judge_response(response, board["ours"])
#
#     def total_score(item: tuple[str, list[str]]) -> float:
#         word, orig_targets = item
#         base, real_targets = parsed.get(word, (4.0, orig_targets[:1]))
#
#         # Векторная проверка по словарю vectors.py
#         black_hits = closest_match(word, board["assassin"])
#         opp_hits = closest_match(word, board["opponents"])
#         neut_hits = closest_match(word, board["neutral"])
#         our_hits = closest_match(word, board["ours"])
#
#         if black_hits > 0:
#             return -100.0  # Мгновенная дисквалификация при совпадении с чёрным по базе
# # Жёсткий штраф, если слово в базе связано с соперниками сильнее или наравне с нами
#         opp_penalty = 4.0 * opp_hits + 1.5 * neut_hits
#         # Небольшой бонус за 2+ надёжных слова (меньше прежнего, чтобы не раздувать цифры)
#         count_bonus = 0.8 * (len(real_targets) - 1) if len(real_targets) >= 2 else 0.0
#         # Ограничиваем число максимум 3 (или 2, если оценка ниже 8)
#         return base + count_bonus + (0.5 * our_hits) - opp_penalty
#
#     best_word, orig_targets = max(items, key=total_score)
#     _, verified_targets = parsed.get(best_word, (5.0, orig_targets[:1]))
#
#     # Режем завышенные числа: если слов больше 2, оставляем 3 только при высокой уверенности
#     safe_count = len(verified_targets) if verified_targets else 1
#     safe_count = max(1, min(safe_count, len(board["ours"]), 3))
#
#     return f"{best_word} {safe_count}"
#
#
# def _parse_judge_response(
#     text: str, ours: list[str]
# ) -> dict[str, tuple[float, list[str]]]:
#     """Разобрать строки вида 'слово | 8 | ЛУНА, РАКЕТА'."""
#     ours_map = {w.strip().upper(): w.strip() for w in ours}
#     result: dict[str, tuple[float, list[str]]] = {}
#
#     for line in text.splitlines():
#         if "|" not in line:
#             continue
#         parts = [p.strip() for p in line.split("|")]
#         if len(parts) < 2:
#             continue
#
#         word_tokens = re.findall(r"[А-Яа-яЁё]+", parts[0])
#         score_match = re.search(r"([0-9]+(?:[.,][0-9]+)?)", parts[1])
#         if not word_tokens or not score_match:
#             continue
#
#         word = word_tokens[0].lower()
#         score = float(score_match.group(1).replace(",", "."))
#
#         real_targets: list[str] = []
#         if len(parts) >= 3:
#             for tok in re.findall(r"[А-Яа-яЁё]+", parts[2]):
#                 up = tok.upper()
#                 if up in ours_map and ours_map[up] not in real_targets:
#                     real_targets.append(ours_map[up])
#
#         result[word] = (score, real_targets)
#
#     return result





"""Выбор финальной подсказки: векторный предфильтр -> один запрос «игрок-угадыватель» -> симуляция хода.

Идея: вместо того чтобы просить LLM поставить балл от 0 до 10, мы просим её сыграть
за угадывающего (без знания цветов карточек) и смотрим, какие слова она назовёт.
Дальше ход «разыгрывается» кодом: свои карточки приносят очки, нейтральная и чужая
обрывают ход, чёрная — катастрофа. Число в подсказке выбирается максимизацией
ожидаемого результата. Если LLM недоступна, то же самое делается по порядку из vectors.py.
"""

import random
import re

import support.llm as llm
from .board import Board
from .vectors import card_similarities, is_known, similarity

MAX_COUNT = 3          # больше трёх своих слов одной подсказкой не обещаем
TOP_FOR_LLM = 4        # сколько кандидатов отдаём угадывателю (один запрос на всех)
GUESSES_PER_CLUE = 4   # сколько слов просим назвать на каждую подсказку
MIN_SIM = 0.15         # слабее этого связь по словарю считаем отсутствием связи
BLACK_VETO = 0.5       # такая связь с чёрной карточкой по словарю — подсказка отбрасывается
W_LLM, W_VEC = 0.7, 0.3

POINTS = {"ours": 1.0, "neutral": 0.0, "opponents": -1.0, "assassin": -10.0}
STOPS_TURN = {"neutral", "opponents", "assassin"}
UNFILLED_PENALTY = 0.5  # штраф за каждое обещанное, но не подкреплённое слово
BONUS_OURS = 0.5        # награда за удачную бонусную попытку


def _card_types(board: Board) -> dict[str, str]:
    types = {}
    for kin in ("ours", "opponents", "neutral", "assassin"):
        for card in board[kin]:
            types[card] = kin
    return types


def _simulate(order: list[str], types: dict[str, str], count: int) -> float:
    """Очки за ход, если угадывающий идёт по списку order, а мы объявили число count.

    Объявленные count попыток оплачиваются полностью. Если в списке для них не хватает слов,
    пустой слот штрафуется (число обещано, а связи нет). Бонусная попытка (count+1-я)
    засчитывается со скидкой, если она удачна, и в полную силу, если она ошибочна.
    """
    points = 0.0
    for i in range(count):
        if i >= len(order):
            return points - UNFILLED_PENALTY * (count - i)
        kind = types[order[i]]
        points += POINTS[kind]
        if kind in STOPS_TURN:
            return points
    if len(order) > count:
        kind = types[order[count]]
        points += BONUS_OURS if kind == "ours" else POINTS[kind]
    return points


def _vector_order(word: str, board: Board, types: dict[str, str]) -> list[str]:
    """Карточки по убыванию связи со словарём. Слабее MIN_SIM — «угадывающий не знает»."""
    sims = card_similarities(word, list(types))
    ranked = sorted(zip(sims, types), key=lambda pair: -pair[0])
    return [card for sim, card in ranked if sim >= MIN_SIM]


def _best_count(orders: list[tuple[float, list[str]]], types, limit: int) -> tuple[float, int]:
    """Выбрать число 1..limit с лучшим взвешенным результатом по всем источникам порядка."""
    best = (float("-inf"), 1)
    for count in range(1, limit + 1):
        value = sum(w * _simulate(order, types, count) for w, order in orders)
        if value > best[0]:
            best = (value, count)
    return best


def _prefilter(items, board, types, limit):
    """Оставить самые перспективные кандидаты по словарю, не тратя запросы к LLM."""
    def key(item):
        word, claimed = item
        order = _vector_order(word, board, types)
        value, _ = _best_count([(1.0, order)], types, MAX_COUNT)
        return value + 0.3 * len(claimed)
    return sorted(items, key=key, reverse=True)[:limit]


def _guesser_prompt(clues: list[str], board: Board, types: dict[str, str]) -> str:
    cards = list(types)
    random.Random(len(cards)).shuffle(cards)   # порядок на столе не должен выдавать цвета
    lines = "\n".join(f"- {clue}" for clue in clues)
    return (
        "Ты игрок в Codenames (Кодовые имена). На столе лежат слова:\n"
        f"{', '.join(cards)}\n\n"
        f"Для каждой подсказки назови {GUESSES_PER_CLUE} слов со стола, которые к ней подходят, "
        "от самого подходящего к менее подходящему. Используй только слова со стола.\n\n"
        f"ПОДСКАЗКИ:\n{lines}\n\n"
        "Формат ответа, по одной строке на подсказку:\n"
        "подсказка: СЛОВО1, СЛОВО2, СЛОВО3, СЛОВО4\n"
        "Никаких пояснений."
    )


def _parse_guesses(text: str, clues: list[str], cards: list[str]) -> dict[str, list[str]]:
    result: dict[str, list[str]] = {}
    for line in text.splitlines():
        if ":" not in line:
            continue
        left, right = line.split(":", 1)
        tokens = re.findall(r"[А-Яа-яЁё]+", left)
        clue = tokens[0].lower() if tokens else ""
        if clue not in clues:
            continue
        upper = right.upper()
        found = []
        for card in cards:
            match = re.search(rf"(?<![А-ЯЁ]){re.escape(card.upper())}(?![А-ЯЁ])", upper)
            if match:
                found.append((match.start(), card))
        result[clue] = [card for _, card in sorted(found)]
    return result


def pick_best_clue(
    candidates: list[tuple[str, list[str]]], board: Board, use_llm: bool = True
) -> str:
    """Вернуть строку «слово число». use_llm=False — чисто словарный режим (для fallback)."""
    unique: dict[str, list[str]] = {}
    for word, targets in candidates:
        if word not in unique or len(targets) > len(unique[word]):
            unique[word] = targets
    if not unique:
        raise ValueError("Пустой список кандидатов для оценки.")

    types = _card_types(board)
    limit = max(1, min(MAX_COUNT, len(board["ours"])))
    items = _prefilter(list(unique.items()), board, types, TOP_FOR_LLM if use_llm else len(unique))

    guesses: dict[str, list[str]] = {}
    if use_llm and len(items) > 1:
        try:
            clues = [word for word, _ in items]
            reply = llm.ask(_guesser_prompt(clues, board, types))
            guesses = _parse_guesses(reply, clues, list(types))
        except Exception as err:   # лимит запросов, таймаут, Ollama не отвечает
            print(f"[LOG] Угадыватель недоступен ({err}), решаю по словарю.")

    scored = []
    for word, claimed in items:
        black = max((similarity(word, c) for c in board["assassin"]), default=0.0)
        vec_order = _vector_order(word, board, types)
        llm_order = guesses.get(word)

        sources = []
        if llm_order is not None:
            sources.append((W_LLM, llm_order))
        if is_known(word):
            sources.append((W_VEC if llm_order is not None else 1.0, vec_order))
        if not sources:                  # ни LLM, ни словаря: оценки нет, остаётся заявка кандидата
            scored.append((-50.0, 1, word))
            continue

        value, count = _best_count(sources, types, limit)
        value -= 2.0 * black             # страховка по словарю против чёрной карточки

        vetoed = black >= BLACK_VETO or any(types[c] == "assassin" for c in (llm_order or [])[:count + 1])
        if vetoed:
            value -= 100.0
        scored.append((value, count, word))

    # при равенстве — выше средняя связь со своими карточками, затем меньше риск
    def tie_key(row):
        value, count, word = row
        ours_sim = sorted(card_similarities(word, board["ours"]), reverse=True)[:count]
        return (value, sum(ours_sim) / max(1, len(ours_sim)))

    value, count, word = max(scored, key=tie_key)
    return f"{word} {max(1, min(count, limit))}"