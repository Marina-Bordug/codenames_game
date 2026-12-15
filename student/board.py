from typing import TypedDict


class Board(TypedDict):
    """Доска капитана. Каждое поле — список слов так, как они написаны на карточках."""

    ours: list[str]  # Закрытые карточки своей команды.
    opponents: list[str]  # Закрытые карточки соперников.
    neutral: list[str]  # Закрытые нейтральные карточки.
    assassin: list[str]  # Закрытые чёрные карточки.
    all: list[str]  # Все надписи на доске, в том числе уже открытые.
