from __future__ import annotations

import asyncio
import datetime as dt
import warnings
from zoneinfo import ZoneInfo

from telegram import Update, LinkPreviewOptions
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    ApplicationBuilder,
    CommandHandler,
    ContextTypes,
    Defaults,
)

from app.config import load_config, get_point
from app.db import DB
from app.excel_store import ExcelStore
from app.sheets import GoogleSheetsStore

from app.flows.registration import handler as registration_handler
from app.flows.open_report import handler as open_report_handler
from app.flows.close_report import handler as close_report_handler
from app.flows.qa import handler as qa_handler
from app.flows.suggestion import handler as suggestion_handler
from app.flows.weekly import handler as weekly_handler
from app.flows.admin import set_chat_handler, broadcast_handler

# Suppress a noisy ConversationHandler warning that is safe to ignore.
try:
    from telegram.warnings import PTBUserWarning

    warnings.filterwarnings(
        "ignore",
        message=r"If 'per_message=False', 'CallbackQueryHandler' will not be tracked for every message\..*",
        category=PTBUserWarning,
    )
except Exception:
    pass

def _parse_hhmm(v: str) -> dt.time:
    hh, mm = v.split(":")
    return dt.time(int(hh), int(mm))

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "Команды:\n"
        "/start — регистрация/меню\n"
        "/help — помощь\n"
        "/set_report_chat — привязать чат к точке (админ)\n"
        "/broadcast — рассылка всем сотрудникам (админ)"
    )

async def _notify_missing_reports(context: ContextTypes.DEFAULT_TYPE) -> None:
    cfg = context.bot_data["cfg"]
    db: DB = context.bot_data["db"]

    if not cfg.manager_chat_ids:
        return

    for p in cfg.points:
        tz = ZoneInfo(p.timezone)
        now = dt.datetime.now(tz)
        report_date = now.date()
        date_str = report_date.strftime("%d.%m.%Y")

        open_deadline = _parse_hhmm(p.open_deadline)
        close_deadline = _parse_hhmm(p.close_deadline)

        if now.time() >= open_deadline:
            has = await db.has_open_report(p.city, p.name, date_str)
            if not has:
                if await db.mark_notice("OPEN_MISSING", p.city, p.name, date_str):
                    txt = f"Нет отчета об открытии\nГород: {p.city}\nТочка: {p.name}\nДата: {date_str}"
                    for chat_id in cfg.manager_chat_ids:
                        try:
                            await context.bot.send_message(chat_id=chat_id, text=txt)
                        except Exception:
                            pass

        if now.time() >= close_deadline:
            has = await db.has_close_report(p.city, p.name, date_str)
            if not has:
                if await db.mark_notice("CLOSE_MISSING", p.city, p.name, date_str):
                    txt = f"Нет отчета о закрытии\nГород: {p.city}\nТочка: {p.name}\nДата: {date_str}"
                    for chat_id in cfg.manager_chat_ids:
                        try:
                            await context.bot.send_message(chat_id=chat_id, text=txt)
                        except Exception:
                            pass

async def on_error(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    try:
        err = context.error
        if update and hasattr(update, "effective_chat") and getattr(update, "effective_chat"):
            await context.bot.send_message(chat_id=update.effective_chat.id, text="Произошла ошибка. Попробуйте еще раз.")
    except Exception:
        pass

async def post_init(app: Application) -> None:
    cfg = app.bot_data["cfg"]
    db: DB = app.bot_data["db"]
    await db.init()

    if cfg.google_service_account_json and cfg.google_sheet_id:
        try:
            gs = GoogleSheetsStore(cfg.google_service_account_json, cfg.google_sheet_id)
            await gs.ensure()
            app.bot_data["gs"] = gs
        except Exception:
            pass

    # JobQueue is optional in PTB and is only available when installing
    # `python-telegram-bot[job-queue]` (APScheduler).
    if app.job_queue is not None:
        app.job_queue.run_repeating(_notify_missing_reports, interval=600, first=30)
    else:
        # Don't crash if the optional dependency is missing.
        # Bot will run, but deadline notifications won't work.
        print('WARN: JobQueue is not available. Install: pip install "python-telegram-bot[job-queue]"')

def build_app() -> Application:
    cfg = load_config()
    defaults = Defaults(
        parse_mode=ParseMode.HTML,
        link_preview_options=LinkPreviewOptions(is_disabled=True),
    )
    app = ApplicationBuilder().token(cfg.token).defaults(defaults).post_init(post_init).build()

    db = DB(cfg.db_path)
    excel = ExcelStore(cfg.excel_path)

    app.bot_data["cfg"] = cfg
    app.bot_data["db"] = db
    app.bot_data["excel"] = excel

    app.add_handler(registration_handler())
    app.add_handler(open_report_handler())
    app.add_handler(close_report_handler())
    app.add_handler(qa_handler())
    app.add_handler(suggestion_handler())
    app.add_handler(weekly_handler())
    app.add_handler(set_chat_handler())
    app.add_handler(broadcast_handler())

    app.add_handler(CommandHandler("help", help_cmd))
    app.add_error_handler(on_error)
    return app

def main() -> None:
    app = build_app()
    app.run_polling(close_loop=False)

if __name__ == "__main__":
    main()
