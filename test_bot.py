from student.strategy import get_clue

def make_board(ours, opponents, neutral, assassin):
    return {
        "ours": ours,
        "opponents": opponents,
        "neutral": neutral,
        "assassin": assassin,
        "all": ours + opponents + neutral + assassin,
        "revealed": []
    }

boards = {
    "1. Обычная доска (Еда / Природа)": make_board(
        ours=["ЯБЛОКО", "ГРУША", "ПИРОГ", "ВОЛНА", "ПЕСОК", "БЕРЕГ", "МОЛОТОК", "ГВОЗДЬ"],
        opponents=["КОРОЛЬ", "ЗАМОК", "МЕЧ", "ЩИТ", "ЛОШАДЬ", "РЫЦАРЬ", "БАШНЯ", "ДРАКОН"],
        neutral=["ЧАСЫ", "ОКНО", "КНИГА", "СТУЛ", "БУМАГА", "ЛАМПА", "КЛЮЧ"],
        assassin=["ЯД"]  # Ловушка для ЯБЛОКА и ГРУШИ!
    ),
    "2. Сложная доска (Разнобой + опасный убийца)": make_board(
        ours=["СЦЕНА", "ЗАНАВЕС", "РОЛЬ", "ИГЛА", "НИТКА", "ТКАНЬ", "ПУГОВИЦА", "БИЛЕТ"],
        opponents=["ВРАЧ", "БОЛЬНИЦА", "УКОЛ", "ТАБЛЕТКА", "ГРАДУСНИК", "АПТЕКА", "ХАЛАТ", "КРОВЬ"],
        neutral=["СНЕГ", "ВЕТЕР", "ОБЛАКО", "ДОЖДЬ", "ГРОЗА", "ТУМАН", "МОРОЗ"],
        assassin=["ОПЕРАЦИЯ"]  # Опасно для ИГЛЫ/НИТКИ и ВРАЧА!
    ),
    "3. Эндшпиль (осталось всего 2 слова)": make_board(
        ours=["ШАХМАТЫ", "КОРОЛЕВА"],
        opponents=["ФУТБОЛ", "МЯЧ", "ВОРОТА"],
        neutral=["СТОЛ", "СТУЛ", "ЛАМПА"],
        assassin=["ПЕШКА"]  # Однокоренное/близкое к шахматам!
    )
}

if __name__ == "__main__":
    for name, board in boards.items():
        print(f"\n=== {name} ===")
        print("Наши слова:", ", ".join(board["ours"]))
        print("Чёрное слово:", ", ".join(board["assassin"]))
        try:
            clue = get_clue(board)
        except ValueError as exc:
            print(exc)
            continue
        print("Итог:", clue)
