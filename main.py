# -*- coding: utf-8 -*-
"""
ᴀꜱʜᴢ ┆أَشز - Telegram Bot
المكتبة: pyTelegramBotAPI  |  قاعدة البيانات: SQLite

متغيرات البيئة (Railway -> Variables):
    BOT_TOKEN       توكن البوت (مطلوب)
    ADMIN_ID        آيدي الأدمن (الافتراضي 7457589748)
    ADMIN_USERNAME  يوزر الأدمن بدون @ (اختياري، لزر التواصل)
    PAY_INFO        نص بيانات الدفع (زين كاش / آسيا)
    DB_PATH         مسار قاعدة البيانات (الافتراضي ashz.db)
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
    "💳 طرق الدفع: زين كاش / آسيا\nتواصل مع الإدارة للحصول على رقم الدفع.",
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

# أقسام القائمة الرئيسية (عدّل النصوص والتفاصيل كما تريد)
SECTIONS = {
    "fund": (
        "📢 تمويل قناتك",
        "📢 تمويل قناتك\n\n"
        "نزوّد قناتك أو حسابك بمشتركين ومتابعين وتفاعل حقيقي وبجودة عالية.\n\n"
        "لتقديم الطلب اضغط «🛒 طلب الخدمة»، أو تواصل مع الإدارة لمعرفة الأسعار.",
    ),
    "verify": (
        "🔵 توثيق حسابك",
        "🔵 توثيق حسابك\n\n"
        "نساعدك في توثيق حساباتك على المنصات المختلفة.\n\n"
        "لتقديم الطلب اضغط «🛒 طلب الخدمة»، أو تواصل مع الإدارة لمعرفة التفاصيل والأسعار.",
    ),
    "ads": (
        "📣 الإعلانات",
        "📣 الإعلانات\n\n"
        "نقدّم خدمات الإعلانات والترويج لحساباتك ومنتجاتك.\n\n"
        "لتقديم الطلب اضغط «🛒 طلب الخدمة»، أو تواصل مع الإدارة لمعرفة التفاصيل والأسعار.",
    ),
    "recover": (
        "🔐 استرداد الحسابات",
        "🔐 استرداد الحسابات\n\n"
        "نساعدك في استرداد الحسابات المعطلة أو المسروقة.\n\n"
        "لتقديم الطلب اضغط «🛒 طلب الخدمة»، أو تواصل مع الإدارة لمعرفة التفاصيل.",
    ),
}

# منصات متجر الخدمات
PLATFORMS = {
    "instagram": ("📸 إنستغرام", None),
    "tiktok": ("🎵 تيك توك", None),
    "facebook": ("📘 فيسبوك", None),
    "youtube": ("▶️ يوتيوب", None),
    "telegram": ("✈️ تيليجرام", None),
    "twitter": ("𝕏 تويتر (إكس)", None),
    "snapchat": ("👻 سناب شات", None),
    "whatsapp": ("💬 واتساب", None),
    "threads": ("🧵 ثريدز", None),
    "games": (
        "🎮 الألعاب والشحن",
        "🎮 الألعاب والشحن\n\nشحن الألعاب والبطاقات بأسرع وقت.\n"
        "لتقديم الطلب اضغط «🛒 طلب الخدمة»، أو تواصل مع الإدارة لمعرفة الأسعار.",
    ),
    "telecom": (
        "📱 آسيا سيل وزين وأثير",
        "📱 آسيا سيل وزين وأثير\n\nشحن الرصيد وبطاقات الاتصالات.\n"
        "لتقديم الطلب اضغط «🛒 طلب الخدمة»، أو تواصل مع الإدارة لمعرفة الأسعار.",
    ),
    "itunes": (
        "🍎 آيتونز",
        "🍎 آيتونز\n\nبطاقات آيتونز بجميع الفئات.\n"
        "لتقديم الطلب اضغط «🛒 طلب الخدمة»، أو تواصل مع الإدارة لمعرفة الأسعار.",
    ),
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


def main_menu():
    kb = types.InlineKeyboardMarkup(row_width=2)
    kb.add(
        types.InlineKeyboardButton("🛒 الخدمات", callback_data="services"),
        types.InlineKeyboardButton("📢 تمويل قناتك", callback_data="sec:fund"),
    )
    kb.add(
        types.InlineKeyboardButton("🔵 توثيق حسابك", callback_data="sec:verify"),
        types.InlineKeyboardButton("👤 حساب", callback_data="account"),
    )
    kb.add(
        types.InlineKeyboardButton("💰 المحفظة", callback_data="wallet"),
        types.InlineKeyboardButton("📦 طلباتي", callback_data="myorders"),
    )
    kb.add(
        types.InlineKeyboardButton("🔎 فحص الطلبات", callback_data="checkorder"),
        types.InlineKeyboardButton("📣 الإعلانات", callback_data="sec:ads"),
    )
    kb.add(types.InlineKeyboardButton("🔐 استرداد الحسابات", callback_data="sec:recover"))
    return kb


def back_markup(extra=None):
    kb = types.InlineKeyboardMarkup(row_width=1)
    if extra:
        for b in extra:
            kb.add(b)
    kb.add(types.InlineKeyboardButton(BACK_TEXT, callback_data="menu"))
    return kb


def welcome_text():
    return f"{WELCOME}\n\n✅ الطلبات التي أنجزناها ({done_count()}) طلب"


def services_markup():
    kb = types.InlineKeyboardMarkup(row_width=2)
    btns = [
        types.InlineKeyboardButton(name, callback_data=f"svc:{key}")
        for key, (name, _) in PLATFORMS.items()
    ]
    kb.add(*btns)
    kb.add(types.InlineKeyboardButton(BACK_TEXT, callback_data="menu"))
    return kb


def service_name(key):
    if key in PLATFORMS:
        return PLATFORMS[key][0]
    if key in SECTIONS:
        return SECTIONS[key][0]
    return key


def platform_text(key):
    name, custom = PLATFORMS[key]
    if custom:
        return custom
    return (
        f"{name}\n\n"
        "خدمات المتابعين والمشاهدات واللايكات والتفاعل متوفرة لهذه المنصة.\n"
        "لتقديم الطلب اضغط «🛒 طلب الخدمة»، أو تواصل مع الإدارة لمعرفة الأسعار والتفاصيل."
    )


def order_buttons(key, back_cb=None):
    kb = types.InlineKeyboardMarkup(row_width=1)
    kb.add(types.InlineKeyboardButton("🛒 طلب الخدمة", callback_data=f"order:{key}"))
    kb.add(types.InlineKeyboardButton("💬 تواصل مع الإدارة", url=contact_url()))
    if back_cb:
        kb.add(types.InlineKeyboardButton("🔙 رجوع للخدمات", callback_data=back_cb))
    kb.add(types.InlineKeyboardButton(BACK_TEXT, callback_data="menu"))
    return kb


# ───────────────────────── دوال مساعدة للعرض ─────────────────────────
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


# ───────────────────────── الطلبات ─────────────────────────
def start_order(call, key):
    msg = bot.send_message(
        call.message.chat.id,
        f"🛒 طلب: {service_name(key)}\n\n"
        "أرسل الآن الرابط أو اليوزر المطلوب (حسابك / قناتك / المنشور)،\n"
        "ويمكنك كتابة التفاصيل والكمية معه.\n\n"
        "للإلغاء أرسل /cancel",
    )
    bot.register_next_step_handler(msg, got_link, key)


def got_link(message, key):
    if not message.text or message.text.startswith("/"):
        bot.send_message(message.chat.id, "تم إلغاء الطلب.", reply_markup=back_markup())
        return
    link = message.text.strip()
    msg = bot.send_message(
        message.chat.id,
        f"{PAY_INFO}\n\n"
        "بعد الدفع أرسل صورة إيصال الدفع هنا.\n"
        "للإلغاء أرسل /cancel",
    )
    bot.register_next_step_handler(msg, got_receipt, key, link)


def got_receipt(message, key, link):
    if message.text and message.text.startswith("/"):
        bot.send_message(message.chat.id, "تم إلغاء الطلب.", reply_markup=back_markup())
        return
    if message.content_type not in ("photo", "document"):
        msg = bot.send_message(message.chat.id, "أرسل صورة إيصال الدفع من فضلك، أو /cancel للإلغاء.")
        bot.register_next_step_handler(msg, got_receipt, key, link)
        return

    user = message.from_user
    order_id = q(
        "INSERT INTO orders(user_id,service,link) VALUES(?,?,?)",
        (user.id, service_name(key), link),
        commit=True,
    )

    caption = (
        f"📥 طلب جديد #{order_id}\n"
        f"الخدمة: {service_name(key)}\n"
        f"الرابط/التفاصيل: {link}\n"
        f"المستخدم: {user.first_name} | @{user.username or '-'} | {user.id}"
    )
    kb = types.InlineKeyboardMarkup()
    kb.add(
        types.InlineKeyboardButton("✅ قبول", callback_data=f"ord:accept:{order_id}"),
        types.InlineKeyboardButton("❌ رفض", callback_data=f"ord:reject:{order_id}"),
    )
    try:
        if message.content_type == "photo":
            bot.send_photo(ADMIN_ID, message.photo[-1].file_id, caption=caption, reply_markup=kb)
        else:
            bot.send_document(ADMIN_ID, message.document.file_id, caption=caption, reply_markup=kb)
    except Exception as e:
        logging.error("تعذر إرسال الطلب للأدمن: %s", e)

    bot.send_message(
        message.chat.id,
        f"✅ تم استلام طلبك رقم #{order_id} وسيتم مراجعته قريباً.\n"
        "يمكنك متابعته من «🔎 فحص الطلبات».",
        reply_markup=back_markup(),
    )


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
        "reject": f"❌ تم رفض طلبك #{order_id}. تواصل مع الإدارة لمعرفة السبب.",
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


# ───────────────────────── معالج الأزرار ─────────────────────────
@bot.callback_query_handler(func=lambda c: True)
def on_callback(call):
    data = call.data
    uid = call.from_user.id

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

    if data == "menu":
        edit(call, welcome_text(), main_menu())

    elif data == "services":
        edit(call, "🛒 متجر أشز للخدمات\nاختر المنصة لعرض الخدمات المتاحة", services_markup())

    elif data.startswith("svc:"):
        key = data.split(":")[1]
        if key in PLATFORMS:
            edit(call, platform_text(key), order_buttons(key, back_cb="services"))

    elif data.startswith("sec:"):
        key = data.split(":")[1]
        if key in SECTIONS:
            edit(call, SECTIONS[key][1], order_buttons(key))

    elif data.startswith("order:"):
        start_order(call, data.split(":")[1])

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
            "لشحن المحفظة تواصل مع الإدارة."
        )
        edit(call, text, back_markup([types.InlineKeyboardButton("💬 تواصل مع الإدارة", url=contact_url())]))

    elif data == "myorders":
        rows = q("SELECT * FROM orders WHERE user_id=? ORDER BY id DESC LIMIT 10", (uid,), many=True)
        if not rows:
            text = "📦 طلباتي\n\nلا توجد طلبات حتى الآن."
        else:
            lines = [f"#{r['id']} • {r['service']} • {STATUS_AR.get(r['status'], r['status'])}" for r in rows]
            text = "📦 آخر طلباتك\n\n" + "\n".join(lines)
        edit(call, text, back_markup())

    elif data == "checkorder":
        msg = bot.send_message(call.message.chat.id, "🔎 أرسل رقم الطلب الذي تريد فحصه:")
        bot.register_next_step_handler(msg, got_check)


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
