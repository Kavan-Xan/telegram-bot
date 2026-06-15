import logging
from telegram import Update
from telegram.ext import (
    ApplicationBuilder, CommandHandler, MessageHandler,
    ContextTypes, filters
)
from config import BOT_TOKEN, ADMIN_ID
from database import (
    init_db, get_or_create_code, get_user_id_by_code,
    save_message_link, get_user_id_by_message
)

logging.basicConfig(level=logging.INFO)


# ----------- دستور /start -----------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id

    if user_id == ADMIN_ID:
        bot_username = (await context.bot.get_me()).username
        link = f"https://t.me/{bot_username}"
        await update.message.reply_text(
            "👋 سلام! این پنل مدیریت ربات پیام ناشناس توست.\n\n"
            f"🔗 لینک ناشناس برای اشتراک‌گذاری:\n{link}\n\n"
            "هرکس که با این لینک وارد ربات شه و پیام بده، "
            "پیامش به همراه یک کد شناسایی برای تو ارسال می‌شه.\n\n"
            "برای پاسخ دادن، فقط روی پیام دریافتی Reply بزن."
        )
    else:
        await update.message.reply_text(
            "👋 سلام!\n"
            "هر پیامی که اینجا بفرستی، به صورت کاملاً ناشناس "
            "برای صاحب این لینک ارسال می‌شه.\n\n"
            "هویت تو فاش نخواهد شد ✅\n"
            "اگه جوابی بهت بدن، می‌تونی روی همون جواب Reply بزنی تا دوباره پیام بفرستی.\n\n"
            "همین الان پیامت رو بنویس و بفرست 👇"
        )


# ----------- وقتی کاربر عادی پیام می‌فرسته (پیام جدید یا ریپلای) -----------
async def receive_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    msg = update.message

    # کد ثابت این کاربر رو می‌گیریم (یا می‌سازیم)
    code = get_or_create_code(user_id)

    header = f"📩 پیام جدید از کاربر #{code}:"

    try:
        await context.bot.send_message(chat_id=ADMIN_ID, text=header)

        sent_message = await forward_content(context, ADMIN_ID, msg)

        if sent_message:
            save_message_link(sent_message.message_id, user_id)

        await update.message.reply_text("✅ پیام شما با موفقیت و به صورت ناشناس ارسال شد.")

    except Exception as e:
        logging.error(f"خطا در ارسال پیام: {e}")
        await update.message.reply_text("❌ ارسال پیام با خطا مواجه شد. دوباره تلاش کن.")


# ----------- وقتی ادمین به یک پیام Reply می‌زند -----------
async def admin_reply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message

    if not msg.reply_to_message:
        await update.message.reply_text(
            "ℹ️ برای پاسخ، باید روی پیام ناشناس مربوطه (یا تأیید ارسالش) Reply بزنی."
        )
        return

    replied_id = msg.reply_to_message.message_id
    target_user_id = get_user_id_by_message(replied_id)

    if not target_user_id:
        await update.message.reply_text(
            "⚠️ امکان شناسایی فرستنده این پیام وجود ندارد.\n"
            "نکته: باید مستقیماً روی پیامی که محتوای کاربر رو نشون می‌ده Reply بزنی (نه روی هدر «پیام جدید از...»)."
        )
        return

    try:
        await context.bot.send_message(
            chat_id=target_user_id,
            text="📬 پاسخی برای پیام شما ارسال شد:"
        )

        sent_message = await forward_content(context, target_user_id, msg)

        # برای اینکه اگه کاربر روی این جواب ریپلای کرد، ما بفهمیم باید به ادمین برسه
        if sent_message:
            save_message_link(sent_message.message_id, target_user_id)

        await update.message.reply_text("✅ پاسخ شما ارسال شد و کاربر مطلع شد.")

    except Exception as e:
        logging.error(f"خطا در ارسال پاسخ: {e}")
        await update.message.reply_text("❌ ارسال پاسخ با خطا مواجه شد (احتمالاً کاربر ربات را بلاک کرده).")


# ----------- وقتی کاربر عادی به یک پیام (جواب ادمین) ریپلای می‌زند -----------
async def user_reply_to_admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # همون منطق receive_message استفاده می‌شه، چون باید برای ادمین بفرستیم
    await receive_message(update, context)


# ----------- تابع کمکی برای فوروارد انواع پیام (متن، عکس، ویدیو و...) -----------
async def forward_content(context: ContextTypes.DEFAULT_TYPE, chat_id: int, msg):
    if msg.text:
        return await context.bot.send_message(chat_id=chat_id, text=msg.text)
    elif msg.photo:
        return await context.bot.send_photo(chat_id=chat_id, photo=msg.photo[-1].file_id, caption=msg.caption)
    elif msg.video:
        return await context.bot.send_video(chat_id=chat_id, video=msg.video.file_id, caption=msg.caption)
    elif msg.voice:
        return await context.bot.send_voice(chat_id=chat_id, voice=msg.voice.file_id)
    elif msg.sticker:
        return await context.bot.send_sticker(chat_id=chat_id, sticker=msg.sticker.file_id)
    elif msg.document:
        return await context.bot.send_document(chat_id=chat_id, document=msg.document.file_id, caption=msg.caption)
    elif msg.video_note:
        return await context.bot.send_video_note(chat_id=chat_id, video_note=msg.video_note.file_id)
    elif msg.audio:
        return await context.bot.send_audio(chat_id=chat_id, audio=msg.audio.file_id, caption=msg.caption)
    return None


# ----------- روتر اصلی پیام‌ها -----------
async def message_router(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id

    if user_id == ADMIN_ID:
        await admin_reply(update, context)
    else:
        # هم پیام جدید و هم ریپلای کاربر، با همین تابع مدیریت می‌شه
        await receive_message(update, context)


# ----------- اجرای ربات -----------
def main():
    init_db()

    app = ApplicationBuilder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.ALL & ~filters.COMMAND, message_router))

    print("ربات با موفقیت اجرا شد...")
    app.run_polling()


if __name__ == "__main__":
    main()