"""Sparse theme counts and a per-turn board profile."""
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
import unicodedata


def norm(word):
    return unicodedata.normalize("NFC", word).replace("\u0301", "").lower().replace("ё", "е")


def train(text: str) -> dict[str, Counter[str]]:
    model = defaultdict(Counter)
    for line in text.splitlines():
        words = sorted(set(norm(line).split()))
        for hint in words:
            model[hint].update(words)
    return dict(model)


DATA = Path(__file__).with_name("слова_для_подсказок.txt")
_text = DATA.read_text(encoding="utf-8")
MODEL = train(_text)
DISPLAY = {norm(w): w for w in _text.lower().split()}
ORDER = {h: i for i, h in enumerate(MODEL)}
INDEX = defaultdict(set)
for hint, counts in MODEL.items():
    for token in counts:
        INDEX[token].add(hint)


@lru_cache(maxsize=4096)
def tokens(card):
    return tuple(norm(card).split())


def closest_match(hint: str, cards: list[str]) -> int:
    row = MODEL.get(norm(hint))
    if not row:
        return 0
    return max((row.get(t, 0) for card in cards for t in tokens(card)), default=0)


class Profiles:
    def __init__(self, board):
        self.groups = {g: [tokens(c) for c in board[g]]
                       for g in ("ours", "opponents", "neutral", "assassin")}
        self.unknown_black = any(len(c) != 1 or c[0] not in INDEX
                                 for c in self.groups["assassin"])
        self.cache = {}

    def related(self):
        hits = set()
        for card in self.groups["ours"]:
            for token in card:
                hits.update(INDEX.get(token, ()))
        return [DISPLAY[h] for h in sorted(hits, key=ORDER.get)]

    def __call__(self, word):
        key = norm(word)
        if key not in self.cache:
            row = MODEL.get(key, {})
            self.cache[key] = {
                group: tuple(max((row.get(t, 0) for t in card), default=0)
                             for card in cards)
                for group, cards in self.groups.items()
            }
        return self.cache[key]
