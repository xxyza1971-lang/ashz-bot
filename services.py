from aiogram import F, Router
from aiogram.types import CallbackQuery, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

import db
from handlers.common import show
from keyboards import back_home

router = Router()


@router.callback_query(F.data == "services")
async def platforms_grid(call: CallbackQuery):
    kb = InlineKeyboardBuilder()
    for p in await db.platforms():
        kb.button(text=f"{p['emoji']} {p['title']}", callback_data=f"pf:{p['slug']}")
    kb.adjust(2)  # عمودان
    kb.row(*back_home().inline_keyboard[0])
    await show(call, "🛒 متجر أشز للخدمات\nاختر المنصة لعرض الخدمات المتاحة",
               kb.as_markup())


@router.callback_query(F.data.startswith("pf:"))
async def platform_services(call: CallbackQuery):
    platform = await db.platform_by_slug(call.data[3:])
    if not platform:
        return await show(call, "هذا القسم غير متاح.", back_home("services"))
    items = await db.services_of(platform["id"])
    title = f"{platform['emoji']} {platform['title']}"
    if not items:
        return await show(call, f"{title}\n\nلا توجد خدمات متاحة حالياً.",
                          back_home("services"))
    kb = InlineKeyboardBuilder()
    for s in items:
        kb.button(text=f"{s['title']} - {s['price_iqd']:,} د.ع", callback_data=f"sv:{s['id']}")
    kb.adjust(1)
    kb.row(*back_home("services").inline_keyboard[0])
    await show(call, f"{title}\nاختر الخدمة:", kb.as_markup())


@router.callback_query(F.data.startswith("sv:"))
async def service_detail(call: CallbackQuery):
    s = await db.service(int(call.data[3:]))
    if not s:
        return await show(call, "هذه الخدمة غير متاحة.", back_home("services"))
    mode = "تلقائي" if s["exec_mode"] == "api" else "يدوي (بتدخل الإدارة)"
    text = (f"{s['title']}\n\n{s['description'] or ''}\n\n"
            f"السعر: {s['price_iqd']:,} د.ع\n"
            f"الحد الأدنى: {s['min_qty']} | الحد الأعلى: {s['max_qty']}\n"
            f"التنفيذ: {mode}")
    await show(call, text, back_home(f"pf:{s['platform_slug']}"))
