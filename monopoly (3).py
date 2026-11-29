#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Монополия (упрощённая) — человек против бота.
Запуск: python monopoly.py

Используется только стандартная библиотека (tkinter, random), поэтому
игра работает везде, где установлен tkinter. Pillow/pygame не нужны.
Фишки рисуются цветными кружками (без эмодзи), чтобы не было сбоев
отрисовки на разных платформах.
"""

import random
import tkinter as tk
from tkinter import messagebox

# ---------------------------------------------------------------------------
# Константы игры
# ---------------------------------------------------------------------------
BOARD_SIZE = 7            # сетка 7x7
N_CELLS = 24              # клеток по периметру: 7 + 6 + 6 + 5
CELL = 88                 # размер клетки в пикселях
START_MONEY = 1500        # стартовый капитал
PASS_START_BONUS = 200    # бонус за проход через «Старт»
TREASURE_BONUS = 500      # награда за сокровище
CONTRACT_REFUSE_CHANCE = 0.2  # шанс, что в контракте на покупку откажут
CRISIS_RENT_FACTOR = 0.5  # аренда во время кризиса
RENT_GROWTH_EVERY = 6     # каждые N кругов аренда растёт (чтобы игра не тянулась вечно)
RENT_GROWTH_STEP = 0.25   # на +25% от базовой

PLAYER_COLORS = ["#e03131", "#1c7ed6"]  # красный — «Вы», синий — «Бот»

# Фон клеток по типам
KIND_COLORS = {
    "start": "#b7e4c7",
    "jail": "#cfcfcf",
    "rest": "#bde0fe",
    "event": "#ffe8a3",
    "property": "#fdfdf5",
}

# Случайные события: (текст, тип, значение)
EVENTS = [
    ("Выиграли в лотерею: +500$", "money", 500),
    ("Сломали телефон: -200$", "money", -200),
    ("Получили премию: +300$", "money", 300),
    ("Попали под дождь: пропуск следующего хода", "skip", 0),
    ("Нашли кошелёк: +150$", "money", 150),
    ("Штраф за парковку: -100$", "money", -100),
    ("Удачная инвестиция: +400$", "money", 400),
    ("Ремонт квартиры: -300$", "money", -300),
]


# ---------------------------------------------------------------------------
# Клетка поля
# ---------------------------------------------------------------------------
class Cell:
    """Одна клетка поля: Старт, Недвижимость, Событие, Тюрьма или Отдых."""

    def __init__(self, index, kind, name, price=0, rent=0, color=None):
        self.index = index
        self.kind = kind          # start / property / event / jail / rest
        self.name = name
        self.price = price
        self.rent = rent
        self.color = color        # цвет группы (только для недвижимости)
        self.owner = None         # владелец (Player или None)

    @property
    def is_property(self):
        return self.kind == "property"


def build_board():
    """Создаёт список из 24 клеток."""
    special = {
        0: ("start", "СТАРТ"),
        3: ("event", "Событие"),
        6: ("jail", "Тюрьма"),
        9: ("event", "Событие"),
        12: ("rest", "Отдых"),
        15: ("event", "Событие"),
        21: ("event", "Событие"),
    }
    # индекс: (название, цена, аренда, цвет группы)
    props = {
        1: ("Ул. Липовая", 60, 54, "#8B5A2B"),
        2: ("Ул. Кленовая", 70, 63, "#8B5A2B"),
        4: ("Пр. Мира", 100, 90, "#5BC0EB"),
        5: ("Пр. Победы", 110, 99, "#5BC0EB"),
        7: ("Наб. Речная", 140, 126, "#E07BB5"),
        8: ("Наб. Морская", 150, 135, "#E07BB5"),
        10: ("Ул. Театральная", 180, 162, "#F28C28"),
        11: ("Ул. Музейная", 190, 171, "#F28C28"),
        13: ("Пл. Красная", 220, 198, "#D64545"),
        14: ("Пл. Ратушная", 230, 207, "#D64545"),
        16: ("Ул. Торговая", 260, 234, "#F2C94C"),
        17: ("Ул. Банковская", 270, 243, "#F2C94C"),
        18: ("Парк Горького", 300, 270, "#3FA34D"),
        19: ("Парк Победы", 310, 279, "#3FA34D"),
        20: ("Парк Сказок", 320, 288, "#3FA34D"),
        22: ("Бизнес-центр", 380, 342, "#2F4B9B"),
        23: ("Башня Люкс", 400, 360, "#2F4B9B"),
    }
    cells = []
    for i in range(N_CELLS):
        if i in special:
            kind, name = special[i]
            cells.append(Cell(i, kind, name))
        else:
            name, price, rent, color = props[i]
            cells.append(Cell(i, "property", name, price, rent, color))
    return cells


def grid_pos(i):
    """Индекс клетки -> (строка, столбец) на сетке 7x7 (движение против часовой)."""
    if i <= 6:                 # нижний ряд, справа налево
        return 6, 6 - i
    if i <= 12:                # левый столбец, снизу вверх
        return 6 - (i - 6), 0
    if i <= 18:                # верхний ряд, слева направо
        return 0, i - 12
    return i - 18, 6           # правый столбец, сверху вниз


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


# ---------------------------------------------------------------------------
# Игра
# ---------------------------------------------------------------------------
class MonopolyGame:
    """Логика игры и интерфейс tkinter."""

    def __init__(self, root):
        self.root = root
        self.token = 0            # «поколение» игры: отменяет отложенные вызовы
        self.root.title("Монополия")
        self.root.resizable(False, False)
        self._build_ui()
        self.new_game()

    # ------------------------------------------------------------------
    # Построение интерфейса
    # ------------------------------------------------------------------
    def _build_ui(self):
        main = tk.Frame(self.root, padx=8, pady=8)
        main.pack()

        # Левая часть — поле
        self.canvas = tk.Canvas(
            main, width=BOARD_SIZE * CELL, height=BOARD_SIZE * CELL,
            bg="white", highlightthickness=1, highlightbackground="#444")
        self.canvas.grid(row=0, column=0, sticky="n")

        # Правая часть — управление
        right = tk.Frame(main, padx=12)
        right.grid(row=0, column=1, sticky="n")

        self.turn_label = tk.Label(right, text="", font=("Arial", 13, "bold"))
        self.turn_label.pack(anchor="w")
        self.crisis_label = tk.Label(right, text="", font=("Arial", 10, "bold"),
                                     fg="#c92a2a")
        self.crisis_label.pack(anchor="w")

        btns = tk.Frame(right)
        btns.pack(fill="x", pady=6)
        self.roll_btn = tk.Button(btns, text="Бросить кубик", width=18,
                                  command=self.on_roll)
        self.buy_btn = tk.Button(btns, text="Купить недвижимость", width=18,
                                 command=self.on_buy)
        self.end_btn = tk.Button(btns, text="Закончить ход", width=18,
                                 command=self.on_end)
        self.new_btn = tk.Button(btns, text="Новая игра", width=18,
                                 command=self.new_game)
        self.roll_btn.grid(row=0, column=0, padx=2, pady=2)
        self.buy_btn.grid(row=0, column=1, padx=2, pady=2)
        self.end_btn.grid(row=1, column=0, padx=2, pady=2)
        self.new_btn.grid(row=1, column=1, padx=2, pady=2)

        # Статус игроков
        self.status = []
        for _ in range(2):
            frame = tk.Frame(right, bd=2, relief="groove", padx=6, pady=4)
            frame.pack(fill="x", pady=3)
            name_l = tk.Label(frame, font=("Arial", 11, "bold"), anchor="w")
            money_l = tk.Label(frame, font=("Arial", 10), anchor="w")
            props_l = tk.Label(frame, font=("Arial", 9), anchor="w",
                               justify="left", wraplength=390)
            state_l = tk.Label(frame, font=("Arial", 9, "bold"), anchor="w",
                               fg="#c92a2a")
            for w in (name_l, money_l, props_l, state_l):
                w.pack(fill="x")
            self.status.append({"frame": frame, "name": name_l, "money": money_l,
                                "props": props_l, "state": state_l})

        # Журнал событий
        tk.Label(right, text="Журнал событий", font=("Arial", 10, "bold"),
                 anchor="w").pack(fill="x", pady=(6, 0))
        log_frame = tk.Frame(right)
        log_frame.pack(fill="both", expand=True)
        scroll = tk.Scrollbar(log_frame)
        scroll.pack(side="right", fill="y")
        self.log_text = tk.Text(log_frame, width=52, height=15, wrap="word",
                                font=("Arial", 9), state="disabled",
                                yscrollcommand=scroll.set)
        self.log_text.pack(side="left", fill="both", expand=True)
        scroll.config(command=self.log_text.yview)

        # Цветовые теги журнала
        self.log_text.tag_config("plus", foreground="#2b8a3e")
        self.log_text.tag_config("minus", foreground="#c92a2a")
        self.log_text.tag_config("crisis", foreground="#c92a2a",
                                 font=("Arial", 9, "bold"))
        self.log_text.tag_config("treasure", foreground="#b8860b",
                                 font=("Arial", 9, "bold"))
        self.log_text.tag_config("round", foreground="#868e96")
        self.log_text.tag_config("event", foreground="#862e9c")
        self.log_text.tag_config("buy", foreground="#1864ab")
        self.log_text.tag_config("skip", foreground="#8d5524")
        self.log_text.tag_config("final", font=("Arial", 10, "bold"))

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

    def log(self, text, tag=None):
        """Добавляет строку в журнал."""
        self.log_text.config(state="normal")
        if tag:
            self.log_text.insert("end", text + "\n", tag)
        else:
            self.log_text.insert("end", text + "\n")
        self.log_text.see("end")
        self.log_text.config(state="disabled")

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
        """Попытка покупки клетки (защита от повторной покупки и нехватки денег).

        Возвращает True, если действие выполнено (куплено или отказано в
        контракте) — после этого ход заканчивается. False — покупка невозможна.
        """
        if not self.can_buy(player):
            return False
        cell = self.board[player.position]
        # Случайный отказ в контракте: деньги не списываются, клетка остаётся свободной
        if random.random() < CONTRACT_REFUSE_CHANCE:
            self.log("%s: в контракте на «%s» отказано! Сделка не состоялась."
                     % (player.name, cell.name), "minus")
            self.update_ui()
            return True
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

    # ------------------------------------------------------------------
    # Обновление интерфейса
    # ------------------------------------------------------------------
    def update_ui(self):
        cur = self.players[self.current]
        if self.game_over:
            self.turn_label.config(text="Игра окончена", fg="#333")
        else:
            self.turn_label.config(text="Круг %d · Ходит: %s" % (self.round, cur.name),
                                   fg=cur.color)
        self.crisis_label.config(
            text="ФИНАНСОВЫЙ КРИЗИС: аренда −50%" if self.crisis_active else "")

        for i, pl in enumerate(self.players):
            w = self.status[i]
            active = (i == self.current and not self.game_over)
            bg = "#fff3b0" if active else "#f2f2f2"
            w["frame"].config(bg=bg, relief="solid" if active else "groove")
            title = "● %s%s" % (pl.name, "  ← ходит" if active else "")
            w["name"].config(text=title, fg=pl.color, bg=bg)
            w["money"].config(text="Деньги: %d$" % pl.money, bg=bg)
            names = ", ".join(c.name for c in pl.properties) or "нет"
            w["props"].config(text="Объекты (%d): %s" % (len(pl.properties), names),
                              bg=bg)
            state = []
            if pl.bankrupt:
                state.append("БАНКРОТ")
            if pl.skip_turn:
                state.append("пропустит следующий ход")
            w["state"].config(text="; ".join(state), bg=bg)

        human = self.players[0]
        self.roll_btn.config(
            state="normal" if (self.phase == "wait_roll" and not self.game_over)
            else "disabled")
        self.buy_btn.config(
            state="normal" if (self.phase == "wait_action" and self.can_buy(human))
            else "disabled")
        self.end_btn.config(
            state="normal" if (self.phase == "wait_action" and not self.game_over)
            else "disabled")
        self.redraw()

    # ------------------------------------------------------------------
    # Отрисовка поля
    # ------------------------------------------------------------------
    def redraw(self):
        c = self.canvas
        c.delete("all")

        # Центр поля
        c.create_rectangle(CELL, CELL, (BOARD_SIZE - 1) * CELL,
                           (BOARD_SIZE - 1) * CELL, fill="#e8f1e4", outline="")
        mid = BOARD_SIZE * CELL / 2
        c.create_text(mid, mid - 150, text="МОНОПОЛИЯ", font=("Arial", 26, "bold"),
                      fill="#2b8a3e")
        c.create_text(mid, mid - 105, text="Круг %d" % self.round,
                      font=("Arial", 13), fill="#495057")
        # Кубик
        c.create_rectangle(mid - 36, mid - 70, mid + 36, mid + 2, fill="white",
                           outline="#333", width=2)
        c.create_text(mid, mid - 34,
                      text=str(self.last_dice) if self.last_dice else "–",
                      font=("Arial", 34, "bold"), fill="#222")
        if self.crisis_active:
            c.create_text(mid, mid + 50, text="ФИНАНСОВЫЙ КРИЗИС\nаренда −50%",
                          font=("Arial", 13, "bold"), fill="#c92a2a",
                          justify="center")
        if self.treasure_pos is not None:
            t = self.board[self.treasure_pos].name
            c.create_text(mid, mid + 110, text="★ Сокровище: «%s»" % t,
                          font=("Arial", 10), fill="#b8860b", width=300,
                          justify="center")
        else:
            c.create_text(mid, mid + 110, text="Сокровище уже найдено",
                          font=("Arial", 10), fill="#868e96")

        subtitles = {"start": "+%d$ за круг" % PASS_START_BONUS,
                     "jail": "пропуск хода", "rest": "отдых", "event": "?"}

        for cell in self.board:
            row, col = grid_pos(cell.index)
            x, y = col * CELL, row * CELL
            owner = cell.owner
            c.create_rectangle(x + 2, y + 2, x + CELL - 2, y + CELL - 2,
                               fill=KIND_COLORS[cell.kind],
                               outline=owner.color if owner else "#555",
                               width=4 if owner else 1)
            if cell.is_property:
                # Цветная полоса группы, название, цена, аренда
                c.create_rectangle(x + 6, y + 6, x + CELL - 6, y + 20,
                                   fill=cell.color, outline="#333")
                c.create_text(x + CELL / 2, y + 33, text=cell.name,
                              font=("Arial", 8, "bold"), width=CELL - 14,
                              justify="center")
                rent_txt = "аренда %d$" % self.rent_for(cell)
                c.create_text(x + CELL / 2, y + 54,
                              text="%d$\n%s" % (cell.price, rent_txt),
                              font=("Arial", 8),
                              fill="#c92a2a" if self.crisis_active else "#333",
                              justify="center")
            else:
                c.create_text(x + CELL / 2, y + 30, text=cell.name,
                              font=("Arial", 10, "bold"), width=CELL - 10,
                              justify="center")
                c.create_text(x + CELL / 2, y + 52, text=subtitles[cell.kind],
                              font=("Arial", 8), fill="#444", justify="center")

            # Сокровище
            if self.treasure_pos == cell.index:
                c.create_oval(x + CELL - 26, y + 6, x + CELL - 6, y + 26,
                              fill="#ffd43b", outline="#b8860b", width=2)
                c.create_text(x + CELL - 16, y + 16, text="★",
                              font=("Arial", 10, "bold"), fill="#7a5c00")

        # Фишки игроков (поверх клеток)
        for i, pl in enumerate(self.players):
            row, col = grid_pos(pl.position)
            x, y = col * CELL, row * CELL
            cx = x + CELL / 2 + (-14 if i == 0 else 14)
            cy = y + CELL - 14
            if i == self.current and not self.game_over:
                # Подсветка текущего игрока
                c.create_oval(cx - 11, cy - 11, cx + 11, cy + 11,
                              outline="#ffb703", width=3)
            c.create_oval(cx - 7, cy - 7, cx + 7, cy + 7, fill=pl.color,
                          outline="#222", width=1)


# ---------------------------------------------------------------------------
def main():
    root = tk.Tk()
    MonopolyGame(root)
    root.mainloop()


if __name__ == "__main__":
    main()
