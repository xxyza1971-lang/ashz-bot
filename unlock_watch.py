# -*- coding: utf-8 -*-
"""
راصد الحسابات (مراقب الفك) - حسابات إنستغرام فقط.
يُربط من main.py عبر unlock_watch.setup(...)

ملاحظة صريحة: لا توجد واجهة رسمية من إنستغرام لمعرفة حالة الحساب (نشط/محظور).
الفحص هنا يقرأ صفحة الملف الشخصي العامة، وهو تقدير قد يخطئ، وقد يحجب إنستغرام
الطلبات من سيرفرات Railway. النتائج تُعرض في الاختبار الفعلي فقط.
"""
import os
import re
import time
import logging
import threading
from datetime import datetime, timezone

import requests
from telebot import types

log = logging.getLogger("unlock_watch")

CHECK_EVERY = 60         # فحص كل دقيقة تقريباً (كل حساب يُفحص مرة كل دورة)        # ثانية بين كل دورة فحص
PER_CHECK_SLEEP = 2      # ثانية بين كل حساب لتقليل الحجب
MAX_ADD = 500
MAX_FILTER = 50000
UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
      "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")

IG_RE = re.compile(r"^(?!\.)(?!.*\.\.)(?!.*\.$)[A-Za-z0-9._]{1,30}$")
URL_RE = re.compile(r"instagram\.com/([A-Za-z0-9._]{1,30})", re.I)

_bot = _q = _gate = _is_admin = _back = _get_setting = _set_setting = None
_owner = "admin"
_tz = None
_check = None            # يمكن استبداله في الاختبار
_who = {}                # uid -> يوزر تيليجرام الزبون (لحقل By)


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
    proxy = os.environ.get("IG_PROXY", "").strip()
    proxies = {"http": proxy, "https": proxy} if proxy else None
    r = None
    for attempt in range(3):          # إعادة المحاولة عند الخطأ دون إيقاف الحلقة
        try:
            r = requests.get(f"https://www.instagram.com/{username}/",
                             headers={"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"},
                             timeout=15, allow_redirects=True, proxies=proxies)
            break
        except Exception:
            time.sleep(3 * (attempt + 1))
    if r is None:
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
    name = _who.get(uid)
    return f"@{name}" if name else "-"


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
import os as _os
ASSET_DIR = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "assets")
ASSETS = {"unban": "unban.gif", "wait": "wait.gif", "eye": "eye.gif", "hands": "hands.gif"}


def _send_anim(chat_id, text, kb, key):
    """يرسل GIF حسب الحالة (unban = تم الفك، wait = بانتظار الفك) والنص كـ Caption.
    يحفظ file_id بعد أول إرسال، فلا يُرفع الملف مرة أخرى."""
    fkey = f"gif_fid:{key}"
    try:
        fid = _get_setting(fkey, "")
        if fid:
            return _bot.send_animation(chat_id, fid, caption=text, reply_markup=kb)
        path = _os.path.join(ASSET_DIR, ASSETS[key])
        if _os.path.exists(path):
            with open(path, "rb") as fh:
                m = _bot.send_animation(chat_id, fh, caption=text, reply_markup=kb)
            anim = getattr(m, "animation", None)
            if anim is not None:
                _set_setting(fkey, anim.file_id)
            return m
    except Exception:
        log.exception("فشل إرسال الصورة المتحركة")
    return _bot.send_message(chat_id, text, reply_markup=kb)


def _local(epoch):
    return datetime.fromtimestamp(epoch, _tz or timezone.utc)


def fmt_date(epoch):
    """اليوم/الشهر/السنة"""
    return _local(epoch).strftime("%d/%m/%Y")


def fmt_clock(epoch):
    """الساعة:الدقائق:الثواني صباحاً أو مساءً"""
    d = _local(epoch)
    return d.strftime("%I:%M:%S") + (" صباحاً" if d.hour < 12 else " مساءً")


def unban_text(username, tat_s, when, by, ban_type=None):
    return (f"✅ تم تنشيط الحساب\n"
            f"يمكنك استخدام @{username} مرة أخرى\n"
            f"TAT: {fmt_tat(tat_s)}\n"
            f"الوقت: {fmt_date(when)}\n"
            f"الساعه: {fmt_clock(when)}\n"
            f"نوع الباند: {ban_type or 'غير محدد'}\n"
            f"بواسطة: {by}")


def ban_text(username, ban_type, when, by):
    return (f"🚨 تم باند الحساب\n"
            f"الحساب: @{username}\n"
            f"نوع الباند: {ban_type or 'غير محدد'}\n"
            f"الوقت: {fmt_date(when)}\n"
            f"الساعه: {fmt_clock(when)}\n"
            f"بواسطة: {by}")


def _ig_url(username):
    return f"https://www.instagram.com/{username}/"


# ───────────────────────── المراقبة الدورية ─────────────────────────
def _apply(r, new):
    """يطبّق نتيجة الفحص على سجل واحد ويرسل الإشعار المناسب."""
    uid, u, old = r["user_id"], r["username"], r["status"]
    if new == "unknown":
        return
    now = int(time.time())
    if new == "active":
        if old == "banned":
            tat = now - (r["banned_at"] or now)
            _q("UPDATE ig_watch SET status='active', since=?, banned_at=NULL WHERE user_id=? AND username=?",
               (now, uid, u), commit=True)
            txt = unban_text(u, tat, now, r["added_by"] or "-", r["ban_type"])
            try:
                _send_anim(uid, txt, None, "unban")
            except Exception:
                pass
            pub = _get_setting(f"pub:{uid}", "")
            if pub:
                try:
                    _send_anim(pub, txt, None, "unban")
                except Exception:
                    log.warning("تعذر النشر في القناة %s", pub)
        elif old != "active":
            _q("UPDATE ig_watch SET status='active', since=? WHERE user_id=? AND username=?",
               (now, uid, u), commit=True)
    elif new == "missing" and old in ("active", "unknown"):
        _q("UPDATE ig_watch SET status='banned', banned_at=? WHERE user_id=? AND username=?",
           (now, uid, u), commit=True)
        try:
            _send_anim(uid, ban_text(u, r["ban_type"], now, r["added_by"] or "-"), None, "wait")
        except Exception:
            pass


def _process_row(r):
    """فحص سجل واحد (يُستخدم عند الحاجة لفحص فردي)."""
    _apply(r, _check_username(r["username"]))


def _run_cycle():
    """فحص كل يوزر فريد مرة واحدة، ثم تطبيق النتيجة على كل المراقبين له."""
    rows = _q("SELECT * FROM ig_watch", many=True)
    by_name = {}
    for r in rows:
        by_name.setdefault(r["username"], []).append(r)
    for name, watchers in by_name.items():
        try:
            new = _check_username(name)
            for r in watchers:
                try:
                    _apply(r, new)
                except Exception:
                    log.exception("فشل تطبيق نتيجة %s", name)
        except Exception:
            log.exception("فشل فحص %s", name)
        time.sleep(PER_CHECK_SLEEP)


def _watch_loop():
    while True:
        time.sleep(CHECK_EVERY)
        try:
            _run_cycle()
        except Exception:
            log.exception("حلقة المراقبة فشلت")


# ───────────────────────── الواجهة ─────────────────────────
def _send(chat_id, uid, text, kb=None, gif=True):
    """يرسل الصورة المتحركة مع النص كـ Caption، وإن لم تُحفظ صورة يرسل النص فقط."""
    if not gif:
        return _bot.send_message(chat_id, text, reply_markup=kb)
    gif_id = _get_setting("unlock_gif", "")
    if gif_id:
        return _bot.send_animation(chat_id, gif_id, caption=text, reply_markup=kb)
    return _send_anim(chat_id, text, kb, "eye")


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
        [_btn("مفرد", "uw:single"), _btn("قائمة", "uw:list")],
        [_btn("فلترة قائمة", "uw:filter"), _btn("مراقب الباند", "uw:band")],
        [_btn("حساباتي", "uw:mine")],
        [_btn("حذف حساب من قائمتي", "uw:del")],
        [_btn("الإعدادات", "uw:settings"), _btn("LANG • اللغة", "uw:lang")],
    ])


MAIN_TITLE = "راصد الحسابات"


def show_main(chat_id, uid):
    """صورة واحدة (wait.gif) مع العنوان والأزرار ملتصقة بها في رسالة واحدة."""
    _send_anim(chat_id, MAIN_TITLE, _main_kb(), "wait")


def _back_row():
    return [_btn("الرئيسية", "uw:main")]


def _ask_single(chat_id, uid):
    msg = _send(chat_id, uid, "👤 مراقبة حساب مفرد\n\nأرسل اليوزر: (مثال: @x.98)",
                _kb([[_btn("إلغاء", "uw:cancel")]]))
    _bot.register_next_step_handler(msg, _on_single_user)


def _on_single_user(m):
    chat_id, uid = m.chat.id, m.from_user.id
    if not m.text or m.text.startswith("/"):
        return _send(chat_id, uid, "تم الإلغاء.", _main_kb())
    users = parse_users(m.text)
    if not users:
        msg = _send(chat_id, uid, "❌ يوزر إنستغرام غير صالح. أرسله مرة أخرى:",
                    _kb([[_btn("إلغاء", "uw:cancel")]]))
        return _bot.register_next_step_handler(msg, _on_single_user)
    u = users[0]
    msg = _send(chat_id, uid,
                f"الحساب › @{u}\n\nنوع الباند (اختياري):\n"
                "أرسل نوع الباند (مثال: commercial أو impersonation أو 180 days)\n"
                "أو اضغط تخطي للمتابعة بدون نوع:",
                _kb([[_btn("تخطي", f"uw:skip:{u}"), _btn("إلغاء", "uw:cancel")]]))
    _bot.register_next_step_handler(msg, _on_ban_type, u)


def _on_ban_type(m, username):
    chat_id, uid = m.chat.id, m.from_user.id
    if not m.text or m.text.startswith("/"):
        return _send(chat_id, uid, "تم الإلغاء.", _main_kb())
    _finish_single(chat_id, uid, username, m.text.strip()[:60])


def _finish_single(chat_id, uid, username, ban_type):
    status = _add_user(uid, username, ban_type)
    _send_anim(chat_id,
          f"جاري المراقبة\nالحساب: @{username}\nالنمط: مفرد\n"
          f"الحالة: {LABEL[status]}\nالإضافة: {fmt_day_ts(int(time.time()))}",
          _kb([[types.InlineKeyboardButton("فتح في انستقرام ↗", url=_ig_url(username))],
               [_btn("الرئيسية", "uw:main"), _btn("حساباتي", "uw:mine")]]), "wait")


def _ask_list(chat_id, uid):
    _send(chat_id, uid, "📋 قائمة اليوزرات\n\nأرسل اليوزرات أو ملف .txt",
          _kb([[_btn("حذف", "uw:del"), _btn("إضافة للمراقبة", "uw:addlist")],
               [_btn("فلترة (بدون مراقبة)", "uw:filter")],
               [_btn("رجوع", "uw:main")]]))


def _ask_text_input(chat_id, uid, title, hint, mode):
    msg = _send(chat_id, uid, f"{title}\n\n{hint}", _kb([[_btn("إلغاء", "uw:cancel")]]))
    _bot.register_next_step_handler(msg, _on_list_input, mode)


def _read_text(m):
    if m.document and (m.document.file_name or "").lower().endswith(".txt"):
        raw = _bot.download_file(_bot.get_file(m.document.file_id).file_path)
        return raw.decode("utf-8", "ignore")
    return m.text or ""


def _on_list_input(m, mode):
    chat_id, uid = m.chat.id, m.from_user.id
    if (m.text or "").startswith("/"):
        return _send(chat_id, uid, "تم الإلغاء.", _main_kb())
    users = parse_users(_read_text(m))
    limit = MAX_FILTER if mode == "filter" else MAX_ADD
    if not users:
        msg = _send(chat_id, uid, "❌ لم أجد يوزرات إنستغرام صالحة. أرسلها مرة أخرى:",
                    _kb([[_btn("إلغاء", "uw:cancel")]]))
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
                  _main_kb())
        threading.Thread(target=run, daemon=True).start()
        return _send(chat_id, uid, f"⏳ جارٍ فحص {len(users)} يوزر، سأرسل النتيجة عند الانتهاء.")
    for u in users:
        _add_user(uid, u)
    _send(chat_id, uid, f"✅ تمت إضافة {len(users)} يوزر للمراقبة (ستتم مراقبة الحسابات المبندة).",
          _main_kb())


def _ask_band(chat_id, uid):
    msg = _send(chat_id, uid,
                f"مراقب الباند\n\nالحسابات المراقبة حالياً: {_count(uid)}\n"
                "أرسل يوزر نشط (أو قائمة / ملف .txt) لمراقبته:\n"
                "(سيصلك إشعار فوري مع الوقت والتفاصيل عند الباند)",
                _kb([[_btn("حذف", "uw:del"), _btn("إضافة", "uw:bandadd")],
                     [_btn("حسابات الباند", "uw:bands")],
                     [_btn("رجوع", "uw:main")]]))
    _bot.register_next_step_handler(msg, _on_band_input)


def _on_band_input(m):
    chat_id, uid = m.chat.id, m.from_user.id
    if (m.text or "").startswith("/"):
        return _send(chat_id, uid, "تم الإلغاء.", _main_kb())
    users = parse_users(_read_text(m))
    if not users:
        msg = _send(chat_id, uid, "❌ لم أجد يوزراً صالحاً. أرسله مرة أخرى:",
                    _kb([[_btn("إلغاء", "uw:cancel")]]))
        return _bot.register_next_step_handler(msg, _on_band_input)
    users = users[:MAX_ADD]
    last = None
    for u in users:
        last = (u, _add_user(uid, u))
    if len(users) == 1:
        u, status = last
        return _send_anim(chat_id,
                     f"مراقبة الباند\nالحساب: @{u}\nالنمط: مراقب الباند\n"
                     f"الحالة: {LABEL[status]}\nالإضافة: {fmt_day_ts(int(time.time()))}",
                     _kb([[types.InlineKeyboardButton("فتح في انستقرام ↗", url=_ig_url(u))],
                          [_btn("الرئيسية", "uw:main"), _btn("حساباتي", "uw:mine"),
                           _btn("مراقب الباند", "uw:band")]]), "wait")
    _send(chat_id, uid, f"✅ تمت إضافة {len(users)} حساب للمراقبة.", _main_kb())


def _show_mine(chat_id, uid):
    rows = _rows(uid)
    if not rows:
        return _send(chat_id, uid, "لا توجد حسابات مراقبة حالياً.", _main_kb())
    lines = "\n".join(f"• @{r['username']} — {LABEL.get(r['status'], r['status'])}" for r in rows)
    active = sum(1 for r in rows if r["status"] == "active")
    banned = sum(1 for r in rows if r["status"] == "banned")
    other = len(rows) - active - banned
    stats = f"المرصود: {len(rows)} | النشط: {active} | المعطل: {banned} | غير ذلك: {other}"
    _send(chat_id, uid, f"حساباتي ({len(rows)}):\n{stats}\n\n{lines}", _main_kb())


def _show_bands(chat_id, uid):
    rows = [r for r in _rows(uid) if r["status"] == "banned"]
    if not rows:
        return _send(chat_id, uid, "لا توجد حسابات مبندة حالياً.", _main_kb())
    lines = "\n".join(f"• @{r['username']} — منذ {fmt_day_ts(r['banned_at'] or int(time.time()))}" for r in rows)
    _send(chat_id, uid, f"🚫 حسابات الباند ({len(rows)}):\n{lines}", _main_kb())


def _ask_delete(chat_id, uid):
    msg = _send(chat_id, uid, "حذف حساب من قائمتي\n\nأرسل اليوزرات المراد حذفها:",
                _kb([[_btn("إلغاء", "uw:cancel")]]))
    _bot.register_next_step_handler(msg, _on_delete)


def _on_delete(m):
    chat_id, uid = m.chat.id, m.from_user.id
    if (m.text or "").startswith("/"):
        return _send(chat_id, uid, "تم الإلغاء.", _main_kb())
    users = parse_users(_read_text(m))
    _remove(uid, users)
    _send(chat_id, uid, f"🗑 تم حذف {len(users)} حساب من قائمتك.", _main_kb())


def _ask_pub(chat_id, uid):
    msg = _send(chat_id, uid,
                "📢 ربط قناة النشر\n\nأرسل يوزر قناتك (مثال: @mychannel) لنشر إشعار فك الباند فيها.\n"
                "ملاحظة: يجب أن يكون البوت مشرفاً في القناة.",
                _kb([[_btn("إلغاء", "uw:cancel")]]))
    _bot.register_next_step_handler(msg, _on_pub)


def _on_pub(m):
    chat_id, uid = m.chat.id, m.from_user.id
    ch = (m.text or "").strip()
    if not re.match(r"^@[A-Za-z][A-Za-z0-9_]{4,}$", ch):
        return _send(chat_id, uid, "❌ يوزر قناة غير صالح، ألغيت العملية.", _main_kb())
    _set_setting(f"pub:{uid}", ch)
    _send(chat_id, uid, f"✅ تم ربط قناة النشر: {ch}", _main_kb())


def _settings_kb():
    return _kb([[_btn("📢 ربط قناة النشر", "uw:pub")],
                [_btn("الرئيسية", "uw:main")]])


def _lang_kb():
    return _kb([[_btn("« العربية »", "uw:setlang:ar"), _btn("ENGLISH", "uw:setlang:en")],
                [_btn("الرئيسية", "uw:main"), _btn("الإعدادات", "uw:settings")]])


# ───────────────────────── الربط ─────────────────────────
def setup(bot, *, q, gate, is_admin, back_markup, get_setting, set_setting,
          owner_username="", tz=None):
    global _bot, _q, _gate, _is_admin, _get_setting, _set_setting, _owner, _tz
    _bot, _q, _gate, _is_admin = bot, q, gate, is_admin
    _get_setting, _set_setting = get_setting, set_setting
    _owner = (owner_username or "").lstrip("@")
    _tz = tz
    _init_db()
    threading.Thread(target=_watch_loop, daemon=True).start()

    @bot.callback_query_handler(func=lambda c: (c.data or "").startswith("uw:") or c.data == "unlock_main")
    def cb_unlock(c):
        chat_id, uid = c.message.chat.id, c.from_user.id
        _who[uid] = c.from_user.username
        bot.answer_callback_query(c.id)
        blocked = gate(uid)
        if blocked:
            return bot.send_message(chat_id, blocked)
        bot.clear_step_handler_by_chat_id(chat_id)
        action = (c.data.split(":", 1)[1] if ":" in c.data else "main")
        if action in ("main",):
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
                        _kb([[_btn("إلغاء", "uw:cancel")]]))
            _bot.register_next_step_handler(msg, _on_band_input)
        elif action == "bands":
            _show_bands(chat_id, uid)
        elif action == "mine":
            _show_mine(chat_id, uid)
        elif action == "del":
            _ask_delete(chat_id, uid)
        elif action == "settings":
            _send(chat_id, uid, "⚙️ الإعدادات", _settings_kb())
        elif action == "pub":
            _ask_pub(chat_id, uid)
        elif action == "lang":
            _send(chat_id, uid,
                  f"اللغة • اختيار اللغة\n\nاللغة الحالية: {'العربية' if _lang(uid) == 'ar' else 'English'}\n"
                  "اختر لغة واجهة البوت المفضلة:", _lang_kb())
        elif action.startswith("setlang:"):
            _set_setting(f"lang:{uid}", action.split(":", 1)[1])
            _send(chat_id, uid, "✅ تم تغيير اللغة.", _main_kb())
        elif action == "cancel":
            _send(chat_id, uid, "تم الإلغاء.", _main_kb())
        elif action.startswith("skip:"):
            _finish_single(chat_id, uid, action.split(":", 1)[1], None)

    _init_db()
