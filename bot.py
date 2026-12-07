from keep_alive import keep_alive
import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton

keep_alive()

# ================= الإعدادات =================
# ⚠️ ضع التوكن الخاص بك هنا فقط
BOT_TOKEN = '9182955173:AAHJGihew1WWGpDZWW32lZboBzFrzlTU0ZA' 
ADMIN_ID = 7457589748

# روابط القنوات والحسابات
CHANNEL_USERNAME = 'x98lll'
CHANNEL_LINK = 'https://t.me/x98lll'
INSTAGRAM_LINK = 'https://www.instagram.com/x.98'
TIKTOK_LINK = 'https://www.tiktok.com/@x.98lll'

bot = telebot.TeleBot(BOT_TOKEN)

# قواميس البيانات
PLATFORMS = {
    "ig": "📸 إنستغرام",
    "tk": "🎵 تيك توك",
    "fb": "📘 فيسبوك",
    "yt": "▶️ يوتيوب",
    "sn": "👻 سناب شات",
    "th": "🧵 ثريدز",
    "tw": "✖️ تويتر (X)",
    "tg": "✈️ تليجرام",
    "wa": "🟢 واتساب"
}

PLATFORM_SERVICES = [
    "👥 متابعين حقيقيين",
    "💎 متابعين دعم حقيقي",
    "🤖 متابعين دعم وهمي",
    "❤️ لايكات بوست وريلز",
    "💬 تعليقات بوست وريلز",
    "📈 تفاعل ريلز وبوست عام",
    "👀 تفاعل ومشاهدات"
]

# دوال المساعدة
def check_subscription(user_id):
    try:
        member = bot.get_chat_member(f"@{CHANNEL_USERNAME}", user_id)
        return member.status in ['member', 'administrator', 'creator']
    except Exception:
        return False

def get_back_button(callback_data):
    return InlineKeyboardButton("⬅️ رجوع", callback_data=callback_data)

# البداية والقائمة الرئيسية (مع بوابة المتابعة)
@bot.message_handler(commands=['start'])
def send_welcome(message):
    if not check_subscription(message.from_user.id):
        markup = InlineKeyboardMarkup(row_width=1)
        
        join_tg = InlineKeyboardButton("📢 1. اشترك في قناة التليجرام", url=CHANNEL_LINK)
        join_ig = InlineKeyboardButton("📸 2. تابعني على إنستغرام", url=INSTAGRAM_LINK)
        join_tk = InlineKeyboardButton("🎵 3. تابعني على تيك توك", url=TIKTOK_LINK)
        check_btn = InlineKeyboardButton("✅ لقد قمت بالخطوات الثلاث، تحقق", callback_data="check")
        
        markup.add(join_tg, join_ig, join_tk, check_btn)
        
        text = (f"أهلاً بك عزيزي <b>{message.from_user.first_name}</b> 👋\n\n"
                "للاستفادة من خدمات بوت <b>أشز | ASHZ</b> 🚀، يجب عليك إكمال الخطوات التالية أولاً:\n"
                "1️⃣ الاشتراك في قناة التليجرام.\n"
                "2️⃣ متابعة حساب إنستغرام.\n"
                "3️⃣ متابعة حساب تيك توك.\n\n"
                "بعد إكمال الخطوات، اضغط على زر (تحقق) بالأسفل 👇")
        
        bot.send_message(message.chat.id, text, reply_markup=markup, parse_mode='HTML')
    else:
        show_main_menu(message)

@bot.callback_query_handler(func=lambda call: call.data == "check")
def callback_check(call):
    if check_subscription(call.from_user.id):
        bot.delete_message(call.message.chat.id, call.message.message_id)
        show_main_menu(call.message)
    else:
        bot.answer_callback_query(call.id, "❌ لم تشترك في القناة بعد! يرجى الاشتراك في التليجرام ثم التحقق.", show_alert=True)

def show_main_menu(message):
    markup = InlineKeyboardMarkup(row_width=2)
    markup.add(
        InlineKeyboardButton("🛍️ تصفح الخدمات", callback_data="menu_services"),
        InlineKeyboardButton("👑 توثيق الحسابات", callback_data="menu_verify")
    )
    markup.add(
        InlineKeyboardButton("🚨 استرداد الحسابات", callback_data="menu_recovery"),
        InlineKeyboardButton("💬 تواصل مع الدعم", callback_data="menu_support")
    )
    
    text = (f"✨ <b>أهلاً بك عزيزي {message.from_user.first_name}</b> ✨\n\n"
            "في البوت الرسمي لـ <b>أشز | ASHZ</b> 🚀\n"
            "نوفر لك جميع الخدمات الرقمية وحلول السوشيال ميديا باحترافية.\n\n"
            "اختر من القائمة أدناه للبدء:")
    
    bot.send_message(message.chat.id, text, reply_markup=markup, parse_mode='HTML')

# 1. قسم الخدمات
@bot.callback_query_handler(func=lambda call: call.data == "menu_services")
def show_services_menu(call):
    markup = InlineKeyboardMarkup(row_width=2)
    buttons = []
    for key, name in PLATFORMS.items():
        buttons.append(InlineKeyboardButton(name, callback_data=f"plat_{key}"))
    
    markup.add(*buttons)
    markup.add(get_back_button("back_main"))
    
    text = "🛍️ <b>اختر المنصة التي تريد الخدمة عليها:</b>"
    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup, parse_mode='HTML')

@bot.callback_query_handler(func=lambda call: call.data.startswith("plat_"))
def show_platform_services(call):
    platform_key = call.data.split("_")[1]
    platform_name = PLATFORMS.get(platform_key, "المنصة")
    
    markup = InlineKeyboardMarkup(row_width=1)
    for idx, service in enumerate(PLATFORM_SERVICES):
        markup.add(InlineKeyboardButton(service, callback_data=f"srv_{platform_key}_{idx}"))
    
    markup.add(get_back_button("menu_services"))
    
    text = f"📌 <b>خدمات {platform_name}:</b>\n\nاختر الخدمة المطلوبة:"
    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup, parse_mode='HTML')

@bot.callback_query_handler(func=lambda call: call.data.startswith("srv_"))
def handle_specific_service(call):
    _, platform_key, service_idx = call.data.split("_")
    platform_name = PLATFORMS.get(platform_key, "")
    service_name = PLATFORM_SERVICES[int(service_idx)]
    
    msg = bot.edit_message_text(
        f"✅ لقد اخترت: <b>{service_name}</b> على <b>{platform_name}</b>\n\n"
        "يرجى إرسال رابط حسابك (أو اليوزر) والكمية المطلوبة، وسيتم الرد عليك بأقرب وقت.",
        call.message.chat.id, call.message.message_id, parse_mode='HTML'
    )
    bot.register_next_step_handler(msg, forward_to_admin, request_type=f"طلب خدمة: {service_name} - {platform_name}")

# 2. قسم التوثيق
@bot.callback_query_handler(func=lambda call: call.data == "menu_verify")
def show_verify_menu(call):
    markup = InlineKeyboardMarkup(row_width=2)
    verify_platforms = ["ig", "tg", "tk", "sn", "fb", "wa"]
    buttons = [InlineKeyboardButton(PLATFORMS[p], callback_data=f"vfy_{p}") for p in verify_platforms]
    
    markup.add(*buttons)
    markup.add(get_back_button("back_main"))
    
    text = "👑 <b>قسم التوثيق (العلامة الزرقاء):</b>\n\nاختر المنصة التي تريد توثيق حسابك عليها:"
    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup, parse_mode='HTML')

@bot.callback_query_handler(func=lambda call: call.data.startswith("vfy_"))
def handle_verify_request(call):
    platform_key = call.data.split("_")[1]
    platform_name = PLATFORMS.get(platform_key, "")
    
    msg = bot.edit_message_text(
        f"👑 <b>طلب توثيق حساب على {platform_name}</b>\n\n"
        "يرجى إرسال رابط الحساب (أو اليوزر) وشرح بسيط عن سبب طلب التوثيق، وسنقوم بالرد عليك فوراً.",
        call.message.chat.id, call.message.message_id, parse_mode='HTML'
    )
    bot.register_next_step_handler(msg, forward_to_admin, request_type=f"طلب توثيق: {platform_name}")

# 3. قسم استرداد الحسابات
@bot.callback_query_handler(func=lambda call: call.data == "menu_recovery")
def show_recovery_menu(call):
    markup = InlineKeyboardMarkup(row_width=2)
    recovery_platforms = ["ig", "tk", "fb", "tg", "wa", "tw", "sn", "th", "yt"]
    buttons = [InlineKeyboardButton(PLATFORMS[p], callback_data=f"rcv_{p}") for p in recovery_platforms]
    
    markup.add(*buttons)
    markup.add(get_back_button("back_main"))
    
    text = "🚨 <b>قسم استرداد الحسابات المسروقة أو المحظورة:</b>\n\nاختر المنصة التي تواجه بها مشكلة:"
    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup, parse_mode='HTML')

@bot.callback_query_handler(func=lambda call: call.data.startswith("rcv_"))
def handle_recovery_request(call):
    platform_key = call.data.split("_")[1]
    platform_name = PLATFORMS.get(platform_key, "")
    
    msg = bot.edit_message_text(
        f"🚨 <b>استرداد حساب على {platform_name}</b>\n\n"
        "يرجى إرسال رابط أو يوزر الحساب، وشرح المشكلة (مسروق، محظور، إلخ)، وسنقوم بمساعدتك في أقرب وقت.",
        call.message.chat.id, call.message.message_id, parse_mode='HTML'
    )
    bot.register_next_step_handler(msg, forward_to_admin, request_type=f"استرداد حساب: {platform_name}")

# 4. الدعم الفني
@bot.callback_query_handler(func=lambda call: call.data == "menu_support")
def handle_support(call):
    msg = bot.edit_message_text("💬 <b>الدعم الفني</b>\n\nأرسل رسالتك أو استفسارك الآن وسيتم الرد عليك قريباً.", 
                                call.message.chat.id, call.message.message_id, parse_mode='HTML')
    bot.register_next_step_handler(msg, forward_to_admin, request_type="استفسار عام")

@bot.callback_query_handler(func=lambda call: call.data == "back_main")
def back_to_main(call):
    bot.delete_message(call.message.chat.id, call.message.message_id)
    show_main_menu(call.message)

# تحويل الرسائل للمدير
def forward_to_admin(message, request_type="رسالة عامة"):
    user = message.from_user
    
    # معالجة إذا أرسل المستخدم صورة أو ملف بدون نص
    user_text = message.text if message.text else "📎 [مرفق أو رسالة غير نصية]"
    
    admin_text = (
        f"🔔 <b>إشعار جديد</b>\n\n"
        f"📌 <b>النوع:</b> {request_type}\n"
        f"👤 <b>من:</b> {user.first_name}\n"
        f"🆔 <b>اليوزر:</b> @{user.username if user.username else 'لا يوجد'}\n"
        f"🆔 <b>الآيدي:</b> <code>{user.id}</code>\n\n"
        f"💬 <b>محتوى الرسالة:</b>\n{user_text}"
    )
    
    bot.send_message(ADMIN_ID, admin_text, parse_mode='HTML')
    try:
        bot.forward_message(ADMIN_ID, message.chat.id, message.message_id)
    except Exception:
        pass
        
    bot.send_message(message.chat.id, "✅ تم استلام طلبك وإرساله للإدارة. سيتم التواصل معك في أقرب وقت.")
    show_main_menu(message)

# ردود الإدارة على العملاء
@bot.message_handler(func=lambda message: message.chat.id == ADMIN_ID and message.reply_to_message)
def admin_reply(message):
    try:
        if message.reply_to_message.forward_from:
            client_id = message.reply_to_message.forward_from.id
            bot.send_message(client_id, f"📩 <b>رد من الإدارة:</b>\n\n{message.text}", parse_mode='HTML')
            bot.send_message(ADMIN_ID, "✅ تم إرسال ردك للعميل بنجاح.")
        else:
            bot.send_message(ADMIN_ID, "❌ لا يمكن الرد: يبدو أن هذا العميل يحمي خصوصيته أو الرسالة ليست محولة.")
    except Exception as e:
        bot.send_message(ADMIN_ID, f"❌ حدث خطأ: {e}")

print("البوت يعمل الآن...")
bot.infinity_polling()
