import random


STARTING_BALANCE = 10_000
MAX_BET = 1_000_000
SLOT_SYMBOLS = ("🍋", "🍒", "🍇", "🔔", "⭐", "🍀")


def play_slots():
    """Разыграть три символа и вернуть множитель выигрыша."""
    symbols = [random.choice(SLOT_SYMBOLS) for _ in range(3)]
    if symbols[0] == symbols[1] and symbols[1] == symbols[2]:
        multiplier = 5 if symbols[0] == "⭐" else 4
        result_code = "round_win"
    elif (
        symbols[0] == symbols[1]
        or symbols[0] == symbols[2]
        or symbols[1] == symbols[2]
    ):
        multiplier = 1
        result_code = "round_near"
    else:
        multiplier = 0
        result_code = "round_loss"
    return {
        "detail": " ".join(symbols),
        "multiplier": multiplier,
        "result_code": result_code,
    }


def play_dice(choice):
    """Бросить кубик и проверить выбор low или high."""
    if choice not in {"low", "high"}:
        raise ValueError("choice must be 'low' or 'high'")

    roll = random.randint(1, 6)
    if choice == "low":
        won = roll <= 3
    else:
        won = roll >= 4

    if won:
        multiplier = 2
        result_code = "dice_win"
    else:
        multiplier = 0
        result_code = "dice_loss"

    return {
        "detail": str(roll),
        "multiplier": multiplier,
        "result_code": result_code,
    }
