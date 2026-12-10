
"""
ᴀꜱʜᴢ ┆أَشز - Telegram Bot (النسخة النهائية)
المكتبة: pyTelegramBotAPI  |  قاعدة البيانات: SQLite

متغيرات البيئة (Railway -> Variables):
    BOT_TOKEN       توكن البوت (مطلوب)
    ADMIN_ID        آيدي الأدمن (الافتراضي 7457589748)
    ADMIN_USERNAME  يوزرك بدون @ (لزر «تواصل معي»)
    PAY_INFO        نص بيانات الدفع (ماستر / آسيا)
    DB_PATH         مسار قاعدة البيانات
    REFERRAL_POINTS نقاط الإحالة (الافتراضي 5)
"""

import os
import time
import sqlite3
import logging
import threading

import telebot
from telebot import types

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

# ───────────────────────── الإعدادات ─────────────────────────
TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID", "7457589748"))
ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "").lstrip("@")
DB_PATH = os.getenv("DB_PATH", "ashz.db")
REFERRAL_POINTS = int(os.getenv("REFERRAL_POINTS", "5"))
PAY_INFO = os.getenv(
    "PAY_INFO",
    "💳 طرق الدفع: ماستر / آسيا\nتواصل مع الإدارة للحصول على رقم الدفع.",
)

# قنوات الاشتراك الإجباري (البوت لازم يكون أدمن فيها)
CHANNELS = ["@x98lll", "@ioxill", "@k45ii"]

if not TOKEN:
    raise SystemExit("ضع BOT_TOKEN في متغيرات البيئة")

bot = telebot.TeleBot(TOKEN, parse_mode=None)
BOT_USERNAME = bot.get_me().username

# ───────────────────────── النصوص ─────────────────────────
WELCOME = (
    "مرحبًا بك في ᴀꜱʜᴢ ┆أَشز ⚡\n"
    "• استرداد الحسابات المعطلة\n"
    "• توثيق الحسابات\n"
    "• خدمات المتابعين والتفاعل\n"
    "اضغط على زر الخدمة التي تحتاجها الآن لنبدأ معك فوراً."
)

SUB_TEXT = (
    "⚠️ للاستمرار في استخدام البوت يجب الاشتراك في القنوات التالية أولاً،\n"
    "ثم اضغط على زر «✅ تحققت من الاشتراك»."
)

BACK_TEXT = "🔙 رجوع للقائمة الرئيسية"

FREE_TEXT = (
    "🎁 الخدمات المجانية\n\n"
    "تواصل معي لمعرفة الخدمات المجانية المتاحة حالياً."
)

# أسماء المنصات
NAMES = {
    "instagram": "📸 إنستغرام",
    "facebook": "📘 فيسبوك",
    "whatsapp": "💬 واتساب",
    "telegram": "✈️ تيليجرام",
    "twitter": "𝕏 تويتر",
    "snapchat": "👻 سناب شات",
    "tiktok": "🎵 تيك توك",
    "threads": "🧵 ثريدز",
    "youtube": "▶️ يوتيوب",
    "tg_premium": "⭐ مميزين تيليجرام",
    "tg_reactions": "💗 تفاعلات تيليجرام",
}

# ترتيب أزرار كل قسم
VERIFY_ORDER = ["instagram", "facebook", "whatsapp", "telegram", "twitter", "snapchat", "tiktok", "threads"]
ADS_ORDER = ["telegram", "tiktok", "instagram", "youtube", "facebook", "whatsapp", "twitter", "threads", "snapchat"]
RECOVER_ORDER = ["instagram", "facebook", "tiktok", "snapchat", "telegram", "whatsapp", "twitter", "threads"]
SERVICES_ORDER = [
    "tg_premium", "telegram", "instagram", "tiktok", "facebook", "youtube",
    "twitter", "whatsapp", "snapchat", "threads", "tg_reactions",
]

# أسعار التوثيق بالدينار العراقي (عدّلها من هنا). None = غير متوفر حالياً
VERIFY = {
    "instagram": [("شهر", 25000), ("شهرين", 35000), ("ثلاثة أشهر", 50000)],
    "facebook": [("شهر", 25000), ("شهرين", 35000), ("ثلاثة أشهر", 35000)],
    "whatsapp": [("شهر", 25000)],
    "telegram": [("شهري", 8000), ("سنوي", 55000)],
    "snapchat": [("شهري", 8000), ("سنوي", 45000)],
    "threads": [("شهر", 38000)],
    "twitter": [("شهر", 25000), ("سنوي", 12000)],
    "tiktok": None,
}

# أنواع مشاكل استرداد الحسابات
RECOVER_TYPES = ["مسروق", "مخترق", "معطل", "طعن", "نوع الباند"]

# خطوات النماذج: (المفتاح، السؤال، النوع)
FLOWS = {
    "fund": [
        ("link", "🔗 أرسل رابط قناتك:", "text"),
        ("shot", "📸 أرسل صورة (سكرين) للقناة:", "photo"),
        ("qty", "🔢 أرسل الكمية المطلوبة:", "text"),
    ],
    "ads": [
        ("info", "📝 أرسل معلومات الإعلان:", "text"),
        ("link", "🔗 أرسل الرابط:", "text"),
        ("shot", "📸 أرسل صورة (سكرين):", "photo"),
        ("qty", "🔢 أرسل الكمية:", "text"),
        ("time", "⏰ اكتب المدة أو الوقت الذي تريده للإعلان:", "text"),
    ],
    "recover": [
        ("acc", "👤 أرسل يوزر الحساب أو رابطه:", "text"),
        ("shot", "📸 أرسل سكرين الحساب:", "photo"),
        ("msg", "✉️ اترك رسالة فيها تفاصيل مشكلتك:", "text"),
    ],
    "service": [
        ("req", "✍️ اكتب ما تريده بالتفصيل (الخدمة والكمية والرابط):", "text"),
    ],
}
LABELS = {
    "link": "الرابط",
    "qty": "الكمية",
    "info": "المعلومات",
    "time": "المدة/الوقت",
    "acc": "الحساب",
    "msg": "الرسالة",
    "req": "الطلب",
}

STATUS_AR = {
    "pending": "⏳ قيد المراجعة",
    "accepted": "🔄 قيد التنفيذ",
    "done": "✅ مكتمل",
    "rejected": "❌ مرفوض",
}

# ───────────────────────── قاعدة البيانات ─────────────────────────
_lock = threading.Lock()
conn = sqlite3.connect(DB_PATH, check_same_thread=False)
conn.row_factory = sqlite3.Row


def q(sql, args=(), one=False, many=False, commit=False):
    with _lock:
        cur = conn.execute(sql, args)
        if commit:
            conn.commit()
        if one:
            return cur.fetchone()
        if many:
            return cur.fetchall()
        return cur.lastrowid


def init_db():
    q(
        """CREATE TABLE IF NOT EXISTS users(
            user_id INTEGER PRIMARY KEY,
            name TEXT,
            username TEXT,
            points INTEGER DEFAULT 0,
            balance REAL DEFAULT 0,
            referred_by INTEGER,
            ref_rewarded INTEGER DEFAULT 0,
            joined_at TEXT DEFAULT CURRENT_TIMESTAMP
        )""",
        commit=True,
    )
    q(
        """CREATE TABLE IF NOT EXISTS orders(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            service TEXT,
            link TEXT,
            status TEXT DEFAULT 'pending',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )""",
        commit=True,
    )


init_db()


def upsert_user(user, referred_by=None):
    row = q("SELECT user_id FROM users WHERE user_id=?", (user.id,), one=True)
    name = (user.first_name or "") + (" " + user.last_name if user.last_name else "")
    if row:
        q(
            "UPDATE users SET name=?, username=? WHERE user_id=?",
            (name, user.username, user.id),
            commit=True,
        )
        return False
    if referred_by == user.id:
        referred_by = None
    q(
        "INSERT INTO users(user_id,name,username,referred_by) VALUES(?,?,?,?)",
        (user.id, name, user.username, referred_by),
        commit=True,
    )
    return True


def done_count():
    return q("SELECT COUNT(*) c FROM orders WHERE status='done'", one=True)["c"]


# ───────────────────────── الاشتراك الإجباري ─────────────────────────
def missing_channels(user_id):
    if user_id == ADMIN_ID:
        return []
    missing = []
    for ch in CHANNELS:
        try:
            m = bot.get_chat_member(ch, user_id)
            if m.status not in ("member", "administrator", "creator"):
                missing.append(ch)
        except Exception as e:
            logging.warning("تعذر فحص الاشتراك في %s: %s (تأكد أن البوت أدمن فيها)", ch, e)
            missing.append(ch)
    return missing


def sub_markup():
    kb = types.InlineKeyboardMarkup(row_width=1)
    for i, ch in enumerate(CHANNELS, 1):
        kb.add(types.InlineKeyboardButton(f"📢 القناة {i}", url=f"https://t.me/{ch.lstrip('@')}"))
    kb.add(types.InlineKeyboardButton("✅ تحققت من الاشتراك", callback_data="check_sub"))
    return kb


def reward_referrer(user_id):
    row = q("SELECT referred_by, ref_rewarded FROM users WHERE user_id=?", (user_id,), one=True)
    if row and row["referred_by"] and not row["ref_rewarded"]:
        q("UPDATE users SET ref_rewarded=1 WHERE user_id=?", (user_id,), commit=True)
        q(
            "UPDATE users SET points=points+? WHERE user_id=?",
            (REFERRAL_POINTS, row["referred_by"]),
            commit=True,
        )
        try:
            bot.send_message(
                row["referred_by"],
                f"🎉 انضم مستخدم جديد عبر رابطك! حصلت على {REFERRAL_POINTS} نقاط.",
            )
        except Exception:
            pass


# ───────────────────────── لوحات الأزرار ─────────────────────────
def contact_url():
    if ADMIN_USERNAME:
        return f"https://t.me/{ADMIN_USERNAME}"
    return f"tg://user?id={ADMIN_ID}"


def contact_btn():
    return types.InlineKeyboardButton("💬 تواصل معي", url=contact_url())


def main_menu():
    kb = types.InlineKeyboardMarkup(row_width=2)
    kb.add(
        types.InlineKeyboardButton("🛒 الخدمات", callback_data="services"),
        types.InlineKeyboardButton("📢 تمويل قناتك", callback_data="fund"),
    )
    kb.add(
        types.InlineKeyboardButton("🔵 توثيق حسابك", callback_data="verify"),
        types.InlineKeyboardButton("👤 حساب", callback_data="account"),
    )
    kb.add(
        types.InlineKeyboardButton("💰 المحفظة", callback_data="wallet"),
        types.InlineKeyboardButton("📦 طلباتي", callback_data="myorders"),
    )
    kb.add(
        types.InlineKeyboardButton("🔎 فحص الطلبات", callback_data="checkorder"),
        types.InlineKeyboardButton("📣 الإعلانات", callback_data="ads"),
    )
    kb.add(types.InlineKeyboardButton("🔐 استرداد الحسابات", callback_data="recover"))
    return kb


def back_markup(extra=None, back_cb="menu", back_text=BACK_TEXT):
    kb = types.InlineKeyboardMarkup(row_width=1)
    if extra:
        for b in extra:
            kb.add(b)
    kb.add(types.InlineKeyboardButton(back_text, callback_data=back_cb))
    return kb


def platforms_markup(keys, prefix, top=None):
    kb = types.InlineKeyboardMarkup(row_width=2)
    if top:
        kb.add(top)
    kb.add(*[types.InlineKeyboardButton(NAMES[k], callback_data=f"{prefix}:{k}") for k in keys])
    kb.add(types.InlineKeyboardButton(BACK_TEXT, callback_data="menu"))
    return kb


def welcome_text():
    return f"{WELCOME}\n\n✅ الطلبات التي أنجزناها ({done_count()}) طلب"


def edit(call, text, markup=None):
    try:
        bot.edit_message_text(
            text, call.message.chat.id, call.message.message_id, reply_markup=markup
        )
    except telebot.apihelper.ApiTelegramException as e:
        if "not modified" not in str(e):
            bot.send_message(call.message.chat.id, text, reply_markup=markup)


def send_menu(chat_id):
    bot.send_message(chat_id, welcome_text(), reply_markup=main_menu())


def send_sub_required(chat_id):
    bot.send_message(chat_id, SUB_TEXT, reply_markup=sub_markup())


# ───────────────────────── الإدارة والطلبات ─────────────────────────
def admin_order_kb(order_id):
    kb = types.InlineKeyboardMarkup()
    kb.add(
        types.InlineKeyboardButton("✅ قبول", callback_data=f"ord:accept:{order_id}"),
        types.InlineKeyboardButton("❌ رفض", callback_data=f"ord:reject:{order_id}"),
    )
    return kb


def user_line(u):
    return f"المستخدم: {u.first_name} | @{u.username or '-'} | {u.id}"


def notify_admin(text, kb, photo=None):
    try:
        if photo and len(text) <= 1000:
            bot.send_photo(ADMIN_ID, photo, caption=text, reply_markup=kb)
        else:
            bot.send_message(ADMIN_ID, text, reply_markup=kb)
            if photo:
                bot.send_photo(ADMIN_ID, photo)
    except Exception as e:
        logging.error("تعذر إشعار الأدمن: %s", e)


def order_admin_action(call, action, order_id):
    if call.from_user.id != ADMIN_ID:
        bot.answer_callback_query(call.id, "غير مصرح", show_alert=True)
        return
    order = q("SELECT * FROM orders WHERE id=?", (order_id,), one=True)
    if not order:
        bot.answer_callback_query(call.id, "الطلب غير موجود", show_alert=True)
        return

    new_status = {"accept": "accepted", "reject": "rejected", "done": "done"}[action]
    q("UPDATE orders SET status=? WHERE id=?", (new_status, order_id), commit=True)
    bot.answer_callback_query(call.id, STATUS_AR[new_status])

    notify = {
        "accept": f"✅ تم قبول طلبك #{order_id} وجاري التنفيذ.",
        "reject": f"❌ تم رفض طلبك #{order_id}. تواصل معي لمعرفة السبب.",
        "done": f"🎉 تم إنجاز طلبك #{order_id}. شكراً لثقتك بنا!",
    }[action]
    try:
        bot.send_message(order["user_id"], notify)
    except Exception:
        pass

    kb = None
    if action == "accept":
        kb = types.InlineKeyboardMarkup()
        kb.add(types.InlineKeyboardButton("✔️ تم الإنجاز", callback_data=f"ord:done:{order_id}"))

    base = (call.message.caption or call.message.text or "").split("\n\nالحالة:")[0]
    new_text = f"{base}\n\nالحالة: {STATUS_AR[new_status]}"
    try:
        if call.message.content_type == "text":
            bot.edit_message_text(new_text, call.message.chat.id, call.message.message_id, reply_markup=kb)
        else:
            bot.edit_message_caption(new_text, call.message.chat.id, call.message.message_id, reply_markup=kb)
    except Exception:
        pass


# ───────────────────────── نماذج جمع الطلبات ─────────────────────────
def start_flow(chat_id, user, flow, title):
    ctx = {"flow": flow, "title": title, "data": {}, "photo": None, "user": user}
    ask_step(chat_id, ctx, 0)


def ask_step(chat_id, ctx, idx):
    _, prompt, _ = FLOWS[ctx["flow"]][idx]
    msg = bot.send_message(
        chat_id,
        f"{prompt}\n\nللإلغاء اضغط «رجوع» أو أرسل /cancel",
        reply_markup=back_markup(),
    )
    bot.register_next_step_handler(msg, on_step, ctx, idx)


def on_step(message, ctx, idx):
    chat_id = message.chat.id
    if message.text and message.text.startswith("/"):
        bot.send_message(chat_id, "تم إلغاء الطلب.", reply_markup=back_markup())
        return

    key, _, kind = FLOWS[ctx["flow"]][idx]
    if kind == "text":
        if not message.text:
            bot.send_message(chat_id, "أرسل نصاً من فضلك.")
            bot.register_next_step_handler(message, on_step, ctx, idx)
            return
        ctx["data"][key] = message.text.strip()[:900]
    else:
        if not message.photo:
            bot.send_message(chat_id, "أرسل صورة (سكرين) من فضلك.")
            bot.register_next_step_handler(message, on_step, ctx, idx)
            return
        ctx["photo"] = message.photo[-1].file_id

    if idx + 1 < len(FLOWS[ctx["flow"]]):
        ask_step(chat_id, ctx, idx + 1)
    else:
        finish_flow(chat_id, ctx)


def finish_flow(chat_id, ctx):
    user = ctx["user"]
    lines = [f"{LABELS[k]}: {v}" for k, v in ctx["data"].items()]
    if ctx["photo"]:
        lines.append("الصورة: مرفقة")
    details = "\n".join(lines)

    order_id = q(
        "INSERT INTO orders(user_id,service,link) VALUES(?,?,?)",
        (user.id, ctx["title"], details),
        commit=True,
    )
    text = (
        f"📥 طلب جديد #{order_id}\n"
        f"القسم: {ctx['title']}\n\n"
        f"{details}\n\n"
        f"{user_line(user)}"
    )
    notify_admin(text, admin_order_kb(order_id), ctx["photo"])

    bot.send_message(
        chat_id,
        f"✅ تم استلام طلبك رقم #{order_id}.\n"
        "اضغط «💬 تواصل معي» لإكمال الطلب، ويمكنك متابعته من «🔎 فحص الطلبات».",
        reply_markup=back_markup([contact_btn()]),
    )


# ───────────────────────── فحص الطلبات ─────────────────────────
def got_check(message):
    if not message.text or not message.text.strip().isdigit():
        bot.send_message(message.chat.id, "رقم الطلب غير صحيح.", reply_markup=back_markup())
        return
    oid = int(message.text.strip())
    if message.from_user.id == ADMIN_ID:
        order = q("SELECT * FROM orders WHERE id=?", (oid,), one=True)
    else:
        order = q("SELECT * FROM orders WHERE id=? AND user_id=?", (oid, message.from_user.id), one=True)
    if not order:
        bot.send_message(message.chat.id, "لم أجد طلباً بهذا الرقم.", reply_markup=back_markup())
        return
    bot.send_message(
        message.chat.id,
        f"📦 الطلب #{order['id']}\n"
        f"الخدمة: {order['service']}\n"
        f"الحالة: {STATUS_AR.get(order['status'], order['status'])}\n"
        f"التاريخ: {order['created_at']}",
        reply_markup=back_markup(),
    )


# ───────────────────────── /start ─────────────────────────
@bot.message_handler(commands=["start"])
def cmd_start(message):
    ref = None
    parts = message.text.split()
    if len(parts) > 1 and parts[1].isdigit():
        ref = int(parts[1])
        if not q("SELECT 1 FROM users WHERE user_id=?", (ref,), one=True):
            ref = None
    upsert_user(message.from_user, ref)

    if missing_channels(message.from_user.id):
        send_sub_required(message.chat.id)
        return
    reward_referrer(message.from_user.id)
    send_menu(message.chat.id)


# ───────────────────────── معالج الأزرار ─────────────────────────
@bot.callback_query_handler(func=lambda c: True)
def on_callback(call):
    data = call.data
    uid = call.from_user.id
    chat_id = call.message.chat.id

    # أزرار الأدمن
    if data.startswith("ord:"):
        _, action, oid = data.split(":")
        order_admin_action(call, action, int(oid))
        return
    if data.startswith("adm:"):
        admin_panel_action(call, data.split(":")[1])
        return

    if data == "check_sub":
        if missing_channels(uid):
            bot.answer_callback_query(call.id, "لم تشترك في جميع القنوات بعد ❗", show_alert=True)
            return
        bot.answer_callback_query(call.id, "تم التحقق ✅")
        reward_referrer(uid)
        edit(call, welcome_text(), main_menu())
        return

    # فحص الاشتراك قبل أي زر آخر
    if missing_channels(uid):
        bot.answer_callback_query(call.id)
        edit(call, SUB_TEXT, sub_markup())
        return

    bot.answer_callback_query(call.id)
    bot.clear_step_handler_by_chat_id(chat_id)

    if data == "menu":
        edit(call, welcome_text(), main_menu())

    # ───── الخدمات ─────
    elif data == "services":
        top = types.InlineKeyboardButton("🎁 الخدمات المجانية", callback_data="free")
        edit(
            call,
            "🛒 متجر أشز للخدمات\nاختر الخدمة التي تريدها",
            platforms_markup(SERVICES_ORDER, "svc", top),
        )

    elif data == "free":
        edit(call, FREE_TEXT, back_markup([contact_btn()], "services", "🔙 رجوع للخدمات"))

    elif data.startswith("svc:"):
        key = data.split(":")[1]
        if key in NAMES:
            start_flow(chat_id, call.from_user, "service", f"خدمة - {NAMES[key]}")

    # ───── تمويل قناتك ─────
    elif data == "fund":
        start_flow(chat_id, call.from_user, "fund", "تمويل قناة")

    # ───── توثيق حسابك ─────
    elif data == "verify":
        edit(
            call,
            "🔵 توثيق حسابك\n\nاختر المنصة التي تريد توثيق حسابك عليها:",
            platforms_markup(VERIFY_ORDER, "vp"),
        )

    elif data.startswith("vp:"):
        key = data.split(":")[1]
        if key not in VERIFY:
            return
        plans = VERIFY[key]
        if plans is None:
            edit(
                call,
                f"{NAMES[key]}\n\n⚠️ توثيق {NAMES[key]} غير متوفر حالياً.",
                back_markup(back_cb="verify", back_text="🔙 رجوع للمنصات"),
            )
            return
        kb = types.InlineKeyboardMarkup(row_width=1)
        for i, (label, price) in enumerate(plans):
            kb.add(
                types.InlineKeyboardButton(
                    f"{label} — {price:,} دينار", callback_data=f"vd:{key}:{i}"
                )
            )
        kb.add(types.InlineKeyboardButton("🔙 رجوع للمنصات", callback_data="verify"))
        kb.add(types.InlineKeyboardButton(BACK_TEXT, callback_data="menu"))
        edit(
            call,
            f"🔵 توثيق {NAMES[key]}\n\nاختر المدة (الأسعار بالدينار العراقي):",
            kb,
        )

    elif data.startswith("vd:"):
        _, key, idx = data.split(":")
        plans = VERIFY.get(key)
        if not plans or int(idx) >= len(plans):
            return
        label, price = plans[int(idx)]
        service = f"توثيق {NAMES[key]} - {label} ({price:,} دينار)"
        order_id = q(
            "INSERT INTO orders(user_id,service,link) VALUES(?,?,?)",
            (uid, service, "-"),
            commit=True,
        )
        notify_admin(
            f"📥 طلب توثيق #{order_id}\n"
            f"الخدمة: {service}\n"
            f"{user_line(call.from_user)}\n\n"
            "بانتظار وصول الإيصال في محادثتك الخاصة.",
            admin_order_kb(order_id),
        )
        edit(
            call,
            f"✅ اخترت: توثيق {NAMES[key]} — {label}\n"
            f"💵 المبلغ: {price:,} دينار عراقي\n\n"
            f"{PAY_INFO}\n\n"
            "⏱ مدة التنفيذ من دقيقة إلى 15 دقيقة بعد الدفع.\n\n"
            f"بعد التحويل اضغط «💬 تواصل معي» وأرسل صورة الإيصال مع رقم طلبك #{order_id}.",
            back_markup([contact_btn()], "verify", "🔙 رجوع للمنصات"),
        )

    # ───── الإعلانات ─────
    elif data == "ads":
        edit(call, "📣 الإعلانات\n\nاختر المنصة:", platforms_markup(ADS_ORDER, "adp"))

    elif data.startswith("adp:"):
        key = data.split(":")[1]
        if key in NAMES:
            start_flow(chat_id, call.from_user, "ads", f"إعلان - {NAMES[key]}")

    # ───── استرداد الحسابات ─────
    elif data == "recover":
        edit(call, "🔐 استرداد الحسابات\n\nاختر المنصة:", platforms_markup(RECOVER_ORDER, "rp"))

    elif data.startswith("rp:"):
        key = data.split(":")[1]
        if key in NAMES:
            kb = types.InlineKeyboardMarkup(row_width=2)
            kb.add(
                *[
                    types.InlineKeyboardButton(t, callback_data=f"rt:{key}:{i}")
                    for i, t in enumerate(RECOVER_TYPES)
                ]
            )
            kb.add(types.InlineKeyboardButton("🔙 رجوع للمنصات", callback_data="recover"))
            kb.add(types.InlineKeyboardButton(BACK_TEXT, callback_data="menu"))
            edit(call, f"🔐 استرداد حساب {NAMES[key]}\n\nاختر نوع المشكلة:", kb)

    elif data.startswith("rt:"):
        _, key, idx = data.split(":")
        if key in NAMES and int(idx) < len(RECOVER_TYPES):
            title = f"استرداد حساب - {NAMES[key]} - {RECOVER_TYPES[int(idx)]}"
            start_flow(chat_id, call.from_user, "recover", title)

    # ───── الحساب والمحفظة والطلبات ─────
    elif data == "account":
        u = q("SELECT * FROM users WHERE user_id=?", (uid,), one=True)
        refs = q("SELECT COUNT(*) c FROM users WHERE referred_by=? AND ref_rewarded=1", (uid,), one=True)["c"]
        orders = q("SELECT COUNT(*) c FROM orders WHERE user_id=?", (uid,), one=True)["c"]
        text = (
            "👤 حسابي\n\n"
            f"🆔 الآيدي: {uid}\n"
            f"⭐ النقاط: {u['points']}\n"
            f"👥 الإحالات: {refs}\n"
            f"📦 عدد الطلبات: {orders}\n\n"
            f"🔗 رابط الإحالة (كل مشترك جديد = {REFERRAL_POINTS} نقاط):\n"
            f"https://t.me/{BOT_USERNAME}?start={uid}"
        )
        edit(call, text, back_markup())

    elif data == "wallet":
        u = q("SELECT balance FROM users WHERE user_id=?", (uid,), one=True)
        text = (
            "💰 المحفظة\n\n"
            f"رصيدك الحالي: {u['balance']:g}\n\n"
            "لشحن المحفظة تواصل معي."
        )
        edit(call, text, back_markup([contact_btn()]))

    elif data == "myorders":
        rows = q("SELECT * FROM orders WHERE user_id=? ORDER BY id DESC LIMIT 10", (uid,), many=True)
        if not rows:
            text = "📦 طلباتي\n\nلا توجد طلبات حتى الآن."
        else:
            lines = [f"#{r['id']} • {r['service']} • {STATUS_AR.get(r['status'], r['status'])}" for r in rows]
            text = "📦 آخر طلباتك\n\n" + "\n".join(lines)
        edit(call, text, back_markup())

    elif data == "checkorder":
        edit(call, "🔎 | أرسل رقم الطلب", back_markup(back_text="رجوع"))
        bot.register_next_step_handler(call.message, got_check)


# ───────────────────────── لوحة الأدمن ─────────────────────────
def admin_kb():
    kb = types.InlineKeyboardMarkup(row_width=1)
    kb.add(
        types.InlineKeyboardButton("📊 إحصائيات", callback_data="adm:stats"),
        types.InlineKeyboardButton("📨 بث رسالة للجميع", callback_data="adm:broadcast"),
    )
    return kb


@bot.message_handler(commands=["admin"])
def cmd_admin(message):
    if message.from_user.id != ADMIN_ID:
        return
    bot.send_message(message.chat.id, "🛠 لوحة الأدمن", reply_markup=admin_kb())


def admin_panel_action(call, action):
    if call.from_user.id != ADMIN_ID:
        bot.answer_callback_query(call.id, "غير مصرح", show_alert=True)
        return
    bot.answer_callback_query(call.id)
    if action == "stats":
        users = q("SELECT COUNT(*) c FROM users", one=True)["c"]
        total = q("SELECT COUNT(*) c FROM orders", one=True)["c"]
        pending = q("SELECT COUNT(*) c FROM orders WHERE status='pending'", one=True)["c"]
        text = (
            "📊 الإحصائيات\n\n"
            f"👥 المستخدمون: {users}\n"
            f"📦 كل الطلبات: {total}\n"
            f"⏳ قيد المراجعة: {pending}\n"
            f"✅ المكتملة: {done_count()}"
        )
        bot.send_message(call.message.chat.id, text)
    elif action == "broadcast":
        msg = bot.send_message(call.message.chat.id, "أرسل نص الرسالة للبث، أو /cancel للإلغاء.")
        bot.register_next_step_handler(msg, do_broadcast)


def do_broadcast(message):
    if message.from_user.id != ADMIN_ID:
        return
    if not message.text or message.text.startswith("/"):
        bot.send_message(message.chat.id, "تم الإلغاء.")
        return
    ids = [r["user_id"] for r in q("SELECT user_id FROM users", many=True)]
    ok = 0
    for i in ids:
        try:
            bot.send_message(i, message.text)
            ok += 1
        except Exception:
            pass
        time.sleep(0.05)
    bot.send_message(message.chat.id, f"✅ تم الإرسال إلى {ok} من {len(ids)} مستخدم.")


@bot.message_handler(commands=["addbalance", "addpoints"])
def cmd_add(message):
    if message.from_user.id != ADMIN_ID:
        return
    parts = message.text.split()
    if len(parts) != 3:
        bot.send_message(message.chat.id, "الاستخدام: /addbalance <آيدي> <مبلغ>  أو  /addpoints <آيدي> <نقاط>")
        return
    try:
        uid, amount = int(parts[1]), float(parts[2])
    except ValueError:
        bot.send_message(message.chat.id, "قيم غير صحيحة.")
        return
    col = "balance" if parts[0] == "/addbalance" else "points"
    if not q("SELECT 1 FROM users WHERE user_id=?", (uid,), one=True):
        bot.send_message(message.chat.id, "المستخدم غير موجود.")
        return
    q(f"UPDATE users SET {col}={col}+? WHERE user_id=?", (amount, uid), commit=True)
    bot.send_message(message.chat.id, "✅ تم التحديث.")
    try:
        label = "رصيد محفظتك" if col == "balance" else "نقاطك"
        bot.send_message(uid, f"💰 تم تعديل {label}: {amount:+g}")
    except Exception:
        pass


# ───────────────────────── التشغيل ─────────────────────────
if __name__ == "__main__":
    logging.info("Bot @%s started", BOT_USERNAME)
    bot.infinity_polling(skip_pending=True, timeout=30, long_polling_timeout=30)
