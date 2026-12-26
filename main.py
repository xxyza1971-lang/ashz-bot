# -*- coding: utf-8 -*-
"""
ᴀꜱʜᴢ ┆أَشز - Telegram Bot (الدفعة الأولى: الأمان والأساس + تنزيل الفيديوهات)
المكتبة: pyTelegramBotAPI  |  قاعدة البيانات: SQLite

متغيرات البيئة (Railway -> Variables):
    BOT_TOKEN       توكن البوت (مطلوب)
    ADMIN_ID        آيدي الأدمن الرئيسي
    ADMIN_IDS       آيديات أدمن إضافيين مفصولة بفاصلة (اختياري)
    ADMIN_USERNAME  يوزرك بدون @ (لزر «تواصل معي»)
    PAY_INFO        نص بيانات الدفع (ماستر / آسيا)
    DB_PATH         مسار قاعدة البيانات (يفضل /data/ashz.db مع Volume)
    REFERRAL_POINTS نقاط الإحالة (الافتراضي 5)

أوامر الأدمن:
    /admin                      لوحة الأدمن
    /ban <آيدي>  /unban <آيدي>  حظر / فك حظر
    /hours <من> <إلى>           أوقات العمل بتوقيت العراق (مثال: /hours 10 23)
    /hours off                  إلغاء أوقات العمل
    /store open|close           فتح / غلق المتجر
    /backup                     نسخة احتياطية الآن
    /addbalance <آيدي> <مبلغ>   /addpoints <آيدي> <نقاط>
"""

import os
import time
import sqlite3
import logging
import tempfile
import threading
from datetime import datetime, timedelta, timezone

import telebot
from telebot import types
import downloader
import extras
import unlock_watch
import audio_tools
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

ADMINS = {ADMIN_ID}
for _x in os.getenv("ADMIN_IDS", "").replace(" ", "").split(","):
    if _x.lstrip("-").isdigit():
        ADMINS.add(int(_x))


def is_admin(uid):
    return uid in ADMINS


# قنوات الاشتراك الإجباري (البوت لازم يكون أدمن فيها)
CHANNELS = ["@x98lll", "@ioxill", "@k45ii"]

IRAQ_TZ = timezone(timedelta(hours=3))
RATE_LIMIT = 8      # أقصى عدد ضغطات
RATE_WINDOW = 10    # خلال كم ثانية

if not TOKEN:
    raise SystemExit("ضع BOT_TOKEN في متغيرات البيئة")

bot = telebot.TeleBot(TOKEN, parse_mode=None, threaded=True, num_threads=8)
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

BANNED_TEXT = "🚫 تم حظرك من استخدام البوت."
CLOSED_TEXT = "🔴 المتجر مغلق حالياً، نعود قريباً بإذن الله."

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

VERIFY_ORDER = ["instagram", "facebook", "whatsapp", "telegram", "twitter", "snapchat", "tiktok", "threads"]
ADS_ORDER = ["telegram", "tiktok", "instagram", "youtube", "facebook", "whatsapp", "twitter", "threads", "snapchat"]
RECOVER_ORDER = ["instagram", "facebook", "tiktok", "snapchat", "telegram", "whatsapp", "twitter", "threads"]
SERVICES_ORDER = [
    "tg_premium", "telegram", "instagram", "tiktok", "facebook", "youtube",
    "twitter", "whatsapp", "snapchat", "threads", "tg_reactions",
]

# أزرار الخدمات داخل كل منصة في قسم «الخدمات» (عدّل الأسماء كما تريد)
# - نص عادي: يفتح الطلب (رابط ثم كمية)
# - ("اسم", [قائمة]): يفتح أزرار فرعية
# - ("اسم", "poll"): تصويت استطلاع (رابط ثم رقم الخيار ثم كمية)
SERVICE_ITEMS = {
    "instagram": [
        "متابعين", "إعجابات", "إعجابات بث مباشر", "مشاهدات ريلز", "مشاهدات قصة",
        "تعليقات إيجابية", "تعليقات سلبية", "مشاركات", "حفظ", "ريبوست", "تصويت ستوري",
    ],
    "tiktok": ["متابعين", "إعجابات فيديو", "مشاهدات فيديو", "مشاركات فيديو", "حفظ فيديو"],
    "youtube": ["مشتركين", "إعجابات فيديو", "مشاهدات"],
    "twitter": ["متابعين", "مشاهدات تغريدات"],
    "facebook": [
        "متابعين صفحة/حساب", "أعضاء مجموعة", "لايكات فيديو", "مشاركات منشور",
        ("تفاعلات منشور", ["👍 إعجاب", "❤️ حب", "🤗 اهتمام", "😮 واو", "😂 ضحك", "😭 حزن", "😡 غضب"]),
    ],
    "whatsapp": ["أعضاء قناة", ("تصويت استطلاع", "poll")],
    "telegram": [
        "مشتركين", "أعضاء كروب", "مشتركين بوت", "مشاهدات منشورات", "مشاهدات قصة",
        "مشاركات منشور", "تعليقات", ("تصويت استفتاء", "poll"),
    ],
    "tg_premium": ["أعضاء مميزين", "مشتركين بوت مميزين", "تعزيز قناة/كروب", "مشاهدات ستوري مميزين"],
    "tg_reactions": ["👍", "❤️", "😂", "😮", "😢", "🙏", "👏", "🔥", "🏆", "🎉"],
    "snapchat": ["متابعين", "مشاهدات قصة", "مشاهدات سبوتلايت"],
    "threads": ["متابعين", "إعجابات", "مشاركات"],
}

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

RECOVER_TYPES = ["مسروق", "مخترق", "معطل", "طعن", "نوع الباند"]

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
    "service_poll": [
        ("link", "🔗 أرسل رابط الاستطلاع أو المنشور:", "text"),
        ("opt", "🔢 أرسل رقم الخيار الذي تريد التصويت له:", "text"),
        ("qty", "🔢 أرسل عدد الأصوات المطلوبة:", "text"),
    ],
    "service_item": [
        ("link", "🔗 أرسل الرابط أو اليوزر المطلوب:", "text"),
        ("qty", "🔢 أرسل الكمية المطلوبة:", "text"),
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
    "opt": "رقم الخيار",
}

STATUS_AR = {
    "pending": "⏳ قيد المراجعة",
    "accepted": "🔄 قيد التنفيذ",
    "done": "✅ مكتمل",
    "rejected": "❌ مرفوض",
}

# ───────────────────────── قاعدة البيانات ─────────────────────────
_lock = threading.Lock()
_db_dir = os.path.dirname(DB_PATH)
if _db_dir:
    os.makedirs(_db_dir, exist_ok=True)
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
    q("CREATE TABLE IF NOT EXISTS banned(user_id INTEGER PRIMARY KEY)", commit=True)
    q("CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT)", commit=True)


init_db()


def get_setting(key, default=""):
    row = q("SELECT value FROM settings WHERE key=?", (key,), one=True)
    return row["value"] if row else default


def set_setting(key, value):
    q("INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)", (key, str(value)), commit=True)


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


# ───────────────────────── الحظر والإغلاق وأوقات العمل ─────────────────────────
def is_banned(uid):
    return q("SELECT 1 FROM banned WHERE user_id=?", (uid,), one=True) is not None


def store_open():
    return get_setting("store_open", "1") == "1"


def gate(uid):
    """يرجع نص المنع إن كان المستخدم ممنوعاً، وإلا None."""
    if is_admin(uid):
        return None
    if is_banned(uid):
        return BANNED_TEXT
    if not store_open():
        return CLOSED_TEXT
    return None


def parse_hours():
    v = get_setting("hours", "")
    try:
        a, b = v.split("-")
        return int(a), int(b)
    except Exception:
        return None


def in_work_hours():
    h = parse_hours()
    if not h:
        return True
    a, b = h
    if a == b:
        return True
    now = datetime.now(IRAQ_TZ).hour
    return (a <= now < b) if a < b else (now >= a or now < b)


def hours_notice():
    if in_work_hours():
        return ""
    a, b = parse_hours()
    return (
        f"\n\n⏰ نحن خارج أوقات العمل حالياً (من {a}:00 إلى {b}:00 بتوقيت العراق). "
        "سنرد عليك قريباً."
    )


_hits = {}


def rate_limited(uid):
    if is_admin(uid):
        return False
    now = time.time()
    arr = [t for t in _hits.get(uid, []) if now - t < RATE_WINDOW]
    arr.append(now)
    _hits[uid] = arr
    return len(arr) > RATE_LIMIT


# ───────────────────────── النسخ الاحتياطي ─────────────────────────
def make_backup_file():
    path = os.path.join(tempfile.gettempdir(), f"ashz_backup_{time.strftime('%Y%m%d_%H%M')}.db")
    with _lock:
        dest = sqlite3.connect(path)
        conn.backup(dest)
        dest.close()
    return path


def send_backup(chat_id):
    path = make_backup_file()
    try:
        with open(path, "rb") as f:
            bot.send_document(chat_id, f, caption="💾 نسخة احتياطية من قاعدة البيانات")
    finally:
        try:
            os.remove(path)
        except OSError:
            pass


def backup_loop():
    time.sleep(300)
    while True:
        try:
            send_backup(ADMIN_ID)
        except Exception as e:
            logging.error("فشل النسخ الاحتياطي: %s", e)
        time.sleep(24 * 3600)


# ───────────────────────── الاشتراك الإجباري ─────────────────────────
def missing_channels(user_id):
    if is_admin(user_id):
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
        types.InlineKeyboardButton("📥 تنزيل فيديو", callback_data="dl"),
        types.InlineKeyboardButton("🎵 تحويل الفيديو إلى أغاني", callback_data="v2a"),
    )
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
    kb.add(
        types.InlineKeyboardButton("🔐 استرداد الحسابات", callback_data="recover"),
        types.InlineKeyboardButton("📡 الراصد", callback_data="rd"),
    )
    kb.add(types.InlineKeyboardButton("راصد الحسابات", callback_data="uw:main"))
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
    extras.send_intro(chat_id)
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
    for aid in ADMINS:
        try:
            if photo and len(text) <= 1000:
                bot.send_photo(aid, photo, caption=text, reply_markup=kb)
            else:
                bot.send_message(aid, text, reply_markup=kb)
                if photo:
                    bot.send_photo(aid, photo)
        except Exception as e:
            logging.error("تعذر إشعار الأدمن %s: %s", aid, e)


def finalize_order(order_id, action, ref, reason=None):
    order = q("SELECT * FROM orders WHERE id=?", (order_id,), one=True)
    if not order:
        return
    new_status = {"accept": "accepted", "reject": "rejected", "done": "done"}[action]
    q("UPDATE orders SET status=? WHERE id=?", (new_status, order_id), commit=True)

    notify = {
        "accept": f"✅ تم قبول طلبك #{order_id} وجاري التنفيذ.",
        "reject": f"❌ تم رفض طلبك #{order_id}.",
        "done": f"🎉 تم إنجاز طلبك #{order_id}. شكراً لثقتك بنا!",
    }[action]
    if action == "reject":
        notify += f"\nالسبب: {reason}" if reason else "\nتواصل معي لمعرفة السبب."
    try:
        bot.send_message(order["user_id"], notify)
    except Exception:
        pass

    kb = None
    if action == "accept":
        kb = types.InlineKeyboardMarkup()
        kb.add(types.InlineKeyboardButton("✔️ تم الإنجاز", callback_data=f"ord:done:{order_id}"))

    new_text = f"{ref['base']}\n\nالحالة: {STATUS_AR[new_status]}"
    if reason:
        new_text += f"\nالسبب: {reason}"
    try:
        if ref["ctype"] == "text":
            bot.edit_message_text(new_text[:4000], ref["chat_id"], ref["message_id"], reply_markup=kb)
        else:
            bot.edit_message_caption(new_text[:1024], ref["chat_id"], ref["message_id"], reply_markup=kb)
    except Exception:
        pass


def order_admin_action(call, action, order_id):
    if not is_admin(call.from_user.id):
        bot.answer_callback_query(call.id, "غير مصرح", show_alert=True)
        return
    if not q("SELECT 1 FROM orders WHERE id=?", (order_id,), one=True):
        bot.answer_callback_query(call.id, "الطلب غير موجود", show_alert=True)
        return

    base = (call.message.caption or call.message.text or "").split("\n\nالحالة:")[0]
    ref = {
        "chat_id": call.message.chat.id,
        "message_id": call.message.message_id,
        "ctype": call.message.content_type,
        "base": base,
    }

    if action == "reject":
        bot.answer_callback_query(call.id)
        msg = bot.send_message(
            call.message.chat.id,
            f"✍️ اكتب سبب رفض الطلب #{order_id}\n(أو أرسل - لرفضه بدون سبب، أو /cancel للتراجع)",
        )
        bot.register_next_step_handler(msg, got_reject_reason, order_id, ref)
        return

    bot.answer_callback_query(call.id, {"accept": "✅ تم القبول", "done": "✅ تم الإنجاز"}[action])
    finalize_order(order_id, action, ref)


def got_reject_reason(message, order_id, ref):
    if not is_admin(message.from_user.id):
        return
    if not message.text or message.text.startswith("/"):
        bot.send_message(message.chat.id, "تم التراجع، لم يُرفض الطلب.")
        return
    txt = message.text.strip()
    reason = None if txt == "-" else txt[:200]
    finalize_order(order_id, "reject", ref, reason)
    bot.send_message(message.chat.id, f"✅ تم رفض الطلب #{order_id} وإشعار الزبون.")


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
    blocked = gate(message.from_user.id)
    if blocked:
        bot.send_message(chat_id, blocked)
        return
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
        "اضغط «💬 تواصل معي» لإكمال الطلب، ويمكنك متابعته من «🔎 فحص الطلبات»."
        + hours_notice(),
        reply_markup=back_markup([contact_btn()]),
    )


# ───────────────────────── فحص الطلبات ─────────────────────────
def got_check(message):
    if not message.text or not message.text.strip().isdigit():
        bot.send_message(message.chat.id, "رقم الطلب غير صحيح.", reply_markup=back_markup())
        return
    oid = int(message.text.strip())
    if is_admin(message.from_user.id):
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
    uid = message.from_user.id
    audio_tools.reset(uid)
    ref = None
    parts = message.text.split()
    if len(parts) > 1 and parts[1].isdigit():
        ref = int(parts[1])
        if not q("SELECT 1 FROM users WHERE user_id=?", (ref,), one=True):
            ref = None
    upsert_user(message.from_user, ref)

    blocked = gate(uid)
    if blocked:
        bot.send_message(message.chat.id, blocked)
        return
    if rate_limited(uid):
        return
    if missing_channels(uid):
        send_sub_required(message.chat.id)
        return
    reward_referrer(uid)
    send_menu(message.chat.id)


# ───────────────────────── تحويل الفيديو إلى أغاني ─────────────────────────
# يجب أن يبقى قبل معالج التنزيل والمعالج العام
audio_tools.setup(
    bot,
    q=q,
    gate=gate,
    back_markup=back_markup,
    missing_channels=missing_channels,
    send_sub_required=send_sub_required,
)

# ───────────────────────── تنزيل الفيديوهات ─────────────────────────
# يجب أن يبقى هذا السطر قبل معالج الأزرار العام أدناه
downloader.setup(
    bot,
    db_path=DB_PATH,
    admin_id=ADMIN_ID,
    is_admin=is_admin,
    gate=gate,
    missing_channels=missing_channels,
    send_sub_required=send_sub_required,
    back_markup=back_markup,
)


# ───────────────────────── معالج الأزرار ─────────────────────────
extras.setup(
    bot,
    q=q,
    is_admin=is_admin,
    gate=gate,
    missing_channels=missing_channels,
    send_sub_required=send_sub_required,
    back_markup=back_markup,
    status_ar=STATUS_AR,
    tz=IRAQ_TZ,
    get_setting=get_setting,
    set_setting=set_setting,
)

# مراقب الفك: يجب أن يبقى قبل معالج الأزرار العام
unlock_watch.setup(
    bot,
    q=q,
    gate=gate,
    is_admin=is_admin,
    back_markup=back_markup,
    get_setting=get_setting,
    set_setting=set_setting,
)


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

    blocked = gate(uid)
    if blocked:
        bot.answer_callback_query(call.id, blocked, show_alert=True)
        return
    if rate_limited(uid):
        bot.answer_callback_query(call.id, "⏳ تمهّل قليلاً")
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
            kb = types.InlineKeyboardMarkup(row_width=2)
            kb.add(
                *[
                    types.InlineKeyboardButton(
                        e if isinstance(e, str) else e[0], callback_data=f"si:{key}:{i}"
                    )
                    for i, e in enumerate(SERVICE_ITEMS.get(key, []))
                ]
            )
            kb.add(types.InlineKeyboardButton("✍️ طلب آخر", callback_data=f"si:{key}:x"))
            kb.add(types.InlineKeyboardButton("🔙 رجوع للخدمات", callback_data="services"))
            kb.add(types.InlineKeyboardButton(BACK_TEXT, callback_data="menu"))
            edit(call, f"{NAMES[key]}\n\nاختر الخدمة التي تريدها:", kb)

    elif data.startswith("si:"):
        _, key, idx = data.split(":")
        if key in NAMES:
            items = SERVICE_ITEMS.get(key, [])
            if idx == "x":
                start_flow(chat_id, call.from_user, "service", f"خدمة - {NAMES[key]}")
            elif idx.isdigit() and int(idx) < len(items):
                entry = items[int(idx)]
                if isinstance(entry, str):
                    start_flow(chat_id, call.from_user, "service_item", f"خدمة - {NAMES[key]} - {entry}")
                elif entry[1] == "poll":
                    start_flow(chat_id, call.from_user, "service_poll", f"خدمة - {NAMES[key]} - {entry[0]}")
                else:
                    kb = types.InlineKeyboardMarkup(row_width=2)
                    kb.add(
                        *[
                            types.InlineKeyboardButton(t, callback_data=f"ss:{key}:{idx}:{j}")
                            for j, t in enumerate(entry[1])
                        ]
                    )
                    kb.add(types.InlineKeyboardButton("🔙 رجوع", callback_data=f"svc:{key}"))
                    kb.add(types.InlineKeyboardButton(BACK_TEXT, callback_data="menu"))
                    edit(call, f"{NAMES[key]} - {entry[0]}\n\nاختر النوع:", kb)

    elif data.startswith("ss:"):
        _, key, idx, sub = data.split(":")
        items = SERVICE_ITEMS.get(key, [])
        if key in NAMES and idx.isdigit() and int(idx) < len(items):
            entry = items[int(idx)]
            if isinstance(entry, tuple) and isinstance(entry[1], list) and sub.isdigit() and int(sub) < len(entry[1]):
                title = f"خدمة - {NAMES[key]} - {entry[0]} - {entry[1][int(sub)]}"
                start_flow(chat_id, call.from_user, "service_item", title)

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
            f"بعد التحويل اضغط «💬 تواصل معي» وأرسل صورة الإيصال مع رقم طلبك #{order_id}."
            + hours_notice(),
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
def admin_text():
    h = parse_hours()
    hours = f"من {h[0]}:00 إلى {h[1]}:00" if h else "غير محددة"
    return (
        "🛠 لوحة الأدمن\n\n"
        f"المتجر: {'🟢 مفتوح' if store_open() else '🔴 مغلق'}\n"
        f"أوقات العمل: {hours}\n\n"
        "الأوامر:\n"
        "/ban <آيدي> • /unban <آيدي>\n"
        "/hours <من> <إلى> • /hours off\n"
        "/store open|close\n"
        "/backup\n"
        "/addbalance <آيدي> <مبلغ>\n"
        "/addpoints <آيدي> <نقاط>"
    )


def admin_kb():
    kb = types.InlineKeyboardMarkup(row_width=1)
    toggle = "🔴 إغلاق المتجر" if store_open() else "🟢 فتح المتجر"
    kb.add(
        types.InlineKeyboardButton("📊 إحصائيات", callback_data="adm:stats"),
        types.InlineKeyboardButton("📨 بث رسالة للجميع", callback_data="adm:broadcast"),
        types.InlineKeyboardButton(toggle, callback_data="adm:store"),
        types.InlineKeyboardButton("💾 نسخة احتياطية الآن", callback_data="adm:backup"),
    )
    return kb


@bot.message_handler(commands=["admin"])
def cmd_admin(message):
    if not is_admin(message.from_user.id):
        return
    bot.send_message(message.chat.id, admin_text(), reply_markup=admin_kb())


def admin_panel_action(call, action):
    if not is_admin(call.from_user.id):
        bot.answer_callback_query(call.id, "غير مصرح", show_alert=True)
        return
    bot.answer_callback_query(call.id)
    if action == "stats":
        users = q("SELECT COUNT(*) c FROM users", one=True)["c"]
        total = q("SELECT COUNT(*) c FROM orders", one=True)["c"]
        pending = q("SELECT COUNT(*) c FROM orders WHERE status='pending'", one=True)["c"]
        banned = q("SELECT COUNT(*) c FROM banned", one=True)["c"]
        text = (
            "📊 الإحصائيات\n\n"
            f"👥 المستخدمون: {users}\n"
            f"🚫 المحظورون: {banned}\n"
            f"📦 كل الطلبات: {total}\n"
            f"⏳ قيد المراجعة: {pending}\n"
            f"✅ المكتملة: {done_count()}"
        )
        text += "\n\n" + downloader.stats_text()
        bot.send_message(call.message.chat.id, text)
    elif action == "broadcast":
        msg = bot.send_message(call.message.chat.id, "أرسل نص الرسالة للبث، أو /cancel للإلغاء.")
        bot.register_next_step_handler(msg, do_broadcast)
    elif action == "store":
        set_setting("store_open", "0" if store_open() else "1")
        try:
            bot.edit_message_text(
                admin_text(), call.message.chat.id, call.message.message_id, reply_markup=admin_kb()
            )
        except Exception:
            pass
    elif action == "backup":
        try:
            send_backup(call.message.chat.id)
        except Exception as e:
            bot.send_message(call.message.chat.id, f"تعذر إنشاء النسخة: {e}")


def do_broadcast(message):
    if not is_admin(message.from_user.id):
        return
    if not message.text or message.text.startswith("/"):
        bot.send_message(message.chat.id, "تم الإلغاء.")
        return
    ids = [
        r["user_id"]
        for r in q("SELECT user_id FROM users WHERE user_id NOT IN (SELECT user_id FROM banned)", many=True)
    ]
    ok = 0
    for i in ids:
        try:
            bot.send_message(i, message.text)
            ok += 1
        except Exception:
            pass
        time.sleep(0.05)
    bot.send_message(message.chat.id, f"✅ تم الإرسال إلى {ok} من {len(ids)} مستخدم.")


@bot.message_handler(commands=["ban", "unban"])
def cmd_ban(message):
    if not is_admin(message.from_user.id):
        return
    parts = message.text.split()
    if len(parts) != 2 or not parts[1].isdigit():
        bot.send_message(message.chat.id, "الاستخدام: /ban <آيدي>  أو  /unban <آيدي>")
        return
    uid = int(parts[1])
    if is_admin(uid):
        bot.send_message(message.chat.id, "لا يمكن حظر أدمن.")
        return
    if parts[0] == "/ban":
        q("INSERT OR REPLACE INTO banned(user_id) VALUES(?)", (uid,), commit=True)
        bot.send_message(message.chat.id, f"🚫 تم حظر {uid}.")
    else:
        q("DELETE FROM banned WHERE user_id=?", (uid,), commit=True)
        bot.send_message(message.chat.id, f"✅ تم فك حظر {uid}.")


@bot.message_handler(commands=["hours"])
def cmd_hours(message):
    if not is_admin(message.from_user.id):
        return
    parts = message.text.split()
    if len(parts) == 2 and parts[1].lower() == "off":
        set_setting("hours", "")
        bot.send_message(message.chat.id, "✅ تم إلغاء أوقات العمل.")
        return
    if len(parts) == 3 and parts[1].isdigit() and parts[2].isdigit():
        a, b = int(parts[1]), int(parts[2])
        if 0 <= a <= 23 and 0 <= b <= 23:
            set_setting("hours", f"{a}-{b}")
            bot.send_message(message.chat.id, f"✅ أوقات العمل: من {a}:00 إلى {b}:00 بتوقيت العراق.")
            return
    bot.send_message(message.chat.id, "الاستخدام: /hours 10 23  أو  /hours off")


@bot.message_handler(commands=["store"])
def cmd_store(message):
    if not is_admin(message.from_user.id):
        return
    parts = message.text.split()
    if len(parts) == 2 and parts[1].lower() in ("open", "close"):
        set_setting("store_open", "1" if parts[1].lower() == "open" else "0")
        bot.send_message(message.chat.id, "🟢 المتجر مفتوح." if store_open() else "🔴 المتجر مغلق.")
    else:
        bot.send_message(message.chat.id, "الاستخدام: /store open  أو  /store close")


@bot.message_handler(commands=["backup"])
def cmd_backup(message):
    if not is_admin(message.from_user.id):
        return
    try:
        send_backup(message.chat.id)
    except Exception as e:
        bot.send_message(message.chat.id, f"تعذر إنشاء النسخة: {e}")


@bot.message_handler(commands=["addbalance", "addpoints"])
def cmd_add(message):
    if not is_admin(message.from_user.id):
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
    try:
        bot.set_my_commands([types.BotCommand("start", "رسالة البدء")])
        bot.set_chat_menu_button(menu_button=types.MenuButtonCommands())
    except Exception as e:
        logging.warning("تعذر تفعيل زر القائمة: %s", e)
    threading.Thread(target=backup_loop, daemon=True).start()
    downloader.start_background()
    bot.infinity_polling(skip_pending=True, timeout=30, long_polling_timeout=30)
