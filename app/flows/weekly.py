from __future__ import annotations

from pathlib import Path
import yaml
import json
from telegram import Update
from telegram.ext import ContextTypes, ConversationHandler, MessageHandler, CallbackQueryHandler, filters

from app.config import BotConfig, list_cities, list_points_for_city, get_point
from app.keyboards import cities_kb, points_kb, MAIN_MENU
from app.db import DB
from app.excel_store import ExcelStore
from app.utils import parse_date, fmt_date, now_local_iso, now_iso_utc

PREFIX = "week"
S_CITY, S_POINT, S_STEP = 1, 2, 3

def _load_steps():
    raw = yaml.safe_load(Path("./data/weekly.yaml").read_text(encoding="utf-8"))
    return raw.get("steps", [])

async def entry(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    cfg: BotConfig = context.bot_data["cfg"]
    db: DB = context.bot_data["db"]
    user = update.effective_user
    if not user or not await db.get_user(user.id):
        await update.message.reply_text("Сначала зарегистрируйтесь через /start.")
        return ConversationHandler.END

    context.user_data["week_steps"] = _load_steps()
    context.user_data["week_answers"] = {}
    context.user_data["week_step_idx"] = 0

    await update.message.reply_text("Выберите город:", reply_markup=cities_kb(list_cities(cfg.points), PREFIX))
    return S_CITY

async def on_city(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()
    cfg: BotConfig = context.bot_data["cfg"]
    city = q.data.split(":", 2)[2]
    context.user_data["week_city"] = city
    pts = list_points_for_city(cfg.points, city)
    await q.edit_message_text("Выберите торговую точку:", reply_markup=points_kb(pts, PREFIX))
    return S_POINT

async def on_point(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()
    point = q.data.split(":", 2)[2]
    context.user_data["week_point"] = point

    cfg: BotConfig = context.bot_data["cfg"]
    city = context.user_data["week_city"]
    p = get_point(cfg.points, city, point)
    context.user_data["week_tz"] = p.timezone

    steps = context.user_data["week_steps"]
    if not steps:
        await q.edit_message_text("Структура недельного отчета пока не задана.")
        await context.bot.send_message(chat_id=update.effective_chat.id, text="Главное меню:", reply_markup=MAIN_MENU)
        return ConversationHandler.END

    await q.edit_message_text(steps[0]["question"])
    return S_STEP

async def on_step(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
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

    steps = context.user_data["week_steps"]
    idx = int(context.user_data["week_step_idx"])
    tz = context.user_data["week_tz"]

    step = steps[idx]
    key = step["key"]
    typ = step.get("type", "text")

    raw = (update.message.text or "").strip()
    if typ == "date":
        try:
            d = parse_date(raw, tz=tz)
            value = fmt_date(d)
        except Exception:
            await update.message.reply_text("Не понял дату. Формат: 15.12.2025")
            return S_STEP
    else:
        if not raw:
            await update.message.reply_text("Пусто. Введите текст.")
            return S_STEP
        value = raw

    answers = context.user_data["week_answers"]
    answers[key] = value

    idx += 1
    context.user_data["week_step_idx"] = idx

    if idx < len(steps):
        await update.message.reply_text(steps[idx]["question"])
        return S_STEP

    city = context.user_data["week_city"]
    point = context.user_data["week_point"]
    p = get_point(cfg.points, city, point)

    sent_at_local = now_local_iso(p.timezone)
    sent_at_utc = now_iso_utc()
    week_start = str(answers.get("week_start") or sent_at_local[:10])

    await db.add_weekly(user.id, city, point, week_start, answers, sent_at_utc)
    await excel.write_weekly(sent_at_local, u.full_name, city, point, week_start, json.dumps(answers, ensure_ascii=False))

    chat_id = await db.get_report_chat(city, point)
    if chat_id:
        text = "<b>Недельный отчет</b>\n" + "\n".join([f"<b>{k}:</b> {v}" for k, v in answers.items()])
        await context.bot.send_message(chat_id=chat_id, text=text, parse_mode="HTML")

    await update.message.reply_text("Недельный отчет сохранен.", reply_markup=MAIN_MENU)
    return ConversationHandler.END

def handler() -> ConversationHandler:
    return ConversationHandler(
        entry_points=[MessageHandler(filters.Regex("^Недельный отчет$"), entry)],
        states={
            S_CITY: [CallbackQueryHandler(on_city, pattern=f"^{PREFIX}:city:")],
            S_POINT: [CallbackQueryHandler(on_point, pattern=f"^{PREFIX}:point:")],
            S_STEP: [MessageHandler(filters.TEXT & ~filters.COMMAND, on_step)],
        },
        fallbacks=[],
        allow_reentry=True,
        name="weekly",
    )
