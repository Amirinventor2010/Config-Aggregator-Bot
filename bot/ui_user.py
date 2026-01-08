from __future__ import annotations
from telegram import InlineKeyboardButton, InlineKeyboardMarkup


def main_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🔗 دریافت لینک اشتراک", callback_data="sub_menu")],
        [InlineKeyboardButton("درباره ما", callback_data="about")],
    ])


def sub_settings_menu(b64: bool, limit: int) -> InlineKeyboardMarkup:
    b64_txt = "روشن ✅" if b64 else "خاموش ❌"
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(f"Base64: {b64_txt}", callback_data="toggle_b64")],
        [
            InlineKeyboardButton("➖", callback_data="limit_dec"),
            InlineKeyboardButton(f"Limit: {limit}", callback_data="noop"),
            InlineKeyboardButton("➕", callback_data="limit_inc"),
        ],
        [InlineKeyboardButton("📌 خروجی لینک", callback_data="gen_link")],
        [InlineKeyboardButton("⬅️ بازگشت", callback_data="back_main")],
    ])
