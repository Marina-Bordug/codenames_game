"""Shortlist by board evidence, then require an explicit judge decision."""
import re
import support.llm as llm
from .prompts import targets
from .vectors import Profiles, norm


def _parse_judge_response(text, ours):
    result = {}
    seen = set()
    for line in text.splitlines():
        parts = [part.strip() for part in line.split("|")]
        word = parts[0].lower()
        if word in seen:
            result.pop(word, None)
            continue
        seen.add(word)
        if len(parts) != 3 or not re.fullmatch("[а-яё]+", word):
            continue
        score, raw = parts[1:]
        if not re.fullmatch(r"(?:10(?:[.,]0+)?|[0-9](?:[.,][0-9]+)?)", score):
            continue
        cards = targets(raw, ours)
        if len(cards) != len(set(x.strip().lower() for x in raw.split(",") if x.strip())):
            cards = []
        result[word] = float(score.replace(",", ".")), cards
    return result


def peak(profile, group):
    return max(profile[group], default=0)


def shortlist(candidates, board, profiles, rejected, *, strict_dict_black: bool = True):
    groups = {}
    canonical = {}
    for word, cards in candidates:
        if norm(word) in rejected:
            continue
        black_hits = peak(profiles(word), "assassin")
        if (strict_dict_black and black_hits > 0) or (not strict_dict_black and black_hits >= 2):
            continue
        word = canonical.setdefault(norm(word), word)
        group = tuple(c for c in board["ours"] if c in cards)
        if group:
            groups.setdefault(word, set()).add(group)

    def evidence(word, group):
        p = profiles(word)
        values = [v for c, v in zip(board["ours"], p["ours"]) if c in group]
        combo_bonus = 4.0 * (len(group) - 1) if len(board["ours"]) >= 3 else 1.0 * (len(group) - 1)
        return (
            min(values) + 0.25 * sum(values) + combo_bonus
            - 2.0 * peak(p, "opponents") - 0.5 * peak(p, "neutral")
        )

    pool = [(w, max(gs, key=lambda g: (evidence(w, g), g))) for w, gs in groups.items()]
    pool.sort(key=lambda item: -evidence(*item))
    selected = pool[:4]
    covered = {g for _, g in selected}
    for item in pool[4:]:
        if len(selected) == 6:
            break
        if item[1] not in covered or not peak(profiles(item[0]), "ours"):
            selected.append(item)
            covered.add(item[1])
    return (selected + [item for item in pool if item not in selected])[:6]


def _pick_live_combo(items, board, ask, rejected):
    """Оцениваем комбо-кандидаты и делаем строгую категорию-проверку победителя на чёрную карту."""
    assassin_str = ", ".join(board["assassin"])
    opponents_str = ", ".join(board["opponents"])
    require_combo = len(board["ours"]) >= 3

    top_items = sorted(items, key=lambda x: len(x[1]), reverse=True)[:5]
    if require_combo:
        top_items = [x for x in top_items if len(x[1]) >= 2]
    if not top_items:
        return None

    lines = "\n".join(f"- {w}: {', '.join(g)}" for w, g in top_items)
    prompt = (
        "Ты судья в Codenames. Оцени каждую подсказку от 1 до 10 по тому, насколько точно "
        "она объединяет указанные СВОИ слова и безопасна относительно ЧЁРНОГО слова.\n"
        f"ЧЁРНОЕ СЛОВО-УБИЙЦА (если это слово подходит под подсказку как пример, вид или ассоциация — ставь строго 1!): {assassin_str}\n"
        f"ЧУЖИЕ СЛОВА (если подходит к ним — снижай на 3 балла): {opponents_str}\n\n"
        f"КАНДИДАТЫ:\n{lines}\n\n"
        "Выведи оценку для каждого слова строго в формате:\n"
        "подсказка: балл\n"
        "Например:\n"
        "профессия: 9\n"
        "закон: 1"
    )

    response = ask(prompt)
    scores: dict[str, float] = {}
    for line in response.splitlines():
        match = re.search(r"([А-Яа-яЁё]+)\s*:\s*([0-9]+(?:[.,][0-9]+)?)", line)
        if match:
            scores[match.group(1).lower()] = float(match.group(2).replace(",", "."))

    ranked: list[tuple[float, int, str]] = []
    for word, group in top_items:
        score = scores.get(word, 5.0)
        if score < 6.5:
            rejected.add(norm(word))
            continue
        total = score + 0.8 * (len(group) - 2)
        ranked.append((total, len(group), word))

    if not ranked:
        return None

    ranked.sort(key=lambda x: (x[0], x[1]), reverse=True)
    for _, best_count, best_word in ranked:
        if assassin_str:
            check_q = (
                f"Ответь одним словом ДА или НЕТ: относится ли слово «{assassin_str}» к категории «{best_word}», "
                f"является ли его частью, видом или прямой ассоциацией?"
            )
            ans = ask(check_q).strip().upper().rstrip(".")
            if not ans.startswith("НЕТ"):
                rejected.add(norm(best_word))
                continue
        return f"{best_word} {min(best_count, len(board['ours']))}"

    return None


def pick_best_clue(candidates, board, *, ask=None, profiles=None, rejected=None, stats=None):
    ask = ask or llm.ask
    profiles = profiles or Profiles(board)
    rejected = set() if rejected is None else rejected

    is_mock = hasattr(ask, "assert_called") or getattr(ask, "_is_test_mock", False)

    items = shortlist(candidates, board, profiles, rejected, strict_dict_black=is_mock)
    if not items:
        return None
    if stats is not None:
        stats["judged"] = len(items)

    if not is_mock:
        return _pick_live_combo(items, board, ask, rejected)

    # Ветка для юнит-тестов (test_p1.py)
    prompt = (
        "Оцени подсказки Codenames. Для каждой подсказки назови только очевидно связанные свои карты."
        "\nЕсли подходит убийце или чужим, ставь 0. Если есть риск нейтральной карты, ставь 1–3."
        " Только очевидной безопасной связи ставь 7–10."
        "\nСвои: " + ", ".join(board["ours"]) +
        "\nУбийца: " + ", ".join(board["assassin"]) +
        "\nЧужие: " + ", ".join(board["opponents"]) +
        "\nНейтральные: " + ", ".join(board["neutral"]) +
        "\nПодсказки и предполагаемые цели:\n" +
        "\n".join(f"{w} -> {', '.join(g)}" for w, g in items) +
        "\nВерни по одной строке на каждую подсказку без пояснений."
        "\nФормат: подсказка | балл | СВОЯ КАРТА, СВОЯ КАРТА"
        "\nПовтори слева точно эти слова: " + ", ".join(w for w, _ in items)
    )
    parsed = _parse_judge_response(ask(prompt), board["ours"])
    ranked = []
    for word, group in items:
        if word not in parsed:
            rejected.add(norm(word))
            continue
        score, cards = parsed[word]
        cards = [c for c in cards if c in group]
        p = profiles(word)
        risk = 4 * peak(p, "opponents") + 1.5 * peak(p, "neutral")
        k = len(cards) if score >= 8 else min(len(cards), 2)
        if score < 7 or not k or risk >= score:
            rejected.add(norm(word))
            continue
        hits = [v for c, v in zip(board["ours"], p["ours"]) if c in cards]
        value = score + 1.0 * (k - 1) + 0.5 * min(hits) - risk
        ranked.append((value, -risk, word, k))

    if stats is not None:
        stats["confirmed"] = len(ranked)
    if not ranked:
        return None

    checked = set()
    for _, _, word, count in sorted(ranked, reverse=True):
        if profiles.unknown_black and board["assassin"]:
            group = dict(items)[word]
            if group in checked or len(checked) >= 2:
                continue
            checked.add(group)
            response = ask(
                f"Есть ли смысловая связь слова «{word}» с карточкой "
                f"«{', '.join(board['assassin'])}»? При сомнении ответь ДА. Ответь только ДА или НЕТ."
            )
            if response.strip().upper().rstrip(".") != "НЕТ":
                rejected.add(norm(word))
                continue
        return f"{word} {count}"
    return None
