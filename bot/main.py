from __future__ import annotations

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes
from telegram.error import BadRequest

from .config import BotSettings
from .db import BotDB
from .ui_user import main_menu, sub_settings_menu
from .ui_admin import admin_menu
from .jobs import post_latest_configs_job


ABOUT_TEXT = (
    "ℹ️ درباره FNET00\n\n"
    "FNET00 یک بات هوشمند برای مدیریت و انتشار کانفیگ‌های V2Ray است.\n\n"
    "این بات:\n"
    "• کانفیگ‌ها را از منابع مختلف جمع‌آوری می‌کند\n"
    "• موارد تکراری یا بی‌کیفیت را فیلتر می‌کند\n"
    "• فقط کانفیگ‌های جدید و قابل استفاده را منتشر می‌کند\n"
    "• به‌صورت خودکار و زمان‌بندی‌شده در کانال ارسال می‌کند\n\n"
    "امکانات:\n"
    "• لینک اشتراک با تنظیم limit و base64\n"
    "• ارسال خودکار کانفیگ‌ها به کانال\n"
    "• جلوگیری از ارسال تکراری\n"
    "• رابط کاربری فارسی و ساده\n\n"
    "هدف ما:\n"
    "دسترسی راحت‌تر، مرتب‌تر و قابل اعتمادتر به کانفیگ‌های سالم V2Ray.\n\n"
    "❤️ Telegram | @FNET00"
)


def is_admin(settings: BotSettings, user_id: int) -> bool:
    return user_id in settings.admin_ids


def build_sub_url(base_url: str, b64: bool, limit: int) -> str:
    b64_str = "true" if b64 else "false"
    return f"{base_url.rstrip('/')}/sub?b64={b64_str}&limit={int(limit)}"


async def _safe_edit(q, text: str, reply_markup=None, disable_web_page_preview: bool = False):
    try:
        await q.edit_message_text(text, reply_markup=reply_markup, disable_web_page_preview=disable_web_page_preview)
    except BadRequest as e:
        if "Message is not modified" in str(e):
            return
        raise


def admin_settings_menu(force_join_enabled: bool) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(f"جوین اجباری: {'روشن ✅' if force_join_enabled else 'خاموش ❌'}", callback_data="adm_toggle_force_join")],
        [InlineKeyboardButton("تنظیم کانال جوین اجباری", callback_data="adm_help_set_force_join")],
        [InlineKeyboardButton("تنظیم کانال مقصد ارسال", callback_data="adm_help_set_target")],
        [InlineKeyboardButton("تنظیم زمان‌بندی/تعدادها", callback_data="adm_help_set_schedule")],
        [InlineKeyboardButton("⬅️ بازگشت", callback_data="back_main")],
    ])


def admin_users_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📃 لیست کاربران بن‌شده", callback_data="adm_list_banned")],
        [InlineKeyboardButton("ℹ️ راهنمای بن/رفع‌بن", callback_data="adm_help_ban")],
        [InlineKeyboardButton("⬅️ بازگشت", callback_data="back_main")],
    ])


async def must_join_guard(settings: BotSettings, update: Update, context: ContextTypes.DEFAULT_TYPE, db: BotDB) -> bool:
    user_id = update.effective_user.id

    # ban check
    if await db.is_banned(user_id):
        txt = "🚫 شما توسط ادمین از استفاده از بات محروم شده‌اید."
        if update.callback_query:
            await update.callback_query.answer()
            try:
                await update.callback_query.edit_message_text(txt)
            except BadRequest:
                pass
        else:
            await update.message.reply_text(txt)
        return True

    # allow force-join override from DB settings
    fj_enabled = (await db.get_setting("force_join_enabled", "0")) == "1"
    fj_chat = await db.get_setting("force_join_chat", settings.force_join_chat or "")

    # if not set in DB, fall back to env setting
    if fj_chat == "" and settings.force_join_chat:
        fj_chat = settings.force_join_chat

    if not fj_enabled:
        # if DB not enabled, use env only if env enabled
        fj_enabled = bool(settings.force_join_enabled)

    if not fj_enabled or not fj_chat:
        return False

    try:
        member = await context.bot.get_chat_member(fj_chat, user_id)
        if member.status in ("member", "administrator", "creator"):
            return False
    except Exception:
        pass

    txt = (
        "🚫 برای استفاده از بات، ابتدا باید عضو کانال زیر بشی:\n\n"
        f"{fj_chat}\n\n"
        "بعد دوباره /start رو بزن."
    )
    if update.callback_query:
        await update.callback_query.answer()
        try:
            await update.callback_query.edit_message_text(txt)
        except BadRequest:
            pass
    else:
        await update.message.reply_text(txt)

    return True


def build_app(
    settings: BotSettings,
    db: BotDB,
    *,
    target_chat: str,
    every_seconds: int,
    batch_size: int,
    fetch_limit: int,
    min_batch: int,
) -> Application:
    app = Application.builder().token(settings.bot_token).build()

    async def on_error(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
        print("[BOT ERROR]", context.error)

    app.add_error_handler(on_error)

    # --- Commands ---
    async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if await must_join_guard(settings, update, context, db):
            return

        user_id = update.effective_user.id
        await db.ensure_user(user_id, settings.default_b64, settings.default_limit)
        await db.inc_stat("start_count", 1)

        await update.message.reply_text("سلام 👋\nاز منوی زیر انتخاب کن:", reply_markup=main_menu())

    async def admin_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not is_admin(settings, update.effective_user.id):
            return
        await update.message.reply_text("پنل ادمین:", reply_markup=admin_menu())

    async def ban_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not is_admin(settings, update.effective_user.id):
            return
        if not context.args or not context.args[0].isdigit():
            await update.message.reply_text("فرمت صحیح:\n/ban 123456789")
            return
        uid = int(context.args[0])
        await db.set_ban(uid, True)
        await update.message.reply_text(f"✅ کاربر {uid} بن شد.")

    async def unban_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not is_admin(settings, update.effective_user.id):
            return
        if not context.args or not context.args[0].isdigit():
            await update.message.reply_text("فرمت صحیح:\n/unban 123456789")
            return
        uid = int(context.args[0])
        await db.set_ban(uid, False)
        await update.message.reply_text(f"✅ کاربر {uid} رفع بن شد.")

    async def set_force_join_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not is_admin(settings, update.effective_user.id):
            return
        if not context.args:
            await update.message.reply_text("فرمت صحیح:\n/set_force_join @ChannelUsername")
            return
        ch = context.args[0].strip()
        if not ch.startswith("@"):
            ch = "@" + ch
        await db.set_setting("force_join_chat", ch)
        await update.message.reply_text(f"✅ کانال جوین اجباری شد: {ch}")

    async def toggle_force_join_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not is_admin(settings, update.effective_user.id):
            return
        cur = (await db.get_setting("force_join_enabled", "0")) == "1"
        await db.set_setting("force_join_enabled", "0" if cur else "1")
        await update.message.reply_text(f"✅ جوین اجباری {'خاموش شد' if cur else 'روشن شد'}")

    async def set_target_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not is_admin(settings, update.effective_user.id):
            return
        if not context.args:
            await update.message.reply_text("فرمت صحیح:\n/set_target @YourChannel")
            return
        ch = context.args[0].strip()
        if not ch.startswith("@"):
            ch = "@" + ch
        await db.set_setting("post_target_chat", ch)
        await update.message.reply_text(f"✅ مقصد ارسال شد: {ch}\n(برای اعمال کامل روی job ممکنه نیاز به ری‌استارت داشته باشه)")

    async def set_schedule_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """
        /set_schedule every_seconds batch_size min_batch fetch_limit
        مثال:
        /set_schedule 1800 5 2 1000
        """
        if not is_admin(settings, update.effective_user.id):
            return
        if len(context.args) != 4 or not all(a.isdigit() for a in context.args):
            await update.message.reply_text("فرمت صحیح:\n/set_schedule 1800 5 2 1000")
            return
        await db.set_setting("post_every_seconds", context.args[0])
        await db.set_setting("post_batch_size", context.args[1])
        await db.set_setting("post_min_batch", context.args[2])
        await db.set_setting("sub_fetch_limit", context.args[3])
        await update.message.reply_text("✅ زمان‌بندی/تعدادها ذخیره شد.\n(برای اعمال کامل روی job ممکنه نیاز به ری‌استارت داشته باشه)")

    async def posttest_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not is_admin(settings, update.effective_user.id):
            return
        try:
            await context.bot.send_message(chat_id=target_chat, text="✅ تست ارسال موفق بود", disable_web_page_preview=True)
            await update.message.reply_text("✅ پیام تست ارسال شد")
        except Exception as e:
            await update.message.reply_text(f"❌ خطا:\n{type(e).__name__}: {e}")

    async def jobtest_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not is_admin(settings, update.effective_user.id):
            return
        await update.message.reply_text("⏳ اجرای دستی job ...")
        summary = await post_latest_configs_job(
            context,
            db=db,
            agg_base_url=settings.agg_base_url,
            target_chat=target_chat,
            fetch_limit=fetch_limit,
            batch_size=batch_size,
            min_batch=min_batch,
        )
        await update.message.reply_text(
            "✅ نتیجه job:\n"
            f"• fetched: {summary.get('fetched','?')}\n"
            f"• shareable: {summary.get('shareable','?')}\n"
            f"• picked: {summary.get('picked','?')}\n"
            f"• skipped: {summary.get('skipped', False)}\n"
            f"• reason: {summary.get('reason','')}\n"
        )

    # --- Callback clicks ---
    async def on_click(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        q = update.callback_query
        await q.answer()

        if await must_join_guard(settings, update, context, db):
            return

        user_id = update.effective_user.id
        data = q.data

        await db.ensure_user(user_id, settings.default_b64, settings.default_limit)
        b64, limit = await db.get_user_prefs(user_id)

        # user menu
        if data == "about":
            await _safe_edit(q, ABOUT_TEXT, reply_markup=main_menu(), disable_web_page_preview=True)
            return

        if data == "sub_menu":
            await _safe_edit(q, "🔗 تنظیمات لینک اشتراک", reply_markup=sub_settings_menu(b64, limit))
            return

        if data == "toggle_b64":
            await db.set_user_b64(user_id, not b64)
            b64, limit = await db.get_user_prefs(user_id)
            await _safe_edit(q, "🔗 تنظیمات لینک اشتراک", reply_markup=sub_settings_menu(b64, limit))
            return

        if data == "limit_inc":
            await db.set_user_limit(user_id, min(limit + 50, 5000))
            b64, limit = await db.get_user_prefs(user_id)
            await _safe_edit(q, "🔗 تنظیمات لینک اشتراک", reply_markup=sub_settings_menu(b64, limit))
            return

        if data == "limit_dec":
            await db.set_user_limit(user_id, max(limit - 50, 1))
            b64, limit = await db.get_user_prefs(user_id)
            await _safe_edit(q, "🔗 تنظیمات لینک اشتراک", reply_markup=sub_settings_menu(b64, limit))
            return

        if data == "gen_link":
            url = build_sub_url(settings.agg_base_url, b64, limit)
            await _safe_edit(q, f"✅ لینک اشتراک شما:\n\n{url}", reply_markup=main_menu())
            return

        if data == "back_main":
            await _safe_edit(q, "از منوی زیر انتخاب کن:", reply_markup=main_menu())
            return

        # admin menu callbacks
        if data == "admin_stats":
            if not is_admin(settings, user_id):
                return
            stats = await db.get_stats()
            users_count = await db.get_users_count()
            banned_count = await db.get_banned_count()
            txt = (
                "📊 آمار بات\n\n"
                f"👥 تعداد کاربران: {users_count}\n"
                f"⛔️ کاربران بن‌شده: {banned_count}\n"
                f"▶️ تعداد /start: {stats.get('start_count', 0)}\n"
            )
            await _safe_edit(q, txt, reply_markup=admin_menu())
            return

        if data == "admin_users":
            if not is_admin(settings, user_id):
                return
            await _safe_edit(
                q,
                "👤 مدیریت کاربران\n\n"
                "گزینه‌ها:",
                reply_markup=admin_users_menu(),
            )
            return

        if data == "adm_list_banned":
            if not is_admin(settings, user_id):
                return
            banned = await db.list_banned_users(limit=50)
            if not banned:
                txt = "✅ هیچ کاربر بن‌شده‌ای وجود ندارد."
            else:
                txt = "⛔️ لیست بن‌شده‌ها (تا 50):\n\n" + "\n".join([f"• {x}" for x in banned])
            await _safe_edit(q, txt, reply_markup=admin_users_menu())
            return

        if data == "adm_help_ban":
            if not is_admin(settings, user_id):
                return
            txt = (
                "راهنمای بن/رفع‌بن:\n\n"
                "• /ban USER_ID\n"
                "• /unban USER_ID\n\n"
                "برای گرفتن USER_ID می‌تونی از @userinfobot کمک بگیری."
            )
            await _safe_edit(q, txt, reply_markup=admin_users_menu())
            return

        if data == "adm_settings":
            if not is_admin(settings, user_id):
                return
            fj_enabled = (await db.get_setting("force_join_enabled", "0")) == "1"
            await _safe_edit(q, "⚙️ تنظیمات ادمین:", reply_markup=admin_settings_menu(fj_enabled))
            return

        if data == "adm_toggle_force_join":
            if not is_admin(settings, user_id):
                return
            cur = (await db.get_setting("force_join_enabled", "0")) == "1"
            await db.set_setting("force_join_enabled", "0" if cur else "1")
            fj_enabled = not cur
            await _safe_edit(q, "⚙️ تنظیمات ادمین:", reply_markup=admin_settings_menu(fj_enabled))
            return

        if data == "adm_help_set_force_join":
            await _safe_edit(q, "برای تنظیم کانال جوین اجباری:\n/set_force_join @Channel", reply_markup=admin_settings_menu(True))
            return

        if data == "adm_help_set_target":
            await _safe_edit(q, "برای تنظیم کانال مقصد ارسال:\n/set_target @Channel", reply_markup=admin_settings_menu(True))
            return

        if data == "adm_help_set_schedule":
            await _safe_edit(q, "برای تنظیم زمان‌بندی/تعدادها:\n/set_schedule 1800 5 2 1000", reply_markup=admin_settings_menu(True))
            return

    # handlers
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("admin", admin_cmd))
    app.add_handler(CommandHandler("ban", ban_cmd))
    app.add_handler(CommandHandler("unban", unban_cmd))
    app.add_handler(CommandHandler("toggle_force_join", toggle_force_join_cmd))
    app.add_handler(CommandHandler("set_force_join", set_force_join_cmd))
    app.add_handler(CommandHandler("set_target", set_target_cmd))
    app.add_handler(CommandHandler("set_schedule", set_schedule_cmd))
    app.add_handler(CommandHandler("posttest", posttest_cmd))
    app.add_handler(CommandHandler("jobtest", jobtest_cmd))
    app.add_handler(CallbackQueryHandler(on_click))

    # job
    app.job_queue.run_repeating(
        lambda ctx: post_latest_configs_job(
            ctx,
            db=db,
            agg_base_url=settings.agg_base_url,
            target_chat=target_chat,
            fetch_limit=fetch_limit,
            batch_size=batch_size,
            min_batch=min_batch,
        ),
        interval=int(every_seconds),
        first=1,
        job_kwargs={"max_instances": 1, "coalesce": True, "misfire_grace_time": 1},
    )

    return app
