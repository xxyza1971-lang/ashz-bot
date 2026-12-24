# -*- coding: utf-8 -*-
"""
ميزات إضافية لبوت أَشز (ملف مستقل يُربط من main.py):

  📡 الراصد               متابعة طلبات الزبون النشطة وحالتها لحظة بلحظة
  🎵 تحويل فيديو إلى صوت   رابط فيديو أو ملف فيديو  ->  MP3
  🖼 صورة متحركة ترحيبية    تظهر قبل القائمة عند /start  (أوامر الأدمن: /setgif  /delgif)

يُربط بالبوت من main.py عبر: extras.setup(bot, ...)
لا يحتاج مكتبات جديدة (يعتمد على yt-dlp و ffmpeg الموجودين أصلاً لوحدة التنزيل).
"""
import os
import time
import shutil
import logging
import tempfile
import subprocess
from datetime import datetime, timezone

import downloader

log = logging.getLogger("extras")

CAPTION = downloader.CAPTION
MAX_IN_BYTES = 20 * 1024 * 1024  # أقصى حجم يسمح تيليجرام للبوت بتنزيله من الزبون
VIDEO_EXT = (".mp4", ".mov", ".mkv", ".avi", ".webm", ".3gp", ".m4v", ".flv", ".mpeg", ".mpg")

AUDIO_INTRO = (
    "🎵 تحويل فيديو إلى صوت\n\n"
    "أرسل أحد الخيارين:\n"
    "• رابط فيديو من TikTok / Instagram / Facebook / YouTube / Snapchat / Pinterest\n"
    "• أو ملف فيديو مباشرة (حتى 20MB)\n\n"
    "ويصلك الصوت بصيغة MP3."
)

_bot = None
_get_setting = None


# ───────────────────────── صورة الترحيب المتحركة ─────────────────────────
def send_intro(chat_id):
    """تُستدعى قبل قائمة /start. لا تفعل شيئاً إن لم تُحدَّد صورة."""
    if _bot is None or _get_setting is None:
        return
    raw = _get_setting("intro_media", "")
    if ":" not in raw:
        return
    kind, file_id = raw.split(":", 1)
    try:
        if kind == "animation":
            _bot.send_animation(chat_id, file_id)
        elif kind == "video":
            _bot.send_video(chat_id, file_id)
        elif kind == "sticker":
            _bot.send_sticker(chat_id, file_id)
    except Exception as e:
        log.warning("تعذر إرسال الصورة المتحركة: %s", e)


# ───────────────────────── الربط مع البوت ─────────────────────────
def setup(bot, *, q, is_admin, gate, missing_channels, send_sub_required,
          back_markup, status_ar, tz, get_setting, set_setting):
    global _bot, _get_setting
    from telebot import types

    _bot, _get_setting = bot, get_setting

    def allowed(user, chat_id):
        blocked = gate(user.id)
        if blocked:
            bot.send_message(chat_id, blocked)
            return False
        if missing_channels(user.id):
            send_sub_required(chat_id)
            return False
        return True

    def stamp():
        return datetime.now(tz).strftime("%H:%M:%S")

    def fmt_time(s):
        try:
            dt = datetime.strptime(str(s)[:19], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
            return dt.astimezone(tz).strftime("%Y-%m-%d %H:%M")
        except Exception:
            return s or "-"

    def edit(call, text, kb):
        try:
            bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=kb)
        except Exception as e:
            if "not modified" not in str(e):
                bot.send_message(call.message.chat.id, text, reply_markup=kb)

    # ═════════════════════════ 📡 الراصد ═════════════════════════
    def radar_main(uid):
        rows = q(
            "SELECT * FROM orders WHERE user_id=? AND status IN ('pending','accepted') "
            "ORDER BY id DESC LIMIT 10",
            (uid,), many=True,
        )

        def count(st):
            return q("SELECT COUNT(*) c FROM orders WHERE user_id=? AND status=?", (uid, st), one=True)["c"]

        text = (
            "📡 الراصد\n\n"
            "أتابع لك طلباتك، وستصلك رسالة تلقائية عند قبول أي طلب أو رفضه أو إنجازه.\n\n"
            f"⏳ قيد المراجعة: {count('pending')}\n"
            f"🔄 قيد التنفيذ: {count('accepted')}\n"
            f"✅ المكتملة: {count('done')}\n"
            f"❌ المرفوضة: {count('rejected')}\n\n"
        )
        kb = types.InlineKeyboardMarkup(row_width=1)
        if rows:
            text += "اضغط على الطلب لعرض تفاصيله:"
            for r in rows:
                svc = r["service"] or ""
                svc = svc if len(svc) <= 26 else svc[:25] + "…"
                kb.add(types.InlineKeyboardButton(
                    f"#{r['id']} • {svc} • {status_ar.get(r['status'], r['status'])}",
                    callback_data=f"rdo:{r['id']}"))
        else:
            text += "لا توجد طلبات نشطة حالياً."
        text += f"\n\n🕒 آخر تحديث: {stamp()}"
        kb.add(types.InlineKeyboardButton("🔄 تحديث", callback_data="rd"))
        kb.add(types.InlineKeyboardButton("🔙 رجوع للقائمة الرئيسية", callback_data="menu"))
        return text, kb

    @bot.callback_query_handler(func=lambda c: c.data == "rd" or (c.data or "").startswith("rdo:"))
    def cb_radar(c):
        chat_id = c.message.chat.id
        bot.answer_callback_query(c.id)
        if not allowed(c.from_user, chat_id):
            return
        bot.clear_step_handler_by_chat_id(chat_id)
        uid = c.from_user.id
        if c.data == "rd":
            text, kb = radar_main(uid)
            edit(c, text, kb)
            return
        try:
            oid = int(c.data.split(":", 1)[1])
        except ValueError:
            return
        if is_admin(uid):
            order = q("SELECT * FROM orders WHERE id=?", (oid,), one=True)
        else:
            order = q("SELECT * FROM orders WHERE id=? AND user_id=?", (oid, uid), one=True)
        kb = types.InlineKeyboardMarkup(row_width=1)
        kb.add(types.InlineKeyboardButton("🔙 رجوع للراصد", callback_data="rd"))
        kb.add(types.InlineKeyboardButton("🔙 رجوع للقائمة الرئيسية", callback_data="menu"))
        if not order:
            edit(c, "لم أجد هذا الطلب.", kb)
            return
        details = (order["link"] or "").strip()
        body = f"\n\nتفاصيل الطلب:\n{details[:700]}" if details and details != "-" else ""
        kb2 = types.InlineKeyboardMarkup(row_width=1)
        kb2.add(types.InlineKeyboardButton("🔄 تحديث", callback_data=f"rdo:{oid}"))
        kb2.add(types.InlineKeyboardButton("🔙 رجوع للراصد", callback_data="rd"))
        kb2.add(types.InlineKeyboardButton("🔙 رجوع للقائمة الرئيسية", callback_data="menu"))
        edit(
            c,
            f"📡 الراصد — الطلب #{order['id']}\n\n"
            f"القسم: {order['service']}\n"
            f"الحالة: {status_ar.get(order['status'], order['status'])}\n"
            f"التاريخ: {fmt_time(order['created_at'])}"
            f"{body}\n\n🕒 آخر تحديث: {stamp()}",
            kb2,
        )

    # ═════════════════════════ 🎵 فيديو إلى صوت ═════════════════════════
    def begin(uid, chat_id, admin):
        """نفس حدّ وقفل وحدة التنزيل: 30 في الساعة وعملية واحدة لكل مستخدم."""
        if not admin:
            n = downloader._q("SELECT COUNT(*) FROM dl WHERE user_id=? AND ts>?",
                              (uid, int(time.time()) - 3600), one=True)[0]
            if n >= downloader.HOURLY_LIMIT:
                bot.send_message(chat_id, "⏳ وصلت للحد المسموح في الساعة، حاول بعد قليل.")
                return False
        with downloader._active_lock:
            if uid in downloader._active:
                bot.send_message(chat_id, "⏳ لديك عملية قيد التنفيذ، انتظر حتى تنتهي.")
                return False
            downloader._active.add(uid)
        return True

    def file_job(chat_id, uid, file_id, ext, status_id, reply_to):
        tmp = tempfile.mkdtemp(prefix="v2a_", dir=downloader.TMP_ROOT)
        row = downloader._q("INSERT INTO dl(user_id,platform,ts,ok) VALUES(?,?,?,0)",
                            (uid, "Video→MP3", int(time.time())), commit=True)
        try:
            info = bot.get_file(file_id)
            data = bot.download_file(info.file_path)
            src = os.path.join(tmp, "in" + ext)
            with open(src, "wb") as fh:
                fh.write(data)
            out = os.path.join(tmp, "audio.mp3")
            ok = False
            for bitrate in ("192k", "96k"):
                if os.path.exists(out):
                    os.remove(out)
                r = subprocess.run(
                    ["ffmpeg", "-y", "-i", src, "-vn", "-map", "a:0", "-c:a", "libmp3lame", "-b:a", bitrate, out],
                    capture_output=True, text=True, timeout=downloader.DL_TIMEOUT)
                if r.returncode != 0 or not os.path.exists(out) or os.path.getsize(out) == 0:
                    break
                if os.path.getsize(out) <= downloader.MAX_BYTES:
                    ok = True
                    break
            if not ok:
                downloader._safe_edit(chat_id, status_id,
                                      "❌ تعذر استخراج الصوت. تأكد أن الفيديو يحتوي صوتاً وأن الملف سليم.")
                return
            downloader._safe_edit(chat_id, status_id, "📤 جارٍ الإرسال...")
            try:
                with open(out, "rb") as fh:
                    bot.send_audio(chat_id, fh, caption=CAPTION, reply_to_message_id=reply_to, timeout=180)
            except Exception:
                log.exception("send_audio failed, sending as document")
                with open(out, "rb") as fh:
                    bot.send_document(chat_id, fh, caption=CAPTION, reply_to_message_id=reply_to, timeout=180)
            downloader._q("UPDATE dl SET ok=1 WHERE id=?", (row,), commit=True)
            downloader._safe_delete(chat_id, status_id)
        except subprocess.TimeoutExpired:
            downloader._safe_edit(chat_id, status_id, "⏱ استغرق التحويل وقتاً طويلاً وتم إلغاؤه.")
        except Exception:
            log.exception("video→audio job crashed")
            downloader._safe_edit(chat_id, status_id, "❌ حدث خطأ غير متوقع، حاول مرة أخرى.")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
            with downloader._active_lock:
                downloader._active.discard(uid)

    def pick_video(m):
        """يرجع (file_id, size, ext) إن كانت الرسالة فيديو، وإلا None."""
        if m.video:
            return m.video.file_id, m.video.file_size, ".mp4"
        if m.video_note:
            return m.video_note.file_id, m.video_note.file_size, ".mp4"
        d = m.document
        if d:
            name = (d.file_name or "").lower()
            if (d.mime_type or "").startswith("video/") or name.endswith(VIDEO_EXT):
                ext = os.path.splitext(name)[1] if name.endswith(VIDEO_EXT) else ".mp4"
                return d.file_id, d.file_size, ext
        return None

    def ask_again(m, text):
        msg = bot.send_message(m.chat.id, text, reply_markup=back_markup())
        bot.register_next_step_handler(msg, on_audio_input)

    def on_audio_input(m):
        chat_id = m.chat.id
        user = m.from_user
        if not allowed(user, chat_id):
            return
        if m.text and m.text.startswith("/"):
            bot.send_message(chat_id, "تم الإلغاء.", reply_markup=back_markup())
            return

        # 1) رابط
        if m.text:
            found = downloader.URL_RE.search(m.text)
            if not found:
                ask_again(m, "أرسل رابط فيديو أو ملف فيديو من فضلك.")
                return
            url = found.group(0)
            platform = downloader.detect_platform(url)
            if not platform:
                ask_again(m, "❌ هذا الرابط غير مدعوم.\nالمنصات: TikTok, Instagram, Facebook, "
                             "YouTube, Snapchat, Pinterest.")
                return
            downloader._start(chat_id, user, url, platform, True, m.message_id, is_admin=is_admin(user.id))
            return

        # 2) ملف فيديو
        picked = pick_video(m)
        if not picked:
            ask_again(m, "أرسل ملف فيديو أو رابطاً من فضلك.")
            return
        file_id, size, ext = picked
        if size and size > MAX_IN_BYTES:
            ask_again(m, "📦 الملف أكبر من 20MB، وتيليجرام لا يسمح للبوت بتنزيله.\n"
                         "أرسل ملفاً أصغر أو أرسل رابط الفيديو بدلاً منه.")
            return
        if not begin(user.id, chat_id, is_admin(user.id)):
            return
        st = bot.send_message(chat_id, "⏳ جارٍ استخراج الصوت، انتظر قليلاً...")
        downloader._pool.submit(file_job, chat_id, user.id, file_id, ext, st.message_id, m.message_id)

    @bot.callback_query_handler(func=lambda c: c.data == "v2a")
    def cb_v2a(c):
        chat_id = c.message.chat.id
        bot.answer_callback_query(c.id)
        if not allowed(c.from_user, chat_id):
            return
        bot.clear_step_handler_by_chat_id(chat_id)
        msg = bot.send_message(chat_id, AUDIO_INTRO, reply_markup=back_markup())
        bot.register_next_step_handler(msg, on_audio_input)

    # ═════════════════════════ 🖼 الصورة المتحركة (للأدمن) ═════════════════════════
    def got_gif(m):
        if not is_admin(m.from_user.id):
            return
        if m.text and m.text.startswith("/"):
            bot.send_message(m.chat.id, "تم الإلغاء.")
            return
        media = None
        if m.animation:
            media = ("animation", m.animation.file_id)
        elif m.video:
            media = ("video", m.video.file_id)
        elif m.sticker:
            media = ("sticker", m.sticker.file_id)
        elif m.document and (m.document.mime_type or "") in ("image/gif", "video/mp4"):
            media = ("animation", m.document.file_id)
        if not media:
            msg = bot.send_message(m.chat.id, "أرسل صورة متحركة (GIF) أو فيديو قصيراً أو ملصقاً متحركاً، أو /cancel.")
            bot.register_next_step_handler(msg, got_gif)
            return
        set_setting("intro_media", f"{media[0]}:{media[1]}")
        bot.send_message(m.chat.id, "✅ تم الحفظ. هذه معاينتها، وستظهر للزبائن قبل القائمة عند /start:")
        send_intro(m.chat.id)

    @bot.message_handler(commands=["setgif", "delgif"])
    def cmd_gif(m):
        if not is_admin(m.from_user.id):
            return
        if m.text.strip().lower().startswith("/delgif"):
            set_setting("intro_media", "")
            bot.send_message(m.chat.id, "✅ تم حذف الصورة المتحركة.")
            return
        msg = bot.send_message(
            m.chat.id,
            "أرسل الآن الصورة المتحركة (GIF) أو فيديو قصيراً أو ملصقاً متحركاً.\nللإلغاء أرسل /cancel")
        bot.register_next_step_handler(msg, got_gif)
