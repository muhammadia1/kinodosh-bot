import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, ContextTypes, filters
import json
import os
from datetime import datetime

# Logging sozlamalari
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO,
    handlers=[
        logging.FileHandler('bot.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Sozlamalar
BOT_TOKEN = "8501896227:AAFgbflAnm-48DhrQmpAvV5tAbDrgXhTJ_g"  # Bot tokeningizni bu yerga qo'ying
ADMIN_IDS = [1485103265]  # Admin ID raqamlarini bu yerga qo'ying (masalan: [123456789, 987654321])
CHANNEL_USERNAME = "@kinodosh"  # Majburiy obuna kanali
CHANNEL_ID = -1003517403161  # Kanal ID raqamini bu yerga qo'ying (masalan: -1001234567890)

# Ma'lumotlar fayllari
MOVIES_FILE = "movies_data.json"
USERS_FILE = "users_data.json"
STATS_FILE = "stats_data.json"

# Ma'lumotlarni yuklash
def load_json(filename):
    if os.path.exists(filename):
        try:
            with open(filename, 'r', encoding='utf-8') as f:
                return json.load(f)
        except:
            return {}
    return {}

# Ma'lumotlarni saqlash
def save_json(filename, data):
    try:
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        logger.error(f"Saqlashda xatolik {filename}: {e}")
        return False

# Statistika yangilash
def update_stats(action):
    stats = load_json(STATS_FILE)
    today = datetime.now().strftime("%Y-%m-%d")
    
    if today not in stats:
        stats[today] = {"views": 0, "users": 0, "searches": 0}
    
    if action in stats[today]:
        stats[today][action] += 1
    
    save_json(STATS_FILE, stats)

# Foydalanuvchi saqlash
def save_user(user_id, username):
    users = load_json(USERS_FILE)
    if str(user_id) not in users:
        users[str(user_id)] = {
            "username": username,
            "joined": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "views": 0
        }
        save_json(USERS_FILE, users)

# Obuna tekshirish (tez)
async def check_subscription(user_id, context):
    try:
        member = await context.bot.get_chat_member(chat_id=CHANNEL_ID, user_id=user_id)
        return member.status in ['member', 'administrator', 'creator']
    except Exception as e:
        logger.error(f"Obuna tekshirishda xatolik: {e}")
        return False

# Start komandasi
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    username = update.effective_user.username or "User"
    
    save_user(user_id, username)
    
    if not await check_subscription(user_id, context):
        keyboard = [
            [InlineKeyboardButton("📢 Kanalga obuna bo'lish", url=f"https://t.me/{CHANNEL_USERNAME.replace('@', '')}")],
            [InlineKeyboardButton("✅ Tekshirish", callback_data="check_sub")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await update.message.reply_text(
            f"🎬 *Kino Bot'ga xush kelibsiz!*\n\n"
            f"Botdan foydalanish uchun kanalimizga obuna bo'ling:\n"
            f"📢 {CHANNEL_USERNAME}\n\n"
            f"Obuna bo'lgandan keyin *✅ Tekshirish* tugmasini bosing.",
            reply_markup=reply_markup,
            parse_mode='Markdown'
        )
        return
    
    welcome_text = "🎬 *Kino Bot'ga xush kelibsiz!*\n\n"
    
    if user_id in ADMIN_IDS:
        welcome_text += (
            "👨‍💼 *Admin Panel:*\n"
            "▫️ Video + kod yuboring (caption: `1234 Film nomi`)\n"
            "▫️ /delete `kod` - Kinoni o'chirish\n"
            "▫️ /list - Kinolar ro'yxati\n"
            "▫️ /stats - Statistika\n"
            "▫️ /users - Foydalanuvchilar\n"
            "▫️ /broadcast - Xabar yuborish\n\n"
        )
    
    welcome_text += "🔢 *Kino kodini yuboring va video oling!*\n\n"
    welcome_text += "📋 Barcha kinolar: /movies"
    
    await update.message.reply_text(welcome_text, parse_mode='Markdown')

# Obuna tekshirish callback
async def check_subscription_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    user_id = query.from_user.id
    
    if await check_subscription(user_id, context):
        await query.answer("✅ Obuna tasdiqlandi!", show_alert=False)
        await query.edit_message_text(
            "✅ *Obuna tasdiqlandi!*\n\n"
            "🎬 Kino Bot'ga xush kelibsiz!\n\n"
            "🔢 Kino kodini yuboring va video oling!\n"
            "📋 Barcha kinolar: /movies",
            parse_mode='Markdown'
        )
    else:
        await query.answer("❌ Siz hali kanalga obuna bo'lmadingiz!", show_alert=True)

# Kinoni o'chirish
async def delete_movie(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    
    if user_id not in ADMIN_IDS:
        return
    
    if len(context.args) != 1:
        await update.message.reply_text("Format: `/delete kod`\n\nMisol: `/delete 1234`", parse_mode='Markdown')
        return
    
    code = context.args[0].strip()
    movies = load_json(MOVIES_FILE)
    
    if code in movies:
        movie_name = movies[code]['name']
        del movies[code]
        save_json(MOVIES_FILE, movies)
        await update.message.reply_text(f"✅ *Kino o'chirildi!*\n\n🔢 Kod: `{code}`\n🎬 Nomi: {movie_name}", parse_mode='Markdown')
    else:
        await update.message.reply_text("❌ Bunday kod topilmadi!")

# Kinolar ro'yxati (Admin)
async def list_movies(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    
    if user_id not in ADMIN_IDS:
        return
    
    movies = load_json(MOVIES_FILE)
    
    if not movies:
        await update.message.reply_text("📝 Hozircha kinolar yo'q.")
        return
    
    text = f"📋 *Jami: {len(movies)} ta kino*\n\n"
    for code, info in sorted(movies.items()):
        text += f"🔢 `{code}` - {info['name']}\n"
    
    # Telegram 4096 belgi limitni hisobga olib bo'laklarga ajratish
    if len(text) > 4000:
        parts = [text[i:i+4000] for i in range(0, len(text), 4000)]
        for part in parts:
            await update.message.reply_text(part, parse_mode='Markdown')
    else:
        await update.message.reply_text(text, parse_mode='Markdown')

# Statistika
async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    
    if user_id not in ADMIN_IDS:
        return
    
    stats_data = load_json(STATS_FILE)
    users = load_json(USERS_FILE)
    movies = load_json(MOVIES_FILE)
    
    total_views = sum(day.get('views', 0) for day in stats_data.values())
    total_searches = sum(day.get('searches', 0) for day in stats_data.values())
    
    text = (
        f"📊 *Statistika*\n\n"
        f"👥 Jami foydalanuvchilar: {len(users)}\n"
        f"🎬 Jami kinolar: {len(movies)}\n"
        f"👁 Jami ko'rishlar: {total_views}\n"
        f"🔍 Jami qidiruvlar: {total_searches}\n"
    )
    
    await update.message.reply_text(text, parse_mode='Markdown')

# Foydalanuvchilar
async def users_list(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    
    if user_id not in ADMIN_IDS:
        return
    
    users = load_json(USERS_FILE)
    
    text = f"👥 *Jami foydalanuvchilar: {len(users)}*\n\n"
    for uid, info in list(users.items())[:50]:  # Faqat 50 ta ko'rsatish
        username = info.get('username', 'NoUsername')
        text += f"▫️ @{username} - ID: `{uid}`\n"
    
    if len(users) > 50:
        text += f"\n... va yana {len(users) - 50} ta"
    
    await update.message.reply_text(text, parse_mode='Markdown')

# Broadcast xabar yuborish
async def broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    
    if user_id not in ADMIN_IDS:
        return
    
    if not context.args:
        await update.message.reply_text(
            "📢 *Xabar yuborish*\n\n"
            "Format: `/broadcast Sizning xabaringiz`\n\n"
            "Misol: `/broadcast Yangi kinolar qo'shildi!`",
            parse_mode='Markdown'
        )
        return
    
    message_text = ' '.join(context.args)
    users = load_json(USERS_FILE)
    
    success = 0
    failed = 0
    
    status_msg = await update.message.reply_text("📤 Xabar yuborilmoqda...")
    
    for uid in users.keys():
        try:
            await context.bot.send_message(chat_id=int(uid), text=message_text)
            success += 1
        except:
            failed += 1
    
    await status_msg.edit_text(
        f"✅ *Xabar yuborildi!*\n\n"
        f"Muvaffaqiyatli: {success}\n"
        f"Muvaffaqiyatsiz: {failed}",
        parse_mode='Markdown'
    )

# Barcha kinolar ro'yxati (Userlar uchun)
async def movies_list(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    
    if not await check_subscription(user_id, context):
        keyboard = [
            [InlineKeyboardButton("📢 Kanalga obuna bo'lish", url=f"https://t.me/{CHANNEL_USERNAME.replace('@', '')}")],
            [InlineKeyboardButton("✅ Tekshirish", callback_data="check_sub")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await update.message.reply_text(
            "❌ Avval kanalga obuna bo'ling!",
            reply_markup=reply_markup
        )
        return
    
    movies = load_json(MOVIES_FILE)
    
    if not movies:
        await update.message.reply_text("📝 Hozircha kinolar yo'q.")
        return
    
    text = f"🎬 *Barcha kinolar* ({len(movies)} ta)\n\n"
    for code, info in sorted(movies.items()):
        text += f"🔢 `{code}` - {info['name']}\n"
    
    text += f"\n\n💡 Kodini yuboring va video oling!"
    
    # Bo'laklarga ajratish
    if len(text) > 4000:
        parts = [text[i:i+4000] for i in range(0, len(text), 4000)]
        for part in parts:
            await update.message.reply_text(part, parse_mode='Markdown')
    else:
        await update.message.reply_text(text, parse_mode='Markdown')

# Xabarlarni qayta ishlash
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    username = update.effective_user.username or "User"
    
    save_user(user_id, username)
    
    # Obuna tekshirish
    if not await check_subscription(user_id, context):
        keyboard = [
            [InlineKeyboardButton("📢 Kanalga obuna bo'lish", url=f"https://t.me/{CHANNEL_USERNAME.replace('@', '')}")],
            [InlineKeyboardButton("✅ Tekshirish", callback_data="check_sub")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await update.message.reply_text(
            "❌ Avval kanalga obuna bo'ling!",
            reply_markup=reply_markup
        )
        return
    
    # Admin video yuborsa
    if update.message.video and user_id in ADMIN_IDS:
        if update.message.caption:
            parts = update.message.caption.strip().split(maxsplit=1)
            code = parts[0].strip()
            name = parts[1].strip() if len(parts) > 1 else "Nomsiz kino"
            file_id = update.message.video.file_id
            
            movies = load_json(MOVIES_FILE)
            movies[code] = {"file_id": file_id, "name": name}
            save_json(MOVIES_FILE, movies)
            
            await update.message.reply_text(
                f"✅ *Kino qo'shildi!*\n\n"
                f"🔢 Kod: `{code}`\n"
                f"🎬 Nomi: {name}",
                parse_mode='Markdown'
            )
            return
        else:
            await update.message.reply_text("❌ Video uchun caption yozing!\n\nFormat: `kod Film nomi`", parse_mode='Markdown')
            return
    
    # User kod yuborsa
    if update.message.text:
        code = update.message.text.strip()
        movies = load_json(MOVIES_FILE)
        
        update_stats("searches")
        
        if code in movies:
            movie = movies[code]
            
            # Foydalanuvchi statistikasi
            users = load_json(USERS_FILE)
            if str(user_id) in users:
                users[str(user_id)]['views'] = users[str(user_id)].get('views', 0) + 1
                save_json(USERS_FILE, users)
            
            update_stats("views")
            
            await update.message.reply_video(
                video=movie['file_id'],
                caption=f"🎬 *{movie['name']}*\n🔢 Kod: `{code}`\n\n📢 Kanal: {CHANNEL_USERNAME}",
                parse_mode='Markdown'
            )
        else:
            await update.message.reply_text(
                f"❌ Kod `{code}` topilmadi!\n\n"
                f"📋 Barcha kinolar: /movies",
                parse_mode='Markdown'
            )

# Xatoliklarni qayta ishlash
async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    logger.error(f"Update {update} xatolik: {context.error}")

async def main():
    # Bot yaratish
    application = Application.builder().token(BOT_TOKEN).build()
    
    # Handlerlar
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("delete", delete_movie))
    application.add_handler(CommandHandler("list", list_movies))
    application.add_handler(CommandHandler("stats", stats))
    application.add_handler(CommandHandler("users", users_list))
    application.add_handler(CommandHandler("broadcast", broadcast))
    application.add_handler(CommandHandler("movies", movies_list))
    application.add_handler(CallbackQueryHandler(check_subscription_callback, pattern="^check_sub$"))
    application.add_handler(MessageHandler(filters.ALL & ~filters.COMMAND, handle_message))
    application.add_error_handler(error_handler)
    
    # Bot ishga tushirish
    logger.info("🤖 Bot ishga tushdi!")
    print("🤖 Bot ishga tushdi! To'xtatish: Ctrl+C")
    await application.run_polling(allowed_updates=Update.ALL_TYPES, drop_pending_updates=True)

if __name__ == '__main__':
    import asyncio
    asyncio.run(main())