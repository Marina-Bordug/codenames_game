"""Запустить игру и подключить к кнопке функцию стратегии из папки student."""

from student.strategy import get_clue
from support.browser import play

if __name__ == "__main__":
    play(get_clue)
