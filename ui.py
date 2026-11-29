# -*- coding: utf-8 -*-
"""Интерфейс tkinter: построение окна, обновление виджетов, отрисовка поля."""

import tkinter as tk

from board import grid_pos
from config import (BOARD_SIZE, CELL, KIND_COLORS, PASS_START_BONUS)


class GameUI:
    """Миксин с интерфейсом. Логику игры см. в game.py."""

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

    def log(self, text, tag=None):
        """Добавляет строку в журнал."""
        self.log_text.config(state="normal")
        if tag:
            self.log_text.insert("end", text + "\n", tag)
        else:
            self.log_text.insert("end", text + "\n")
        self.log_text.see("end")
        self.log_text.config(state="disabled")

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
