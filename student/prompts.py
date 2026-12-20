"""Генерация кандидатов-подсказок через локальную LLM (задача Участника 2)."""

import re
import support.llm as llm
from .board import Board


def generate_candidates(board: Board) -> list[tuple[str, list[str]]]:
    """Сгенерировать до 10-12 кандидатов вида (слово_подсказка, [целевые_слова])."""
    ours = board["ours"]
    if not ours:
        return []

    # В эндшпиле (1-2 карточки) сразу используем точечный промпт без лишнего запроса
    if len(ours) <= 2:
        prompt_backup = _build_backup_prompt(board)
        response_backup = llm.ask(prompt_backup)
        return _deduplicate(_parse_response(response_backup, ours))

    # 1. Основной запрос: просим объединить по 2-3 наших слова
    prompt_main = _build_main_prompt(board)
    response_main = llm.ask(prompt_main)
    candidates = _parse_response(response_main, ours)

    # 2. Страховочный запрос, только если основной дал меньше 3 вариантов
    if len(candidates) < 3:
        prompt_backup = _build_backup_prompt(board)
        response_backup = llm.ask(prompt_backup)
        candidates.extend(_parse_response(response_backup, ours))

    return _deduplicate(candidates)


def _build_main_prompt(board: Board) -> str:
    """Сформировать основной промпт с жёсткими правилами, фильтрацией соперников и примерами."""
    ours_str = ", ".join(board["ours"])
    assassin_str = ", ".join(board["assassin"])
    opponents_str = ", ".join(board["opponents"])
    neutrals_str = ", ".join(board["neutral"])
    forbidden_str = ", ".join(board["all"])

    return (
        "Ты профессиональный капитан в игре Codenames (Кодовые имена).\n"
        f"НАШИ КАРТОЧКИ (нужно связать по 2 или 3 штуки): {ours_str}\n"
        f"ЧЁРНАЯ КАРТОЧКА-УБИЙЦА (СМЕРТЕЛЬНО ОПАСНО, избегай любых ассоциаций!): {assassin_str}\n"
        f"ЧУЖИЕ КАРТОЧКИ (ОПАСНО, нельзя помогать сопернику): {opponents_str}\n"
        f"НЕЙТРАЛЬНЫЕ КАРТОЧКИ (избегай связей с ними): {neutrals_str}\n"
        f"ВСЕ СЛОВА НА ДОСКЕ (запрещено использовать их и однокоренные слова): {forbidden_str}\n\n"
        "ТВОЯ ЗАДАЧА:\n"
        "Придумай 8 разных слов-ассоциаций. Каждая подсказка должна очевидно объединять 2 или 3 НАШИ карточки, "
        "но НЕ подходить к чёрной, чужим и нейтральным карточкам.\n\n"
        "СТРОГИЕ ПРАВИЛА:\n"
        "1. Подсказка — строго ОДНО русское существительное в именительном падеже и единственном числе (например: космос, театр, океан).\n"
        "2. ЗАПРЕЩЕНЫ прилагательные (лунный, красный), глаголы, наречия, дефисы и аббревиатуры.\n"
        "3. ЗАПРЕЩЕНЫ однокоренные слова к любым словам на доске (если есть ЛУНА — нельзя ЛУННИК).\n"
        "4. ЗАПРЕЩЕНЫ пустые, слишком общие слова: действие, предмет, вещь, явление, часть, вид, тип, тема.\n"
        "5. ПРОВЕРКА НА ОПАСНОСТЬ: перед записью каждой подсказки убедись, что она не ассоциируется ни с одним словом из ЧУЖИХ, НЕЙТРАЛЬНЫХ или ЧЁРНОЙ карточки.\n\n"
        "ПРИМЕРЫ ПРАВИЛЬНОГО ФОРМАТА:\n"
        "космос: ЛУНА, РАКЕТА, ЗВЕЗДА\n"
        "фрукт: ЯБЛОКО, ГРУША\n"
        "ремонт: МОЛОТОК, ГВОЗДЬ, ДОСКА\n\n"
        "Напиши ровно 8 своих строк для НАШИХ КАРТОЧЕК строго по образцу "
        "(одно новое русское существительное, двоеточие, затем 2-3 наши карточки через запятую). "
        "Не пиши нумерацию, скобки, кавычки и пояснения."
    )


def _build_backup_prompt(board: Board) -> str:
    """Упрощённый запасной промпт для 1-2 карточек или при сбое формата."""
    ours_str = ", ".join(board["ours"])
    assassin_str = ", ".join(board["assassin"])
    opponents_str = ", ".join(board["opponents"])
    forbidden_str = ", ".join(board["all"])

    return (
        f"НАШИ СЛОВА: {ours_str}.\n"
        f"ЧЁРНОЕ СЛОВО (запрещено ассоциировать): {assassin_str}.\n"
        f"ЧУЖИЕ СЛОВА (избегай связей): {opponents_str}.\n"
        f"ЗАПРЕЩЁННЫЕ СЛОВА (нельзя использовать и однокоренные): {forbidden_str}.\n\n"
        "Подбери 6 разных русских существительных в именительном падеже и единственном числе, "
        "каждое из которых точно и очевидно связано с 1 или 2 НАШИМИ словами, но не подходит к чёрному и чужим.\n"
        "Напиши строго 6 строк без нумерации и пояснений в формате:\n"
        "ассоциация: НАШЕ_СЛОВО1, НАШЕ_СЛОВО2\n"
        "Пример: фрукт: ЯБЛОКО, ГРУША"
    )


def _parse_response(text: str, ours: list[str]) -> list[tuple[str, list[str]]]:
    """Превратить текст от LLM в список кортежей (слово_подсказка, [список_наших_слов])."""
    ours_map = {w.strip().upper(): w.strip() for w in ours}
    parsed: list[tuple[str, list[str]]] = []
    stop_words = {
        "подсказка", "ассоциация", "слово", "ответ", "пример", "вариант",
        "действие", "действия", "предмет", "предметы", "вещь", "вещи",
        "явление", "тема", "часть", "вид", "тип",
    }

    for raw_line in text.splitlines():
        if ":" not in raw_line:
            continue

        left, right = raw_line.split(":", 1)

        # Извлекаем первое русское слово слева от двоеточия (убирая цифры вроде "1. космос")
        clue_tokens = re.findall(r"[А-Яа-яЁё]+", left)
        if not clue_tokens:
            continue
        clue = clue_tokens[0].lower()
        if clue in stop_words:
            continue

        # Извлекаем целевые слова справа и оставляем только те, что реально есть в board["ours"]
        target_tokens = re.findall(r"[А-Яа-яЁё]+", right)
        matched_targets: list[str] = []
        for token in target_tokens:
            upper_tok = token.upper()
            if upper_tok in ours_map and ours_map[upper_tok] not in matched_targets:
                matched_targets.append(ours_map[upper_tok])

        if matched_targets:
            parsed.append((clue, matched_targets))

    return parsed


def _deduplicate(candidates: list[tuple[str, list[str]]]) -> list[tuple[str, list[str]]]:
    """Убрать повторяющиеся слова-подсказки, оставляя вариант с наибольшим охватом слов."""
    best_by_clue: dict[str, list[str]] = {}
    for clue, targets in candidates:
        if clue not in best_by_clue or len(targets) > len(best_by_clue[clue]):
            best_by_clue[clue] = targets
    return list(best_by_clue.items())
