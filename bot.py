import logging
import json
import os
import re
from telegram import Update, ChatPermissions
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    filters, ContextTypes
)
from datetime import datetime, timedelta

# ══════════════════════════════════════════
#  ضع توكن البوت هنا
BOT_TOKEN = "YOUR_BOT_TOKEN_HERE"
# ══════════════════════════════════════════

logging.basicConfig(
    format="%(asctime)s - %(levelname)s - %(message)s",
    level=logging.INFO
)

# ─────────────────────────────────────────
# قاعدة بيانات الأوامر (ملف JSON)
# ─────────────────────────────────────────
DB_FILE = "custom_commands.json"

def load_db() -> dict:
    if os.path.exists(DB_FILE):
        with open(DB_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"commands": {}, "triggers": {}}

def save_db(db: dict):
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False, indent=2)

# ─────────────────────────────────────────
# كلمات محظورة (عدّلها حسب رغبتك)
# ─────────────────────────────────────────
BANNED_WORDS = ["سبام", "إعلان مدفوع", "اشتراك مجاني"]

# ─────────────────────────────────────────
# دالة التحقق من الأدمن
# ─────────────────────────────────────────
async def is_admin(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    member = await context.bot.get_chat_member(
        update.effective_chat.id, update.effective_user.id
    )
    if member.status not in ["administrator", "creator"]:
        await update.message.reply_text("❌ هذا الأمر للأدمن فقط.")
        return False
    return True

# ─────────────────────────────────────────
# /addcmd — إضافة أمر مخصص
# مثال: /addcmd rules هذه قوانين المجموعة...
# ─────────────────────────────────────────
async def add_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_admin(update, context):
        return
    if len(context.args) < 2:
        await update.message.reply_text(
            "📝 الاستخدام:\n/addcmd <الأمر> <الرد>\n\n"
            "مثال:\n/addcmd rules قوانين المجموعة:\n1. الاحترام\n2. لا إعلانات"
        )
        return

    cmd_name = context.args[0].lower().lstrip("/")
    response = " ".join(context.args[1:])

    db = load_db()
    db["commands"][cmd_name] = {"text": response}
    save_db(db)

    await update.message.reply_text(f"✅ تم إضافة الأمر: /{cmd_name}")

# ─────────────────────────────────────────
# /addtrigger — رد تلقائي على كلمة بدون /
# مثال: /addtrigger مرحبا أهلاً وسهلاً! 👋
# ─────────────────────────────────────────
async def add_trigger(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_admin(update, context):
        return
    if len(context.args) < 2:
        await update.message.reply_text(
            "📝 الاستخدام:\n/addtrigger <الكلمة> <الرد>\n\n"
            "مثال:\n/addtrigger مرحبا أهلاً وسهلاً بك! 👋"
        )
        return

    trigger = context.args[0].lower()
    response = " ".join(context.args[1:])

    db = load_db()
    db["triggers"][trigger] = response
    save_db(db)

    await update.message.reply_text(f'✅ تم إضافة الرد التلقائي على: "{trigger}"')

# ─────────────────────────────────────────
# /delcmd — حذف أمر مخصص
# ─────────────────────────────────────────
async def del_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_admin(update, context):
        return
    if not context.args:
        await update.message.reply_text("الاستخدام: /delcmd <الأمر>")
        return

    cmd_name = context.args[0].lower().lstrip("/")
    db = load_db()

    if cmd_name in db["commands"]:
        del db["commands"][cmd_name]
        save_db(db)
        await update.message.reply_text(f"🗑️ تم حذف الأمر: /{cmd_name}")
    else:
        await update.message.reply_text(f"⚠️ الأمر /{cmd_name} غير موجود.")

# ─────────────────────────────────────────
# /deltrigger — حذف رد تلقائي
# ─────────────────────────────────────────
async def del_trigger(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_admin(update, context):
        return
    if not context.args:
        await update.message.reply_text("الاستخدام: /deltrigger <الكلمة>")
        return

    trigger = context.args[0].lower()
    db = load_db()

    if trigger in db["triggers"]:
        del db["triggers"][trigger]
        save_db(db)
        await update.message.reply_text(f'🗑️ تم حذف الرد التلقائي على: "{trigger}"')
    else:
        await update.message.reply_text(f'⚠️ الكلمة "{trigger}" غير موجودة.')

# ─────────────────────────────────────────
# /listcmds — عرض كل الأوامر والردود
# ─────────────────────────────────────────
async def list_cmds(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db = load_db()
    msg = "📋 الأوامر المخصصة:\n"

    if db["commands"]:
        for name in db["commands"]:
            msg += f"  /{name}\n"
    else:
        msg += "  (لا يوجد)\n"

    msg += "\n🔁 الردود التلقائية:\n"
    if db["triggers"]:
        for trigger in db["triggers"]:
            msg += f'  "{trigger}"\n'
    else:
        msg += "  (لا يوجد)\n"

    await update.message.reply_text(msg)

# ─────────────────────────────────────────
# معالج الرسائل: تنفيذ الأوامر + الردود + الفلترة
# ─────────────────────────────────────────
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    if not msg or not msg.text:
        return

    text = msg.text.strip()
    text_lower = text.lower()
    db = load_db()

    # تنفيذ الأوامر المخصصة
    if text_lower.startswith("/"):
        cmd = text_lower.split()[0].lstrip("/").split("@")[0]
        if cmd in db["commands"]:
            await msg.reply_text(db["commands"][cmd]["text"])
            return

    # الردود التلقائية على الكلمات
    for trigger, response in db["triggers"].items():
        if trigger in text_lower:
            await msg.reply_text(response)
            return

    # فلترة الكلمات المحظورة
    for word in BANNED_WORDS:
        if word.lower() in text_lower:
            await msg.delete()
            await context.bot.send_message(
                chat_id=msg.chat_id,
                text=f"⚠️ {msg.from_user.first_name}، تم حذف رسالتك لاحتوائها على محتوى مخالف."
            )
            return

    # فلترة الروابط لغير الأدمن
    member = await context.bot.get_chat_member(msg.chat_id, msg.from_user.id)
    if member.status not in ["administrator", "creator"]:
        if re.search(r"https?://|t\.me/", text):
            await msg.delete()
            await context.bot.send_message(
                chat_id=msg.chat_id,
                text=f"🔗 {msg.from_user.first_name}، الروابط غير مسموحة للأعضاء."
            )

# ─────────────────────────────────────────
# ترحيب بالأعضاء الجدد
# ─────────────────────────────────────────
async def welcome(update: Update, context: ContextTypes.DEFAULT_TYPE):
    for member in update.message.new_chat_members:
        if member.is_bot:
            continue
        await update.message.reply_text(
            f"👋 أهلاً {member.full_name} في {update.effective_chat.title}!\n"
            "يسعدنا انضمامك، اقرأ قوانين المجموعة واستمتع 🎉"
        )

# ─────────────────────────────────────────
# أوامر الإدارة
# ─────────────────────────────────────────
async def kick_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_admin(update, context): return
    if not update.message.reply_to_message:
        await update.message.reply_text("↩️ ردّ على رسالة العضو.")
        return
    user = update.message.reply_to_message.from_user
    await context.bot.ban_chat_member(update.effective_chat.id, user.id)
    await context.bot.unban_chat_member(update.effective_chat.id, user.id)
    await update.message.reply_text(f"👢 تم طرد {user.full_name}.")

async def ban_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_admin(update, context): return
    if not update.message.reply_to_message:
        await update.message.reply_text("↩️ ردّ على رسالة العضو.")
        return
    user = update.message.reply_to_message.from_user
    await context.bot.ban_chat_member(update.effective_chat.id, user.id)
    await update.message.reply_text(f"🚫 تم حظر {user.full_name} نهائيًا.")

async def mute_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_admin(update, context): return
    if not update.message.reply_to_message:
        await update.message.reply_text("↩️ ردّ على رسالة العضو.")
        return
    minutes = int(context.args[0]) if context.args else 10
    user = update.message.reply_to_message.from_user
    until = datetime.now() + timedelta(minutes=minutes)
    await context.bot.restrict_chat_member(
        update.effective_chat.id, user.id,
        permissions=ChatPermissions(can_send_messages=False),
        until_date=until
    )
    await update.message.reply_text(f"🔇 تم كتم {user.full_name} لمدة {minutes} دقيقة.")

async def unmute_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_admin(update, context): return
    if not update.message.reply_to_message:
        await update.message.reply_text("↩️ ردّ على رسالة العضو.")
        return
    user = update.message.reply_to_message.from_user
    await context.bot.restrict_chat_member(
        update.effective_chat.id, user.id,
        permissions=ChatPermissions(
            can_send_messages=True, can_send_media_messages=True,
            can_send_other_messages=True, can_add_web_page_previews=True
        )
    )
    await update.message.reply_text(f"🔊 تم رفع الكتم عن {user.full_name}.")

async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat
    count = await context.bot.get_chat_member_count(chat.id)
    await update.message.reply_text(
        f"📊 {chat.title}\n👥 الأعضاء: {count}\n🆔 ID: {chat.id}"
    )

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🤖 أوامر البوت:\n\n"
        "👮 إدارة:\n"
        "/kick — طرد عضو (رد على رسالته)\n"
        "/ban — حظر نهائي\n"
        "/mute [دقائق] — كتم\n"
        "/unmute — رفع الكتم\n"
        "/stats — إحصائيات المجموعة\n\n"
        "✏️ أوامر مخصصة (للأدمن):\n"
        "/addcmd <أمر> <رد> — إضافة أمر\n"
        "/addtrigger <كلمة> <رد> — رد تلقائي\n"
        "/delcmd <أمر> — حذف أمر\n"
        "/deltrigger <كلمة> — حذف رد تلقائي\n"
        "/listcmds — عرض جميع الأوامر"
    )

# ─────────────────────────────────────────
# التشغيل
# ─────────────────────────────────────────
def main():
    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", help_cmd))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("kick", kick_user))
    app.add_handler(CommandHandler("ban", ban_user))
    app.add_handler(CommandHandler("mute", mute_user))
    app.add_handler(CommandHandler("unmute", unmute_user))
    app.add_handler(CommandHandler("stats", stats))
    app.add_handler(CommandHandler("addcmd", add_cmd))
    app.add_handler(CommandHandler("addtrigger", add_trigger))
    app.add_handler(CommandHandler("delcmd", del_cmd))
    app.add_handler(CommandHandler("deltrigger", del_trigger))
    app.add_handler(CommandHandler("listcmds", list_cmds))
    app.add_handler(MessageHandler(filters.StatusUpdate.NEW_CHAT_MEMBERS, welcome))
    app.add_handler(MessageHandler(filters.TEXT, handle_message))

    print("✅ البوت شغّال!")
    app.run_polling()

if __name__ == "__main__":
    main()
