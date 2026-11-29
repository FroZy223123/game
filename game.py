# -*- coding: utf-8 -*-
"""Логика игры: ходы, события, кризис, сокровище, банкротство."""

import random
from tkinter import messagebox

from board import build_board
from config import (CRISIS_RENT_FACTOR, EVENTS, N_CELLS, PASS_START_BONUS,
                    PLAYER_COLORS, RENT_GROWTH_EVERY, RENT_GROWTH_STEP,
                    START_MONEY, TREASURE_BONUS)
from player import Player
from ui import GameUI


class MonopolyGame(GameUI):
    """Логика игры (интерфейс — в GameUI)."""

    def __init__(self, root):
        self.root = root
        self.token = 0            # «поколение» игры: отменяет отложенные вызовы
        self.root.title("Монополия")
        self.root.resizable(False, False)
        self._build_ui()
        self.new_game()

    # ------------------------------------------------------------------
    # Вспомогательные методы
    # ------------------------------------------------------------------
    def schedule(self, delay, func):
        """root.after, который игнорируется, если началась новая игра."""
        token = self.token

        def run():
            if token == self.token:
                func()
        self.root.after(delay, run)

    def rent_for(self, cell):
        """Текущая аренда клетки с учётом кризиса."""
        growth = 1 + RENT_GROWTH_STEP * ((self.round - 1) // RENT_GROWTH_EVERY)
        rent = cell.rent * growth
        if self.crisis_active:
            rent *= CRISIS_RENT_FACTOR
        return max(1, int(round(rent)))

    def can_buy(self, player):
        """Можно ли игроку купить клетку, на которой он стоит."""
        if self.game_over or player.bankrupt:
            return False
        cell = self.board[player.position]
        return cell.is_property and cell.owner is None and player.money >= cell.price

    # ------------------------------------------------------------------
    # Новая игра
    # ------------------------------------------------------------------
    def new_game(self):
        self.token += 1  # отменяем все отложенные вызовы прошлой игры
        self.players = [Player("Вы", PLAYER_COLORS[0]),
                        Player("Бот", PLAYER_COLORS[1], is_bot=True)]
        self.board = build_board()
        self.current = 0
        self.round = 1
        self.game_over = False
        self.winner = None
        self.last_dice = None
        self.phase = "busy"   # busy / wait_roll / wait_action / over

        # Финансовый кризис: один раз за игру, начинается в случайном круге 3–6
        self.crisis_active = False
        self.crisis_done = False
        self.crisis_round = random.randint(3, 6)

        # Сокровище: случайная клетка, кроме Старта (индекс 0)
        self.treasure_pos = random.randint(1, N_CELLS - 1)

        self.log_text.config(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.config(state="disabled")

        self.log("=== Новая игра! Стартовый капитал: %d$ ===" % START_MONEY, "final")
        self.log("На поле спрятано сокровище (★) — первый, кто на него попадёт, "
                 "получит +%d$." % TREASURE_BONUS, "treasure")
        self.log("—— Круг 1 ——", "round")

        self.update_ui()
        self.start_turn()

    # ------------------------------------------------------------------
    # Ход игрока
    # ------------------------------------------------------------------
    def start_turn(self):
        """Начало хода текущего игрока."""
        if self.game_over:
            return
        player = self.players[self.current]

        # Пропуск хода (дождь / тюрьма)
        if player.skip_turn:
            player.skip_turn = False
            self.log("Пропуск хода: %s" % player.name, "skip")
            self.phase = "busy"
            self.update_ui()
            self.schedule(900, self.end_turn)
            return

        if player.is_bot:
            self.phase = "busy"
            self.update_ui()
            self.schedule(900, self.bot_turn)   # небольшая задержка для наглядности
        else:
            self.phase = "wait_roll"
            self.update_ui()

    def end_turn(self):
        """Передача хода следующему игроку; учёт кругов и кризиса."""
        if self.game_over:
            return
        self.current = (self.current + 1) % len(self.players)
        if self.current == 0:
            # Все игроки сделали по ходу — закончился круг
            self.round += 1
            self.log("—— Круг %d ——" % self.round, "round")
            if (self.round - 1) % RENT_GROWTH_EVERY == 0:
                self.log("Аренда выросла на %d%% от базовой."
                         % int(RENT_GROWTH_STEP * 100 * ((self.round - 1) // RENT_GROWTH_EVERY)),
                         "round")
            self.update_crisis()
        self.start_turn()

    def update_crisis(self):
        """Кризис длится ровно один круг и случается один раз за игру."""
        if self.crisis_active:
            self.crisis_active = False
            self.crisis_done = True
            self.log("Кризис закончился: аренда снова в полном размере.", "crisis")
        elif not self.crisis_done and self.round >= self.crisis_round:
            self.crisis_active = True
            self.log("*** ФИНАНСОВЫЙ КРИЗИС! В течение этого круга аренда "
                     "снижена на 50%. ***", "crisis")

    # --- действия человека ---
    def on_roll(self):
        if self.game_over or self.phase != "wait_roll":
            return
        player = self.players[self.current]
        if player.is_bot:
            return
        self.phase = "busy"
        self.update_ui()
        self.play_move(player)
        if self.game_over:
            return
        if self.can_buy(player):
            self.phase = "wait_action"
            self.log("Можно купить «%s» за %d$ — или закончить ход."
                     % (self.board[player.position].name,
                        self.board[player.position].price))
            self.update_ui()
        else:
            self.schedule(800, self.end_turn)

    def on_buy(self):
        if self.game_over or self.phase != "wait_action":
            return
        player = self.players[self.current]
        if self.buy(player):
            self.phase = "busy"
            self.update_ui()
            self.schedule(600, self.end_turn)

    def on_end(self):
        if self.game_over or self.phase != "wait_action":
            return
        player = self.players[self.current]
        self.log("%s: отказ от покупки." % player.name)
        self.phase = "busy"
        self.update_ui()
        self.schedule(300, self.end_turn)

    # --- ход бота (единственная стратегия: есть деньги — покупаю) ---
    def bot_turn(self):
        if self.game_over:
            return
        bot = self.players[self.current]
        self.play_move(bot)
        if self.game_over:
            return
        if self.can_buy(bot):
            self.buy(bot)
        self.schedule(1000, self.end_turn)

    # ------------------------------------------------------------------
    # Перемещение и обработка клетки
    # ------------------------------------------------------------------
    def play_move(self, player):
        """Бросок кубика, перемещение, бонус за Старт, сокровище, клетка."""
        dice = random.randint(1, 6)
        self.last_dice = dice
        raw = player.position + dice
        player.position = raw % N_CELLS          # границы поля: замыкаем по кругу
        cell = self.board[player.position]
        self.log("%s: выпало %d → клетка «%s»." % (player.name, dice, cell.name))

        if raw >= N_CELLS:                        # прошли (или встали на) Старт
            self.change_money(player, PASS_START_BONUS, "проход через Старт")
        self.update_ui()

        # Сокровище находится только один раз
        if self.treasure_pos is not None and self.treasure_pos == player.position:
            self.treasure_pos = None
            self.log("%s нашёл(а) сокровище!" % player.name, "treasure")
            self.change_money(player, TREASURE_BONUS, "сокровище")
            self.update_ui()

        if not self.game_over:
            self.process_cell(player, cell)
        self.update_ui()

    def process_cell(self, player, cell):
        if cell.kind == "start":
            self.log("%s на клетке «СТАРТ»." % player.name)

        elif cell.kind == "rest":
            self.log("%s отдыхает — ничего не происходит." % player.name)

        elif cell.kind == "jail":
            player.skip_turn = True
            self.log("%s попал(а) в тюрьму: пропуск следующего хода!" % player.name,
                     "skip")

        elif cell.kind == "event":
            text, kind, value = random.choice(EVENTS)
            self.log("Событие: " + text, "event")
            if kind == "money":
                self.change_money(player, value, "событие")
            elif kind == "skip":
                player.skip_turn = True

        elif cell.is_property:
            if cell.owner is None:
                if player.money < cell.price:
                    self.log("%s: не хватает денег на «%s» (%d$)."
                             % (player.name, cell.name, cell.price))
            elif cell.owner is player:
                self.log("%s на своей клетке «%s»." % (player.name, cell.name))
            else:
                rent = self.rent_for(cell)
                note = " (кризис: скидка 50%)" if self.crisis_active else ""
                owner = cell.owner
                # Владелец получает не больше, чем есть у должника
                paid = max(0, min(rent, player.money))
                owner.money += paid
                self.log("%s платит аренду %d$ игроку %s за «%s»%s."
                         % (player.name, rent, owner.name, cell.name, note))
                self.change_money(player, -rent, "аренда")

    def change_money(self, player, amount, reason):
        """Изменение денег + проверка банкротства."""
        if self.game_over:
            return
        player.money += amount
        sign = "+" if amount >= 0 else "-"
        self.log("%s: %s%d$ (%s). Баланс: %d$"
                 % (player.name, sign, abs(amount), reason, player.money),
                 "plus" if amount >= 0 else "minus")
        if player.money < 0:
            self.declare_bankrupt(player)

    def buy(self, player):
        """Покупка клетки (защита от повторной покупки и нехватки денег)."""
        if not self.can_buy(player):
            return False
        cell = self.board[player.position]
        player.money -= cell.price
        cell.owner = player
        player.properties.append(cell)
        self.log("%s купил(а) «%s» за %d$. Баланс: %d$"
                 % (player.name, cell.name, cell.price, player.money), "buy")
        self.update_ui()
        return True

    # ------------------------------------------------------------------
    # Завершение игры
    # ------------------------------------------------------------------
    def declare_bankrupt(self, player):
        if self.game_over:
            return
        player.bankrupt = True
        self.log("%s — БАНКРОТ!" % player.name, "crisis")
        winner = [p for p in self.players if p is not player][0]
        self.finish_game(winner)

    def finish_game(self, winner):
        self.game_over = True
        self.winner = winner
        self.phase = "over"
        self.log("=== Игра окончена. Победитель: %s ===" % winner.name, "final")
        self.update_ui()
        self.schedule(300, self.show_result)

    def show_result(self):
        lines = []
        for p in self.players:
            extra = " (банкрот)" if p.bankrupt else ""
            lines.append("%s: %d$%s" % (p.name, p.money, extra))
        messagebox.showinfo(
            "Игра окончена",
            "Победитель: %s\n\nИтоговые деньги:\n%s\n\n"
            "Нажмите «Новая игра», чтобы сыграть снова."
            % (self.winner.name, "\n".join(lines)))
