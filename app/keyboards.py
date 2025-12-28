from __future__ import annotations

from typing import List
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup

MAIN_MENU = ReplyKeyboardMarkup(
    [
        ["Отчет об открытии", "Отчет о закрытии"],
        ["Вопрос-ответ", "Предложение компании"],
        ["Недельный отчет"],
    ],
    resize_keyboard=True,
)

def cities_kb(cities: List[str], prefix: str) -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(c, callback_data=f"{prefix}:city:{c}")] for c in cities]
    return InlineKeyboardMarkup(rows)

def points_kb(points: List[str], prefix: str) -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(p, callback_data=f"{prefix}:point:{p}")] for p in points]
    return InlineKeyboardMarkup(rows)

def qa_kb(questions: List[str], prefix: str) -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(q, callback_data=f"{prefix}:q:{i}")] for i, q in enumerate(questions)]
    return InlineKeyboardMarkup(rows)
