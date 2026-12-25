# -*- coding: utf-8 -*-
"""
راصد الحسابات / مراقب الفك (unlock_watch.py)
متوافق مباشرة مع main.py:
    unlock_watch.setup(
        bot, q=q, gate=gate, is_admin=is_admin,
        back_markup=back_markup, get_setting=get_setting, set_setting=set_setting
    )
"""
import io
import json
import logging
import os
import re
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

from telebot import types

log = logging.getLogger("unlock_watch")

IRAQ_TZ = timezone(timedelta(hours=3))
CHECK_INTERVAL = int(os.getenv("UW_CHECK_INTERVAL", "30"))   # ثوانٍ بين الدورات
MAX_FILTER_USERS = 50000
DEFAULT_BY = os.getenv("UW_DEFAULT_BY", "")
DEFAULT_GIF = os.getenv("UW_DEFAULT_GIF", "")

_USER_RE = re.compile(r"^[A-Za-z0-9._]{1,30}$")

_bot = None
_q = None
_gate = None
_is_admin = None
_back_markup = None
_get_setting = None
_set_setting = None

_state = {}          # uid -> dict(mode, username, ...)
_state_lock = threading.Lock()
_worker_started = False


# ───────────────────────── قاعدة البيانات ─────────────────────────
def _init_db():
    _q(
        """CREATE TABLE IF NOT EXISTS uw_watches(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            username TEXT NOT NULL,
            watch_type TEXT NOT NULL DEFAULT 'unlock',
            ban_type TEXT DEFAULT '',
            last_status TEXT DEFAULT '',
            added_at REAL NOT NULL,
            notified INTEGER DEFAULT 0,
            UNIQUE(user_id, username, watch_type)
        )""",
        commit=True,
    )
    _q(
        """CREATE TABLE IF NOT EXISTS uw_prefs(
            user_id INTEGER PRIMARY KEY,
            lang TEXT DEFAULT 'ar',
            by_name TEXT DEFAULT '',
            msg_enabled INTEGER DEFAULT 1,
            custom_msg TEXT DEFAULT '',
            webhook TEXT DEFAULT '',
            gif_enabled INTEGER DEFAULT 1,
            gif_id TEXT DEFAULT ''
        )""",
        commit=True,
    )


def _prefs(uid):
    row = _q("SELECT * FROM uw_prefs WHERE user_id=?", (uid,), one=True)
    if not row:
        _q("INSERT OR IGNORE INTO uw_prefs(user_id) VALUES(?)", (uid,), commit=True)
        row = _q("SELECT * FROM uw_prefs WHERE user_id=?", (uid,), one=True)
    return dict(row) if row else {
        "user_id": uid, "lang": "ar", "by_name": "", "msg_enabled": 1,
        "custom_msg": "", "webhook": "", "gif_enabled": 1, "gif_id": "",
    }


def _set_pref(uid, col, val):
    _prefs(uid)
    _q(f"UPDATE uw_prefs SET {col}=? WHERE user_id=?", (val, uid), commit=True)


# ───────────────────────── أدوات مساعدة ─────────────────────────
def _clean_user(text):
    u = (text or "").strip().lstrip("@").strip()
    if "/" in u:
        parts = [p for p in u.split("?")[0].split("/") if p]
        u = parts[-1] if parts else ""
    u = u.lstrip("@").strip().lower()
    return u if _USER_RE.match(u) else ""


def _parse_users(raw):
    found = []
    seen = set()
    for token in re.split(r"[\s,;]+", raw or ""):
        u = _clean_user(token)
        if u and u not in seen:
            seen.add(u)
            found.append(u)
            if len(found) >= MAX_FILTER_USERS:
                break
    return found


def _format_tat(seconds):
    seconds = max(0, int(seconds))
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h}h {m}m {s}s"


def _now_str():
    return datetime.now(IRAQ_TZ).strftime("%m/%d/%Y %I:%M:%S %p")


def _kb(rows):
    kb = types.InlineKeyboardMarkup(row_width=2)
    for row in rows:
        kb.row(*row)
    return kb


def _btn(text, cb):
    return types.InlineKeyboardButton(text, callback_data=cb)


def _send_or_edit(chat_id, text, kb=None, uid=None, message=None):
    p = _prefs(uid) if uid else {"gif_enabled": 1, "gif_id": ""}
    gif = (p.get("gif_id") or DEFAULT_GIF) if p.get("gif_enabled", 1) else ""

    if message is not None:
        try:
            if message.content_type == "animation" and gif:
                return _bot.edit_message_caption(
                    text, chat_id, message.message_id, reply_markup=kb
                )
            if message.content_type == "text" and not gif:
                return _bot.edit_message_text(
                    text, chat_id, message.message_id, reply_markup=kb
                )
        except Exception as e:
            if "not modified" in str(e).lower():
                return message

    if gif:
        try:
            return _bot.send_animation(chat_id, gif, caption=text, reply_markup=kb)
        except Exception:
            log.warning("تعذر إرسال GIF، سيتم الإرسال كنص.")
    return _bot.send_message(chat_id, text, reply_markup=kb)


def _post_webhook(url, payload):
    if not url or not url.startswith(("http://", "https://")):
        return
    try:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=data,
            headers={"Content-Type": "application/json", "User-Agent": "AshzBot/1.0"},
            method="POST",
        )
        urllib.request.urlopen(req, timeout=10).read()
    except Exception as e:
        log.warning("فشل إرسال Webhook: %s", e)


# ───────────────────────── فحص حالة حساب إنستغرام ─────────────────────────
def check_instagram_status(username):
    """
    يرجع:
      'active'   -> الحساب ظاهر ونشط
      'inactive' -> الحساب غير موجود أو معطّل/مبند
      None       -> تعذر التأكد (Rate Limit أو خطأ شبكة)
    """
    url = f"https://www.instagram.com/{username}/"
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": (
                "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
                "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
            ),
            "Accept-Language": "en-US,en;q=0.9",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=12) as resp:
            body = resp.read().decode("utf-8", "ignore")
            low = body.lower()
            if (
                "page isn't available" in low
                or "sorry, this page" in low
                or "broken" in low and "link you followed" in low
            ):
                return "inactive"
            if f'property="og:title"' in low or f"@{username}" in low:
                return "active"
            return None
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return "inactive"
        if e.code in (401, 429, 403):
            return None
        return None
    except Exception:
        return None


# ───────────────────────── النصوص والأزرار ─────────────────────────
def _main_view(uid):
    p = _prefs(uid)
    ar = p["lang"] != "en"
    title = "‹ راصد الحسابات ›" if ar else "‹ Monitor v2 ›"
    rows = [
        [_btn("قائمة" if ar else "List", "uw:list"), _btn("مفرد" if ar else "Single", "uw:single")],
        [_btn("مراقب الباند" if ar else "Ban Monitor", "uw:ban"), _btn("فلترة قائمة" if ar else "Filter List", "uw:filter")],
        [_btn("حساباتي" if ar else "My Accounts", "uw:my:0")],
        [_btn("حذف حساب من قائمتي" if ar else "Delete Account", "uw:del:0")],
        [_btn("الإعدادات" if ar else "Settings", "uw:settings"), _btn("اللغة • LANG", "uw:lang")],
        [_btn("🔙 رجوع للقائمة الرئيسية" if ar else "🔙 Main Menu", "menu")],
    ]
    return title, _kb(rows)


def _settings_view(uid):
    p = _prefs(uid)
    ar = p["lang"] != "en"
    name = p["by_name"] or ("لا يوجد ❌" if ar else "None ❌")
    if p["msg_enabled"]:
        msg_s = (p["custom_msg"] or ("تم فك الباند (افتراضي)" if ar else "Unbanned (default)")) + " ✅"
    else:
        msg_s = "معطل ❌" if ar else "Disabled ❌"
    wh = p["webhook"] or ("لا يوجد ❌" if ar else "None ❌")
    gif_s = ("مفعل ✅" if ar else "Enabled ✅") if p["gif_enabled"] else ("معطل ❌" if ar else "Disabled ❌")
    lang_s = "العربية" if ar else "ENGLISH"
    text = (
        f"‹ {'الإعدادات' if ar else 'Settings'} ›\n\n"
        f"{'الاسم' if ar else 'Name'}: {name}\n"
        f"{'الرسالة' if ar else 'Message'}: {msg_s}\n"
        f"{'الويب هوك' if ar else 'Webhook'}: {wh}\n"
        f"gif: {gif_s}\n"
        f"{'اللغة' if ar else 'Language'}: {lang_s}"
    )
    rows = [
        [_btn("تعيين الاسم" if ar else "Set Name", "uw:s:name"), _btn("الويب هوك" if ar else "Webhook", "uw:s:wh")],
        [_btn("تعيين الرسالة" if ar else "Set Msg", "uw:s:msg"),
         _btn(f"{'الرسالة' if ar else 'Msg'}: {'مفعل' if p['msg_enabled'] else 'معطل'}", "uw:s:msgtog")],
        [_btn("تعيين gif" if ar else "Set GIF", "uw:s:gif"),
         _btn(f"gif: {'مفعل ✅' if p['gif_enabled'] else 'معطل ❌'}", "uw:s:giftog")],
        [_btn("مسح الاسم" if ar else "Clear Name", "uw:s:clrname"),
         _btn("استعادة الرسالة" if ar else "Reset Msg", "uw:s:rstmsg")],
        [_btn("مسح الويب هوك" if ar else "Clear Webhook", "uw:s:clrwh"),
         _btn("استعادة gif" if ar else "Reset GIF", "uw:s:rstgif")],
        [_btn("اللغة • LANG", "uw:lang"), _btn("رجوع" if ar else "Back", "uw:main")],
    ]
    return text, _kb(rows)


def _lang_view(uid):
    p = _prefs(uid)
    ar = p["lang"] != "en"
    text = (
        f"‹ {'اللغة • اختيار اللغة' if ar else 'Language'} ›\n\n"
        f"{'اللغة الحالية' if ar else 'Current'}: {'العربية' if ar else 'ENGLISH'}\n\n"
        f"{'اختر لغة واجهة البوت المفضلة:' if ar else 'Choose your preferred language:'}"
    )
    rows = [
        [_btn("‹ العربية ›" if ar else "العربية", "uw:setlang:ar"),
         _btn("‹ ENGLISH ›" if not ar else "ENGLISH", "uw:setlang:en")],
        [_btn("الإعدادات" if ar else "Settings", "uw:settings"),
         _btn("الرئيسية" if ar else "Home", "uw:main")],
    ]
    return text, _kb(rows)


def _list_accounts(uid, watch_type="unlock", page=0, for_delete=False):
    rows = _q(
        "SELECT * FROM uw_watches WHERE user_id=? AND watch_type=? ORDER BY id DESC",
        (uid, watch_type),
        many=True,
    )
    ar = _prefs(uid)["lang"] != "en"
    if not rows:
        txt = ("لا توجد حسابات للحذف." if for_delete else "لا توجد حسابات.") if ar else (
            "No accounts to delete." if for_delete else "No accounts."
        )
        return txt, _kb([[_btn("رجوع" if ar else "Back", "uw:ban" if watch_type == "ban" else "uw:main")]])

    per_page = 10
    total = len(rows)
    start = page * per_page
    chunk = rows[start:start + per_page]
    lines = [f"عدد الحسابات: {total}" if ar else f"Total: {total}", ""]
    kb_rows = []
    for r in chunk:
        st = r["last_status"] or "..."
        bt = f" ({r['ban_type']})" if r["ban_type"] else ""
        lines.append(f"• @{r['username']} — {st}{bt}")
        if for_delete:
            kb_rows.append([_btn(f"🗑 @{r['username']}", f"uw:rm:{r['id']}:{watch_type}")])

    nav = []
    if page > 0:
        tag = "del" if for_delete else ("bmy" if watch_type == "ban" else "my")
        nav.append(_btn("◀", f"uw:{tag}:{page - 1}"))
    if start + per_page < total:
        tag = "del" if for_delete else ("bmy" if watch_type == "ban" else "my")
        nav.append(_btn("▶", f"uw:{tag}:{page + 1}"))
    if nav:
        kb_rows.append(nav)
    kb_rows.append([_btn("رجوع" if ar else "Back", "uw:ban" if watch_type == "ban" else "uw:main")])
    return "\n".join(lines), _kb(kb_rows)


# ───────────────────────── إضافة وحذف الحسابات ─────────────────────────
def _add_watch(uid, username, watch_type="unlock", ban_type=""):
    _q(
        """INSERT OR REPLACE INTO uw_watches(user_id, username, watch_type, ban_type, last_status, added_at, notified)
           VALUES(?, ?, ?, ?, '', ?, 0)""",
        (uid, username, watch_type, ban_type[:64], time.time()),
        commit=True,
    )


def _remove_watch(uid, username, watch_type="unlock"):
    _q(
        "DELETE FROM uw_watches WHERE user_id=? AND username=? AND watch_type=?",
        (uid, username, watch_type),
        commit=True,
    )


# ───────────────────────── عامل الرصد في الخلفية ─────────────────────────
def _send_alert(row, event, tat_str, now_str):
    uid = row["user_id"]
    username = row["username"]
    p = _prefs(uid)
    by = p["by_name"] or DEFAULT_BY
    lines = []
    if event == "unlock":
        if p["msg_enabled"] and p["custom_msg"]:
            lines.append(p["custom_msg"])
        lines.append(f"You can use @{username} again")
    else:
        lines.append(f"@{username} has been banned")
    if row["ban_type"]:
        lines.append(f"Ban Type: {row['ban_type']}")
    lines.append(f"TAT: {tat_str}")
    lines.append(f"Time: {now_str}")
    if by:
        lines.append(f"By: {by}")
    text = "\n".join(lines)

    gif = (p.get("gif_id") or DEFAULT_GIF) if p.get("gif_enabled", 1) else ""
    try:
        if gif:
            _bot.send_animation(uid, gif, caption=text)
        else:
            _bot.send_message(uid, text)
    except Exception as e:
        log.warning("تعذر إرسال إشعار لـ %s: %s", uid, e)

    if p.get("webhook"):
        _post_webhook(p["webhook"], {
            "event": event,
            "username": username,
            "ban_type": row["ban_type"] or "",
            "tat": tat_str,
            "time": now_str,
            "by": by,
        })


def _monitor_loop():
    while True:
        try:
            rows = _q("SELECT * FROM uw_watches WHERE notified=0", many=True)
            if not rows:
                time.sleep(CHECK_INTERVAL)
                continue

            by_user = {}
            for r in rows:
                by_user.setdefault(r["username"], []).append(dict(r))

            for username, watchers in by_user.items():
                status = check_instagram_status(username)
                if status is None:
                    time.sleep(2)
                    continue
                now_ts = time.time()
                now_s = _now_str()
                for w in watchers:
                    _q("UPDATE uw_watches SET last_status=? WHERE id=?", (status, w["id"]), commit=True)
                    if w["watch_type"] == "unlock" and status == "active":
                        _q("UPDATE uw_watches SET notified=1 WHERE id=?", (w["id"],), commit=True)
                        _send_alert(w, "unlock", _format_tat(now_ts - w["added_at"]), now_s)
                    elif w["watch_type"] == "ban" and status == "inactive":
                        _q("UPDATE uw_watches SET notified=1 WHERE id=?", (w["id"],), commit=True)
                        _send_alert(w, "ban", _format_tat(now_ts - w["added_at"]), now_s)
                time.sleep(1.5)
        except Exception:
            log.exception("خطأ في حلقة راصد الحسابات")
        time.sleep(CHECK_INTERVAL)


def _run_filter(chat_id, uid, usernames):
    active, inactive, unknown = [], [], []
    for u in usernames:
        st = check_instagram_status(u)
        if st == "active":
            active.append(u)
        elif st == "inactive":
            inactive.append(u)
        else:
            unknown.append(u)
        time.sleep(0.5)

    summary = (
        f"‹ نتيجة فلترة القائمة ›\n\n"
        f"✅ نشط: {len(active)}\n"
        f"🚫 معطّل/غير متاح: {len(inactive)}\n"
        f"⚠️ غير مؤكد: {len(unknown)}"
    )
    _bot.send_message(chat_id, summary)
    for title, items, fname in (
        ("نشط", active, "active.txt"),
        ("معطّل", inactive, "inactive.txt"),
    ):
        if items:
            buf = io.BytesIO(("\n".join(items)).encode("utf-8"))
            buf.name = fname
            _bot.send_document(chat_id, buf, caption=f"{title}: {len(items)}")


# ───────────────────────── الربط مع main.py ─────────────────────────
def setup(bot, *, q, gate, is_admin, back_markup, get_setting, set_setting):
    global _bot, _q, _gate, _is_admin, _back_markup, _get_setting, _set_setting, _worker_started
    _bot = bot
    _q = q
    _gate = gate
    _is_admin = is_admin
    _back_markup = back_markup
    _get_setting = get_setting
    _set_setting = set_setting

    _init_db()

    if not _worker_started:
        _worker_started = True
        threading.Thread(target=_monitor_loop, daemon=True).start()

    @bot.callback_query_handler(func=lambda c: (c.data or "").startswith("uw:"))
    def on_uw_cb(c):
        uid, chat_id = c.from_user.id, c.message.chat.id
        blocked = _gate(uid)
        if blocked:
            bot.answer_callback_query(c.id, blocked, show_alert=True)
            return
        bot.answer_callback_query(c.id)
        data = c.data
        ar = _prefs(uid)["lang"] != "en"

        if data == "uw:main":
            with _state_lock:
                _state.pop(uid, None)
            t, kb = _main_view(uid)
            _send_or_edit(chat_id, t, kb, uid, c.message)
            return

        if data == "uw:cancel":
            with _state_lock:
                _state.pop(uid, None)
            t, kb = _main_view(uid)
            _send_or_edit(chat_id, t, kb, uid, c.message)
            return

        if data == "uw:single":
            t = "‹ مراقبة حساب مفرد ›\nأرسل اليوزر لمراقبته." if ar else "‹ Single Monitor ›\nSend username to monitor."
            kb = _kb([[_btn("إضافة" if ar else "Add", "uw:single:add"), _btn("حذف" if ar else "Delete", "uw:single:del")],
                      [_btn("رجوع" if ar else "Back", "uw:main")]])
            _send_or_edit(chat_id, t, kb, uid, c.message)
            return

        if data in ("uw:single:add", "uw:single:del"):
            mode = "single_add" if data.endswith("add") else "single_del"
            with _state_lock:
                _state[uid] = {"mode": mode}
            t = "أرسل اليوزر الآن (مثال: @x.98):" if ar else "Send username now:"
            _send_or_edit(chat_id, t, _kb([[_btn("إلغاء" if ar else "Cancel", "uw:cancel")]]), uid, c.message)
            return

        if data == "uw:skip_ban":
            with _state_lock:
                st = _state.pop(uid, None)
            if st and st.get("username"):
                _add_watch(uid, st["username"], "unlock", "")
                _send_or_edit(chat_id, f"✅ تمت إضافة @{st['username']} للمراقبة.", _main_view(uid)[1], uid, c.message)
            return

        if data == "uw:list":
            t = "‹ قائمة اليوزرات ›\nأرسل اليوزرات أو ملف .txt" if ar else "‹ Username List ›\nSend usernames or .txt file"
            kb = _kb([
                [_btn("إضافة للمراقبة" if ar else "Add", "uw:list:add"), _btn("حذف" if ar else "Delete", "uw:list:del")],
                [_btn("فلترة (بدون مراقبة)" if ar else "Filter Only", "uw:filter")],
                [_btn("رجوع" if ar else "Back", "uw:main")],
            ])
            _send_or_edit(chat_id, t, kb, uid, c.message)
            return

        if data in ("uw:list:add", "uw:list:del"):
            mode = "list_add" if data.endswith("add") else "list_del"
            with _state_lock:
                _state[uid] = {"mode": mode}
            t = "أرسل اليوزرات أو ارفع ملف .txt:" if ar else "Send usernames or upload .txt:"
            _send_or_edit(chat_id, t, _kb([[_btn("إلغاء" if ar else "Cancel", "uw:cancel")]]), uid, c.message)
            return

        if data == "uw:filter":
            with _state_lock:
                _state[uid] = {"mode": "filter"}
            t = (
                "‹ فلترة القائمة ›\nأرسل اليوزرات أو ارفع ملف .txt (بحد أقصى 50,000):\n(فحص فقط — بدون إضافة للمراقبة)"
                if ar else
                "‹ Filter List ›\nSend usernames or .txt (max 50,000):\n(check only)"
            )
            _send_or_edit(chat_id, t, _kb([[_btn("إلغاء" if ar else "Cancel", "uw:cancel")]]), uid, c.message)
            return

        if data == "uw:ban":
            cnt = _q("SELECT COUNT(*) c FROM uw_watches WHERE user_id=? AND watch_type='ban'", (uid,), one=True)["c"]
            t = (
                f"‹ مراقب الباند ›\n\nالحسابات المراقبة حالياً: {cnt}\n\n"
                "أرسل يوزر نشط (أو قائمة / ملف .txt) لمراقبته:\n"
                "(سيصلك إشعار فوري مع الوقت والتفاصيل عند الباند)"
            )
            kb = _kb([
                [_btn("إضافة" if ar else "Add", "uw:ban:add"), _btn("حذف" if ar else "Delete", "uw:ban:del")],
                [_btn("حسابات الباند" if ar else "Ban Accounts", "uw:bmy:0")],
                [_btn("رجوع" if ar else "Back", "uw:main")],
            ])
            _send_or_edit(chat_id, t, kb, uid, c.message)
            return

        if data in ("uw:ban:add", "uw:ban:del"):
            mode = "ban_add" if data.endswith("add") else "ban_del"
            with _state_lock:
                _state[uid] = {"mode": mode}
            t = "أرسل اليوزر (أو قائمة / ملف .txt):" if ar else "Send username(s) or .txt:"
            _send_or_edit(chat_id, t, _kb([[_btn("إلغاء" if ar else "Cancel", "uw:cancel")]]), uid, c.message)
            return

        if data.startswith(("uw:my:", "uw:bmy:", "uw:del:")):
            _, tag, pstr = data.split(":", 2)
            page = int(pstr) if pstr.isdigit() else 0
            wt = "ban" if tag == "bmy" else "unlock"
            t, kb = _list_accounts(uid, wt, page, for_delete=(tag == "del"))
            _send_or_edit(chat_id, t, kb, uid, c.message)
            return

        if data.startswith("uw:rm:"):
            parts = data.split(":")
            wid = int(parts[2])
            wt = parts[3] if len(parts) > 3 else "unlock"
            _q("DELETE FROM uw_watches WHERE id=? AND user_id=?", (wid, uid), commit=True)
            t, kb = _list_accounts(uid, wt, 0, for_delete=True)
            _send_or_edit(chat_id, t, kb, uid, c.message)
            return

        if data == "uw:lang":
            t, kb = _lang_view(uid)
            _send_or_edit(chat_id, t, kb, uid, c.message)
            return

        if data.startswith("uw:setlang:"):
            _set_pref(uid, "lang", data.split(":")[-1])
            t, kb = _lang_view(uid)
            _send_or_edit(chat_id, t, kb, uid, c.message)
            return

        if data == "uw:settings":
            t, kb = _settings_view(uid)
            _send_or_edit(chat_id, t, kb, uid, c.message)
            return

        if data.startswith("uw:s:"):
            act = data.split(":")[-1]
            p = _prefs(uid)
            if act == "msgtog":
                _set_pref(uid, "msg_enabled", 0 if p["msg_enabled"] else 1)
            elif act == "giftog":
                _set_pref(uid, "gif_enabled", 0 if p["gif_enabled"] else 1)
            elif act == "clrname":
                _set_pref(uid, "by_name", "")
            elif act == "rstmsg":
                _set_pref(uid, "custom_msg", "")
                _set_pref(uid, "msg_enabled", 1)
            elif act == "clrwh":
                _set_pref(uid, "webhook", "")
            elif act == "rstgif":
                _set_pref(uid, "gif_id", "")
                _set_pref(uid, "gif_enabled", 1)
            elif act in ("name", "msg", "wh", "gif"):
                with _state_lock:
                    _state[uid] = {"mode": f"set_{act}"}
                prompts = {
                    "name": "أرسل الاسم (سيظهر في سطر By:):",
                    "msg": "أرسل نص الرسالة المخصصة عند فك الباند:",
                    "wh": "أرسل رابط الويب هوك (http/https):",
                    "gif": "أرسل صورة متحركة (GIF) الآن:",
                }
                _send_or_edit(chat_id, prompts[act], _kb([[_btn("إلغاء", "uw:settings")]]), uid, c.message)
                return
            t, kb = _settings_view(uid)
            _send_or_edit(chat_id, t, kb, uid, c.message)

    @bot.message_handler(
        content_types=["text", "document", "animation"],
        func=lambda m: m.from_user and m.from_user.id in _state and not (m.text or "").startswith("/"),
    )
    def on_uw_msg(m):
        uid, chat_id = m.from_user.id, m.chat.id
        with _state_lock:
            st = _state.get(uid)
        if not st:
            return
        mode = st["mode"]

        if mode == "set_gif":
            if m.animation:
                _set_pref(uid, "gif_id", m.animation.file_id)
                _set_pref(uid, "gif_enabled", 1)
                with _state_lock:
                    _state.pop(uid, None)
                t, kb = _settings_view(uid)
                _send_or_edit(chat_id, t, kb, uid)
            else:
                bot.send_message(chat_id, "أرسل ملف GIF من فضلك.")
            return

        raw = m.text or ""
        if m.document:
            try:
                info = bot.get_file(m.document.file_id)
                raw = bot.download_file(info.file_path).decode("utf-8", "ignore")
            except Exception:
                bot.send_message(chat_id, "تعذر قراءة الملف.")
                return

        if mode == "set_name":
            _set_pref(uid, "by_name", raw.strip()[:64])
            with _state_lock:
                _state.pop(uid, None)
            t, kb = _settings_view(uid)
            _send_or_edit(chat_id, t, kb, uid)
            return

        if mode == "set_msg":
            _set_pref(uid, "custom_msg", raw.strip()[:300])
            _set_pref(uid, "msg_enabled", 1)
            with _state_lock:
                _state.pop(uid, None)
            t, kb = _settings_view(uid)
            _send_or_edit(chat_id, t, kb, uid)
            return

        if mode == "set_wh":
            val = raw.strip()
            if not val.startswith(("http://", "https://")):
                bot.send_message(chat_id, "أرسل رابطاً يبدأ بـ http:// أو https://")
                return
            _set_pref(uid, "webhook", val)
            with _state_lock:
                _state.pop(uid, None)
            t, kb = _settings_view(uid)
            _send_or_edit(chat_id, t, kb, uid)
            return

        if mode == "single_ban_type":
            _add_watch(uid, st["username"], "unlock", raw.strip()[:64])
            with _state_lock:
                _state.pop(uid, None)
            _send_or_edit(chat_id, f"✅ تمت إضافة @{st['username']} للمراقبة.", _main_view(uid)[1], uid)
            return

        users = _parse_users(raw)
        if not users:
            bot.send_message(chat_id, "لم أجد يوزراً صالحاً. أرسل اليوزر بدون مسافات.")
            return

        if mode == "single_add":
            u = users[0]
            with _state_lock:
                _state[uid] = {"mode": "single_ban_type", "username": u}
            t = (
                f"‹ الحساب › @{u}\n\n"
                "نوع الباند (اختياري):\n"
                "أرسل نوع الباند (مثال: impersonation أو commercial أو 180 days)\n"
                "أو اضغط تخطي للمتابعة بدون نوع:"
            )
            kb = _kb([[_btn("تخطي", "uw:skip_ban"), _btn("إلغاء", "uw:cancel")]])
            _send_or_edit(chat_id, t, kb, uid)
            return

        if mode == "single_del":
            _remove_watch(uid, users[0], "unlock")
            with _state_lock:
                _state.pop(uid, None)
            _send_or_edit(chat_id, f"🗑 تم حذف @{users[0]}.", _main_view(uid)[1], uid)
            return

        if mode in ("list_add", "ban_add"):
            wt = "ban" if mode == "ban_add" else "unlock"
            for u in users:
                _add_watch(uid, u, wt, "")
            with _state_lock:
                _state.pop(uid, None)
            _send_or_edit(chat_id, f"✅ تمت إضافة {len(users)} حساب للمراقبة.", _main_view(uid)[1], uid)
            return

        if mode in ("list_del", "ban_del"):
            wt = "ban" if mode == "ban_del" else "unlock"
            for u in users:
                _remove_watch(uid, u, wt)
            with _state_lock:
                _state.pop(uid, None)
            _send_or_edit(chat_id, f"🗑 تم حذف {len(users)} حساب.", _main_view(uid)[1], uid)
            return

        if mode == "filter":
            with _state_lock:
                _state.pop(uid, None)
            bot.send_message(chat_id, f"⏳ جاري فحص {len(users)} يوزر...")
            threading.Thread(target=_run_filter, args=(chat_id, uid, users), daemon=True).start()
