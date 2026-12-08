import json
import os
import sqlite3
import time
import telebot

bot = telebot.TeleBot(os.environ["BOT_TOKEN"])
ADMIN = 7457589748
CHANNEL = "@x98lll"

db = sqlite3.connect(os.getenv("DB_PATH", "ashz_max.db"), check_same_thread=False,
                     isolation_level=None)
db.execute("CREATE TABLE IF NOT EXISTS requests(id INTEGER PRIMARY KEY, user INTEGER,"
           " kind TEXT, status TEXT DEFAULT '⏳ تم الاستلام 10%', rating INTEGER)")
db.execute("CREATE TABLE IF NOT EXISTS links(msg INTEGER PRIMARY KEY, user INTEGER)")
db.execute("CREATE TABLE IF NOT EXISTS chats(user INTEGER PRIMARY KEY)")
state = {}
SECTIONS = {"services": "الخدمات", "ver": "التوثيق", "check": "فحص الطلب",
            "mine": "طلباتي", "me": "معلوماتي", "terms": "شروط الاستخدام",
            "new": "طلب جديد"}

KINDS = {"srv": "🛒 خدمة (تصميم / إدارة حساب)", "rec": "👤 استرداد حساب",
         "ver": "💎 توثيق حساب", "usr": "💳 يوزرات", "ads": "💰 إعلانات",
         "sup": "📊 الدعم"}


def btn(text, data, style="primary"):
    return {"text": text, "callback_data": data, "style": style}


def kb(*rows):
    return json.dumps({"inline_keyboard": list(rows)})


MENU = kb(
    [btn("🛒 الخدمات", "services", "success")],
    [btn("👤 استرداد حسابات", "new:rec")],
    [btn("💎 توثيق الحسابات", "ver"), btn("💱 فحص الطلب", "check")],
    [btn("💳 يوزرات ونقل", "new:usr"), btn("🪪 معلوماتي", "me")],
    [btn("🔍 شروط الاستخدام", "terms"), btn("📅 طلباتي", "mine")],
    [btn("💰 إعلانات", "new:ads"), btn("📊 الدعم / الوكيل", "new:sup")])


SERVICES = {"design": "🎨 تصميم منشورات", "video": "🎬 مونتاج فيديو",
            "manage": "📱 إدارة حسابات"}
BACK_ROW = [btn("↩️ رجوع", "menu", "danger")]
BACK = kb(BACK_ROW)


def joined(user):
    try:
        status = bot.get_chat_member(CHANNEL, user).status
        return status in ("creator", "administrator", "member")
    except Exception:
        return False


def show_menu(user):
    if joined(user):
        bot.send_message(user, "أهلاً بك في ᴀꜱʜᴢ ┆أَشز\nاختر من القائمة:", reply_markup=MENU)
        return
    bot.send_message(user, "اشترك في القناة أولاً، وتابعنا:\n"
                     "https://instagram.com/x.98\nhttps://tiktok.com/@x.98lll",
                     reply_markup=kb(
                         [{"text": "📢 القناة", "url": "https://t.me/x98lll"}],
                         [btn("✅ تحققت", "menu", "success")]))


history, frozen = {}, {}


def is_spam(update):
    # أكثر من 8 رسائل أو ضغطات خلال 10 ثوانٍ = تجميد دقيقة
    user, now = update.from_user.id, time.time()
    if user == ADMIN:
        return False
    if frozen.get(user, 0) > now:
        return True
    history[user] = [t for t in history.get(user, []) if now - t < 10] + [now]
    if len(history[user]) <= 8:
        return False
    frozen[user] = now + 60
    bot.send_message(user, "⛔ طلبات كثيرة، انتظر دقيقة.")
    return True


# يجب أن يبقى هذان المعالجان قبل بقية المعالجات
@bot.message_handler(func=is_spam, chat_types=["private"],
                     content_types=["text", "photo", "voice", "video", "document"])
def block_messages(m):
    pass


@bot.callback_query_handler(func=is_spam)
def block_clicks(c):
    bot.answer_callback_query(c.id, "انتظر قليلاً ⏳")


@bot.message_handler(commands=["start", "cancel"], chat_types=["private"])
def start(m):
    state.pop(m.from_user.id, None)
    show_menu(m.from_user.id)


@bot.callback_query_handler(func=lambda c: True)
def clicks(c):
    user = c.from_user.id
    action, _, value = c.data.partition(":")
    bot.answer_callback_query(c.id)

    if action == "st" and user == ADMIN:
        oid, code = value.split(":")
        status = {"w": "⚙️ جاري التنفيذ 50%", "d": "✅ مكتمل 100%", "x": "❌ مرفوض"}[code]
        row = db.execute("SELECT user FROM requests WHERE id=?", (oid,)).fetchone()
        if row:
            db.execute("UPDATE requests SET status=? WHERE id=?", (status, oid))
            stars = kb([btn(f"{n}⭐", f"rate:{oid}:{n}") for n in range(1, 6)])
            bot.send_message(row[0], f"طلبك #{oid}: {status}",
                             reply_markup=stars if code == "d" else None)
            bot.send_message(ADMIN, f"تم تحديث #{oid}: {status}")
        return
    if action == "rate":
        oid, n = value.split(":")
        db.execute("UPDATE requests SET rating=? WHERE id=? AND user=?", (n, oid, user))
        bot.send_message(user, "شكراً لتقييمك 🌟")
        bot.send_message(ADMIN, f"تقييم الطلب #{oid}: {n}/5")
        return

    state.pop(user, None)
    if user != ADMIN and action in SECTIONS and joined(user):
        section = SECTIONS[action]
        if action == "new":
            section += ": " + KINDS[value.split(":")[0]]
        note = bot.send_message(
            ADMIN, f"🔔 {c.from_user.first_name} (@{c.from_user.username}) | {user}\n"
            f"ضغط على: {section}\nاعمل Reply للتواصل معه.")
        db.execute("INSERT OR REPLACE INTO links VALUES(?,?)", (note.message_id, user))
    if action == "menu" or not joined(user):
        show_menu(user)
    elif action == "services":
        bot.send_message(user, "🤩 | مرحباً بك في قسم : الخدمات\n🟩 | اختر ما تريد ⬇️",
                         reply_markup=kb(*[[btn(name, f"new:srv:{key}")]
                                           for key, name in SERVICES.items()], BACK_ROW))
    elif action == "ver":
        bot.send_message(user, "التوثيق يتم عبر الطرق الرسمية، والموافقة بيد المنصة.\n"
                         "اختر المدة:", reply_markup=kb(
                             [btn("شهر", "new:ver:1"), btn("شهرين", "new:ver:2"),
                              btn("3 أشهر", "new:ver:3")], BACK_ROW))
    elif action == "new":
        kind, _, months = value.partition(":")
        state[user] = {"kind": kind, "step": "text", "months": months}
        bot.send_message(user, "أرسل اليوزر والرابط وشرح طلبك برسالة واحدة.\n"
                         "⚠️ لا ترسل كلمة المرور أو رمز التحقق.\nللإلغاء: /cancel", reply_markup=BACK)
    elif action == "check":
        state[user] = {"step": "check"}
        bot.send_message(user, "🔎 | أرسل رقم الطلب", reply_markup=BACK)
    elif action == "mine":
        rows = db.execute("SELECT id,kind,status FROM requests WHERE user=?"
                          " ORDER BY id DESC LIMIT 10", (user,)).fetchall()
        text = "\n".join(f"#{i} {KINDS[k]}: {s}" for i, k, s in rows)
        bot.send_message(user, text or "لا توجد طلبات بعد.")
    elif action == "me":
        count = db.execute("SELECT COUNT(*) FROM requests WHERE user=?", (user,)).fetchone()[0]
        bot.send_message(user, f"🪪 الآيدي: {user}\nعدد طلباتك: {count}")
    elif action == "terms":
        bot.send_message(user, "• لا نطلب كلمات المرور أو رموز التحقق.\n"
                         "• الاسترداد والتوثيق غير مضمونين، والقرار للمنصة.\n"
                         "• نخدم صاحب الحساب فقط.\n• اتفق على السعر قبل الدفع.")


def to_admin(user, message_id):
    sent = bot.copy_message(ADMIN, user, message_id)
    db.execute("INSERT OR REPLACE INTO links VALUES(?,?)", (sent.message_id, user))


def create_request(m, data):
    user = m.from_user.id
    oid = db.execute("INSERT INTO requests(user,kind) VALUES(?,?)",
                     (user, data["kind"])).lastrowid
    extra = data["months"]
    if extra in SERVICES:
        months = f"\nالخدمة: {SERVICES[extra]}"
    else:
        months = f"\nالمدة (أشهر): {extra}" if extra else ""
    info = bot.send_message(
        ADMIN, f"🔔 طلب #{oid}: {KINDS[data['kind']]}{months}\n"
        f"{m.from_user.first_name} (@{m.from_user.username}) | {user}\n\n"
        f"{data['text']}\n\nاعمل Reply على هذه الرسالة للرد.",
        reply_markup=kb([btn("⚙️ قبول", f"st:{oid}:w"),
                         btn("✅ مكتمل", f"st:{oid}:d", "success"),
                         btn("❌ رفض", f"st:{oid}:x", "danger")]))
    db.execute("INSERT OR REPLACE INTO links VALUES(?,?)", (info.message_id, user))
    if m.content_type == "photo":
        to_admin(user, m.message_id)
    bot.send_message(user, f"✅ وصل طلبك، رقمه #{oid}. سنتواصل معك هنا.")


@bot.message_handler(content_types=["text", "photo", "voice", "video", "document"],
                     chat_types=["private"])
def messages(m):
    user = m.from_user.id
    if user == ADMIN and m.reply_to_message:
        row = db.execute("SELECT user FROM links WHERE msg=?",
                         (m.reply_to_message.message_id,)).fetchone()
        if row:
            bot.copy_message(row[0], ADMIN, m.message_id)
            db.execute("INSERT OR IGNORE INTO chats VALUES(?)", (row[0],))
            bot.reply_to(m, "✅ وصل ردك")
            return
    data = state.get(user)
    if not data:
        has_request = db.execute("SELECT 1 FROM requests WHERE user=? UNION "
                                 "SELECT 1 FROM chats WHERE user=?", (user, user)).fetchone()
        if user != ADMIN and has_request and joined(user):
            to_admin(user, m.message_id)
        else:
            show_menu(user)
    elif data["step"] == "check":
        row = db.execute("SELECT status FROM requests WHERE id=? AND user=?",
                         ((m.text or "").lstrip("#"), user)).fetchone()
        state.pop(user)
        bot.send_message(user, row[0] if row else "لم أجد هذا الطلب.")
    elif data["step"] == "text":
        if not m.text:
            bot.send_message(user, "أرسل التفاصيل كتابةً أولاً.")
            return
        data["text"] = m.text[:3000]
        if data["kind"] in ("rec", "ver"):
            data["step"] = "photo"
            bot.send_message(user, "الآن أرسل لقطة شاشة للحساب:")
        else:
            create_request(m, state.pop(user))
    elif m.content_type == "photo":
        create_request(m, state.pop(user))
    else:
        bot.send_message(user, "أرسل صورة (سكرين) من فضلك.")


bot.infinity_polling()
