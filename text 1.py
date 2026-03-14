import telebot
import dropbox
import os

# আপনার সব ইনফরমেশন এখানে সেট করা আছে
BOT_TOKEN = '8669481996:AAHhJzF8kvIaFfOO3aUBVWPG5YnTHm-JULQ'
APP_KEY = 'indcxec2z4ybv7c'
APP_SECRET = 'p7hnwc0tljyqc4i'
REFRESH_TOKEN = '70WkZ-iSuQcAAAAAAAAAAfs4jrX8-C8tfJPQjXOJ428UlXQOMCU9kp2FEqgfiAW-'

bot = telebot.TeleBot(BOT_TOKEN)

# ড্রপবক্স কানেকশন (অটো-রিফ্রেশ মোড)
dbx = dropbox.Dropbox(
    app_key=APP_KEY,
    app_secret=APP_SECRET,
    oauth2_refresh_token=REFRESH_TOKEN
)

def chunk_upload(file_path, dest_path):
    """বড় ফাইল আপলোড করার জন্য বিশেষ ফাংশন"""
    f = open(file_path, 'rb')
    file_size = os.path.getsize(file_path)
    CHUNK_SIZE = 4 * 1024 * 1024  # প্রতিবার ৪ এমবি করে আপলোড হবে

    if file_size <= CHUNK_SIZE:
        dbx.files_upload(f.read(), dest_path, mode=dropbox.files.WriteMode.overwrite)
    else:
        # বড় ফাইলের জন্য সেশন শুরু করা
        upload_session_start_result = dbx.files_upload_session_start(f.read(CHUNK_SIZE))
        cursor = dropbox.files.UploadSessionCursor(session_id=upload_session_start_result.session_id, offset=f.tell())
        commit = dropbox.files.CommitInfo(path=dest_path, mode=dropbox.files.WriteMode.overwrite)

        while f.tell() < file_size:
            if (file_size - f.tell()) <= CHUNK_SIZE:
                dbx.files_upload_session_finish(f.read(CHUNK_SIZE), cursor, commit)
            else:
                dbx.files_upload_session_append_v2(f.read(CHUNK_SIZE), cursor)
                cursor.offset = f.tell()
    f.close()

@bot.message_handler(commands=['start'])
def welcome(message):
    bot.reply_to(message, "বট সচল হয়েছে! আপনি যেকোনো ভিডিও বা ডকুমেন্ট পাঠান, আমি ড্রপবক্সে আপলোড করে আপনাকে সরাসরি লিঙ্ক দিয়ে দেব।")

@bot.message_handler(content_types=['video', 'document'])
def handle_upload(message):
    file_name = ""
    try:
        sent_msg = bot.reply_to(message, "⏳ প্রসেস শুরু হচ্ছে...")
        
        # ফাইল আইডি এবং নাম নির্ধারণ
        if message.content_type == 'video':
            file_id = message.video.file_id
            file_name = f"video_{message.chat.id}_{message.message_id}.mp4"
        else:
            file_id = message.document.file_id
            file_name = message.document.file_name

        # ১. টেলিগ্রাম থেকে ডাউনলোড
        bot.edit_message_text("📥 টেলিগ্রাম থেকে ডাউনলোড হচ্ছে...", message.chat.id, sent_msg.message_id)
        file_info = bot.get_file(file_id)
        downloaded_file = bot.download_file(file_info.file_path)
        
        with open(file_name, 'wb') as f:
            f.write(downloaded_file)

        # ২. ড্রপবক্সে আপলোড (Chunk Upload)
        bot.edit_message_text("⬆️ ড্রপবক্সে আপলোড হচ্ছে...", message.chat.id, sent_msg.message_id)
        dropbox_path = f'/{file_name}'
        chunk_upload(file_name, dropbox_path)

        # ৩. শেয়ারিং লিঙ্ক তৈরি
        bot.edit_message_text("🔗 লিঙ্ক জেনারেট হচ্ছে...", message.chat.id, sent_msg.message_id)
        shared_link = dbx.sharing_create_shared_link_with_settings(dropbox_path)
        
        # সরাসরি ডাউনলোড লিঙ্ক বানানো (?dl=1)
        direct_url = shared_link.url.replace('?dl=0', '?dl=1')

        response_text = (
            "✅ আপলোড সম্পন্ন হয়েছে!\n\n"
            f"📄 ফাইলের নাম: {file_name}\n"
            f"🔗 সরাসরি ডাউনলোড লিঙ্ক:\n`{direct_url}`"
        )
        
        bot.edit_message_text(response_text, message.chat.id, sent_msg.message_id, parse_mode="Markdown")

    except Exception as e:
        bot.send_message(message.chat.id, f"❌ ভুল হয়েছে: {str(e)}")
    
    finally:
        # কাজ শেষে ফোন থেকে ফাইল ডিলিট করা
        if file_name and os.path.exists(file_name):
            os.remove(file_name)

if __name__ == "__main__":
    print("বটটি এখন সক্রিয় আছে...")
    bot.infinity_polling()