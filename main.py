#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Точка входа: python main.py"""

import tkinter as tk

from game import MonopolyGame


def main():
    root = tk.Tk()
    MonopolyGame(root)
    root.mainloop()


if __name__ == "__main__":
    main()
