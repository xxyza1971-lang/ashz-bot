from keep_alive import keep_alive
import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton

keep_alive()

BOT_TOKEN = '9182955173:AAEKimMFFUrm2ryjCEZal78ThENsDarTgk4'
ADMIN_ID = 7457589748
CHANNEL_USERNAME = 'x98lll'
CHANNEL_LINK = 'https://t.me/x98lll'

bot = telebot.TeleBot(BOT_TOKEN)

def check_subscription(user_id):
    try:
        member = bot.get_chat_member(f"@{CHANNEL_USERNAME}", user_id)
        return member.status in ['member', 'administrator', 'creator']
    except Exception:
        return False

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
    btn_services = InlineKeyboardButton("🛍️ تصفح الخدمات", callback_data="services")
    btn_support = InlineKeyboardButton("💬 تواصل مع الدعم", callback_data="support")
    markup.add(btn_services, btn_support)
    text = (f"أهلاً بك {message.from_user.first_name} في بوت **أشز | ASHZ**.\n\n"
            "نوفر لك جميع الخدمات الرقمية وحلول السوشيال ميديا باحترافية.\n"
            "اختر من القائمة أدناه:")
    bot.send_message(message.chat.id, text, reply_markup=markup, parse_mode='Markdown')

@bot.callback_query_handler(func=lambda call: call.data == "check")
def callback_check(call):
    if check_subscription(call.from_user.id):
        bot.delete_message(call.message.chat.id, call.message.message_id)
        show_main_menu(call.message)
    else:
        bot.answer_callback_query(call.id, "❌ لم تشترك في القناة بعد!", show_alert=True)

@bot.callback_query_handler(func=lambda call: call.data == "services")
def callback_services(call):
    text = ("**🛍️ قائمة الخدمات المتوفرة:**\n\n"
            "نوفر جميع الخدمات الرقمية وحلول السوشيال ميديا بجودة عالية.\n\n"
            "لطلب خدمة معينة أو الاستفسار عن الأسعار، يرجى الضغط على زر (تواصل مع الدعم) وإرسال تفاصيل طلبك.")
    markup = InlineKeyboardMarkup()
    back_btn = InlineKeyboardButton("⬅️ رجوع", callback_data="back")
    support_btn = InlineKeyboardButton("💬 تواصل مع الدعم", callback_data="support")
    markup.add(support_btn)
    markup.add(back_btn)
    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup, parse_mode='Markdown')

@bot.callback_query_handler(func=lambda call: call.data == "back")
def callback_back(call):
    bot.delete_message(call.message.chat.id, call.message.message_id)
    show_main_menu(call.message)

@bot.callback_query_handler(func=lambda call: call.data == "support")
def callback_support(call):
    msg = bot.edit_message_text("💬 **تم تفعيل الدعم الفني.**\n\n"
                          "أرسل الآن رسالتك أو طلبك، وسنقوم بالرد عليك في أقرب وقت.",
                          call.message.chat.id, call.message.message_id, parse_mode='Markdown')
    bot.register_next_step_handler(msg, forward_to_admin)

def forward_to_admin(message):
    if message.content_type == 'text':
        user = message.from_user
        user_info = f"👤 **رسالة جديدة من:**\nالاسم: {user.first_name}\nاليوزر: @{user.username}\nالآيدي: `{user.id}`\n\n**محتوى الرسالة:**\n{message.text}"
        bot.send_message(ADMIN_ID, user_info, parse_mode='Markdown')
        bot.forward_message(ADMIN_ID, message.chat.id, message.message_id)
        bot.send_message(message.chat.id, "✅ تم إرسال رسالتك للإدارة، سيتم الرد عليك قريباً.")
        show_main_menu(message)
    else:
        bot.send_message(message.chat.id, "❌ عذراً، يمكنك إرسال النصوص فقط للدعم.")
        show_main_menu(message)

@bot.message_handler(func=lambda message: message.chat.id == ADMIN_ID and message.reply_to_message)
def admin_reply(message):
    try:
        client_id = message.reply_to_message.forward_from.id
        bot.send_message(client_id, f"📩 **رد من الإدارة:**\n\n{message.text}", parse_mode='Markdown')
        bot.send_message(ADMIN_ID, "✅ تم إرسال ردك للعميل بنجاح.")
    except Exception as e:
        bot.send_message(ADMIN_ID, "❌ خطأ: تأكد من أنك ترد على رسالة العميل المحولة.")

bot.infinity_polling()
