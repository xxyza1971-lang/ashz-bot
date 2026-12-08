import telebot
import sqlite3
import time
import re
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton
from keep_alive import keep_alive

keep_alive()

# ================= الإعدادات =================
BOT_TOKEN = '9182955173:AAHJGihew1WWGpDZWW32lZboBzFrzlTU0ZA' 
ADMIN_ID = 7457589748
BOT_USERNAME = 'x98lll_bot' 
CHANNEL_USERNAME = 'x98lll'
CHANNEL_LINK = 'https://t.me/x98lll'
INSTAGRAM_LINK = 'https://www.instagram.com/x.98'
TIKTOK_LINK = 'https://www.tiktok.com/@x.98lll'
SUPPORT_LINK = 'https://t.me/x98lll' 

bot = telebot.TeleBot(BOT_TOKEN)

# ================= قاعدة البيانات =================
def init_db():
    conn = sqlite3.connect('ashz_max.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, name TEXT, points INTEGER DEFAULT 0, invited_by INTEGER)''')
    c.execute('''CREATE TABLE IF NOT EXISTS orders (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, type TEXT, details TEXT, status TEXT, date TEXT)''')
    conn.commit()
    conn.close()

init_db()

def get_user(user_id):
    conn = sqlite3.connect('ashz_max.db')
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE id = ?", (user_id,))
    user = c.fetchone()
    conn.close()
    return user

def add_user(user_id, name, invited_by=None):
    conn = sqlite3.connect('ashz_max.db')
    c = conn.cursor()
    c.execute("INSERT OR IGNORE INTO users (id, name, invited_by) VALUES (?, ?, ?)", (user_id, name, invited_by))
    conn.commit()
    conn.close()

def add_points(user_id, points):
    conn = sqlite3.connect('ashz_max.db')
    c = conn.cursor()
    c.execute("UPDATE users SET points = points + ? WHERE id = ?", (points, user_id))
    conn.commit()
    conn.close()

def add_order(user_id, order_type, details):
    conn = sqlite3.connect('ashz_max.db')
    c = conn.cursor()
    date_str = time.strftime("%Y-%m-%d %H:%M")
    c.execute("INSERT INTO orders (user_id, type, details, status, date) VALUES (?, ?, ?, 'قيد الانتظار', ?)", (user_id, order_type, details, date_str))
    order_id = c.lastrowid
    conn.commit()
    conn.close()
    return order_id

# ================= الحالة =================
user_state = {}
admin_state = {}

PAYMENT_METHODS = "💳 <b>طرق الدفع المعتمدة:</b>\n1️⃣ زين كاش: 07700000000\n2️⃣ آسيا حوالة: 07700000000\n\nبعد الدفع، ارفع صورة الإيصال هنا لإكمال الطلب."

def check_subscription(user_id):
    try:
        member = bot.get_chat_member(f"@{CHANNEL_USERNAME}", user_id)
        return member.status in ['member', 'administrator', 'creator']
    except Exception:
        return False

# ================= الواجهات الفخمة (Reply Keyboards) =================
def main_menu_keyboard(user_id):
    markup = ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    
    btn_services = KeyboardButton("🛍️ الخدمات")
    btn_fund = KeyboardButton("📢 تمويل قناتك")
    btn_collect = KeyboardButton("💎 جمع نقاط")
    btn_transfer = KeyboardButton("🎁 تحويل نقاط")
    btn_code = KeyboardButton("🎟️ استخدام كود")
    btn_account = KeyboardButton("👤 الحساب")
    btn_check = KeyboardButton("🔍 فحص الطلب")
    btn_history = KeyboardButton("📜 طلباتي")
    btn_charge = KeyboardButton("💰 شحن نقاط")
    btn_status = KeyboardButton("📊 اكتمال الطلبات")
    
    btn_real_support = KeyboardButton("🥺 دعم حقيقي")
    btn_tg_support = KeyboardButton("✈️ دعم التليجرام")
    btn_terms = KeyboardButton("⚠️ شروط الاستخدام")
    btn_daily = KeyboardButton("🎁 هدية يومية")
    
    markup.add(btn_services, btn_fund)
    markup.add(btn_collect, btn_transfer)
    markup.add(btn_code, btn_account)
    markup.add(btn_check, btn_history)
    markup.add(btn_charge, btn_status)
    markup.add(btn_daily)
    markup.add(btn_real_support, btn_tg_support)
    markup.add(btn_terms)
    
    if user_id == ADMIN_ID:
        markup.add(KeyboardButton("👨‍💻 لوحة الإدارة"))
        
    return markup

def services_keyboard():
    markup = ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    
    btn_free = KeyboardButton("🎁 الخدمات المجانية")
    btn_premium = KeyboardButton("💎 تليجرام مميزين")
    btn_tg = KeyboardButton("✈️ تليجرام")
    btn_ig = KeyboardButton("📸 انستغرام")
    btn_tk = KeyboardButton("🎵 تيك توك")
    btn_yt = KeyboardButton("▶️ يوتيوب")
    btn_fb = KeyboardButton("📘 فيسبوك")
    btn_wa = KeyboardButton("🟢 واتساب")
    btn_tw = KeyboardButton("✖️ تويتر")
    btn_th = KeyboardButton("🧵 ثريدز")
    btn_sn = KeyboardButton("👻 سناب")
    btn_reactions = KeyboardButton("❤️ تفاعلات تليجرام")
    
    btn_back = KeyboardButton("⬅️ رجوع للقائمة الرئيسية")
    
    markup.add(btn_free)
    markup.add(btn_premium, btn_tg)
    markup.add(btn_ig, btn_tk)
    markup.add(btn_yt, btn_fb)
    markup.add(btn_wa, btn_tw)
    markup.add(btn_th, btn_sn)
    markup.add(btn_reactions)
    markup.add(btn_back)
    
    return markup

# ================= البداية والتحقق =================
@bot.message_handler(commands=['start'])
def send_welcome(message):
    args = message.text.split()
    invited_by = None
    if len(args) > 1 and args[1].isdigit():
        invited_by = int(args[1])
        if invited_by != message.from_user.id:
            add_points(invited_by, 50)

    add_user(message.from_user.id, message.from_user.first_name, invited_by)

    if not check_subscription(message.from_user.id):
        markup = InlineKeyboardMarkup(row_width=1)
        markup.add(
            InlineKeyboardButton("📢 1. اشترك في قناة التليجرام", url=CHANNEL_LINK),
            InlineKeyboardButton("📸 2. تابعني على إنستغرام", url=INSTAGRAM_LINK),
            InlineKeyboardButton("🎵 3. تابعني على تيك توك", url=TIKTOK_LINK),
            InlineKeyboardButton("✅ تحقق", callback_data="check")
        )
        bot.send_message(message.chat.id, "⚠️ يجب إكمال الخطوات الثلاث أولاً لاستخدام البوت:", reply_markup=markup)
    else:
        show_main_menu(message)

@bot.callback_query_handler(func=lambda call: call.data == "check")
def callback_check(call):
    if check_subscription(call.from_user.id):
        bot.delete_message(call.message.chat.id, call.message.message_id)
        show_main_menu(call.message)
    else:
        bot.answer_callback_query(call.id, "❌ لم تشترك في القناة بعد! يرجى الاشتراك ثم التحقق.", show_alert=True)

def show_main_menu(message):
    user = get_user(message.from_user.id)
    points = user[2] if user else 0
    text = (f"أهلاً بك في بوت <b>أشز | ASHZ</b> 🚀\n"
            f"🆔 ايديك: <code>{message.from_user.id}</code>\n"
            f"💎 عدد نقاطك: {points} نقطة\n\n"
            "اختر من القائمة أدناه:")
    bot.send_message(message.chat.id, text, reply_markup=main_menu_keyboard(message.from_user.id), parse_mode='HTML')

# ================= أزرار القائمة الرئيسية =================
@bot.message_handler(func=lambda message: message.text == "🛍️ الخدمات")
def menu_services_handler(message):
    bot.send_message(message.chat.id, "اهلاً بك في قسم الخدمات، اختر المنصة:", reply_markup=services_keyboard())

@bot.message_handler(func=lambda message: message.text == "⬅️ رجوع للقائمة الرئيسية")
def back_to_main_handler(message):
    show_main_menu(message)

@bot.message_handler(func=lambda message: message.text == "👤 الحساب")
def account_handler(message):
    user = get_user(message.from_user.id)
    points = user[2] if user else 0
    ref_link = f"https://t.me/{BOT_USERNAME}?start={message.from_user.id}"
    
    text = (f"👤 <b>حسابك:</b>\n"
            f"🆔 الآيدي: <code>{message.from_user.id}</code>\n"
            f"🌟 نقاطك الحالية: <b>{points}</b>\n\n"
            f"🎁 <b>نظام الإحالة:</b>\n"
            f"شارك الرابط التالي وستحصل على 50 نقطة لكل صديق ينضم:\n"
            f"<code>{ref_link}</code>")
    bot.send_message(message.chat.id, text, parse_mode='HTML')

@bot.message_handler(func=lambda message: message.text == "📜 طلباتي")
def history_handler(message):
    conn = sqlite3.connect('ashz_max.db')
    c = conn.cursor()
    c.execute("SELECT id, type, status, date FROM orders WHERE user_id = ? ORDER BY id DESC LIMIT 5", (message.from_user.id,))
    rows = c.fetchall()
    conn.close()
    
    if not rows: 
        text = "📜 لا يوجد لديك طلبات سابقة."
    else:
        text = "📜 <b>آخر 5 طلبات:</b>\n\n"
        for r in rows: 
            text += f"🔹 رقم الطلب: <code>{r[0]}</code>\nالخدمة: {r[1]}\nالحالة: <b>{r[2]}</b>\nالتاريخ: {r[3]}\n\n"
    
    bot.send_message(message.chat.id, text, parse_mode='HTML')

@bot.message_handler(func=lambda message: message.text == "🔍 فحص الطلب")
def check_order_handler(message):
    msg = bot.send_message(message.chat.id, "🔍 يرجى إرسال رقم الطلب للفحص:")
    bot.register_next_step_handler(msg, process_order_check)

def process_order_check(message):
    order_id = message.text.strip()
    conn = sqlite3.connect('ashz_max.db')
    c = conn.cursor()
    c.execute("SELECT status FROM orders WHERE id = ? AND user_id = ?", (order_id, message.from_user.id))
    res = c.fetchone()
    conn.close()
    
    if res:
        bot.send_message(message.chat.id, f"✅ حالة طلبك رقم ({order_id}):\n<b>{res[0]}</b>", parse_mode='HTML')
    else:
        bot.send_message(message.chat.id, "❌ لم يتم العثور على طلب بهذا الرقم يخص حسابك.")
    show_main_menu(message)

@bot.message_handler(func=lambda message: message.text in ["🥺 دعم حقيقي", "✈️ دعم التليجرام"])
def support_handler(message):
    bot.send_message(message.chat.id, f"💬 للتواصل مع الدعم الفني المباشر، يرجى مراسلة المدير:\n{SUPPORT_LINK}")

@bot.message_handler(func=lambda message: message.text == "⚠️ شروط الاستخدام")
def terms_handler(message):
    text = "⚠️ <b>شروط الاستخدام:</b>\n\n1. البوت غير مسؤول عن أي ضرر يلحق بالحساب.\n2. يمنع استخدام البوت لأغراض مخالفة.\n3. الدفع يتم عبر الإيصالات المعتمدة.\n4. في حالة رفض الطلب، يتم تعويضك بالنقاط."
    bot.send_message(message.chat.id, text, parse_mode='HTML')

# ================= طلب الخدمات ورفع الإيصال =================
@bot.message_handler(func=lambda message: message.text in [
    "🎁 الخدمات المجانية", "💎 تليجرام مميزين", "✈️ تليجرام", "📸 انستغرام", 
    "🎵 تيك توك", "▶️ يوتيوب", "📘 فيسبوك", "🟢 واتساب", "✖️ تويتر", 
    "🧵 ثريدز", "👻 سناب", "❤️ تفاعلات تليجرام"
])
def service_selected(message):
    service_name = message.text
    user_state[message.from_user.id] = service_name
    
    msg = bot.send_message(message.chat.id, f"✅ اخترت قسم: <b>{service_name}</b>\n\nيرجى إرسال تفاصيل طلبك (نوع الخدمة، الرابط أو اليوزر، والكمية المطلوبة):", parse_mode='HTML')
    bot.register_next_step_handler(msg, ask_for_receipt)

def ask_for_receipt(message):
    details = message.text
    user_state[message.from_user.id + 1] = details 
    
    msg = bot.send_message(message.chat.id, f"✅ تم تسجيل التفاصيل.\n\n{PAYMENT_METHODS}", parse_mode='HTML')
    bot.register_next_step_handler(msg, receive_receipt)

def receive_receipt(message):
    if not message.photo:
        bot.send_message(message.chat.id, "❌ يرجى إرسال صورة الإيصال (Screenshot).")
        return show_main_menu(message)
    
    user_id = message.from_user.id
    details = user_state.get(user_id + 1, "غير محدد")
    request_type = user_state.get(user_id, "طلب خدمة")
    
    order_id = add_order(user_id, request_type, details)
    add_points(user_id, 10)
    
    user_state.pop(user_id, None)
    user_state.pop(user_id + 1, None)

    bot.send_message(message.chat.id, f"✅ تم استلام طلبك بنجاح!\nرقم طلبك هو: <code>{order_id}</code>\nسيتم مراجعته من قبل الإدارة.", parse_mode='HTML')
    
    admin_msg = f"🔔 <b>طلب جديد + إيصال دفع</b>\n\n🆔 الطلب: <code>{order_id}</code>\n📌 النوع: {request_type}\n📝 التفاصيل: {details}\n👤 من: {message.from_user.first_name}\n🆔 المستخدم: <code>{user_id}</code>"
    bot.send_message(ADMIN_ID, admin_msg, parse_mode='HTML')
    bot.forward_message(ADMIN_ID, message.chat.id, message.message_id)
    
    show_main_menu(message)

# ================= لوحة الإدارة =================
@bot.message_handler(func=lambda message: message.text == "👨‍💻 لوحة الإدارة" and message.from_user.id == ADMIN_ID)
def admin_panel_handler(message):
    conn = sqlite3.connect('ashz_max.db')
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM users")
    users_count = c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM orders")
    orders_count = c.fetchone()[0]
    conn.close()
    
    markup = InlineKeyboardMarkup(row_width=1)
    markup.add(InlineKeyboardButton("📢 إرسال إذاعة للكل", callback_data="admin_broadcast"))
    markup.add(InlineKeyboardButton("⚙️ إدارة الطلبات (قيد الانتظار)", callback_data="admin_orders"))
    
    text = f"👨‍💻 <b>لوحة التحكم</b>\n\n👥 المستخدمين: {users_count}\n📦 الطلبات: {orders_count}"
    bot.send_message(message.chat.id, text, reply_markup=markup, parse_mode='HTML')

@bot.callback_query_handler(func=lambda call: call.data == "admin_broadcast" and call.from_user.id == ADMIN_ID)
def admin_broadcast(call):
    admin_state[ADMIN_ID] = 'broadcasting'
    bot.send_message(ADMIN_ID, "✍️ أرسل الآن الرسالة للإذاعة:")

@bot.message_handler(func=lambda message: message.chat.id == ADMIN_ID and admin_state.get(ADMIN_ID) == 'broadcasting')
def do_broadcast(message):
    admin_state[ADMIN_ID] = None
    conn = sqlite3.connect('ashz_max.db')
    c = conn.cursor()
    c.execute("SELECT id FROM users")
    users = c.fetchall()
    conn.close()
    
    count = 0
    for user in users:
        try:
            bot.send_message(user[0], f"📢 <b>إعلان:</b>\n\n{message.text}", parse_mode='HTML')
            count += 1
        except: pass
    bot.send_message(ADMIN_ID, f"✅ تم الإرسال لـ {count} مستخدم.")

@bot.callback_query_handler(func=lambda call: call.data == "admin_orders" and call.from_user.id == ADMIN_ID)
def admin_orders(call):
    conn = sqlite3.connect('ashz_max.db')
    c = conn.cursor()
    c.execute("SELECT id, type FROM orders WHERE status = 'قيد الانتظار' ORDER BY id ASC LIMIT 10")
    orders = c.fetchall()
    conn.close()
    
    markup = InlineKeyboardMarkup(row_width=1)
    if not orders:
        markup.add(InlineKeyboardButton("لا توجد طلبات قيد الانتظار", callback_data="no_orders"))
    else:
        for o in orders:
            markup.add(InlineKeyboardButton(f"طلب #{o[0]} - {o[1][:15]}", callback_data=f"manage_ord_{o[0]}"))
    
    bot.edit_message_text("⚙️ اختر طلباً لإدارته:", call.message.chat.id, call.message.message_id, reply_markup=markup, parse_mode='HTML')

@bot.callback_query_handler(func=lambda call: call.data.startswith("manage_ord_") and call.from_user.id == ADMIN_ID)
def manage_order(call):
    order_id = call.data.split("_")[2]
    markup = InlineKeyboardMarkup(row_width=2)
    markup.add(
        InlineKeyboardButton("✅ مكتمل", callback_data=f"ord_done_{order_id}"),
        InlineKeyboardButton("❌ رفض", callback_data=f"ord_rej_{order_id}")
    )
    markup.add(InlineKeyboardButton("⬅️ رجوع", callback_data="admin_orders"))
    bot.edit_message_text(f"إدارة الطلب #{order_id}، ماذا تريد أن تفعل؟", call.message.chat.id, call.message.message_id, reply_markup=markup)

@bot.callback_query_handler(func=lambda call: (call.data.startswith("ord_done_") or call.data.startswith("ord_rej_")) and call.from_user.id == ADMIN_ID)
def update_order_status(call):
    parts = call.data.split("_")
    status = "مكتمل ✅" if parts[1] == "done" else "مرفوض ❌"
    order_id = parts[2]
    
    conn = sqlite3.connect('ashz_max.db')
    c = conn.cursor()
    c.execute("UPDATE orders SET status = ? WHERE id = ?", (status, order_id))
    c.execute("SELECT user_id, type FROM orders WHERE id = ?", (order_id,))
    order_info = c.fetchone()
    conn.commit()
    conn.close()
    
    if order_info:
        try:
            bot.send_message(order_info[0], f"🔔 <b>تحديث بخصوص طلبك:</b>\n\nطلبك رقم <code>{order_id}</code> ({order_info[1]})\nالحالة الجديدة: <b>{status}</b>", parse_mode='HTML')
        except: pass

    bot.answer_callback_query(call.id, "تم التحديث وإشعار الزبون.")
    admin_orders(call)

# ================= الردود التلقائية والتحويل =================
@bot.message_handler(func=lambda message: message.chat.id == ADMIN_ID and message.reply_to_message)
def admin_reply(message):
    try:
        if message.reply_to_message.forward_from:
            client_id = message.reply_to_message.forward_from.id
            bot.send_message(client_id, f"📩 <b>رد الإدارة:</b>\n\n{message.text}", parse_mode='HTML')
    except: pass

@bot.message_handler(func=lambda message: message.chat.id != ADMIN_ID and not message.text.startswith('/'))
def auto_replies(message):
    if message.from_user.id in user_state:
        return # تجنب التعارض مع عمليات الشراء
    
    text = message.text.lower() if message.text else ""
    if "سلام" in text or "هلا" in text or "مرحبا" in text:
        bot.reply_to(message, "وعليكم السلام ورحمة الله 🌿\nأهلاً بك في بوت أشز. اختر من القائمة للبدء.")
    elif "بوت" in text:
        bot.reply_to(message, "لتصفح الخدمات اضغط على زر (🛍️ الخدمات) في الأسفل.")

print("بوت أشز الشامل يعمل الآن...")
bot.infinity_polling()
