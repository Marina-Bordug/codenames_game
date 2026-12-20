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


def shortlist(candidates, board, profiles, rejected):
    groups = {}
    canonical = {}
    for word, cards in candidates:
        if norm(word) in rejected or peak(profiles(word), "assassin"):
            continue
        word = canonical.setdefault(norm(word), word)
        group = tuple(c for c in board["ours"] if c in cards)
        if group:
            groups.setdefault(word, set()).add(group)

    def evidence(word, group):
        p = profiles(word)
        values = [v for c, v in zip(board["ours"], p["ours"]) if c in group]
        return (min(values) + .25 * sum(values) + .4 * (min(len(values), 3)-1)
                - 4 * peak(p, "opponents") - 1.5 * peak(p, "neutral"))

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


def pick_best_clue(candidates, board, *, ask=None, profiles=None, rejected=None, stats=None):
    ask = ask or llm.ask
    profiles = profiles or Profiles(board)
    rejected = set() if rejected is None else rejected
    items = shortlist(candidates, board, profiles, rejected)
    if not items:
        return None
    if stats is not None:
        stats["judged"] = len(items)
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
        "\nПовтори слева точно эти слова: " + ", ".join(w for w, _ in items))
    parsed = _parse_judge_response(ask(prompt), board["ours"])
    ranked = []
    for word, group in items:
        if word not in parsed:
            # A missing or malformed judgment cannot become a reserve approval.
            rejected.add(norm(word))
            continue
        score, cards = parsed[word]
        cards = [c for c in cards if c in group]
        p = profiles(word)
        risk = 4 * peak(p, "opponents") + 1.5 * peak(p, "neutral")
        k = min(len(cards), 3 if score >= 8 else 2)
        if score < 7 or not k or risk >= score:
            rejected.add(norm(word))
            continue
        hits = [v for c, v in zip(board["ours"], p["ours"]) if c in cards]
        value = score + .8 * (k-1) + .5 * min(hits) - risk
        ranked.append((value, -risk, word, k))
    if stats is not None:
        stats["confirmed"] = len(ranked)
    if not ranked:
        return None
    checked = set()
    for _, _, word, count in sorted(ranked, reverse=True):
        if profiles.unknown_black:
            # If the leader is unsafe, try a different set of targets once.
            group = dict(items)[word]
            if group in checked or len(checked) >= 2:
                continue
            checked.add(group)
            response = ask(f"Есть ли смысловая связь слова «{word}» с карточкой "
                           f"«{', '.join(board['assassin'])}»? При сомнении ответь ДА. Ответь только ДА или НЕТ.")
            if response.strip().upper().rstrip(".") != "НЕТ":
                rejected.add(norm(word))
                continue
        return f"{word} {count}"
    return None
