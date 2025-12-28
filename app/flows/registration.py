from __future__ import annotations

from telegram import Update
from telegram.ext import ContextTypes, ConversationHandler, CommandHandler, MessageHandler, filters

from app.keyboards import MAIN_MENU
from app.db import DB

REG_NAME = 1

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    db: DB = context.bot_data["db"]
    user = update.effective_user
    if not user:
        return ConversationHandler.END

    existing = await db.get_user(user.id)
    if existing:
        await update.message.reply_text("Главное меню:", reply_markup=MAIN_MENU)
        return ConversationHandler.END

    await update.message.reply_text("Введите фамилию и имя (например: Иванов Иван):")
    return REG_NAME

async def got_name(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    db: DB = context.bot_data["db"]
    user = update.effective_user
    if not user:
        return ConversationHandler.END

    text = (update.message.text or "").strip()
    parts = [p for p in text.split() if p]
    if len(parts) < 2:
        await update.message.reply_text("Нужно фамилия и имя, одним сообщением.")
        return REG_NAME

    last_name = parts[0]
    first_name = " ".join(parts[1:])
    await db.upsert_user(user.id, first_name=first_name, last_name=last_name)

    await update.message.reply_text("Готово. Главное меню:", reply_markup=MAIN_MENU)
    return ConversationHandler.END

def handler() -> ConversationHandler:
    return ConversationHandler(
        entry_points=[CommandHandler("start", start)],
        states={
            REG_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, got_name)],
        },
        fallbacks=[CommandHandler("start", start)],
        allow_reentry=True,
        name="registration",
    )
