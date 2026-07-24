import os
import sqlite3
import asyncio
from datetime import datetime
from telegram import Update, BotCommand
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

# Configuration from Environment Variables
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "7949204732:AAFWI_WsClKnljQprSzbZ-XAdl68N73QAQc")
DATABASE_URL = "warnings.db"

# --- DATABASE SETUP ---
def init_db():
    conn = sqlite3.connect(DATABASE_URL)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS warnings (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            first_name TEXT,
            warning_count INTEGER DEFAULT 0,
            last_warning_time TEXT
        )
    """)
    conn.commit()
    conn.close()

init_db()

def db_get_user(user_id):
    conn = sqlite3.connect(DATABASE_URL)
    cursor = conn.cursor()
    cursor.execute("SELECT user_id, username, first_name, warning_count FROM warnings WHERE user_id = ?", (user_id,))
    row = cursor.fetchone()
    conn.close()
    return row

def db_add_warning(user_id, username, first_name):
    conn = sqlite3.connect(DATABASE_URL)
    cursor = conn.cursor()
    cursor.execute("SELECT warning_count FROM warnings WHERE user_id = ?", (user_id,))
    row = cursor.fetchone()
    
    if row:
        new_count = row[0] + 1
        cursor.execute("UPDATE warnings SET warning_count = ?, username = ?, first_name = ?, last_warning_time = ? WHERE user_id = ?",
                       (new_count, username, first_name, str(datetime.now()), user_id))
    else:
        new_count = 1
        cursor.execute("INSERT INTO warnings (user_id, username, first_name, warning_count, last_warning_time) VALUES (?, ?, ?, ?, ?)",
                       (user_id, username, first_name, new_count, str(datetime.now())))
    conn.commit()
    conn.close()
    return new_count

def db_reset_warning(user_id):
    conn = sqlite3.connect(DATABASE_URL)
    cursor = conn.cursor()
    cursor.execute("UPDATE warnings SET warning_count = 0 WHERE user_id = ?", (user_id,))
    conn.commit()
    conn.close()

def db_get_all_warnings():
    conn = sqlite3.connect(DATABASE_URL)
    cursor = conn.cursor()
    cursor.execute("SELECT user_id, username, first_name, warning_count FROM warnings WHERE warning_count > 0")
    rows = cursor.fetchall()
    conn.close()
    return rows

# --- HELPER FUNCTIONS ---
async def is_admin(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    chat = update.effective_chat
    user = update.effective_user
    if chat.type == "private":
        return True
    try:
        member = await chat.get_member(user.id)
        return member.status in ["creator", "administrator"]
    except Exception:
        return False

# --- COMMAND HANDLERS ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    text = (
        f"🛡️ Welcome, {user.first_name}!\n\n"
        "This group is protected by Antivirus Bot.\n\n"
        "⚠️ Only \"/commands\" are allowed for members. After 3 warnings, you will be automatically banned.\n\n"
        "Please follow the rules. Enjoy your stay! 👋"
    )
    await update.message.reply_text(text)

async def warnings_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_admin(update, context):
        await update.message.reply_text(
            "❌ Access Denied\n\nOnly the Group Owner and Admins can use this command."
        )
        return

    records = db_get_all_warnings()
    if not records:
        await update.message.reply_text("╭━━━━━━━━━━━━━━━━━━━━━━━━╮\n⚠️ WARNING LIST\n╰━━━━━━━━━━━━━━━━━━━━━━━━╯\n\nNo warnings recorded yet!\n\nTotal Users : 0")
        return

    msg = "╭━━━━━━━━━━━━━━━━━━━━━━━━╮\n⚠️ WARNING LIST\n╰━━━━━━━━━━━━━━━━━━━━━━━━╯\n\n"
    for r in records:
        uid, uname, fname, count = r
        display_name = f"@{uname}" if uname else fname
        msg += f"👤 {display_name} 🆔 {uid} ⚠️ Warnings : {count} / 3\n"
        msg += "━━━━━━━━━━━━━━━━━━\n"
    
    msg += f"\nTotal Users : {len(records)}"
    await update.message.reply_text(msg)

async def reset_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_admin(update, context):
        await update.message.reply_text(
            "❌ Access Denied\n\nOnly the Group Owner and Admins can use this command."
        )
        return

    if not context.args:
        await update.message.reply_text("⚠️ Please specify a user! Usage: /reset @username or User ID")
        return

    target = context.args[0].replace("@", "")
    target_user_id = None
    target_username = target

    # Check if target is user ID or Username
    if target.isdigit():
        target_user_id = int(target)
        user_data = db_get_user(target_user_id)
        if user_data:
            target_username = user_data[1] or str(target_user_id)
    else:
        # Search in DB by username
        conn = sqlite3.connect(DATABASE_URL)
        cursor = conn.cursor()
        cursor.execute("SELECT user_id FROM warnings WHERE username = ?", (target,))
        row = cursor.fetchone()
        conn.close()
        if row:
            target_user_id = row[0]

    if not target_user_id:
        await update.message.reply_text(f"❌ User @{target} not found in database records.")
        return

    db_reset_warning(target_user_id)
    await update.message.reply_text(
        f"✅ Warning Reset Successfully\n\n👤 User : @{target_username}\n⚠️ Current Warning : 0 / 3"
    )

# --- MESSAGE MODERATION ---
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    user = update.effective_user
    chat = update.effective_chat

    if not message or not user:
        return

    # Ignore private chats moderation
    if chat.type == "private":
        return

    # Allow Admins/Owners completely
    if await is_admin(update, context):
        return

    # Check if message is a valid command starting with '/'
    if message.text and message.text.startswith("/"):
        return

    # If it's normal text (without /), link, photo, or any unusual content -> Trigger Security Action
    try:
        await message.delete()
    except Exception:
        pass

    username = user.username or user.first_name
    current_warnings = db_add_warning(user.id, username, user.first_name)

    display_handle = f"@{username}" if user.username else user.first_name

    if current_warnings < 3:
        warning_text = (
            "╭━━━━━━━━━━━━━━━━━━━━╮\n"
            " 🛡️ GROUP SECURITY \n"
            "╰━━━━━━━━━━━━━━━━━━━━╯\n\n"
            f"👤 User : {display_handle}\n\n"
            f"⚠️ WARNING : {current_warnings} / 3\n\n"
            "🚫 Sending Text, Links and Photos is not allowed.\n\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            "❗ One more warning and you will be removed permanently."
        )
        sent_msg = await chat.send_message(warning_text)

        # Auto remove warning message after 10 seconds
        async def delete_warning_msg():
            await asyncio.sleep(10)
            try:
                await sent_msg.delete()
            except Exception:
                pass

        asyncio.create_task(delete_warning_msg())

    else:
        # 3 Warnings reached -> Ban + Kick
        try:
            await chat.ban_member(user.id)
            ban_msg = await chat.send_message(
                f"🚫 **User Banned**\n\n👤 {display_handle} has reached 3 warnings and has been permanently removed from the group."
            )
            # Clean up warning data post-ban if preferred, or keep it in DB
            db_reset_warning(user.id)
            
            await asyncio.sleep(10)
            await ban_msg.delete()
        except Exception as e:
            print(f"Failed to ban user: {e}")

# --- BOT COMMAND MENU SETUP ---
async def post_init(application: Application):
    commands = [
        BotCommand("start", "Start the security bot"),
        BotCommand("warnings", "View warning lists (Admin only)"),
        BotCommand("reset", "Reset user warnings (Admin only)")
    ]
    await application.bot.set_my_commands(commands)

# --- MAIN APP ENTRY ---
def main():
    application = Application.builder().token(TOKEN).post_init(post_init).build()

    # Handlers
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("warnings", warnings_command))
    application.add_handler(CommandHandler("reset", reset_command))

    # Moderator handler for all non-command messages (text, photos, links, documents, etc.)
    application.add_handler(MessageHandler(~filters.COMMAND & ~filters.ChatType.PRIVATE, handle_message))

    # Check execution mode (Polling for Termux / Local)
    print("Bot is starting...")
    application.run_polling()

if __name__ == "__main__":
    main()
