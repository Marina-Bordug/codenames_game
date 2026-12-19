"""Генерация кандидатов-подсказок через локальную LLM (задача Участника 2)."""

import re
import support.llm as llm
from .board import Board


def generate_candidates(board: Board) -> list[tuple[str, list[str]]]:
    """Сгенерировать до 10-12 кандидатов вида (слово_подсказка, [целевые_слова])."""
    ours = board["ours"]
    if not ours:
        return []

    # 1. Основной запрос: просим объединить по 2-3 наших слова
    prompt_main = _build_main_prompt(board)
    response_main = llm.ask(prompt_main)
    candidates = _parse_response(response_main, ours)

    # 2. Если модель выдала меньше 3 хороших вариантов (например, осталась 1-2 карточки
    # или модель сбилась с формата), делаем второй страховочный запрос
    if len(ours) <= 2:
        prompt_backup = _build_backup_prompt(board)
        response_backup = llm.ask(prompt_backup)
        candidates.extend(_parse_response(response_backup, ours))
    if len(candidates) < 3:
        prompt_backup = _build_backup_prompt(board)
        response_backup = llm.ask(prompt_backup)
        candidates.extend(_parse_response(response_backup, ours))

    return _deduplicate(candidates)


def _build_main_prompt(board: Board) -> str:
    """Сформировать основной промпт с жёсткими правилами и примерами."""
    ours_str = ", ".join(board["ours"])
    assassin_str = ", ".join(board["assassin"])
    opponents_str = ", ".join(board["opponents"])
    forbidden_str = ", ".join(board["all"])

    return (
        "Ты профессиональный капитан в игре Codenames (Кодовые имена).\n"
        f"НАШИ КАРТОЧКИ (нужно связать по 2 или 3 штуки): {ours_str}\n"
        f"ЧЁРНАЯ КАРТОЧКА-УБИЙЦА (СМЕРТЕЛЬНО ОПАСНО, избегай любых ассоциаций!): {assassin_str}\n"
        f"ЧУЖИЕ КАРТОЧКИ (нельзя помогать сопернику): {opponents_str}\n"
        f"ВСЕ СЛОВА НА ДОСКЕ (запрещено использовать их и однокоренные слова): {forbidden_str}\n\n"
        "ТВОЯ ЗАДАЧА:\n"
        "Придумай 8 разных слов-ассоциаций. Каждая подсказка должна объединять 2 или 3 НАШИ карточки, "
        "но НЕ подходить к чёрной и чужим карточкам.\n\n"
        "СТРОГИЕ ПРАВИЛА:\n"
        "1. Подсказка — строго ОДНО русское существительное в именительном падеже (например: космос, театр, океан).\n"
        "2. ЗАПРЕЩЕНЫ прилагательные (лунный, красный), глаголы, наречия, дефисы и аббревиатуры.\n"
        "3. ЗАПРЕЩЕНЫ однокоренные слова к любым словам на доске (если есть ЛУНА — нельзя ЛУННИК).\n\n"
        "ПРИМЕРЫ ПРАВИЛЬНОЙ ЛОГИКИ:\n"
        "Пример 1 (карточки ЛУНА, РАКЕТА, ЗВЕЗДА): космос: ЛУНА, РАКЕТА, ЗВЕЗДА\n"
        "Пример 2 (карточки ЯБЛОКО, ГРУША): фрукт: ЯБЛОКО, ГРУША\n"
        "Пример 3 (карточки МОЛОТОК, ГВОЗДЬ, ДОСКА): ремонт: МОЛОТОК, ГВОЗДЬ, ДОСКА\n\n"
        "4. ЗАПРЕЩЕНЫ слишком общие, пустые слова вроде: действие, предмет, вещь, явление, часть, вид, тип.\n"
        "5. Используй строго ЕДИНСТВЕННОЕ число (например, 'инструмент', а не 'инструменты').\n"
        "Выведи ровно 8 строк строго в формате:\n"
        "ПРИМЕРЫ ПРАВИЛЬНОЙ ЛОГИКИ:\n"
        "космос: ЛУНА, РАКЕТА, ЗВЕЗДА\n"
        "фрукт: ЯБЛОКО, ГРУША\n"
        "ремонт: МОЛОТОК, ГВОЗДЬ, ДОСКА\n\n"
        "Теперь напиши 8 своих строк для НАШИХ КАРТОЧЕК по тому же образцу (сначала одно новое русское существительное, потом двоеточие, потом 2-3 наши карточки через запятую). "
        "Не пиши нумерацию, скобки, кавычки и объяснения."
    )


def _build_backup_prompt(board: Board) -> str:
    """Упрощённый запасной промпт, если первый запрос дал мало кандидатов."""
    ours_str = ", ".join(board["ours"])
    assassin_str = ", ".join(board["assassin"])
    forbidden_str = ", ".join(board["all"])

    return (
        f"Даны слова: {ours_str}.\n"
        f"Для каждого слова или пары слов подбери одно связанное по смыслу русское существительное "
        f"в именительном падеже.\n"
        f"Нельзя использовать слова: {forbidden_str} и любые однокоренные к ним.\n"
        f"Подсказка не должна быть связана со словом: {assassin_str}.\n"
        "Формат ответа (строго по одной на строку):\n"
         "Формат ответа (строго по одной на строку, без слова 'подсказка'):\n"
        "Напиши 5 строк в формате:\n"
        "тема: КАРТОЧКА1, КАРТОЧКА2\n"
        "Например: фрукт: ЯБЛОКО, ГРУША"
    )


def _parse_response(text: str, ours: list[str]) -> list[tuple[str, list[str]]]:
    """Превратить текст от LLM в список кортежей (слово_подсказка, [список_наших_слов])."""
    ours_map = {w.strip().upper(): w.strip() for w in ours}
    parsed: list[tuple[str, list[str]]] = []
    STOP_WORDS = {"подсказка", "ассоциация", "слово", "ответ", "пример", "вариант", "действие",
                  "действия", "предмет", "предметы", "вещь", "вещи", "явление", "тема"}

    for raw_line in text.splitlines():
        if ":" not in raw_line:
            continue

        left, right = raw_line.split(":", 1)

        # Извлекаем первое русское слово слева от двоеточия (убирая цифры вроде "1. космос")
        clue_tokens = re.findall(r"[А-Яа-яЁё]+", left)
        if not clue_tokens:
            continue
        clue = clue_tokens[0].lower()
        if clue in STOP_WORDS:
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
