# -*- coding: utf-8 -*-
"""
مراقب الفك (Monitor) لبوت أَشز - وحدة مستقلة تُربط من main.py
تراقب يوزرات تيليجرام، وعند تحوّلها من محظورة/معطلة إلى نشطة تُرسل إشعاراً للمستخدم.
"""
import re
import time
import logging
import threading
from datetime import datetime, timezone

from telebot import types

log = logging.getLogger("unlock_watch")

CHECK_EVERY = 300          # ثانية بين كل دورة فحص
PER_USER_MAX = 50000       # حد الملف
BATCH_SLEEP = 0.4          # تأخير بين كل يوزر لتجنب حظر البوت من تيليجرام
USER_RE = re.compile(r"^@?([A-Za-z][A-Za-z0-9_]{4,31})$")

TEXTS = {
    "ar": {
        "title": "مراقب الفك",
        "main": "🔎 مراقب الفك",
        "single": "👤 مراقبة حساب مفرد\n\nأرسل اليوزر لمراقبته (مثال: @username):",
        "list": "📋 قائمة اليوزرات\n\nأرسل اليوزرات (كل يوزر في سطر) أو ارفع ملف txt:",
        "filter": "🔍 فلترة القائمة\n\nأرسل اليوزرات أو ارفع ملف txt (بحد أقصى 50,000) للفحص فقط بدون إضافة للمراقبة:",
        "band": "📡 مراقب الباند\n\nالحسابات المراقبة حالياً: {n}\n\nأرسل يوزر نشط أو قائمة أو ملف txt لمراقبته، وسيصلك إشعار فوري بالوقت والتفاصيل عند الباند.",
        "lang": "🌐 اللغة • اختيار اللغة\n\nاللغة الحالية: {cur}\n\nاختر لغة واجهة البوت المفضلة:",
        "added": "✅ تمت إضافة {n} يوزر للمراقبة.",
        "removed": "🗑 تم حذف {n} يوزر من قائمتك.",
        "none": "لا توجد حسابات مراقبة حالياً.",
        "mine": "📋 حساباتي المراقبة ({n}):\n{lines}",
        "invalid": "❌ لم أتعرف على أي يوزر صالح في رسالتك.",
        "filter_done": "🔍 نتيجة الفلترة:\nنشط: {active}\nمحظور/معطل: {banned}\nغير موجود: {missing}",
        "unlocked": "🔓 فُكّ الحظر عن @{u}\n⏱ المدة: {dur}\n🕒 الوقت: {t}\n👤 بواسطة: {by}",
        "cancel": "تم الإلغاء.",
        "limit": "📦 تجاوزت الحد (50,000 يوزر).",
    },
    "en": {
        "title": "Unlock Monitor",
        "main": "🔎 Unlock Monitor",
        "single": "👤 Single account monitor\n\nSend the username to monitor (e.g. @username):",
        "list": "📋 Username list\n\nSend usernames (one per line) or upload a txt file:",
        "filter": "🔍 Filter list\n\nSend usernames or upload a txt file (max 50,000) to check only, without monitoring:",
        "band": "📡 Ban monitor\n\nCurrently monitored: {n}\n\nSend an active username, a list or a txt file. You'll get an instant alert with time and details when unbanned.",
        "lang": "🌐 LANG • Language\n\nCurrent language: {cur}\n\nChoose the bot interface language:",
        "added": "✅ {n} username(s) added to monitoring.",
        "removed": "🗑 {n} username(s) removed from your list.",
        "none": "No monitored accounts yet.",
        "mine": "📋 My monitored accounts ({n}):\n{lines}",
        "invalid": "❌ No valid username found in your message.",
        "filter_done": "🔍 Filter result:\nActive: {active}\nBanned/disabled: {banned}\nNot found: {missing}",
        "unlocked": "🔓 Ban lifted for @{u}\n⏱ Duration: {dur}\n🕒 Time: {t}\n👤 Checked by: {by}",
        "cancel": "Cancelled.",
        "limit": "📦 Limit exceeded (50,000 usernames).",
    },
}

_bot = None
_q = None
_gate = None
_is_admin = None
_back = None
_get_setting = None
_set_setting = None
_pending = {}   # uid -> mode   (single | list | filter | band)
_state = {}     # uid -> {username: {"status": "active|banned|missing", "since": ts}}


def _lang(uid):
    return _get_setting(f"lang:{uid}", "ar") or "ar"


def _t(uid, key, **kw):
    return TEXTS[_lang(uid)][key].format(**kw)


def _now_str():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


# ───────────── التخزين ─────────────
def _init_db():
    _q("""CREATE TABLE IF NOT EXISTS unlock_watch(
            user_id INTEGER, username TEXT, status TEXT DEFAULT 'unknown',
            since INTEGER, added_at TEXT DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY(user_id, username))""", commit=True)


def _add(uid, usernames):
    for u in usernames:
        _q("INSERT OR IGNORE INTO unlock_watch(user_id,username) VALUES(?,?)", (uid, u), commit=True)


def _remove(uid, usernames):
    for u in usernames:
        _q("DELETE FROM unlock_watch WHERE user_id=? AND username=?", (uid, u), commit=True)


def _list(uid):
    return _q("SELECT username,status,since FROM unlock_watch WHERE user_id=? ORDER BY added_at DESC",
              (uid,), many=True)


def _count(uid):
    return _q("SELECT COUNT(*) c FROM unlock_watch WHERE user_id=?", (uid,), one=True)["c"]


# ───────────── تحليل المدخلات ─────────────
def parse_usernames(text):
    out, seen = [], set()
    for raw in re.split(r"[\s,;]+", text or ""):
        m = USER_RE.match(raw.strip())
        if m:
            u = m.group(1).lower()
            if u not in seen:
                seen.add(u)
                out.append(u)
        if len(out) > PER_USER_MAX:
            break
    return out


# ───────────── الفحص ─────────────
def check_username(username):
    """يرجع: active | banned | missing | unknown.
    تيليجرام لا يعطي حالة الحظر مباشرة، لذلك نعتمد على get_chat:
    - يوزر لحساب نشط: ينجح الطلب.
    - يوزر غير موجود: 'chat not found' => missing.
    - أي خطأ آخر متكرر يعتبر محظوراً/معطلاً (تقدير، لا يضمن الدقة)."""
    try:
        _bot.get_chat("@" + username)
        return "active"
    except Exception as e:
        msg = str(e).lower()
        if "not found" in msg or "username_not_occupied" in msg:
            return "missing"
        if "flood" in msg or "too many" in msg:
            time.sleep(5)
            return "unknown"
        return "banned"


def _run_check(uid, usernames):
    result = {"active": 0, "banned": 0, "missing": 0}
    for u in usernames:
        st = check_username(u)
        if st in result:
            result[st] += 1
        time.sleep(BATCH_SLEEP)
    return result


def _watch_loop():
    while True:
        time.sleep(CHECK_EVERY)
        try:
            rows = _q("SELECT user_id, username, status FROM unlock_watch", many=True)
            for r in rows:
                new = check_username(r["username"])
                if r["status"] == "banned" and new == "active":
                    _q("UPDATE unlock_watch SET status='active', since=? WHERE user_id=? AND username=?",
                       (int(time.time()), r["user_id"], r["username"]), commit=True)
                    try:
                        _bot.send_message(r["user_id"], _t(r["user_id"], "unlocked",
                                          u=r["username"], dur="-", t=_now_str(), by="Auto"))
                    except Exception:
                        pass
                elif new != "unknown" and new != r["status"]:
                    _q("UPDATE unlock_watch SET status=?, since=? WHERE user_id=? AND username=?",
                       (new, int(time.time()), r["user_id"], r["username"]), commit=True)
                time.sleep(BATCH_SLEEP)
        except Exception:
            log.exception("watch loop failed")


# ───────────── الواجهة ─────────────
def _menu_kb(uid):
    kb = types.InlineKeyboardMarkup(row_width=2)
    kb.add(types.InlineKeyboardButton("مفرد", callback_data="uw:single"),
           types.InlineKeyboardButton("قائمة", callback_data="uw:list"))
    kb.add(types.InlineKeyboardButton("فلترة قائمة", callback_data="uw:filter"),
           types.InlineKeyboardButton("مراقب الباند", callback_data="uw:band"))
    kb.add(types.InlineKeyboardButton("حساباتي", callback_data="uw:mine"))
    kb.add(types.InlineKeyboardButton("حذف حساب من قائمتي", callback_data="uw:del"))
    kb.add(types.InlineKeyboardButton("الإعدادات", callback_data="uw:settings"),
           types.InlineKeyboardButton("LANG • اللغة", callback_data="uw:lang"))
    return kb


def _back_kb(uid):
    return _back()


def _send_main(chat_id, uid):
    gif = _get_setting("unlock_gif", "")
    caption = f"‹ {TEXTS[_lang(uid)]['title']} ›"
    if gif:
        _bot.send_animation(chat_id, gif, caption=caption)
    else:
        _bot.send_message(chat_id, caption)
    _bot.send_message(chat_id, "⬇️", reply_markup=_menu_kb(uid))


def _ask(chat_id, uid, mode):
    _pending[uid] = mode
    text = _t(uid, "band", n=_count(uid)) if mode == "band" else _t(uid, mode)
    msg = _bot.send_message(chat_id, text, reply_markup=_back())
    _bot.register_next_step_handler(msg, _handle_input)


def _handle_input(m):
    uid = m.from_user.id
    mode = _pending.pop(uid, None)
    if not mode:
        return
    if m.text and m.text.startswith("/"):
        _bot.send_message(m.chat.id, _t(uid, "cancel"), reply_markup=_back())
        return
    text = m.text or ""
    if m.document and (m.document.file_name or "").lower().endswith(".txt"):
        raw = _bot.download_file(_bot.get_file(m.document.file_id).file_path)
        text = raw.decode("utf-8", "ignore")
    names = parse_usernames(text)
    if not names:
        _bot.send_message(m.chat.id, _t(uid, "invalid"), reply_markup=_back())
        return
    if len(names) > PER_USER_MAX:
        _bot.send_message(m.chat.id, _t(uid, "limit"), reply_markup=_back())
        return
    if mode == "single":
        names = names[:1]
    if mode == "filter":
        res = _run_check(uid, names)
        _bot.send_message(m.chat.id, _t(uid, "filter_done", active=res["active"],
                          banned=res["banned"], missing=res["missing"]), reply_markup=_back())
        return
    _add(uid, names)
    _bot.send_message(m.chat.id, _t(uid, "added", n=len(names)), reply_markup=_back())


def setup(bot, *, q, gate, is_admin, back_markup, get_setting, set_setting, unlock_gif_key="unlock_gif"):
    global _bot, _q, _gate, _is_admin, _back, _get_setting, _set_setting
    _bot, _q, _gate, _is_admin = bot, q, gate, is_admin
    _back = lambda: back_markup()
    _get_setting, _set_setting = get_setting, set_setting
    _init_db()
    threading.Thread(target=_watch_loop, daemon=True).start()

    @bot.callback_query_handler(func=lambda c: (c.data or "").startswith("uw:") or c.data == "unlock_main")
    def cb_unlock(c):
        chat_id = c.message.chat.id
        uid = c.from_user.id
        bot.answer_callback_query(c.id)
        if gate(uid):
            bot.send_message(chat_id, gate(uid))
            return
        bot.clear_step_handler_by_chat_id(chat_id)
        action = c.data.split(":", 1)[1] if ":" in c.data else "main"
        if action == "main":
            _send_main(chat_id, uid)
        elif action in ("single", "list", "filter", "band"):
            _ask(chat_id, uid, action)
        elif action == "mine":
            rows = _list(uid)
            if not rows:
                bot.send_message(chat_id, _t(uid, "none"), reply_markup=_back())
            else:
                lines = "\n".join(f"• @{r['username']} — {r['status']}" for r in rows)
                bot.send_message(chat_id, _t(uid, "mine", n=len(rows), lines=lines), reply_markup=_back())
        elif action == "del":
            msg = bot.send_message(chat_id, "🗑 أرسل اليوزرات التي تريد حذفها من قائمتك:", reply_markup=_back())
            bot.register_next_step_handler(msg, _handle_delete)
        elif action == "settings":
            bot.send_message(chat_id, "⚙️ الإعدادات: الفحص كل 5 دقائق، والحد 50,000 يوزر.", reply_markup=_back())
        elif action == "lang":
            kb = types.InlineKeyboardMarkup(row_width=2)
            kb.add(types.InlineKeyboardButton("‹ العربية ›", callback_data="uw:setlang:ar"),
                   types.InlineKeyboardButton("ENGLISH", callback_data="uw:setlang:en"))
            kb.add(types.InlineKeyboardButton("الإعدادات", callback_data="uw:settings"),
                   types.InlineKeyboardButton("الرئيسية", callback_data="uw:main"))
            bot.send_message(chat_id, _t(uid, "lang", cur=_lang(uid)), reply_markup=kb)
        elif action.startswith("setlang:"):
            _set_setting(f"lang:{uid}", action.split(":", 1)[1])
            bot.send_message(chat_id, "✅", reply_markup=_back())


def _handle_delete(m):
    uid = m.from_user.id
    names = parse_usernames(m.text or "")
    _remove(uid, names)
    _bot.send_message(m.chat.id, _t(uid, "removed", n=len(names)), reply_markup=_back())
