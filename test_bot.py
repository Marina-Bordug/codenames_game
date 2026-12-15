from support.llm import ask
from student.strategy import get_clue

# 1. Проверяем саму модель Qwen
print("Ответ модели:", ask("Напиши одно русское слово на тему космоса."))

# 2. Проверяем всю стратегию целиком на вымышленном поле
ours = ["ЛУНА", "РАКЕТА", "ЗВЕЗДА", "КОРАБЛЬ", "НОЧЬ", "СВЕТ", "ПЛАНЕТА", "МАРС"]
opponents = ["ЯБЛОКО", "СТОЛ", "КНИГА", "РЕКА", "ЛЕС", "ДОМ", "ОКНО", "ДВЕРЬ"]
neutral = ["КОТ", "СОБАКА", "ЧАСЫ", "СТУЛ", "МОРЕ", "ГОРА", "СНЕГ"]
assassin = ["ВЗРЫВ"]

fake_board = {
    "ours": ours,
    "opponents": opponents,
    "neutral": neutral,
    "assassin": assassin,
    "all": ours + opponents + neutral + assassin,
    "revealed": []
}

print("Итоговая подсказка бота:", get_clue(fake_board))
