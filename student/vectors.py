"""Модель учится по файлу «слова_для_подсказок.txt». Каждая строка — одна тема.

При запуске train считает, сколько раз два слова встретились в одной строке.
Число в MODEL[подсказка][карточка] показывает, сколько у слов общих тем.
Для пары, которая вместе не встречалась, счётчик Counter возвращает ноль.

Стратегия вызывает closest_match отдельно для своих карточек, для чужих
и нейтральных, а затем для чёрной. Она выбирает подсказку по этим трём оценкам.
"""

from collections import Counter
from pathlib import Path


def train(text: str) -> dict[str, Counter[str]]:
    """Собрать для каждой подсказки счётчик связанных с ней слов."""
    model: dict[str, Counter[str]] = {}
    for line in text.lower().splitlines():
        words = sorted(set(line.split()))
        card_words = {word.replace("ё", "е") for word in words}
        for hint in words:
            if hint not in model:
                model[hint] = Counter()
            model[hint].update(card_words)
    return model


DATA = Path(__file__).with_name("слова_для_подсказок.txt")
MODEL = train(DATA.read_text(encoding="utf-8"))


def closest_match(hint: str, cards: list[str]) -> int:
    """Вернуть число общих тем с самым близким словом на этих карточках."""
    counts = MODEL.get(hint.lower(), Counter())
    words = " ".join(cards).lower().replace("ё", "е").split()
    return max((counts[word] for word in words), default=0)
