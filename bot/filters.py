from __future__ import annotations

import re
from urllib.parse import unquote


TME_RE = re.compile(r"(?i)\bt\.me\b")
TG_RE = re.compile(r"(?i)\btelegram\b")
JOIN_RE = re.compile(r"(?i)\bjoin\b|invite|channel")


# مثل @VPN_ROOM
HANDLE_RE = re.compile(r"@[\w\d_]{4,32}", re.IGNORECASE)

# تکرار هندل: @ABC----@ABC----@ABC
REPEATED_HANDLE_RE = re.compile(r"(@[\w\d_]{4,32})(?:[-_]{1,32}\1){1,}", re.IGNORECASE)

# تکرار کلمه: VPN_ROOM-----VPN_ROOM-----VPN_ROOM (حتی بدون @)
REPEATED_WORD_RE = re.compile(r"(\b[\w\d_]{4,32}\b)(?:[-_]{1,32}\1){2,}", re.IGNORECASE)


def _decoded(uri: str) -> str:
    # فقط بخش بدون name را بررسی می‌کنیم و درصدها را decode می‌کنیم
    base = uri.split("#", 1)[0].strip()
    return unquote(base)


def is_shareable_config(uri: str) -> bool:
    """
    True => قابل ارسال
    False => تبلیغاتی/انحصاری/دارای الگوی تکرار کانال
    """
    s = _decoded(uri)

    # بلاک‌های واضح
    if TME_RE.search(s) or TG_RE.search(s) or JOIN_RE.search(s):
        return False

    # اگر "هندل" تلگرام داخلش هست ولی فقط یک بار به صورت طبیعی، ممکنه OK باشه.
    # اما اگر تکراری/اسپمی شد، قطعاً NO.
    if REPEATED_HANDLE_RE.search(s):
        return False

    # تکرار کلمه/توکن پشت سر هم (نمونه VPN_ROOM...)
    if REPEATED_WORD_RE.search(s):
        return False

    # اگر تعداد هندل‌ها خیلی زیاد بود هم رد کن (مثلاً 3 تا به بالا)
    handles = HANDLE_RE.findall(s)
    if len(handles) >= 3:
        return False

    return True
