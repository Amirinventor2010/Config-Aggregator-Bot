from __future__ import annotations

import httpx


async def fetch_subscription_plain(base_url: str, limit: int) -> list[str]:
    """
    از سرویس aggregator خروجی plain می‌گیرد و به لیست کانفیگ تبدیل می‌کند.
    """
    url = f"{base_url.rstrip('/')}/sub?b64=false&limit={int(limit)}"
    async with httpx.AsyncClient(timeout=20) as client:
        r = await client.get(url)
        r.raise_for_status()
        text = r.text.strip()

    if not text:
        return []

    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    return lines
