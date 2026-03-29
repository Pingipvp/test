from __future__ import annotations

import logging
import os
from dotenv import load_dotenv
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
)

from .db import ensure_db, get_stats, set_consent, upsert_user

load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN", "")
INVITE_LINK = os.getenv("INVITE_LINK", "")
BOT_NAME = os.getenv("BOT_NAME", "@your_bot")
ADMIN_USER_IDS = {
    int(x.strip()) for x in os.getenv("ADMIN_USER_IDS", "").split(",") if x.strip().isdigit()
}

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s", level=logging.INFO
)
logger = logging.getLogger(__name__)


def main_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton("🚀 Получить доступ", callback_data="request_access")],
            [InlineKeyboardButton("ℹ️ Как это работает", callback_data="help_info")],
        ]
    )


def confirm_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton("✅ Подтверждаю", callback_data="confirm_access")],
            [InlineKeyboardButton("⬅️ Назад", callback_data="go_back")],
        ]
    )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    if not user or not update.message:
        return
    upsert_user(user.id, user.username, user.first_name)
    text = (
        f"Привет, {user.first_name or 'друг'}!\n\n"
        "Этот бот выдает ссылку доступа в чат или канал только после явного нажатия кнопки.\n\n"
        "Нажми <b>Получить доступ</b>, чтобы продолжить."
    )
    await update.message.reply_text(text, reply_markup=main_menu(), parse_mode=ParseMode.HTML)


async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    await update.message.reply_text(
        "Сценарий простой:\n"
        "1) /start\n"
        "2) Нажимаешь 'Получить доступ'\n"
        "3) Подтверждаешь действие\n"
        "4) Получаешь invite link"
    )


async def stats_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    if not update.message or not user:
        return
    if user.id not in ADMIN_USER_IDS:
        await update.message.reply_text("Эта команда доступна только администратору.")
        return
    stats = get_stats()
    await update.message.reply_text(
        f"Статистика:\nВсего пользователей: {stats['total']}\nС подтверждением: {stats['consented']}"
    )


async def on_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not query:
        return
    await query.answer()
    user = query.from_user
    upsert_user(user.id, user.username, user.first_name)

    if query.data == "request_access":
        await query.edit_message_text(
            "Нажимая подтверждение, ты запрашиваешь invite-ссылку для входа в чат/канал.",
            reply_markup=confirm_menu(),
        )
        return

    if query.data == "help_info":
        await query.edit_message_text(
            "Бот не добавляет в чат автоматически. Он выдает ссылку, по которой пользователь входит сам.",
            reply_markup=main_menu(),
        )
        return

    if query.data == "go_back":
        await query.edit_message_text("Главное меню:", reply_markup=main_menu())
        return

    if query.data == "confirm_access":
        set_consent(user.id, True)
        if not INVITE_LINK:
            await query.edit_message_text(
                "Ссылка еще не настроена. Заполни INVITE_LINK в .env и перезапусти бота."
            )
            return
        await query.edit_message_text(
            f"Готово. Вот твоя ссылка доступа:\n\n{INVITE_LINK}\n\n"
            "Открой ее и вступи в чат сам."
        )
        return


if __name__ == "__main__":
    if not BOT_TOKEN:
        raise RuntimeError("Заполни BOT_TOKEN в .env")
    ensure_db()
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("stats", stats_cmd))
    app.add_handler(CallbackQueryHandler(on_callback))
    app.run_polling(close_loop=False)
