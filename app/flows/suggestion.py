from __future__ import annotations

from telegram import Update
from telegram.ext import ContextTypes, ConversationHandler, MessageHandler, filters

from app.keyboards import MAIN_MENU
from app.db import DB
from app.excel_store import ExcelStore
from app.utils import now_iso_utc

S_TEXT = 1

async def entry(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text("Напишите ваше предложение одним сообщением:")
    return S_TEXT

async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    db: DB = context.bot_data["db"]
    excel: ExcelStore = context.bot_data["excel"]

    user = update.effective_user
    if not user:
        return ConversationHandler.END
    u = await db.get_user(user.id)
    if not u:
        await update.message.reply_text("Сначала зарегистрируйтесь через /start.")
        return ConversationHandler.END

    text = (update.message.text or "").strip()
    if len(text) < 3:
        await update.message.reply_text("Слишком коротко. Попробуйте еще раз.")
        return S_TEXT

    await db.add_suggestion(user.id, text)
    await excel.write_suggestion(now_iso_utc(), u.full_name, text)

    await update.message.reply_text("Спасибо! Предложение сохранено.", reply_markup=MAIN_MENU)
    return ConversationHandler.END

def handler() -> ConversationHandler:
    return ConversationHandler(
        entry_points=[MessageHandler(filters.Regex("^Предложение компании$"), entry)],
        states={S_TEXT: [MessageHandler(filters.TEXT & ~filters.COMMAND, on_text)]},
        fallbacks=[],
        allow_reentry=True,
        name="suggestion",
    )
