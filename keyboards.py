from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

MAIN_ITEMS = [
    ("🛒 الخدمات", "services"), ("📦 طلباتي", "orders"),
    ("💰 المحفظة", "wallet"), ("👤 حسابي", "account"),
    ("🎁 النقاط وتحويلها", "points"), ("🔐 استرداد الحسابات", "recovery"),
    ("📢 الإعلانات", "ads"), ("🎫 الدعم الفني", "support"),
    ("📊 الإحصائيات", "stats"),
]


def main_menu(is_admin: bool = False) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for text, data in MAIN_ITEMS:
        kb.button(text=text, callback_data=data)
    kb.adjust(2)
    if is_admin:
        kb.row(InlineKeyboardButton(text="🛠 لوحة الإدارة", callback_data="admin"))
    return kb.as_markup()


def back_home(back_to: str | None = None) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    if back_to:
        kb.button(text="↩️ رجوع", callback_data=back_to)
    kb.button(text="🏠 الرئيسية", callback_data="menu")
    kb.adjust(2)
    return kb.as_markup()


def join_keyboard(channel: str) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="📢 اشترك في القناة", url=f"https://t.me/{channel.lstrip('@')}")
    kb.button(text="✅ تحققت من الاشتراك", callback_data="menu")
    kb.adjust(1)
    return kb.as_markup()
