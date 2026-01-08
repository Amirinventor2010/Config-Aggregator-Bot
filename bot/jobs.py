from __future__ import annotations

import asyncio
import os
import time
from datetime import datetime
from urllib.parse import urlparse
import html
import re

from telegram.ext import ContextTypes

from .db import BotDB
from .filters import is_shareable_config
from .sub_fetch import fetch_subscription_plain


# -----------------------------
# Cross-process lock (file lock)
# -----------------------------
_LOCK_PATH = os.path.join(os.getcwd(), "post_job.lock")
_LOCK_TTL_SECONDS = 30  # اگر بات کرش کرد، قفل نهایتاً بعد 30 ثانیه آزاد می‌شه

# In-process lock (برای همپوشانی داخل یک پروسه)
_JOB_LOCK = asyncio.Lock()

# UUID pattern
UUID_RE = re.compile(r"(?i)\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b")


def _try_acquire_file_lock() -> bool:
    now = int(time.time())
    try:
        if os.path.exists(_LOCK_PATH):
            mtime = int(os.path.getmtime(_LOCK_PATH))
            if now - mtime < _LOCK_TTL_SECONDS:
                return False
            try:
                os.remove(_LOCK_PATH)
            except Exception:
                return False

        with open(_LOCK_PATH, "w", encoding="utf-8") as f:
            f.write(str(now))
        return True
    except Exception:
        return False


def _release_file_lock() -> None:
    try:
        if os.path.exists(_LOCK_PATH):
            os.remove(_LOCK_PATH)
    except Exception:
        pass


def _extract_uuid(uri: str) -> str | None:
    base = uri.split("#", 1)[0].strip()

    p = urlparse(base)
    if p.username:
        m = UUID_RE.search(p.username)
        if m:
            return m.group(0).lower()

    m = UUID_RE.search(base)
    if m:
        return m.group(0).lower()

    return None


def make_dedupe_key(uri: str) -> str:
    """
    Dedup key:
    - اگر UUID داشت => uuid:<uuid>
    - اگر نداشت => scheme://username (اگر بود)
    - اگر هیچکدوم نبود => base کامل
    """
    base = uri.split("#", 1)[0].strip()
    u = _extract_uuid(uri)
    if u:
        return f"uuid:{u}"

    p = urlparse(base)
    scheme = (p.scheme or "").lower()
    username = (p.username or "").lower()
    if scheme and username:
        return f"{scheme}://{username}"

    return base.lower()


def build_channel_message(configs: list[str], sub_url: str) -> str:
    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    msg = (
        "#v2rayconfigs\n"
        "#Android #iOS #Windows\n\n"
        "کانفیگ‌های V2Ray ⚡️🎉\n\n"
    )

    for i, c in enumerate(configs, start=1):
        msg += "━━━━━━━━━━━━━━━━━━\n"
        msg += f"<b>Config #{i}</b>\n"
        msg += f"<pre><code>{html.escape(c)}</code></pre>\n"
        msg += "━━━━━━━━━━━━━━━━━━\n\n"

    msg += (
        "💠 آموزش و برنامه: "
        "<a href=\"https://t.me/fnet00/289\">اینجا کلیک کن</a>\n\n"
        "🔗 لینک اشتراک:\n"
        f"<a href=\"{html.escape(sub_url)}\">{html.escape(sub_url)}</a>\n\n"
        f"🚀 بروزرسانی کانفیگ‌ها:\n"
        f"🕒 {html.escape(now)}\n\n"
        "📌 روی کد کلیک کنید تا کپی بشه.\n"
        "🌱 برای حمایت: ری‌اکشن بزنید و کانال رو به دوستاتون معرفی کنید!\n\n"
        "❤️ <b>Telegram | @FNET00</b>"
    )

    return msg


async def collect_postable_configs(
    *,
    db: BotDB,
    agg_base_url: str,
    fetch_limit: int,
    batch_size: int,
) -> dict:
    all_configs = await fetch_subscription_plain(agg_base_url, fetch_limit)
    fetched = len(all_configs)
    if fetched == 0:
        return {
            "fetched": 0,
            "shareable": 0,
            "picked": 0,
            "picked_configs": [],
            "used_fallback": False,
        }

    newest_first = list(reversed(all_configs))

    shareable_candidates: list[str] = []
    for uri in newest_first:
        if is_shareable_config(uri):
            shareable_candidates.append(uri)

    shareable_count = len(shareable_candidates)

    picked: list[str] = []
    picked_keys: set[str] = set()

    for uri in shareable_candidates:
        if len(picked) >= batch_size:
            break

        key = make_dedupe_key(uri)
        if key in picked_keys:
            continue

        if await db.was_posted(key):
            continue

        picked.append(uri)
        picked_keys.add(key)

    picked_configs = list(reversed(picked))  # قدیمی->جدید

    return {
        "fetched": fetched,
        "shareable": shareable_count,
        "picked": len(picked_configs),
        "picked_configs": picked_configs,
        "used_fallback": False,
    }


async def post_latest_configs_job(
    context: ContextTypes.DEFAULT_TYPE,
    *,
    db: BotDB,
    agg_base_url: str,
    target_chat: str,
    fetch_limit: int,
    batch_size: int,
    min_batch: int,
) -> dict:
    if not _try_acquire_file_lock():
        return {
            "fetched": 0,
            "shareable": 0,
            "picked": 0,
            "picked_configs": [],
            "used_fallback": False,
            "skipped": True,
            "reason": "file_lock_busy",
        }

    try:
        if _JOB_LOCK.locked():
            return {
                "fetched": 0,
                "shareable": 0,
                "picked": 0,
                "picked_configs": [],
                "used_fallback": False,
                "skipped": True,
                "reason": "job_lock_busy",
            }

        async with _JOB_LOCK:
            summary = await collect_postable_configs(
                db=db,
                agg_base_url=agg_base_url,
                fetch_limit=fetch_limit,
                batch_size=batch_size,
            )
            summary["skipped"] = False

            if summary["picked"] < int(min_batch):
                return summary

            sub_url = f"{agg_base_url.rstrip('/')}/sub"
            msg = build_channel_message(summary["picked_configs"], sub_url)

            await context.bot.send_message(
                chat_id=target_chat,
                text=msg,
                parse_mode="HTML",
                disable_web_page_preview=True,
            )

            for uri in summary["picked_configs"]:
                await db.mark_posted(make_dedupe_key(uri))

            return summary

    finally:
        _release_file_lock()
