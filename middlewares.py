from aiogram import BaseMiddleware, Bot
from aiogram.types import CallbackQuery, Message

import config
import db
from keyboards import join_keyboard


class AccessMiddleware(BaseMiddleware):
    """يمنع المحظورين، ويطلب الاشتراك في القناة قبل استخدام البوت."""

    async def __call__(self, handler, event, data):
        user = event.from_user
        bot: Bot = data["bot"]
        if user is None or user.is_bot:
            return
        if user.id in config.ADMIN_IDS:
            return await handler(event, data)

        if await db.is_banned(user.id):
            return await self._reply(event, "⛔ تم حظرك من استخدام البوت.")

        channel = config.FORCE_JOIN_CHANNEL
        if channel:
            try:
                member = await bot.get_chat_member(channel, user.id)
                joined = member.status in ("creator", "administrator", "member")
            except Exception:
                joined = True  # إذا لم يكن البوت مشرفاً في القناة لا نغلق البوت على الجميع
            if not joined:
                text = "🔒 للاستخدام، اشترك في قناتنا أولاً ثم اضغط تحققت."
                if isinstance(event, CallbackQuery):
                    await event.answer()
                    return await event.message.answer(
                        text, reply_markup=join_keyboard(channel))
                return await event.answer(text, reply_markup=join_keyboard(channel))
        return await handler(event, data)

    @staticmethod
    async def _reply(event, text: str):
        if isinstance(event, CallbackQuery):
            await event.answer(text, show_alert=True)
        elif isinstance(event, Message):
            await event.answer(text)
