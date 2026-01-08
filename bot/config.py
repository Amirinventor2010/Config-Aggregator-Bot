from __future__ import annotations
from dataclasses import dataclass
import os


@dataclass(frozen=True)
class BotSettings:
    bot_token: str
    admin_ids: set[int]
    force_join_enabled: bool
    force_join_chat: str

    agg_base_url: str
    default_b64: bool
    default_limit: int


def load_settings() -> BotSettings:
    token = os.getenv("BOT_TOKEN", "").strip()
    if not token:
        raise RuntimeError("BOT_TOKEN در .env ست نشده.")

    raw_admins = os.getenv("ADMIN_IDS", "").strip()
    admin_ids: set[int] = set()
    if raw_admins:
        for x in raw_admins.split(","):
            x = x.strip()
            if x.isdigit():
                admin_ids.add(int(x))

    force_join_enabled = os.getenv("FORCE_JOIN_ENABLED", "false").strip().lower() in ("1", "true", "yes", "on")
    force_join_chat = os.getenv("FORCE_JOIN_CHAT", "").strip()

    agg_base_url = os.getenv("AGG_BASE_URL", "http://127.0.0.1:8000").strip().rstrip("/")
    default_b64 = os.getenv("DEFAULT_B64", "true").strip().lower() in ("1", "true", "yes", "on")
    default_limit = int(os.getenv("DEFAULT_LIMIT", "1000").strip())

    if default_limit < 1:
        default_limit = 1

    return BotSettings(
        bot_token=token,
        admin_ids=admin_ids,
        force_join_enabled=force_join_enabled,
        force_join_chat=force_join_chat,
        agg_base_url=agg_base_url,
        default_b64=default_b64,
        default_limit=default_limit,
    )
