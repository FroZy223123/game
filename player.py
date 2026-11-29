# -*- coding: utf-8 -*-
"""Игрок."""

from config import START_MONEY


# ---------------------------------------------------------------------------
# Игрок
# ---------------------------------------------------------------------------
class Player:
    """Состояние одного игрока."""

    def __init__(self, name, color, is_bot=False):
        self.name = name
        self.color = color
        self.is_bot = is_bot
        self.money = START_MONEY
        self.position = 0
        self.properties = []      # список купленных клеток
        self.skip_turn = False    # пропустит ли следующий ход
        self.bankrupt = False
