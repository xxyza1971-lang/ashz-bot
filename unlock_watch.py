# -*- coding: utf-8 -*-
"""
راصد الحسابات (مراقب الفك) - حسابات إنستغرام فقط.
يُربط من main.py عبر unlock_watch.setup(...)

ملاحظة صريحة: لا توجد واجهة رسمية من إنستغرام لمعرفة حالة الحساب (نشط/محظور).
الفحص هنا يقرأ صفحة الملف الشخصي العامة، وهو تقدير قد يخطئ، وقد يحجب إنستغرام
الطلبات من سيرفرات Railway. النتائج تُعرض في الاختبار الفعلي فقط.
"""
import re
import time
import logging
import threading
from datetime import datetime, timezone

import requests
from telebot import types

log = logging.getLogger("unlock_watch")

CHECK_EVERY = 300        # ثانية بين كل دورة فحص
PER_CHECK_SLEEP = 2      # ثانية بين كل حساب لتقليل الحجب
MAX_ADD = 500
MAX_FILTER = 50000
UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
      "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")

# ───────────────────────── الصور المتحركة ─────────────────────────
# الصورة الأولى (الشخص الواقف): للحساب النشط / عند استرداد النشاط (فك الباند)
ANIM_ACTIVE = "CgACAgIAAxkBAAEECxBrLlbqnGcu6vFf4iqSOLW0gFXYxwACtq8AAu9CcEkMKWqy6DXAzz0E"

# الصورة الثانية (اليد البيضاء): للحساب المعطل / الانتظار / الباند
ANIM_BANNED = "CgACAgIAAxkBAAEECxRrLlgMW7iP_sIn8lxvn-avh8iEmwACxa8AAu9CcEnW3N_qxBtVaD0E"

IG_RE = re.compile(r"^(?!\.)(?!.*\.\.)(?!.*\.$)[A-Za-z0-9._]{1,30}$")
URL_RE = re.compile(r"instagram\.com/([A-Za-z0-9._]{1,30})", re.I)

_bot = _q = _gate = _is_admin = _back = _get_setting = _set_setting = None
_owner = "x9iii"
_tz = None
_check = None            # يمكن استبداله في الاختبار
_who = {}                # uid -> يوزر تيليجرام الزبون (لحقل By)
_sim = {}                # محاكاة اختبار: username -> active|missing


# ───────────────────────── الإدخال ─────────────────────────
def parse_users(text):
    """يستخرج يوزرات إنستغرام صالحة من نص: يزيل @، ويستخرج من الروابط، ويتجاهل الفارغ."""
    out, seen = [], set()
    for raw in re.split(r"[\s,;]+", text or ""):
        raw = raw.strip()
        if not raw:
            continue
        m = URL_RE.search(raw)
        cand = m.group(1) if m else raw.lstrip("@").strip("/")
        if IG_RE.match(cand):
            u = cand.lower()
            if u not in seen:
                seen.add(u)
                out.append(u)
    return out


# ───────────────────────── الفحص ─────────────────────────
def check_status(username):
    """يرجع: active | missing | unknown  (banned يُستنتج من الانتقال بين الحالات)."""
    sim = _sim.get((username or "").lower())
    if sim:
        return sim
    try:
        r = requests.get(f"https://www.instagram.com/{username}/",
                         headers={"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"},
                         timeout=15, allow_redirects=True)
    except Exception:
        return "unknown"
    body = r.text or ""
    if r.status_code == 404 or "isn't available" in body or "Sorry, this page" in body:
        return "missing"
    if r.status_code == 200 and ('"username"' in body or "og:title" in body):
        return "active"
    return "unknown"


def _check_username(u):
    return (_check or check_status)(u)


# ───────────────────────── الوقت والتنسيق ─────────────────────────
def fmt_tat(seconds):
    s = int(seconds)
    return f"{s // 3600}h {(s % 3600) // 60}m {s % 60}s"


def fmt_ts(epoch):
    return datetime.fromtimestamp(epoch, _tz or timezone.utc).strftime("%m/%d/%Y %I:%M:%S %p")


def fmt_day_ts(epoch):
    return datetime.fromtimestamp(epoch, _tz or timezone.utc).strftime("%Y/%m/%d - %I:%M:%S %p")


LABEL = {"active": "نشط (بانتظار الباند)", "banned": "بانتظار فك الباند",
         "missing": "غير موجود", "unknown": "بانتظار التحقق"}


# ───────────────────────── التخزين ─────────────────────────
def _init_db():
    _q("""CREATE TABLE IF NOT EXISTS ig_watch(
            user_id INTEGER, username TEXT, status TEXT DEFAULT 'unknown',
            since INTEGER, banned_at INTEGER, ban_type TEXT, added_at INTEGER,
            added_by TEXT, PRIMARY KEY(user_id, username))""", commit=True)
    try:
        _q("ALTER TABLE ig_watch ADD COLUMN added_by TEXT", commit=True)
    except Exception:
        pass   # العمود موجود مسبقاً


def _rows(uid):
    return _q("SELECT * FROM ig_watch WHERE user_id=? ORDER BY added_at DESC", (uid,), many=True)


def _count(uid):
    return _q("SELECT COUNT(*) c FROM ig_watch WHERE user_id=?", (uid,), one=True)["c"]


def _by(uid):
    name = _who.get(uid) or _owner or "x9iii"
    return f"@{name}"


def _add_user(uid, username, ban_type=None):
    """يضيف الحساب ويحدد حالته الأولية. يرجع الحالة المحفوظة."""
    now = int(time.time())
    st = _check_username(username)
    if st == "active":
        status, banned_at = "active", None
    elif st == "unknown":
        status, banned_at = "unknown", None
    else:                       # missing: نعدّه محظوراً بانتظار الفك
        status, banned_at = "banned", now
    _q("INSERT OR REPLACE INTO ig_watch(user_id,username,status,since,banned_at,ban_type,added_at,added_by) "
       "VALUES(?,?,?,?,?,?,?,?)", (uid, username, status, now, banned_at, ban_type, now, _by(uid)), commit=True)
    return status


def _remove(uid, usernames):
    for u in usernames:
        _q("DELETE FROM ig_watch WHERE user_id=? AND username=?", (uid, u), commit=True)


# ───────────────────────── الرسائل ─────────────────────────
def unban_text(username, tat_s, when, by):
    return (f"You can use @{username} again\n"
            f"TAT: {fmt_tat(tat_s)}\n"
            f"Time: {fmt_ts(when)}\n"
            f"By: {by}")


def ban_text(username, ban_type, when, by):
    return (f"🚨 تم باند الحساب\n"
            f"الحساب: @{username}\n"
            f"نوع الباند: {ban_type or 'غير محدد'}\n"
            f"الوقت: {fmt_ts(when)}\n"
            f"بواسطة: {by}")


def _ig_url(username):
    return f"https://www.instagram.com/{username}/"


# ───────────────────────── المراقبة الدورية ─────────────────────────
def _process_row(r):
    uid, u, old = r["user_id"], r["username"], r["status"]
    new = _check_username(u)
    if new == "unknown":
        return
    now = int(time.time())
    by = r["added_by"] if r["added_by"] and r["added_by"] != "-" else _by(uid)
    if new == "active":
        if old == "banned":
            tat = now - (r["banned_at"] or now)
            _q("UPDATE ig_watch SET status='active', since=?, banned_at=NULL WHERE user_id=? AND username=?",
               (now, uid, u), commit=True)
            txt = unban_text(u, tat, now, by)
            _send(uid, uid, txt, gif=True, anim=ANIM_ACTIVE)
            pub = _get_setting(f"pub:{uid}", "")
            if pub:
                try:
                    _send(pub, uid, txt, gif=True, anim=ANIM_ACTIVE)
                except Exception:
                    log.warning("تعذر النشر في القناة %s", pub)
        elif old != "active":
            _q("UPDATE ig_watch SET status='active', since=? WHERE user_id=? AND username=?",
               (now, uid, u), commit=True)
    elif new == "missing" and old in ("active", "unknown"):
        _q("UPDATE ig_watch SET status='banned', banned_at=? WHERE user_id=? AND username=?",
           (now, uid, u), commit=True)
        txt = ban_text(u, r["ban_type"], now, by)
        _send(uid, uid, txt, gif=True, anim=ANIM_BANNED)
        pub = _get_setting(f"pub:{uid}", "")
        if pub:
            try:
                _send(pub, uid, txt, gif=True, anim=ANIM_BANNED)
            except Exception:
                log.warning("تعذر النشر في القناة %s", pub)


def _watch_loop():
    while True:
        time.sleep(CHECK_EVERY)
        try:
            for r in _q("SELECT * FROM ig_watch", many=True):
                try:
                    _process_row(r)
                except Exception:
                    log.exception("فشل فحص %s", r["username"])
                time.sleep(PER_CHECK_SLEEP)
        except Exception:
            log.exception("حلقة المراقبة فشلت")


# ───────────────────────── الواجهة ─────────────────────────
def _send(chat_id, uid, text, kb=None, gif=True, anim=None):
    """يرسل الصورة المتحركة مع النص كـ Caption، وإن تعذر يرسل النص فقط."""
    if not gif:
        return _bot.send_message(chat_id, text, reply_markup=kb)
    gif_id = anim or _get_setting("unlock_gif", "") or ANIM_BANNED
    try:
        return _bot.send_animation(chat_id, gif_id, caption=text, reply_markup=kb)
    except Exception:
        return _bot.send_message(chat_id, text, reply_markup=kb)


def _lang(uid):
    return _get_setting(f"lang:{uid}", "ar") or "ar"


def _kb(rows):
    kb = types.InlineKeyboardMarkup(row_width=2)
    for row in rows:
        kb.row(*[b for b in row])
    return kb


def _btn(text, cb):
    return types.InlineKeyboardButton(text, callback_data=cb)


def _main_kb():
    return _kb([
        [_btn("قائمة", "uw:list"), _btn("مفرد", "uw:single")],
        [_btn("مراقب الباند", "uw:band"), _btn("فلترة قائمة", "uw:filter")],
        [_btn("حساباتي", "uw:mine")],
        [_btn("حذف حساب من قائمتي", "uw:del")],
        [_btn("الإعدادات", "uw:settings"), _btn("LANG • اللغة", "uw:lang")],
    ])


def show_main(chat_id, uid):
    _send(chat_id, uid, "« مراقب الفك »", _main_kb(), anim=ANIM_BANNED)


def _back_row():
    return [_btn("الرئيسية", "uw:main")]


def _ask_single(chat_id, uid):
    msg = _send(chat_id, uid, "👤 مراقبة حساب مفرد\n\nأرسل اليوزر: (مثال: @x.98)",
                _kb([[_btn("إلغاء", "uw:cancel")]]), anim=ANIM_BANNED)
    _bot.register_next_step_handler(msg, _on_single_user)


def _on_single_user(m):
    chat_id, uid = m.chat.id, m.from_user.id
    _who[uid] = m.from_user.username
    if not m.text or m.text.startswith("/"):
        return _send(chat_id, uid, "تم الإلغاء.", _main_kb(), anim=ANIM_BANNED)
    users = parse_users(m.text)
    if not users:
        msg = _send(chat_id, uid, "❌ يوزر إنستغرام غير صالح. أرسله مرة أخرى:",
                    _kb([[_btn("إلغاء", "uw:cancel")]]), anim=ANIM_BANNED)
        return _bot.register_next_step_handler(msg, _on_single_user)
    u = users[0]
    msg = _send(chat_id, uid,
                f"« الحساب › @{u} »\n\nنوع الباند (اختياري):\n"
                "أرسل نوع الباند (مثال: commercial أو impersonation أو 180 days)\n"
                "أو اضغط تخطي للمتابعة بدون نوع:",
                _kb([[_btn("إلغاء", "uw:cancel"), _btn("تخطي", f"uw:skip:{u}")]]), anim=ANIM_BANNED)
    _bot.register_next_step_handler(msg, _on_ban_type, u)


def _on_ban_type(m, username):
    chat_id, uid = m.chat.id, m.from_user.id
    _who[uid] = m.from_user.username
    if not m.text or m.text.startswith("/"):
        return _send(chat_id, uid, "تم الإلغاء.", _main_kb(), anim=ANIM_BANNED)
    _finish_single(chat_id, uid, username, m.text.strip()[:60])


def _finish_single(chat_id, uid, username, ban_type):
    status = _add_user(uid, username, ban_type)
    anim = ANIM_ACTIVE if status == "active" else ANIM_BANNED
    _send(chat_id, uid,
          f"« جاري المراقبة »\n\nالحساب: @{username}\nالنمط: مفرد\n"
          f"الحالة: {LABEL[status]}\nالإضافة: {fmt_day_ts(int(time.time()))}",
          _kb([[types.InlineKeyboardButton("فتح في انستقرام ↗", url=_ig_url(username))],
               [_btn("حساباتي", "uw:mine"), _btn("الرئيسية", "uw:main")]]), anim=anim)


def _ask_list(chat_id, uid):
    _send(chat_id, uid, "« قائمة اليوزرات »\nأرسل اليوزرات أو ملف .txt",
          _kb([[_btn("حذف", "uw:del"), _btn("إضافة للمراقبة", "uw:addlist")],
               [_btn("فلترة (بدون مراقبة)", "uw:filter")],
               [_btn("رجوع", "uw:main")]]), anim=ANIM_BANNED)


def _ask_text_input(chat_id, uid, title, hint, mode):
    msg = _send(chat_id, uid, f"« {title} »\n\n{hint}", _kb([[_btn("إلغاء", "uw:cancel")]]), anim=ANIM_BANNED)
    _bot.register_next_step_handler(msg, _on_list_input, mode)


def _read_text(m):
    if m.document and (m.document.file_name or "").lower().endswith(".txt"):
        raw = _bot.download_file(_bot.get_file(m.document.file_id).file_path)
        return raw.decode("utf-8", "ignore")
    return m.text or ""


def _on_list_input(m, mode):
    chat_id, uid = m.chat.id, m.from_user.id
    _who[uid] = m.from_user.username
    if (m.text or "").startswith("/"):
        return _send(chat_id, uid, "تم الإلغاء.", _main_kb(), anim=ANIM_BANNED)
    users = parse_users(_read_text(m))
    limit = MAX_FILTER if mode == "filter" else MAX_ADD
    if not users:
        msg = _send(chat_id, uid, "❌ لم أجد يوزرات إنستغرام صالحة. أرسلها مرة أخرى:",
                    _kb([[_btn("إلغاء", "uw:cancel")]]), anim=ANIM_BANNED)
        return _bot.register_next_step_handler(msg, _on_list_input, mode)
    if len(users) > limit:
        users = users[:limit]
    if mode == "filter":
        def run():
            res = {"active": 0, "missing": 0, "unknown": 0}
            for u in users:
                st = _check_username(u)
                res[st] = res.get(st, 0) + 1
                time.sleep(PER_CHECK_SLEEP)
            _send(chat_id, uid, f"🔍 نتيجة الفلترة (بدون مراقبة)\nعدد: {len(users)}\n"
                  f"نشط: {res['active']}\nغير موجود: {res['missing']}\nتعذّر التحقق: {res['unknown']}",
                  _main_kb(), anim=ANIM_BANNED)
        threading.Thread(target=run, daemon=True).start()
        return _send(chat_id, uid, f"⏳ جارٍ فحص {len(users)} يوزر، سأرسل النتيجة عند الانتهاء.", anim=ANIM_BANNED)
    last_status = None
    for u in users:
        last_status = _add_user(uid, u)
    anim = ANIM_ACTIVE if (len(users) == 1 and last_status == "active") else ANIM_BANNED
    _send(chat_id, uid, f"✅ تمت إضافة {len(users)} يوزر للمراقبة (ستتم مراقبة الحسابات المبندة).",
          _main_kb(), anim=anim)


def _ask_band(chat_id, uid):
    msg = _send(chat_id, uid,
                f"« مراقب الباند »\n\nالحسابات المراقبة حالياً: {_count(uid)}\n"
                "أرسل يوزر نشط (أو قائمة / ملف .txt) لمراقبته:\n"
                "(سيصلك إشعار فوري مع الوقت والتفاصيل عند الباند)",
                _kb([[_btn("حذف", "uw:del"), _btn("إضافة", "uw:bandadd")],
                     [_btn("حسابات الباند", "uw:bands")],
                     [_btn("رجوع", "uw:main")]]), anim=ANIM_BANNED)
    _bot.register_next_step_handler(msg, _on_band_input)


def _on_band_input(m):
    chat_id, uid = m.chat.id, m.from_user.id
    _who[uid] = m.from_user.username
    if (m.text or "").startswith("/"):
        return _send(chat_id, uid, "تم الإلغاء.", _main_kb(), anim=ANIM_BANNED)
    users = parse_users(_read_text(m))
    if not users:
        msg = _send(chat_id, uid, "❌ لم أجد يوزراً صالحاً. أرسله مرة أخرى:",
                    _kb([[_btn("إلغاء", "uw:cancel")]]), anim=ANIM_BANNED)
        return _bot.register_next_step_handler(msg, _on_band_input)
    users = users[:MAX_ADD]
    last = None
    for u in users:
        last = (u, _add_user(uid, u))
    if len(users) == 1:
        u, status = last
        anim = ANIM_ACTIVE if status == "active" else ANIM_BANNED
        return _send(chat_id, uid,
                     f"« مراقبة الباند »\n\nالحساب: @{u}\nالنمط: مراقب الباند\n"
                     f"الحالة: {LABEL[status]}\nالإضافة: {fmt_day_ts(int(time.time()))}",
                     _kb([[types.InlineKeyboardButton("فتح في انستقرام ↗", url=_ig_url(u))],
                          [_btn("مراقب الباند", "uw:band"), _btn("حساباتي", "uw:mine"),
                           _btn("الرئيسية", "uw:main")]]), anim=anim)
    _send(chat_id, uid, f"✅ تمت إضافة {len(users)} حساب للمراقبة.", _main_kb(), anim=ANIM_BANNED)


def _show_mine(chat_id, uid):
    rows = _rows(uid)
    if not rows:
        return _send(chat_id, uid, "« حساباتي »\n\nلا توجد حسابات مراقبة حالياً.", _main_kb(), anim=ANIM_BANNED)
    lines = "\n".join(f"• @{r['username']} — {LABEL.get(r['status'], r['status'])}" for r in rows)
    has_active = any(r["status"] == "active" for r in rows)
    anim = ANIM_ACTIVE if has_active else ANIM_BANNED
    _send(chat_id, uid, f"« حساباتي » ({len(rows)}):\n{lines}", _main_kb(), anim=anim)


def _show_bands(chat_id, uid):
    rows = [r for r in _rows(uid) if r["status"] == "banned"]
    if not rows:
        return _send(chat_id, uid, "« حسابات الباند »\n\nلا توجد حسابات مبندة حالياً.", _main_kb(), anim=ANIM_BANNED)
    lines = "\n".join(f"• @{r['username']} — منذ {fmt_day_ts(r['banned_at'] or int(time.time()))}" for r in rows)
    _send(chat_id, uid, f"🚫 « حسابات الباند » ({len(rows)}):\n{lines}", _main_kb(), anim=ANIM_BANNED)


def _ask_delete(chat_id, uid):
    msg = _send(chat_id, uid, "🗑️ أرسل اليوزرات التي تريد حذفها من قائمتك:",
                _kb([[_btn("إلغاء", "uw:cancel")]]), anim=ANIM_BANNED)
    _bot.register_next_step_handler(msg, _on_delete)


def _on_delete(m):
    chat_id, uid = m.chat.id, m.from_user.id
    _who[uid] = m.from_user.username
    if (m.text or "").startswith("/"):
        return _send(chat_id, uid, "تم الإلغاء.", _main_kb(), anim=ANIM_BANNED)
    users = parse_users(_read_text(m))
    _remove(uid, users)
    _send(chat_id, uid, f"🗑 تم حذف {len(users)} حساب من قائمتك.", _main_kb(), anim=ANIM_BANNED)


def _ask_pub(chat_id, uid):
    msg = _send(chat_id, uid,
                "📢 ربط / تغيير قناة النشر\n\nأرسل يوزر قناتك (مثال: @mychannel) لنشر إشعار فك الباند فيها مع الصورة المتحركة.\n"
                "ملاحظة: يجب أن يكون البوت مشرفاً في القناة.\n"
                "أرسل - لإلغاء ربط القناة.",
                _kb([[_btn("إلغاء", "uw:cancel")]]), anim=ANIM_BANNED)
    _bot.register_next_step_handler(msg, _on_pub)


def _on_pub(m):
    chat_id, uid = m.chat.id, m.from_user.id
    _who[uid] = m.from_user.username
    ch = (m.text or "").strip()
    if ch == "-":
        _set_setting(f"pub:{uid}", "")
        return _send(chat_id, uid, "✅ تم إلغاء ربط قناة النشر.", _main_kb(), anim=ANIM_BANNED)
    if not re.match(r"^@[A-Za-z][A-Za-z0-9_]{4,}$", ch):
        return _send(chat_id, uid, "❌ يوزر قناة غير صالح، ألغيت العملية.", _main_kb(), anim=ANIM_BANNED)
    _set_setting(f"pub:{uid}", ch)
    _send(chat_id, uid, f"✅ تم ربط قناة النشر: {ch}", _main_kb(), anim=ANIM_BANNED)


def _settings_kb():
    return _kb([[_btn("📢 ربط قناة النشر", "uw:pub")],
                [_btn("الرئيسية", "uw:main")]])


def _lang_kb():
    return _kb([[_btn("ENGLISH", "uw:setlang:en"), _btn("« العربية »", "uw:setlang:ar")],
                [_btn("الإعدادات", "uw:settings"), _btn("الرئيسية", "uw:main")]])


# ───────────────────────── الربط ─────────────────────────
def setup(bot, *, q, gate, is_admin, back_markup, get_setting, set_setting,
          owner_username="", tz=None):
    global _bot, _q, _gate, _is_admin, _get_setting, _set_setting, _owner, _tz
    _bot, _q, _gate, _is_admin = bot, q, gate, is_admin
    _get_setting, _set_setting = get_setting, set_setting
    _owner = (owner_username or "x9iii").lstrip("@")
    _tz = tz
    _init_db()
    threading.Thread(target=_watch_loop, daemon=True).start()

    @bot.callback_query_handler(func=lambda c: (c.data or "").startswith("uw:") or c.data in ("unlock_main", "rd"))
    def cb_unlock(c):
        chat_id, uid = c.message.chat.id, c.from_user.id
        _who[uid] = c.from_user.username
        bot.answer_callback_query(c.id)
        blocked = gate(uid)
        if blocked:
            return bot.send_message(chat_id, blocked)
        bot.clear_step_handler_by_chat_id(chat_id)
        action = (c.data.split(":", 1)[1] if ":" in c.data else "main")
        if action in ("main", "rd"):
            show_main(chat_id, uid)
        elif action == "single":
            _ask_single(chat_id, uid)
        elif action == "list":
            _ask_list(chat_id, uid)
        elif action == "addlist":
            _ask_text_input(chat_id, uid, "إضافة للمراقبة",
                            f"أرسل اليوزرات أو ارفع ملف .txt (بحد أقصى {MAX_ADD}): (ستتم مراقبة الحسابات المبندة)",
                            "add")
        elif action == "filter":
            _ask_text_input(chat_id, uid, "فلترة القائمة",
                            f"أرسل اليوزرات أو ارفع ملف .txt (بحد أقصى {MAX_FILTER:,}): "
                            "(فحص فقط — بدون إضافة للمراقبة)", "filter")
        elif action == "band":
            _ask_band(chat_id, uid)
        elif action == "bandadd":
            msg = _send(chat_id, uid, "مراقب الباند\n\nأرسل يوزر نشط (أو قائمة / ملف .txt):",
                        _kb([[_btn("إلغاء", "uw:cancel")]]), anim=ANIM_BANNED)
            _bot.register_next_step_handler(msg, _on_band_input)
        elif action == "bands":
            _show_bands(chat_id, uid)
        elif action == "mine":
            _show_mine(chat_id, uid)
        elif action == "del":
            _ask_delete(chat_id, uid)
        elif action == "settings":
            _send(chat_id, uid, "⚙️ الإعدادات", _settings_kb(), anim=ANIM_BANNED)
        elif action == "pub":
            _ask_pub(chat_id, uid)
        elif action == "lang":
            _send(chat_id, uid,
                  f"« اللغة • اختيار اللغة »\n\nاللغة الحالية: {'العربية' if _lang(uid) == 'ar' else 'English'}\n"
                  "اختر لغة واجهة البوت المفضلة:", _lang_kb(), anim=ANIM_BANNED)
        elif action.startswith("setlang:"):
            _set_setting(f"lang:{uid}", action.split(":", 1)[1])
            _send(chat_id, uid, "✅ تم تغيير اللغة.", _main_kb(), anim=ANIM_BANNED)
        elif action == "cancel":
            _send(chat_id, uid, "تم الإلغاء.", _main_kb(), anim=ANIM_BANNED)
        elif action.startswith("skip:"):
            _finish_single(chat_id, uid, action.split(":", 1)[1], None)

    @bot.message_handler(commands=["uwsim"])
    def cmd_uwsim(message):
        if _is_admin and not _is_admin(message.from_user.id):
            return
        uid = message.from_user.id
        _who[uid] = message.from_user.username
        parts = (message.text or "").split()
        if len(parts) != 3:
            return _bot.send_message(message.chat.id, "الاستخدام: /uwsim <username> <active|disabled>")
        uname = parts[1].lstrip("@").strip().lower()
        mode = parts[2].strip().lower()
        if mode not in ("active", "disabled"):
            return _bot.send_message(message.chat.id, "الحالة يجب أن تكون active أو disabled")
        _sim[uname] = "active" if mode == "active" else "missing"
        rows = _q("SELECT * FROM ig_watch WHERE LOWER(username)=?", (uname,), many=True) or []
        if not rows:
            return _bot.send_message(message.chat.id, f"⚠️ لا يوجد حساب @{uname} في المراقبة. أضفه أولاً.")
        now = int(time.time())
        for r in rows:
            by = r["added_by"] if r["added_by"] and r["added_by"] != "-" else _by(r["user_id"])
            if mode == "active":
                tat = now - (r["banned_at"] or r["added_at"] or r["since"] or now)
                _q("UPDATE ig_watch SET status='active', since=?, banned_at=NULL WHERE user_id=? AND username=?",
                   (now, r["user_id"], r["username"]), commit=True)
                txt = unban_text(r["username"], tat, now, by)
                _send(r["user_id"], r["user_id"], txt, gif=True, anim=ANIM_ACTIVE)
                pub = _get_setting(f"pub:{r['user_id']}", "")
                if pub:
                    try:
                        _send(pub, r["user_id"], txt, gif=True, anim=ANIM_ACTIVE)
                    except Exception:
                        log.warning("تعذر النشر في القناة %s", pub)
            else:
                _q("UPDATE ig_watch SET status='banned', banned_at=? WHERE user_id=? AND username=?",
                   (now, r["user_id"], r["username"]), commit=True)
                txt = ban_text(r["username"], r["ban_type"], now, by)
                _send(r["user_id"], r["user_id"], txt, gif=True, anim=ANIM_BANNED)
                pub = _get_setting(f"pub:{r['user_id']}", "")
                if pub:
                    try:
                        _send(pub, r["user_id"], txt, gif=True, anim=ANIM_BANNED)
                    except Exception:
                        log.warning("تعذر النشر في القناة %s", pub)
        _bot.send_message(message.chat.id, f"✅ تم تنفيذ محاكاة @{uname} ({mode}) وإرسال الإشعار فوراً.")

    _init_db()
