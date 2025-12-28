from __future__ import annotations

from telegram import Update
from telegram.ext import ContextTypes, MessageHandler, CallbackQueryHandler, ConversationHandler, filters
import yaml
from pathlib import Path

from app.keyboards import qa_kb, MAIN_MENU

PREFIX = "qa"
S_Q = 1

def _load_qa() -> tuple[list[str], list[str]]:
    raw = yaml.safe_load(Path("./data/qa.yaml").read_text(encoding="utf-8"))
    qs = [str(x["q"]) for x in raw.get("questions", [])]
    ans = [str(x["a"]) for x in raw.get("questions", [])]
    return qs, ans

async def entry(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    qs, ans = _load_qa()
    context.user_data["qa_answers"] = ans
    await update.message.reply_text("Выберите вопрос:", reply_markup=qa_kb(qs, PREFIX))
    return S_Q

async def on_pick(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()
    idx = int(q.data.split(":")[-1])
    answers = context.user_data.get("qa_answers", [])
    text = answers[idx] if 0 <= idx < len(answers) else "Ответ не найден."
    await q.edit_message_text(text)
    await context.bot.send_message(chat_id=update.effective_chat.id, text="Главное меню:", reply_markup=MAIN_MENU)
    return ConversationHandler.END

def handler() -> ConversationHandler:
    return ConversationHandler(
        entry_points=[MessageHandler(filters.Regex("^Вопрос-ответ$"), entry)],
        states={
            S_Q: [CallbackQueryHandler(on_pick, pattern=f"^{PREFIX}:q:")],
        },
        fallbacks=[],
        allow_reentry=True,
        name="qa",
    )
