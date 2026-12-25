# -*- coding: utf-8 -*-
"""
تحويل الفيديو إلى أغاني (MP3) - زر «تحويل الفيديو إلى أغاني».
يُربط من main.py عبر audio_tools.setup(...) قبل معالجات الأزرار الأخرى.
"""
import os
import shutil
import logging
import tempfile
import threading
import subprocess

from telebot import types

log = logging.getLogger("audio_tools")

# ضع هنا file_id للـ GIF أو رابط/مسار ملف الـ GIF. إن بقي فارغاً يُرسل النص بدون صورة.
VIDEO_TO_AUDIO_GIF = os.getenv("VIDEO_TO_AUDIO_GIF", "")
_LOCAL_GIF = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "hands.gif")

MAX_DOWNLOAD = 20 * 1024 * 1024        # حد تنزيل الملفات في Bot API
DEFAULT_NAME = "audio"
MAX_COVER_BYTES = 200 * 1024
BITRATES = ("192k", "128k", "96k")

HELP_TEXT = (
    "<b>المساعدة</b>\n"
    "<blockquote>كيف يستخدم البوت؟\n"
    "1. أرسل أي فيديو\n"
    "2. أدخل اسم الملف الصوتي (أو تخطى)\n"
    "3. أدخل اسم الفنان (أو تخطى)\n"
    "4. أرسل صورة الغلاف (أو تخطى)\n"
    "5. استلم الملف الصوتي</blockquote>"
)
NAME_TEXT = (
    "• أرسل اسم الملف الصوتي أو اضغط ( تخطي ) •\n\n"
    "  * ملاحظة: اذا ضغطت ( تخطي ) سيكون اسم الملف ( audio ) تلقائياً •"
)
ARTIST_TEXT = (
    "• أرسل اسم الفنان أو اضغط ( تخطي ) •\n\n"
    "  * ملاحظة: اذا ضغطت ( تخطي ) سيكون اسم الفنان ( audio ) تلقائياً •"
)
COVER_TEXT = "• أرسل صورة الغلاف أو اضغط ( تخطي ) •"
VIDEO_PROMPT = "🎬 أرسل الفيديو الذي تريد تحويله."
WAIT_TEXT = "⏳ جاري تحويل الفيديو إلى ملف صوتي..."
DONE_TEXT = "تم تحويل الفيديو الى ملف صوتي بنجاح"

_bot = None
_q = None
_gate = None
_back = None
_missing = None
_send_sub = None
_state = {}          # uid -> dict(step, video, name, artist, cover)
_lock = threading.Lock()


# ───────────── أدوات الإرسال ─────────────
def _kb(rows):
    kb = types.InlineKeyboardMarkup(row_width=2)
    for row in rows:
        kb.row(*row)
    return kb


def _btn(text, cb):
    return types.InlineKeyboardButton(text, callback_data=cb)


def _send(chat_id, text, kb=None):
    """يرسل الـ GIF ملتصقاً بالنص إن وُجد، وإلا نصاً فقط."""
    if VIDEO_TO_AUDIO_GIF:
        try:
            return _bot.send_animation(chat_id, VIDEO_TO_AUDIO_GIF, caption=text,
                                       reply_markup=kb, parse_mode="HTML")
        except Exception:
            log.warning("تعذر إرسال VIDEO_TO_AUDIO_GIF، سيتم الإرسال كنص.")
    if os.path.exists(_LOCAL_GIF):
        try:
            with open(_LOCAL_GIF, "rb") as f:
                return _bot.send_animation(chat_id, f, caption=text,
                                           reply_markup=kb, parse_mode="HTML")
        except Exception:
            log.warning("تعذر إرسال hands.gif، سيتم الإرسال كنص.")
    return _bot.send_message(chat_id, text, reply_markup=kb, parse_mode="HTML")


def _skip_kb(step):
    return _kb([[_btn("تخطي", f"va:skip:{step}")], [_btn("رجوع", "va:back")]])


def _back_kb():
    return _kb([[_btn("رجوع", "va:back")]])


# ───────────── الخطوات ─────────────
def _start(chat_id, uid):
    with _lock:
        _state[uid] = {"step": "video", "video": None, "name": DEFAULT_NAME,
                       "artist": DEFAULT_NAME, "cover": None}
    _send(chat_id, HELP_TEXT, _back_kb())


def _ask(chat_id, uid, step):
    with _lock:
        if uid not in _state:
            return
        _state[uid]["step"] = step
    text = {"name": NAME_TEXT, "artist": ARTIST_TEXT, "cover": COVER_TEXT}[step]
    _send(chat_id, text, _skip_kb(step))


def _on_video(m):
    uid, chat_id = m.from_user.id, m.chat.id
    with _lock:
        st = _state.get(uid)
        if not st or st["step"] != "video":
            return
    vid = m.video or m.document
    if not vid:
        return _send(chat_id, VIDEO_PROMPT, _back_kb())
    if getattr(vid, "file_size", 0) and vid.file_size > MAX_DOWNLOAD:
        return _send(chat_id, "❌ حجم الفيديو يتجاوز 20MB، وهو الحد الذي تسمح به تيليجرام للتنزيل. أرسل فيديو أصغر.", _back_kb())
    duration = getattr(vid, "duration", 0) or 0
    with _lock:
        st = _state.get(uid)
        if not st or st["step"] != "video":
            return
        st["video"] = {"file_id": vid.file_id, "duration": int(duration)}
    _ask(chat_id, uid, "name")


def _on_text(m):
    uid, chat_id = m.from_user.id, m.chat.id
    with _lock:
        st = _state.get(uid)
        if not st:
            return
        step = st["step"]
    if step == "video":
        return _send(chat_id, VIDEO_PROMPT, _back_kb())
    if step == "name" and m.text:
        with _lock:
            st = _state.get(uid)
            if not st or st["step"] != "name":
                return
            st["name"] = m.text.strip()[:64] or DEFAULT_NAME
        return _ask(chat_id, uid, "artist")
    if step == "artist" and m.text:
        with _lock:
            st = _state.get(uid)
            if not st or st["step"] != "artist":
                return
            st["artist"] = m.text.strip()[:64] or DEFAULT_NAME
        return _ask(chat_id, uid, "cover")
    if step == "cover":
        return _send(chat_id, COVER_TEXT, _skip_kb("cover"))


def _on_photo(m):
    uid, chat_id = m.from_user.id, m.chat.id
    with _lock:
        st = _state.get(uid)
        if not st or st["step"] != "cover" or not m.photo:
            return
        st["cover"] = m.photo[-1].file_id
    _finish(chat_id, uid)


def _skip(chat_id, uid, step):
    with _lock:
        st = _state.get(uid)
        if not st or st["step"] != step:
            return
        if step == "name":
            st["name"] = DEFAULT_NAME
        elif step == "artist":
            st["artist"] = DEFAULT_NAME
        elif step == "cover":
            st["cover"] = None
    if step == "name":
        _ask(chat_id, uid, "artist")
    elif step == "artist":
        _ask(chat_id, uid, "cover")
    elif step == "cover":
        _finish(chat_id, uid)


def _finish(chat_id, uid):
    with _lock:
        st = _state.pop(uid, None)
    if not st or not st.get("video"):
        return
    _send(chat_id, WAIT_TEXT)
    threading.Thread(target=_convert_and_send, args=(chat_id, st), daemon=True).start()


# ───────────── التحويل ─────────────
def _download(file_id, path):
    info = _bot.get_file(file_id)
    data = _bot.download_file(info.file_path)
    with open(path, "wb") as f:
        f.write(data)


def _run(cmd):
    p = subprocess.run(cmd, capture_output=True, timeout=300)
    if p.returncode != 0:
        raise RuntimeError(p.stderr.decode("utf-8", "ignore")[-300:])


def convert_to_mp3(src, dst):
    """يستخرج الصوت ويحوله إلى MP3 (يجرب جودات متعددة إن تجاوز الحجم حد الإرسال)."""
    last_err = None
    for br in BITRATES:
        try:
            _run(["ffmpeg", "-y", "-i", src, "-vn", "-acodec", "libmp3lame", "-b:a", br, dst])
            if os.path.exists(dst) and os.path.getsize(dst) <= MAX_DOWNLOAD:
                return
        except Exception as e:
            last_err = e
    if last_err:
        raise last_err
    raise RuntimeError("حجم الملف الصوتي كبير جداً")


def make_cover(src, dst):
    """يحول الصورة إلى JPEG بحد 320x320 وحجم 200KB كحد أقصى."""
    for q in (5, 10, 15, 20):
        _run(["ffmpeg", "-y", "-i", src, "-frames:v", "1", "-vf",
              "scale=320:320:force_original_aspect_ratio=decrease", "-q:v", str(q), dst])
        if os.path.exists(dst) and os.path.getsize(dst) <= MAX_COVER_BYTES:
            return dst
    return dst


def _convert_and_send(chat_id, st):
    tmp = tempfile.mkdtemp(prefix="a2m_")
    try:
        src = os.path.join(tmp, "in.mp4")
        out = os.path.join(tmp, "out.mp3")
        _download(st["video"]["file_id"], src)
        convert_to_mp3(src, out)
        thumb = None
        if st.get("cover"):
            cover_raw = os.path.join(tmp, "cover_raw")
            _download(st["cover"], cover_raw)
            thumb = make_cover(cover_raw, os.path.join(tmp, "cover.jpg"))
        with open(out, "rb") as audio:
            kwargs = {"title": st["name"], "performer": st["artist"]}
            if st["video"]["duration"]:
                kwargs["duration"] = st["video"]["duration"]
            if thumb and os.path.exists(thumb):
                with open(thumb, "rb") as th:
                    _bot.send_audio(chat_id, audio, thumbnail=th, **kwargs)
            else:
                _bot.send_audio(chat_id, audio, **kwargs)
        _bot.send_message(chat_id, DONE_TEXT)
    except Exception as e:
        log.exception("فشل تحويل الفيديو")
        msg = "❌ حدث خطأ أثناء التحويل."
        err_s = str(e)
        if "Non-zero" in err_s or "Stream map" in err_s or "does not contain" in err_s:
            msg = "❌ هذا الفيديو لا يحتوي على مسار صوتي."
        try:
            _bot.send_message(chat_id, msg)
        except Exception:
            pass
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ───────────── الربط ─────────────
def setup(bot, *, q, gate, back_markup, missing_channels, send_sub_required):
    global _bot, _q, _gate, _back, _missing, _send_sub
    _bot, _q, _gate = bot, q, gate
    _back = back_markup
    _missing = missing_channels
    _send_sub = send_sub_required

    def allowed(c_or_m):
        uid = c_or_m.from_user.id
        if gate(uid):
            return False
        if missing_channels(uid):
            send_sub_required(c_or_m.message.chat.id if hasattr(c_or_m, "message") else c_or_m.chat.id)
            return False
        return True

    @bot.callback_query_handler(func=lambda c: c.data == "v2a")
    def cb_start(c):
        bot.answer_callback_query(c.id)
        if not allowed(c):
            return
        _start(c.message.chat.id, c.from_user.id)

    @bot.callback_query_handler(func=lambda c: (c.data or "").startswith("va:"))
    def cb_actions(c):
        bot.answer_callback_query(c.id)
        uid, chat_id = c.from_user.id, c.message.chat.id
        action = c.data.split(":", 2)
        if len(action) < 2:
            return
        if action[1] == "back":
            with _lock:
                _state.pop(uid, None)
            bot.send_message(chat_id, "🔙 تم الرجوع.", reply_markup=_back())
            return
        if action[1] == "skip" and len(action) == 3:
            _skip(chat_id, uid, action[2])

    @bot.message_handler(content_types=["video", "document"],
                         func=lambda m: m.from_user.id in _state and _state[m.from_user.id]["step"] == "video")
    def msg_video(m):
        if m.content_type == "document" and not (m.document and (m.document.mime_type or "").startswith("video/")):
            return bot.send_message(m.chat.id, VIDEO_PROMPT, reply_markup=_back_kb())
        _on_video(m)

    @bot.message_handler(content_types=["photo"],
                         func=lambda m: m.from_user.id in _state and _state[m.from_user.id]["step"] == "cover")
    def msg_photo(m):
        _on_photo(m)

    @bot.message_handler(content_types=["text"], func=lambda m: m.from_user.id in _state
                         and not (m.text or "").startswith("/"))
    def msg_text(m):
        _on_text(m)
