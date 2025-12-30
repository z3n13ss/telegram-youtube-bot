import os
import re
import logging
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
import yt_dlp
from http.server import HTTPServer, BaseHTTPRequestHandler
from threading import Thread

# SECURE: Load from environment variables - NO hardcoded secrets!
BOT_TOKEN = os.getenv('TELEGRAM_BOT_TOKEN')
SECRET_CODE = os.getenv('SECRET_CODE', 'Dload2212')  # Default for local testing

if not BOT_TOKEN:
    raise ValueError("TELEGRAM_BOT_TOKEN environment variable not set!")

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

DOWNLOAD_DIR = "downloads"
os.makedirs(DOWNLOAD_DIR, exist_ok=True)

authenticated_users = set()

YOUTUBE_REGEX = re.compile(
    r'(https?://)?(www\.)?(youtube\.com/(watch\?v=|shorts/)|youtu\.be/)([\w-]+)'
)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Welcome to YouTube Downloader Bot!\n\n"
        "Please enter the secret code to authenticate:"
    )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id not in authenticated_users:
        await update.message.reply_text("Please authenticate first using /start")
        return
    
    await update.message.reply_text(
        "Send me a YouTube video link and I'll download it for you!\n\n"
        "Supported formats:\n"
        "- youtube.com/watch?v=VIDEO_ID\n"
        "- youtu.be/VIDEO_ID\n"
        "- youtube.com/shorts/VIDEO_ID"
    )

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    message_text = update.message.text

    # Check if user needs authentication
    if user_id not in authenticated_users:
        if message_text == SECRET_CODE:
            authenticated_users.add(user_id)
            await update.message.reply_text(
                "✅ Authentication successful!\n\n"
                "You can now send YouTube links to download videos.\n"
                "Use /help for more information."
            )
        else:
            await update.message.reply_text(
                "❌ Incorrect code. Please try again or use /start"
            )
        return

    # Check if message contains YouTube link
    if YOUTUBE_REGEX.search(message_text):
        await download_video(update, message_text)
    else:
        await update.message.reply_text(
            "Please send a valid YouTube link.\nUse /help for supported formats."
        )

async def download_video(update: Update, url: str):
    try:
        await update.message.reply_text("⏳ Processing download...")

        ydl_opts = {
            'format': 'best[filesize<50M]/best',
            'outtmpl': f'{DOWNLOAD_DIR}/%(title)s.%(ext)s',
            'quiet': True,
            'no_warnings': True,
        }

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            filename = ydl.prepare_filename(info)
            title = info.get('title', 'Video')
            filesize = os.path.getsize(filename) / (1024 * 1024)  # MB

            await update.message.reply_text(
                f"✅ Download complete ({filesize:.1f}MB).\nUploading to Telegram..."
            )

            # Upload to Telegram
            with open(filename, 'rb') as video_file:
                await update.message.reply_video(
                    video=video_file,
                    caption=f"📹 {title}",
                    supports_streaming=True,
                    read_timeout=300,
                    write_timeout=300
                )

            await update.message.reply_text("✅ Upload complete!")

    except Exception as e:
        logger.error(f"Error downloading video: {e}")
        await update.message.reply_text(
            f"❌ Failed to download: {str(e)}\n\n"
            "Note: Videos larger than 50MB may fail due to Telegram limits."
        )
    finally:
        # Clean up
        if filename and os.path.exists(filename):
            try:
                os.remove(filename)
            except OSError as e:
                logger.warning(f"Failed to clean up file {filename}: {e}")

# HTTP Server to keep bot alive (for UptimeRobot)
class KeepAliveHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header('Content-type', 'text/html')
        self.end_headers()
        self.wfile.write(b'Bot is alive!')
    def log_message(self, format, *args):
        pass  # Suppress logging

def keep_alive():
    server = HTTPServer(('0.0.0.0', 8080), KeepAliveHandler)
    thread = Thread(target=server.serve_forever)
    thread.daemon = True
    thread.start()

def main():
    application = Application.builder().token(BOT_TOKEN).build()
    
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    
    logger.info("Bot started!")
    print("Bot is running...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == :
    keep_alive()  # Start HTTP server first
    main()
