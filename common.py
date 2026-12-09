from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message

import config
import db
from keyboards import back_home, main_menu

router = Router()

WELCOME = ("اهلاً بك في بوت ᴀꜱʜᴢ ┆أَشز\n"
           "خدمات رقمية: تصميم، مونتاج، إدارة حسابات، إعلانات، شحن وبطاقات.\n\n"
           "اختر من القائمة:")

STATUS_AR = {"pending": "قيد الانتظار", "review": "قيد المراجعة", "processing": "قيد التنفيذ",
             "completed": "مكتمل", "cancelled": "ملغي", "failed": "فشل"}
KIND_AR = {"topup": "شحن", "order": "خصم طلب", "refund": "استرجاع", "adjust": "تعديل"}


async def show(call: CallbackQuery, text: str, markup: InlineKeyboardMarkup) -> None:
    """يعدل الرسالة الحالية، وإذا تعذر يرسل رسالة جديدة. لا يحذف شيئاً."""
    await call.answer()
    try:
        await call.message.edit_text(text, reply_markup=markup)
    except TelegramBadRequest:
        await call.message.answer(text, reply_markup=markup)


@router.message(CommandStart())
async def start(message: Message, state: FSMContext):
    await state.clear()
    u = message.from_user
    await db.upsert_user(u.id, u.username, u.full_name)
    await message.answer(WELCOME, reply_markup=main_menu(u.id in config.ADMIN_IDS))


@router.message(Command("cancel"))
async def cancel(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("تم الإلغاء.", reply_markup=main_menu(
        message.from_user.id in config.ADMIN_IDS))


@router.callback_query(F.data == "menu")
async def menu(call: CallbackQuery, state: FSMContext):
    await state.clear()
    u = call.from_user
    await db.upsert_user(u.id, u.username, u.full_name)
    await show(call, WELCOME, main_menu(u.id in config.ADMIN_IDS))


@router.callback_query(F.data == "wallet")
async def wallet(call: CallbackQuery):
    uid = call.from_user.id
    bal = await db.balance(uid)
    rows = await db.last_transactions(uid)
    lines = [f"{KIND_AR[r['kind']]}: {r['amount_iqd']:+,} د.ع" for r in rows]
    text = f"💰 رصيدك: {bal:,} د.ع\n\nآخر العمليات:\n" + (
        "\n".join(lines) if lines else "لا توجد عمليات بعد.")
    text += "\n\nلشحن الرصيد تواصل مع الدعم (وسائل الشحن تُضاف في المرحلة التالية)."
    await show(call, text, back_home())


@router.callback_query(F.data == "orders")
async def orders(call: CallbackQuery):
    rows = await db.user_orders(call.from_user.id)
    lines = [f"#{r['id']} | {r['title']} | {r['total_iqd']:,} د.ع | {STATUS_AR[r['status']]}"
             for r in rows]
    await show(call, "📦 طلباتك:\n\n" + ("\n".join(lines) if lines else "لا توجد طلبات بعد."),
               back_home())


@router.callback_query(F.data == "account")
async def account(call: CallbackQuery):
    info = await db.user_info(call.from_user.id)
    if not info:
        return await show(call, "اضغط /start أولاً.", back_home())
    text = (f"👤 حسابي\nالآيدي: {info['id']}\nالاسم: {info['full_name']}\n"
            f"عدد الطلبات: {info['orders_count']}\nالنقاط: {info['points']}\n"
            f"تاريخ التسجيل: {info['created_at']:%Y-%m-%d}")
    await show(call, text, back_home())


@router.callback_query(F.data == "stats")
async def stats(call: CallbackQuery):
    info = await db.user_info(call.from_user.id)
    rows = await db.user_orders(call.from_user.id, 1000)
    done = sum(1 for r in rows if r["status"] == "completed")
    spent = sum(r["total_iqd"] for r in rows if r["status"] == "completed")
    text = (f"📊 إحصائياتك\nكل الطلبات: {len(rows)}\nالمكتملة: {done}\n"
            f"إجمالي ما أنفقته: {spent:,} د.ع\nالنقاط: {info['points'] if info else 0}")
    await show(call, text, back_home())


# أقسام ستُبرمج في المراحل التالية. لا نعرض فيها وظائف غير موجودة.
COMING = {"points": "🎁 النقاط وتحويلها", "recovery": "🔐 استرداد الحسابات",
          "ads": "📢 الإعلانات", "support": "🎫 الدعم الفني"}


@router.callback_query(F.data.in_(COMING))
async def coming(call: CallbackQuery):
    await show(call, f"{COMING[call.data]}\n\nهذا القسم قيد التطوير وسيُفعّل قريباً.",
               back_home())
