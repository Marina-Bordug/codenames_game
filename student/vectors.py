# """Модель учится по файлу «слова_для_подсказок.txt». Каждая строка — одна тема.
#
# При запуске train считает, сколько раз два слова встретились в одной строке.
# Число в MODEL[подсказка][карточка] показывает, сколько у слов общих тем.
# Для пары, которая вместе не встречалась, счётчик Counter возвращает ноль.
#
# Стратегия вызывает closest_match отдельно для своих карточек, для чужих
# и нейтральных, а затем для чёрной. Она выбирает подсказку по этим трём оценкам.
# """
#
# from collections import Counter
# from pathlib import Path
#
#
# def train(text: str) -> dict[str, Counter[str]]:
#     """Собрать для каждой подсказки счётчик связанных с ней слов."""
#     model: dict[str, Counter[str]] = {}
#     for line in text.lower().splitlines():
#         words = sorted(set(line.split()))
#         card_words = {word.replace("ё", "е") for word in words}
#         for hint in words:
#             if hint not in model:
#                 model[hint] = Counter()
#             model[hint].update(card_words)
#     return model
#
#
# DATA = Path(__file__).with_name("слова_для_подсказок.txt")
# MODEL = train(DATA.read_text(encoding="utf-8"))
#
#
# def closest_match(hint: str, cards: list[str]) -> int:
#     """Вернуть число общих тем с самым близким словом на этих карточках."""
#     counts = MODEL.get(hint.lower(), Counter())
#     words = " ".join(cards).lower().replace("ё", "е").split()
#     return max((counts[word] for word in words), default=0)





"""Модель учится по файлу «слова_для_подсказок.txt». Каждая строка — одна тема.

При запуске train считает, сколько раз два слова встретились в одной строке.
MODEL[подсказка][карточка] — число общих тем (прямая связь, как и раньше).

Что добавлено поверх исходной версии:
  * все слова приводятся к начальной форме и к «е» вместо «ё» — и в файле, и в запросах,
    поэтому «лёд» / «лед» / «льда» и «ЯБЛОКИ» / «яблоко» теперь одно и то же слово;
  * similarity() даёт плавную оценку 0..1: прямая связь + «косвенная»
    (у слов совпадают соседи по темам), так что связь находится и без общей строки;
  * is_known() сообщает, есть ли слово в модели: нулевая оценка у незнакомого слова
    означает «не знаю», а не «безопасно».
"""

from collections import Counter
from functools import lru_cache
from math import log, sqrt
from pathlib import Path

from .russian import morph, russian_words


@lru_cache(maxsize=None)
def lemma(word: str) -> str:
    """Начальная форма без «ё». Для неоднозначных слов предпочитаем существительное."""
    word = word.lower().replace("ё", "е")
    parses = morph.parse(word)
    best = next((p for p in parses if "NOUN" in p.tag), parses[0])
    return best.normal_form.replace("ё", "е")


def _tokens(text: str) -> list[str]:
    return [lemma(word) for word in russian_words(text)]


def train(text: str) -> dict[str, Counter[str]]:
    """Собрать для каждой подсказки счётчик связанных с ней слов (сама подсказка не считается)."""
    model: dict[str, Counter[str]] = {}
    for line in text.splitlines():
        words = sorted(set(_tokens(line)))
        for hint in words:
            model.setdefault(hint, Counter()).update(w for w in words if w != hint)
    return model


def _build_ppmi(model: dict[str, Counter[str]]) -> dict[str, dict[str, float]]:
    """Положительный PMI по соседям каждого слова, нормированный до длины 1.

    PMI подчёркивает редкие, но «настоящие» связи и приглушает слова-хабы
    (стол, язык, стена), которые встречаются в разных темах.
    """
    marginal = {word: sum(counter.values()) for word, counter in model.items()}
    total = sum(marginal.values()) or 1
    rows: dict[str, dict[str, float]] = {}
    for word, counter in model.items():
        row = {}
        for other, n in counter.items():
            pmi = log(n * total / (marginal[word] * marginal[other]))
            if pmi > 0:
                row[other] = pmi
        length = sqrt(sum(x * x for x in row.values())) or 1.0
        rows[word] = {other: x / length for other, x in row.items()}
    return rows


DATA = Path(__file__).with_name("слова_для_подсказок.txt")
MODEL = train(DATA.read_text(encoding="utf-8"))
_PPMI = _build_ppmi(MODEL)

DIRECT_DECAY = 0.5   # одна общая тема даёт 0.5, две — 0.75, три — 0.875 ...
INDIRECT_WEIGHT = 0.5


def is_known(word: str) -> bool:
    """Есть ли слово в модели. Для незнакомых слов все оценки равны нулю."""
    return lemma(word) in MODEL


def _cosine(a: str, b: str) -> float:
    row_a, row_b = _PPMI.get(a), _PPMI.get(b)
    if not row_a or not row_b:
        return 0.0
    if len(row_a) > len(row_b):
        row_a, row_b = row_b, row_a
    return sum(x * row_b.get(w, 0.0) for w, x in row_a.items())


@lru_cache(maxsize=100_000)
def _word_similarity(hint: str, card: str) -> float:
    if hint == card:
        return 1.0
    shared = MODEL.get(hint, {}).get(card, 0)
    direct = 1.0 - DIRECT_DECAY ** shared
    return min(1.0, direct + INDIRECT_WEIGHT * _cosine(hint, card))


def similarity(hint: str, card: str) -> float:
    """Связь подсказки с одной карточкой, 0..1. У карточки из нескольких слов берём лучшее слово."""
    h = lemma(hint)
    return max((_word_similarity(h, lemma(w)) for w in russian_words(card)), default=0.0)


def card_similarities(hint: str, cards: list[str]) -> list[float]:
    """Оценка связи для каждой карточки отдельно, в том же порядке, что и cards."""
    return [similarity(hint, card) for card in cards]


def closest_similarity(hint: str, cards: list[str]) -> float:
    """Самая сильная плавная связь подсказки с любой из карточек (0..1)."""
    return max(card_similarities(hint, cards), default=0.0)


def closest_match(hint: str, cards: list[str]) -> int:
    """Число общих тем с самым близким словом на этих карточках (прямая связь).

    Контракт прежний, поэтому strategy.py менять не нужно. Но теперь слова
    сравниваются по начальной форме: «лёд», «лед» и «льда» дают один результат.
    """
    counts = MODEL.get(lemma(hint), {})
    return max(
        (counts.get(lemma(word), 0) for card in cards for word in russian_words(card)),
        default=0,
    )