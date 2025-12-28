from __future__ import annotations

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes, ConversationHandler, CommandHandler, MessageHandler, CallbackQueryHandler, filters

from app.config import BotConfig, list_cities, list_points_for_city, get_point
from app.keyboards import cities_kb, points_kb
from app.db import DB

SET_PREFIX = "setchat"
S_SET_CITY, S_SET_POINT = 1, 2

BC_TEXT = 10

def _is_admin(cfg: BotConfig, user_id: int) -> bool:
    return user_id in set(cfg.admin_ids)

async def set_report_chat_entry(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    cfg: BotConfig = context.bot_data["cfg"]
    user = update.effective_user
    if not user or not _is_admin(cfg, user.id):
        await update.message.reply_text("Недостаточно прав.")
        return ConversationHandler.END

    await update.message.reply_text("Привязка чата: выберите город", reply_markup=cities_kb(list_cities(cfg.points), SET_PREFIX))
    return S_SET_CITY

async def set_chat_city(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()
    cfg: BotConfig = context.bot_data["cfg"]
    city = q.data.split(":", 2)[2]
    context.user_data["set_city"] = city
    pts = list_points_for_city(cfg.points, city)
    await q.edit_message_text("Выберите точку:", reply_markup=points_kb(pts, SET_PREFIX))
    return S_SET_POINT

async def set_chat_point(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()

    cfg: BotConfig = context.bot_data["cfg"]
    db: DB = context.bot_data["db"]

    city = context.user_data["set_city"]
    point = q.data.split(":", 2)[2]
    _ = get_point(cfg.points, city, point)

    chat_id = update.effective_chat.id
    await db.set_report_chat(city, point, chat_id)

    await q.edit_message_text(f"Готово: чат привязан к {city} / {point}.")
    return ConversationHandler.END

async def broadcast_entry(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    cfg: BotConfig = context.bot_data["cfg"]
    user = update.effective_user
    if not user or not _is_admin(cfg, user.id):
        await update.message.reply_text("Недостаточно прав.")
        return ConversationHandler.END

    await update.message.reply_text("Отправьте текст рассылки или фото с подписью:")
    return BC_TEXT

async def broadcast_send(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    cfg: BotConfig = context.bot_data["cfg"]
    db: DB = context.bot_data["db"]

    user_ids = await db.all_user_ids()

    photo = None
    caption = None
    if update.message.photo:
        photo = update.message.photo[-1].file_id
        caption = (update.message.caption or "").strip() or " "
    text = (update.message.text or "").strip()

    for uid in user_ids:
        try:
            if photo:
                await context.bot.send_photo(chat_id=uid, photo=photo, caption=caption, parse_mode=ParseMode.HTML)
            else:
                await context.bot.send_message(chat_id=uid, text=text)
        except Exception:
            pass

    await update.message.reply_text(f"Рассылка отправлена: {len(user_ids)} получателей.")
    return ConversationHandler.END

def set_chat_handler() -> ConversationHandler:
    return ConversationHandler(
        entry_points=[CommandHandler("set_report_chat", set_report_chat_entry)],
        states={
            S_SET_CITY: [CallbackQueryHandler(set_chat_city, pattern=f"^{SET_PREFIX}:city:")],
            S_SET_POINT: [CallbackQueryHandler(set_chat_point, pattern=f"^{SET_PREFIX}:point:")],
        },
        fallbacks=[],
        allow_reentry=True,
        name="set_report_chat",
    )

def broadcast_handler() -> ConversationHandler:
    return ConversationHandler(
        entry_points=[CommandHandler("broadcast", broadcast_entry)],
        states={BC_TEXT: [MessageHandler((filters.TEXT | filters.PHOTO) & ~filters.COMMAND, broadcast_send)]},
        fallbacks=[],
        allow_reentry=True,
        name="broadcast",
    )
