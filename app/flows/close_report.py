from __future__ import annotations

import datetime as dt
from zoneinfo import ZoneInfo

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes, ConversationHandler, MessageHandler, CallbackQueryHandler, filters

from app.config import BotConfig, list_cities, list_points_for_city, get_point
from app.keyboards import cities_kb, points_kb, MAIN_MENU
from app.db import DB
from app.utils import parse_date, fmt_date, parse_float, parse_int, now_local_iso, now_iso_utc, make_caption_close
from app.excel_store import ExcelStore

S_CITY, S_POINT, S_DATE, S_CASH, S_PHOTO, S_REVENUE, S_CONV, S_YDS_C, S_YDS_S = range(9)
PREFIX = "close"

async def entry(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    cfg: BotConfig = context.bot_data["cfg"]
    db: DB = context.bot_data["db"]
    user = update.effective_user
    if not user:
        return ConversationHandler.END
    if not await db.get_user(user.id):
        await update.message.reply_text("Сначала зарегистрируйтесь через /start.")
        return ConversationHandler.END

    await update.message.reply_text("Выберите город:", reply_markup=cities_kb(list_cities(cfg.points), PREFIX))
    return S_CITY

async def on_city(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()

    cfg: BotConfig = context.bot_data["cfg"]
    city = q.data.split(":", 2)[2]
    context.user_data["close_city"] = city

    pts = list_points_for_city(cfg.points, city)
    await q.edit_message_text("Выберите торговую точку:", reply_markup=points_kb(pts, PREFIX))
    return S_POINT

async def on_point(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()

    point = q.data.split(":", 2)[2]
    context.user_data["close_point"] = point

    context.user_data["close_date"] = dt.date.today()
    cfg: BotConfig = context.bot_data["cfg"]
    city = context.user_data["close_city"]
    p = get_point(cfg.points, city, point)

    await q.edit_message_text("Введите дату (ДД.ММ.ГГГГ) или «сегодня»:")
    context.user_data["close_tz"] = p.timezone
    return S_DATE

async def on_date(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    tz = context.user_data["close_tz"]
    try:
        d = parse_date(update.message.text or "", tz=tz)
    except Exception:
        await update.message.reply_text("Не понял дату. Формат: 15.12.2025")
        return S_DATE

    context.user_data["close_date"] = fmt_date(d)
    await update.message.reply_text("Введите остаток наличных на закрытие смены (число):")
    return S_CASH

async def on_cash(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    try:
        cash = parse_float(update.message.text or "")
    except Exception:
        await update.message.reply_text("Нужно число.")
        return S_CASH

    context.user_data["close_cash"] = cash
    await update.message.reply_text("Загрузите фото острова (как фото):")
    return S_PHOTO

async def on_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Принимаем фото как Photo или как документ-картинку."""
    file_id = None
    if update.message.photo:
        file_id = update.message.photo[-1].file_id
    elif update.message.document and (update.message.document.mime_type or "").startswith("image/"):
        file_id = update.message.document.file_id

    if not file_id:
        await update.message.reply_text("Не вижу фото. Пришлите фото/скрин еще раз.")
        return S_PHOTO

    context.user_data["close_photo"] = file_id
    await update.message.reply_text("Введите выручку (число):")
    return S_REVENUE

async def on_revenue(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    try:
        revenue = parse_float(update.message.text or "")
    except Exception:
        await update.message.reply_text("Нужно число.")
        return S_REVENUE
    context.user_data["close_revenue"] = revenue
    await update.message.reply_text("Введите значение конверсии (число):")
    return S_CONV

async def on_conv(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    try:
        conv = parse_float(update.message.text or "")
    except Exception:
        await update.message.reply_text("Нужно число.")
        return S_CONV
    context.user_data["close_conv"] = conv
    await update.message.reply_text("Введите количество привлеченных клиентов в ЮДС (целое):")
    return S_YDS_C

async def on_yds_clients(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    try:
        v = parse_int(update.message.text or "")
    except Exception:
        await update.message.reply_text("Нужно целое число.")
        return S_YDS_C
    context.user_data["close_yds_clients"] = v
    await update.message.reply_text("Введите количество продаж ЮДС (целое):")
    return S_YDS_S

async def on_yds_sales(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    cfg: BotConfig = context.bot_data["cfg"]
    db: DB = context.bot_data["db"]
    excel: ExcelStore = context.bot_data["excel"]

    user = update.effective_user
    if not user:
        return ConversationHandler.END
    u = await db.get_user(user.id)
    if not u:
        await update.message.reply_text("Сначала /start.")
        return ConversationHandler.END

    try:
        yds_sales = parse_int(update.message.text or "")
    except Exception:
        await update.message.reply_text("Нужно целое число.")
        return S_YDS_S

    city = context.user_data["close_city"]
    point = context.user_data["close_point"]
    report_date = context.user_data["close_date"]

    p = get_point(cfg.points, city, point)

    cash_close = float(context.user_data["close_cash"])
    file_id = str(context.user_data["close_photo"])
    revenue = float(context.user_data["close_revenue"])
    conv = float(context.user_data["close_conv"])
    yds_clients = int(context.user_data["close_yds_clients"])

    sent_at_local = now_local_iso(p.timezone)
    sent_at_utc = now_iso_utc()

    try:
        await db.add_close_report(user.id, city, point, report_date, cash_close, file_id, revenue, conv, yds_clients, yds_sales, sent_at_utc)
    except Exception:
        await update.message.reply_text("Не удалось сохранить отчет в базу. Сообщите администратору.")
        return ConversationHandler.END

    try:
        await excel.write_close(p.group, city, point, u.full_name, report_date, cash_close, revenue, conv, yds_clients, yds_sales, sent_at_local, file_id)
    except Exception:
        pass

    if cfg.google_service_account_json and cfg.google_sheet_id and "gs" in context.bot_data:
        gs = context.bot_data["gs"]
        try:
            await gs.append_row("Archive_Group1" if p.group == 1 else "Archive_Group2",
                ["CLOSE", city, point, report_date, u.full_name, "", cash_close, revenue, conv, yds_clients, yds_sales, sent_at_local, file_id]
            )
        except Exception:
            pass

    chat_id = await db.get_report_chat(city, point)
    if chat_id:
        caption = make_caption_close(city, point, report_date, sent_at_local, u.full_name, cash_close, revenue, conv, yds_clients, yds_sales)
        try:
            await context.bot.send_photo(chat_id=chat_id, photo=file_id, caption=caption, parse_mode=ParseMode.HTML)
        except Exception:
            pass

    await update.message.reply_text("Отчет о закрытии сохранен и отправлен.", reply_markup=MAIN_MENU)
    return ConversationHandler.END

def handler() -> ConversationHandler:
    return ConversationHandler(
        entry_points=[MessageHandler(filters.Regex("^Отчет о закрытии$"), entry)],
        states={
            S_CITY: [CallbackQueryHandler(on_city, pattern=f"^{PREFIX}:city:")],
            S_POINT: [CallbackQueryHandler(on_point, pattern=f"^{PREFIX}:point:")],
            S_DATE: [MessageHandler(filters.TEXT & ~filters.COMMAND, on_date)],
            S_CASH: [MessageHandler(filters.TEXT & ~filters.COMMAND, on_cash)],
            S_PHOTO: [MessageHandler(filters.PHOTO | filters.Document.IMAGE, on_photo)],
            S_REVENUE: [MessageHandler(filters.TEXT & ~filters.COMMAND, on_revenue)],
            S_CONV: [MessageHandler(filters.TEXT & ~filters.COMMAND, on_conv)],
            S_YDS_C: [MessageHandler(filters.TEXT & ~filters.COMMAND, on_yds_clients)],
            S_YDS_S: [MessageHandler(filters.TEXT & ~filters.COMMAND, on_yds_sales)],
        },
        fallbacks=[],
        allow_reentry=True,
        name="close_report",
    )