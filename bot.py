from keep_alive import keep_alive
import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton

keep_alive()

# ================= الإعدادات =================
BOT_TOKEN = '9182955173:AAEKimMFFUrm2ryjCEZal78ThENsDarTgk4' # <--- ضع التوكن بين علامتي التنصيص
ADMIN_ID = 7457589748
CHANNEL_USERNAME = 'x98lll'
CHANNEL_LINK = 'https://t.me/x98lll'

bot = telebot.TeleBot(BOT_TOKEN)

# قواميس البيانات (مع الإيموجيات)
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

# ================= دوال المساعدة =================
def check_subscription(user_id):
    try:
        member = bot.get_chat_member(f"@{CHANNEL_USERNAME}", user_id)
        return member.status in ['member', 'administrator', 'creator']
    except Exception:
        return False

def get_back_button(callback_data):
    return InlineKeyboardButton("⬅️ رجوع", callback_data=callback_data)

# ================= البداية والقائمة الرئيسية =================
@bot.message_handler(commands=['start'])
def send_welcome(message):
    if not check_subscription(message.from_user.id):
        markup = InlineKeyboardMarkup()
        join_btn = InlineKeyboardButton("📢 اشترك في القناة أولاً", url=CHANNEL_LINK)
        check_btn = InlineKeyboardButton("✅ تحقق من الاشتراك", callback_data="check")
        markup.add(join_btn, check_btn)
        bot.send_message(message.chat.id, "عذراً عزيزي، للاستفادة من خدماتنا يجب عليك الاشتراك في قناتنا أولاً:", reply_markup=markup)
    else:
        show_main_menu(message)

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
    
    text = (f"✨ **أهلاً بك عزيزي {message.from_user.first_name}** ✨\n\n"
            "في البوت الرسمي لـ **أشز | ASHZ** 🚀\n"
            "نوفر لك جميع الخدمات الرقمية وحلول السوشيال ميديا باحترافية.\n\n"
            "اختر من القائمة أدناه للبدء:")
    
    bot.send_message(message.chat.id, text, reply_markup=markup, parse_mode='Markdown')

@bot.callback_query_handler(func=lambda call: call.data == "check")
def callback_check(call):
    if check_subscription(call.from_user.id):
        bot.delete_message(call.message.chat.id, call.message.message_id)
        show_main_menu(call.message)
    else:
        bot.answer_callback_query(call.id, "❌ لم تشترك في القناة بعد!", show_alert=True)

# ================= 1. قسم الخدمات =================
@bot.callback_query_handler(func=lambda call: call.data == "menu_services")
def show_services_menu(call):
    markup = InlineKeyboardMarkup(row_width=2)
    buttons = []
    for key, name in PLATFORMS.items():
        buttons.append(InlineKeyboardButton(name, callback_data=f"plat_{key}"))
    
    markup.add(*buttons)
    markup.add(get_back_button("back_main"))
    
    text = "🛍️ **اختر المنصة التي تريد الخدمة عليها:**"
    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup, parse_mode='Markdown')

@bot.callback_query_handler(func=lambda call: call.data.startswith("plat_"))
def show_platform_services(call):
    platform_key = call.data.split("_")[1]
    platform_name = PLATFORMS.get(platform_key, "المنصة")
    
    markup = InlineKeyboardMarkup(row_width=1)
    for idx, service in enumerate(PLATFORM_SERVICES):
        markup.add(InlineKeyboardButton(service, callback_data=f"srv_{platform_key}_{idx}"))
    
    markup.add(get_back_button("menu_services"))
    
    text = f"📌 **خدمات {platform_name}:**\n\nاختر الخدمة المطلوبة:"
    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup, parse_mode='Markdown')

@bot.callback_query_handler(func=lambda call: call.data.startswith("srv_"))
def handle_specific_service(call):
    _, platform_key, service_idx = call.data.split("_")
    platform_name = PLATFORMS.get(platform_key, "")
    service_name = PLATFORM_SERVICES[int(service_idx)]
    
    msg = bot.edit_message_text(
        f"✅ لقد اخترت: **{service_name}** على **{platform_name}**\n\n"
        "يرجى إرسال رابط حسابك (أو اليوزر) والكمية المطلوبة، وسيتم الرد عليك بأقرب وقت.",
        call.message.chat.id, call.message.message_id, parse_mode='Markdown'
    )
    bot.register_next_step_handler(msg, forward_to_admin, request_type=f"طلب خدمة: {service_name} - {platform_name}")

# ================= 2. قسم التوثيق =================
@bot.callback_query_handler(func=lambda call: call.data == "menu_verify")
def show_verify_menu(call):
    markup = InlineKeyboardMarkup(row_width=2)
    verify_platforms = ["ig", "tg", "tk", "sn", "fb", "wa"]
    buttons = [InlineKeyboardButton(PLATFORMS[p], callback_data=f"vfy_{p}") for p in verify_platforms]
    
    markup.add(*buttons)
    markup.add(get_back_button("back_main"))
    
    text = "👑 **قسم التوثيق (العلامة الزرقاء):**\n\nاختر المنصة التي تريد توثيق حسابك عليها:"
    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup, parse_mode='Markdown')

@bot.callback_query_handler(func=lambda call: call.data.startswith("vfy_"))
def handle_verify_request(call):
    platform_key = call.data.split("_")[1]
    platform_name = PLATFORMS.get(platform_key, "")
    
    msg = bot.edit_message_text(
        f"👑 **طلب توثيق حساب على {platform_name}**\n\n"
        "يرجى إرسال رابط الحساب (أو اليوزر) وشرح بسيط عن سبب طلب التوثيق، وسنقوم بالرد عليك فوراً.",
        call.message.chat.id, call.message.message_id, parse_mode='Markdown'
    )
    bot.register_next_step_handler(msg, forward_to_admin, request_type=f"طلب توثيق: {platform_name}")

# ================= 3. قسم استرداد الحسابات =================
@bot.callback_query_handler(func=lambda call: call.data == "menu_recovery")
def show_recovery_menu(call):
    markup = InlineKeyboardMarkup(row_width=2)
    recovery_platforms = ["ig", "tk", "fb", "tg", "wa", "tw", "sn", "th", "yt"]
    buttons = [InlineKeyboardButton(PLATFORMS[p], callback_data=f"rcv_{p}") for p in recovery_platforms]
    
    markup.add(*buttons)
    markup.add(get_back_button("back_main"))
    
    text = "🚨 **قسم استرداد الحسابات المسروقة أو المحظورة:**\n\nاختر المنصة التي تواجه بها مشكلة:"
    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup, parse_mode='Markdown')

@bot.callback_query_handler(func=lambda call: call.data.startswith("rcv_"))
def handle_recovery_request(call):
    platform_key = call.data.split("_")[1]
    platform_name = PLATFORMS.get(platform_key, "")
    
    msg = bot.edit_message_text(
        f"🚨 **استرداد حساب على {platform_name}**\n\n"
        "يرجى إرسال رابط أو يوزر الحساب، وشرح المشكلة (مسروق، محظور، إلخ)، وسنقوم بمساعدتك في أقرب وقت.",
        call.message.chat.id, call.message.message_id, parse_mode='Markdown'
    )
    bot.register_next_step_handler(msg, forward_to_admin, request_type=f"استرداد حساب: {platform_name}")

# ================= 4. الدعم الفني =================
@bot.callback_query_handler(func=lambda call: call.data == "menu_support")
def handle_support(call):
    msg = bot.edit_message_text("💬 **الدعم الفني**\n\nأرسل رسالتك أو استفسارك الآن وسيتم الرد عليك قريباً.", 
                                call.message.chat.id, call.message.message_id, parse_mode='Markdown')
    bot.register_next_step_handler(msg, forward_to_admin, request_type="استفسار عام")

@bot.callback_query_handler(func=lambda call: call.data == "back_main")
def back_to_main(call):
    bot.delete_message(call.message.chat.id, call.message.message_id)
    show_main_menu(call.message)

# ================= تحويل الرسائل للمدير =================
def forward_to_admin(message, request_type="رسالة عامة"):
    user = message.from_user
    
    # تجهيز الرسالة التي ستصل لك أنت
    admin_text = (
        f"🔔 **إشعار جديد**\n\n"
        f"📌 **النوع:** {request_type}\n"
        f"👤 **من:** {user.first_name}\n"
        f"🆔 **اليوزر:** @{user.username if user.username else 'لا يوجد'}\n"
        f"🆔 **الآيدي:** `{user.id}`\n\n"
        f"💬 **محتوى الرسالة:**\n{message.text}"
    )
    
    # إرسال الإشعار لك (بدون تنسيقات لكي لا يحدث خطأ)
    bot.send_message(ADMIN_ID, admin_text)
    
    # إرسال نسخة من الرسالة الأصلية لتتمكن من الرد عليها بـ Reply
    bot.forward_message(ADMIN_ID, message.chat.id, message.message_id)
    
    # الرد على العميل
    bot.send_message(message.chat.id, "✅ تم استلام طلبك وإرساله للإدارة. سيتم التواصل معك في أقرب وقت.")
    
    # إعادة عرض القائمة الرئيسية للعميل
    show_main_menu(message)

# ================= ردود الإدارة على العملاء =================
@bot.message_handler(func=lambda message: message.chat.id == ADMIN_ID and message.reply_to_message)
def admin_reply(message):
    try:
        # استخراج آيدي العميل من الرسالة المحولة
        if message.reply_to_message.forward_from:
            client_id = message.reply_to_message.forward_from.id
            bot.send_message(client_id, f"📩 **رد من الإدارة:**\n\n{message.text}")
            bot.send_message(ADMIN_ID, "✅ تم إرسال ردك للعميل بنجاح.")
        else:
            bot.send_message(ADMIN_ID, "❌ لا يمكن الرد: يبدو أن هذا العميل يحمي خصوصيته أو الرسالة ليست محولة.")
    except Exception as e:
        bot.send_message(ADMIN_ID, f"❌ حدث خطأ: {e}")

# تشغيل البوت
print("البوت يعمل الآن...")
bot.infinity_polling()
