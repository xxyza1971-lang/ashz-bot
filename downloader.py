# -*- coding: utf-8 -*-
"""
وحدة تنزيل الفيديوهات لبوت أَشز
TikTok / Instagram / Facebook / YouTube / Snapchat / Pinterest

تُربط بالبوت من main.py عبر: downloader.setup(bot, ...)
ملف كوكيز اختياري (لإنستغرام/فيسبوك): ضعه في نفس مجلد قاعدة البيانات باسم cookies.txt
متغيرات اختيارية: HOURLY_LIMIT (30) ، DL_WORKERS (3) ، DL_TIMEOUT (240)
"""
import os
import re
import sys
import time
import glob
import shutil
import sqlite3
import logging
import tempfile
import threading
import subprocess
from urllib.parse import urlparse
from concurrent.futures import ThreadPoolExecutor

from telebot import types

log = logging.getLogger("downloader")

CAPTION = "✅ تم التنزيل بواسطة ᴀꜱʜᴢ ┆أَشز"
HOURLY_LIMIT = int(os.getenv("HOURLY_LIMIT", "30"))
WORKERS = int(os.getenv("DL_WORKERS", "3"))
DL_TIMEOUT = int(os.getenv("DL_TIMEOUT", "240"))
MAX_BYTES = 49 * 1024 * 1024  # حد تيليجرام لرفع ملفات البوتات

TMP_ROOT = os.path.join(tempfile.gettempdir(), "ashz_dl")
URL_RE = re.compile(r"https?://[^\s]+", re.I)

PLATFORMS = [
    ("TikTok", ("tiktok.com",)),
    ("Instagram", ("instagram.com", "instagr.am")),
    ("Facebook", ("facebook.com", "fb.watch", "fb.com", "fb.me")),
    ("YouTube", ("youtube.com", "youtu.be", "youtube-nocookie.com")),
    ("Snapchat", ("snapchat.com",)),
    ("Pinterest", ("pinterest.", "pin.it")),
]

INTRO = (
    "🔗 أرسل رابط الفيديو\n\n"
    "يقوم البوت بالتنزيل من:\n"
    "✅ TikTok\n✅ Instagram\n✅ Facebook\n✅ YouTube\n✅ Snapchat\n✅ Pinterest\n\n"
    "فقط أرسل الرابط واحصل على الفيديو في الرد."
)

_bot = None
_admin_id = None
_db = None
_db_lock = threading.Lock()
_cookies = None
_pool = ThreadPoolExecutor(max_workers=WORKERS)
_active = set()
_active_lock = threading.Lock()
_pending = {}  # token -> (url, platform, ts)
_last_alert = {}


# ───────────────────────── أدوات ─────────────────────────
def detect_platform(url):
    host = (urlparse(url).netloc or "").lower()
    for name, doms in PLATFORMS:
        if any(d in host for d in doms):
            return name
    return None


def _q(sql, args=(), one=False, commit=False):
    with _db_lock:
        cur = _db.execute(sql, args)
        if commit:
            _db.commit()
            return cur.lastrowid
        rows = cur.fetchall()
        return (rows[0] if rows else None) if one else rows


def _alert(text, key, every=900):
    now = time.time()
    if now - _last_alert.get(key, 0) < every:
        return
    _last_alert[key] = now
    try:
        _bot.send_message(_admin_id, text[:3500])
    except Exception:
        pass


def _safe_edit(chat_id, msg_id, text):
    try:
        _bot.edit_message_text(text, chat_id, msg_id)
    except Exception:
        pass


def _safe_delete(chat_id, msg_id):
    try:
        _bot.delete_message(chat_id, msg_id)
    except Exception:
        pass


def update_ytdlp():
    try:
        r = subprocess.run([sys.executable, "-m", "pip", "install", "-U", "yt-dlp"],
                           capture_output=True, text=True, timeout=240)
        return r.returncode == 0
    except Exception:
        log.exception("yt-dlp update failed")
        return False


def stats_text():
    if _db is None:
        return ""
    ok_all = _q("SELECT COUNT(*) FROM dl WHERE ok=1", one=True)[0]
    ok_24 = _q("SELECT COUNT(*) FROM dl WHERE ok=1 AND ts>?", (int(time.time()) - 86400,), one=True)[0]
    fail_24 = _q("SELECT COUNT(*) FROM dl WHERE ok=0 AND ts>?", (int(time.time()) - 86400,), one=True)[0]
    by = _q("SELECT platform, COUNT(*) c FROM dl WHERE ok=1 GROUP BY platform ORDER BY c DESC")
    lines = "\n".join(f"• {p}: {c}" for p, c in by) or "—"
    return (f"📥 تنزيل الفيديوهات\n"
            f"ناجحة: {ok_all} | آخر 24 ساعة: {ok_24} ناجح / {fail_24} فاشل\n{lines}")


# ───────────────────────── التنزيل ─────────────────────────
def _run_ytdlp(url, outdir, audio, height):
    out = os.path.join(outdir, "%(id)s.%(ext)s")
    cmd = [sys.executable, "-m", "yt_dlp",
           "--no-playlist", "--no-warnings", "--restrict-filenames",
           "--socket-timeout", "20", "--retries", "3", "--fragment-retries", "3",
           "--concurrent-fragments", "4", "-o", out]
    if _cookies and os.path.exists(_cookies):
        cmd += ["--cookies", _cookies]
    if audio:
        cmd += ["-f", "bestaudio/best", "-x", "--audio-format", "mp3", "--audio-quality", "0"]
    else:
        cmd += ["-f", "bv*+ba/b", "-S", f"res:{height},vcodec:h264,acodec:m4a",
                "--merge-output-format", "mp4"]
    cmd.append(url)
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=DL_TIMEOUT)
    files = [f for f in glob.glob(os.path.join(outdir, "*"))
             if not f.endswith((".part", ".ytdl", ".temp"))]
    return r.returncode, files, (r.stderr or "")[-600:]


def _clear(path):
    for f in glob.glob(os.path.join(path, "*")):
        try:
            os.remove(f)
        except Exception:
            pass


def _job(chat_id, uid, url, platform, audio, status_id, reply_to):
    tmp = tempfile.mkdtemp(prefix="dl_", dir=TMP_ROOT)
    row = _q("INSERT INTO dl(user_id,platform,ts,ok) VALUES(?,?,?,0)",
             (uid, platform, int(time.time())), commit=True)
    file, err, too_big, timed_out = None, "", False, False
    try:
        for h in ([0] if audio else [720, 480, 360]):
            _clear(tmp)
            try:
                code, files, err = _run_ytdlp(url, tmp, audio, h)
            except subprocess.TimeoutExpired:
                timed_out = True
                break
            if code == 0 and files:
                f = max(files, key=os.path.getsize)
                if os.path.getsize(f) <= MAX_BYTES:
                    file = f
                    break
                too_big = True      # كبير، جرّب جودة أقل
                continue
            break                   # فشل لسبب آخر

        if file:
            _safe_edit(chat_id, status_id, "📤 جارٍ الإرسال...")
            try:
                with open(file, "rb") as fh:
                    if audio:
                        _bot.send_audio(chat_id, fh, caption=CAPTION,
                                        reply_to_message_id=reply_to, timeout=180)
                    else:
                        _bot.send_video(chat_id, fh, caption=CAPTION, supports_streaming=True,
                                        reply_to_message_id=reply_to, timeout=180)
            except Exception:
                log.exception("send failed, trying as document")
                with open(file, "rb") as fh:
                    _bot.send_document(chat_id, fh, caption=CAPTION,
                                       reply_to_message_id=reply_to, timeout=180)
            _q("UPDATE dl SET ok=1 WHERE id=?", (row,), commit=True)
            _safe_delete(chat_id, status_id)
        else:
            if timed_out:
                msg = "⏱ استغرق التنزيل وقتًا طويلًا وتم إلغاؤه. حاول لاحقًا."
            elif too_big:
                msg = "📦 الفيديو كبير جدًا (أكثر من 50MB حتى بعد خفض الجودة). جرّب فيديو أقصر."
            else:
                msg = ("❌ تعذر تنزيل هذا الرابط.\n"
                       "تأكد أن الفيديو عام (غير خاص) وأن الرابط صحيح، وحاول مرة أخرى.")
                _alert(f"⚠️ فشل تنزيل من {platform}\n{url}\n\n{err}", "fail_" + platform)
            _safe_edit(chat_id, status_id, msg)
    except Exception as e:
        log.exception("download job crashed")
        _safe_edit(chat_id, status_id, "❌ حدث خطأ غير متوقع، حاول مرة أخرى.")
        _alert(f"🚨 خطأ في التنزيل: {e}", "crash", 300)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        with _active_lock:
            _active.discard(uid)


def _start(chat_id, user, url, platform, audio, reply_to=None, is_admin=False):
    uid = user.id
    if not is_admin:
        n = _q("SELECT COUNT(*) FROM dl WHERE user_id=? AND ts>?",
               (uid, int(time.time()) - 3600), one=True)[0]
        if n >= HOURLY_LIMIT:
            _bot.send_message(chat_id, "⏳ وصلت للحد المسموح في الساعة، حاول بعد قليل.")
            return
    with _active_lock:
        if uid in _active:
            _bot.send_message(chat_id, "⏳ لديك تنزيل قيد التنفيذ، انتظر حتى ينتهي.")
            return
        _active.add(uid)
    st = _bot.send_message(chat_id, "⏳ جارٍ التنزيل، انتظر قليلًا...")
    _pool.submit(_job, chat_id, uid, url, platform, audio, st.message_id, reply_to)


def _purge_pending():
    now = time.time()
    for k in [k for k, v in _pending.items() if now - v[2] > 3600]:
        _pending.pop(k, None)


def _daily():
    while True:
        time.sleep(24 * 3600)
        update_ytdlp()   # كل تنزيل يعمل بعملية جديدة فيستخدم النسخة المحدّثة
        for d in glob.glob(os.path.join(TMP_ROOT, "dl_*")):
            try:
                if time.time() - os.path.getmtime(d) > 3600:
                    shutil.rmtree(d, ignore_errors=True)
            except Exception:
                pass


def start_background():
    """تُستدعى مرة واحدة عند تشغيل البوت."""
    shutil.rmtree(TMP_ROOT, ignore_errors=True)
    os.makedirs(TMP_ROOT, exist_ok=True)
    threading.Thread(target=update_ytdlp, daemon=True).start()
    threading.Thread(target=_daily, daemon=True).start()


# ───────────────────────── الربط مع البوت ─────────────────────────
def setup(bot, *, db_path, admin_id, is_admin, gate, missing_channels,
          send_sub_required, back_markup):
    global _bot, _admin_id, _db, _cookies
    _bot, _admin_id = bot, admin_id
    base = os.path.dirname(db_path) or "."
    os.makedirs(base, exist_ok=True)
    os.makedirs(TMP_ROOT, exist_ok=True)
    _cookies = os.getenv("COOKIES_FILE", os.path.join(base, "cookies.txt"))
    _db = sqlite3.connect(os.path.join(base, "downloads.db"), check_same_thread=False)
    _db.executescript("""
        CREATE TABLE IF NOT EXISTS dl(
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER,
            platform TEXT, ts INTEGER, ok INTEGER DEFAULT 0);
        CREATE INDEX IF NOT EXISTS idx_dl_user_ts ON dl(user_id, ts);
    """)
    _db.commit()

    def allowed(user, chat_id):
        """يرجع True إذا يحق للمستخدم الاستخدام (حظر/إغلاق/اشتراك)."""
        blocked = gate(user.id)
        if blocked:
            bot.send_message(chat_id, blocked)
            return False
        if missing_channels(user.id):
            send_sub_required(chat_id)
            return False
        return True

    @bot.callback_query_handler(func=lambda c: c.data == "dl" or (c.data or "").startswith("dlx:"))
    def cb_download(c):
        chat_id = c.message.chat.id
        bot.answer_callback_query(c.id)
        if not allowed(c.from_user, chat_id):
            return
        if c.data == "dl":
            bot.clear_step_handler_by_chat_id(chat_id)
            bot.send_message(chat_id, INTRO, reply_markup=back_markup())
            return
        try:
            _, kind, token = c.data.split(":", 2)
        except ValueError:
            return
        item = _pending.pop(token, None)
        if not item:
            bot.send_message(chat_id, "انتهت صلاحية الطلب، أرسل الرابط مرة أخرى.")
            return
        try:
            bot.delete_message(chat_id, c.message.message_id)
        except Exception:
            pass
        _start(chat_id, c.from_user, item[0], item[1], kind == "a",
               is_admin=is_admin(c.from_user.id))

    @bot.message_handler(
        content_types=["text"],
        func=lambda m: bool(m.text) and not m.text.startswith("/")
        and URL_RE.search(m.text) is not None)
    def on_link(m):
        if not allowed(m.from_user, m.chat.id):
            return
        url = URL_RE.search(m.text).group(0)
        platform = detect_platform(url)
        if not platform:
            bot.send_message(
                m.chat.id,
                "❌ هذا الرابط غير مدعوم.\nالمنصات المدعومة: TikTok, Instagram, "
                "Facebook, YouTube, Snapchat, Pinterest.")
            return
        if platform == "YouTube":
            _purge_pending()
            token = f"{m.from_user.id}{int(time.time() * 1000) % 10**8}"
            _pending[token] = (url, platform, time.time())
            kb = types.InlineKeyboardMarkup()
            kb.row(types.InlineKeyboardButton("🎬 فيديو", callback_data=f"dlx:v:{token}"),
                   types.InlineKeyboardButton("🎵 صوت MP3", callback_data=f"dlx:a:{token}"))
            bot.send_message(m.chat.id, "اختر الصيغة:", reply_markup=kb,
                             reply_to_message_id=m.message_id)
            return
        _start(m.chat.id, m.from_user, url, platform, False, m.message_id,
               is_admin=is_admin(m.from_user.id))
