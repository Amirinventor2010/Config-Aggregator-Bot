from __future__ import annotations

import asyncio
import os

from dotenv import load_dotenv

from bot.config import load_settings
from bot.db import BotDB
from bot.main import build_app


async def main() -> None:
    load_dotenv()

    settings = load_settings()

    # تنظیمات از env
    target_chat = os.getenv("POST_TARGET_CHAT", "@FNET00").strip()
    every_seconds = int(os.getenv("POST_EVERY_SECONDS", "1800").strip())  # 30 دقیقه
    batch_size = int(os.getenv("POST_BATCH_SIZE", "5").strip())          # حداکثر
    fetch_limit = int(os.getenv("SUB_FETCH_LIMIT", "1000").strip())

    # حداقل تعداد کانفیگ برای ارسال
    min_batch = int(os.getenv("POST_MIN_BATCH", "2").strip())

    db_path = os.getenv("BOT_DB_PATH", "bot.db").strip()
    db = BotDB(db_path)
    await db.init()

    app = build_app(
        settings,
        db,
        target_chat=target_chat,
        every_seconds=every_seconds,
        batch_size=batch_size,
        fetch_limit=fetch_limit,
        min_batch=min_batch,   # 👈 جدید
    )

    print("Bot is running...")
    print(f"Auto-post target: {target_chat} | every={every_seconds}s | min={min_batch} | max={batch_size} | fetch_limit={fetch_limit}")
    await app.initialize()
    await app.start()
    await app.updater.start_polling()

    try:
        while True:
            await asyncio.sleep(3600)
    finally:
        await app.updater.stop()
        await app.stop()
        await app.shutdown()


if __name__ == "__main__":
    asyncio.run(main())
