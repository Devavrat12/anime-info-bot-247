from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, BotCommand
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, CallbackQueryHandler, filters, ContextTypes
import httpx
import re
import os
import asyncio # ← Ye line add kar

BOT_TOKEN = os.environ.get("BOT_TOKEN")

def clean_html(text: str) -> str:
    if not text:
        return "No description available"
    text = re.sub(r'<br\s*?>', '\n', text)
    text = re.sub(r'<.*?>', '', text)
    return text.strip()

def format_status(status: str) -> str:
    status_map = {
        "FINISHED": "✅ Completed",
        "RELEASING": "📡 Airing",
        "NOT_YET_RELEASED": "⏳ Upcoming",
        "CANCELLED": "❌ Cancelled",
        "Finished Airing": "✅ Completed",
        "Currently Airing": "📡 Airing"
    }
    return status_map.get(status, f"📌 {status}")

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [[InlineKeyboardButton("🚀 Let's Start", callback_data="show_help")]]
    await update.message.reply_text(
        "🎌 **Anime Search Bot** 🎌\n\n"
        "Welcome! I'm your personal anime info assistant.\n\n"
        "✨ **What I can do:**\n"
        "┣ 📊 Fetch data from **MyAnimeList** & **AniList**\n"
        "┣ 🎬 Show ratings, episodes, status\n"
        "┣ ▶️ Direct trailer links when available\n"
        "┗ 🖼️ HD covers & detailed info\n\n"
        "Click below to see how to use me 👇",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="Markdown"
    )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "📖 **How to Use This Bot**\n\n"
        "**Method 1: Direct Search**\n"
        "Just send me any anime name:\n"
        "`Naruto`\n"
        "`Attack on Titan`\n"
        "`Demon Slayer`\n\n"
        "**Method 2: Command Search**\n"
        "Use `/` before anime name:\n"
        "`/Naruto`\n"
        "`/One Piece`\n"
        "`/Jujutsu Kaisen`\n\n"
        "**Then:**\n"
        "1️⃣ Choose MyAnimeList or AniList\n"
        "2️⃣ Pick your anime from results\n"
        "3️⃣ Get full details\n\n"
        "🎯 **Try now:** Send any anime name!",
        parse_mode="Markdown"
    )

async def search_anime(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.message.text
    if query.startswith('/'):
        query = query[1:]
    if not query:
        await update.message.reply_text("❌ Please send anime name like `/Naruto` or `Naruto`")
        return
    context.user_data["search_query"] = query
    keyboard = [[InlineKeyboardButton("📊 MyAnimeList", callback_data="mal"), InlineKeyboardButton("🦋 AniList", callback_data="anilist")]]
    await update.message.reply_text(f"🔎 **Search:** `{query}`\n\nChoose your source 👇", reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

async def show_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await query.edit_message_text("📖 **How to Use This Bot**\n\n**Method 1: Direct Search**\nJust send me any anime name:\n`Naruto`\n`Attack on Titan`\n`Demon Slayer`\n\n**Method 2: Command Search**\nUse `/` before anime name:\n`/Naruto`\n`/One Piece`\n`/Jujutsu Kaisen`\n\n**Then:**\n1️⃣ Choose MyAnimeList or AniList\n2️⃣ Pick your anime from results\n3️⃣ Get full details\n\n🎯 **Try now:** Send any anime name!", parse_mode="Markdown")

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = context.user_data.get("search_query")
    choice = update.callback_query.data
    await update.callback_query.answer()

    if choice == "show_help":
        await show_help(update, context)
        return

    if choice == "back_search":
        query = context.user_data.get("search_query", "")
        keyboard = [[InlineKeyboardButton("📊 MyAnimeList", callback_data="mal"), InlineKeyboardButton("🦋 AniList", callback_data="anilist")]]
        await update.callback_query.edit_message_text(f"🔎 **Search:** `{query}`\n\nChoose your source 👇", reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")
        return

    async with httpx.AsyncClient(timeout=20.0) as client:
        try:
            if choice == "mal":
                url = f"https://api.jikan.moe/v4/anime?q={query}&limit=5"
                res = await client.get(url)
                if res.status_code == 429:
                    await update.callback_query.edit_message_text("⏳ **Slow Down Bhai**\n\nMyAnimeList bol raha hai: Zyada tez request bhej raha hai. 1 min baad try kar.")
                    return
                data = res.json()
                if not data.get("data"):
                    await update.callback_query.edit_message_text(f"😢 **No results found**\n\nNo MyAnimeList entry for `{query}`\n\nSpelling check kar le.", parse_mode="Markdown")
                    return
                anime_list = data["data"]
                context.user_data["mal_results"] = anime_list
                keyboard = []
                text = f"🎬 **MyAnimeList Results for** `{query}`\n━━━━━━━━━━━━━━━━━━━━\n\n"
                for i, anime in enumerate(anime_list):
                    title = anime["title"]
                    score = anime.get('score', 'N/A')
                    text += f"**{i+1}.** {title} `⭐ {score}`\n"
                    keyboard.append([InlineKeyboardButton(f"📺 {title[:25]}", callback_data=f"mal_detail_{i}")])
                keyboard.append([InlineKeyboardButton("🔙 Back", callback_data="back_search")])
                await update.callback_query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

            elif choice.startswith("mal_detail_"):
                index = int(choice.split("_")[2])
                anime = context.user_data["mal_results"][index]
                buttons = []
                if anime.get("trailer", {}).get("url"):
                    buttons.append([InlineKeyboardButton("▶️ Watch Official Trailer", url=anime["trailer"]["url"])])
                buttons.append([InlineKeyboardButton("🔙 Back to Results", callback_data="mal")])
                buttons.append([InlineKeyboardButton("🏠 Main Menu", callback_data="back_search")])
                genres = ", ".join([g['name'] for g in anime.get('genres', [])[:3]])
                studios = ", ".join([s['name'] for s in anime.get('studios', [])[:2]])
                caption = f"""🎌 **{anime['title']}**
━━━━━━━━━━━━━━━━━━━━

📊 **Source:** MyAnimeList
⭐ **Score:** `{anime.get('score', 'N/A')}/10` `({anime.get('scored_by', 0):,} users)`
🏆 **Rank:** `#{anime.get('rank', 'N/A')}`
🎬 **Episodes:** `{anime.get('episodes', 'N/A')}`
📡 **Status:** {format_status(anime.get('status', 'N/A'))}
📅 **Aired:** `{anime.get('aired', {}).get('string', 'N/A')}`

🎭 **Genres:** {genres if genres else 'N/A'}
🎨 **Studios:** {studios if studios else 'N/A'}
⏱️ **Duration:** `{anime.get('duration', 'N/A')}`
━━━━━━━━━━━━━━━━━━━━"""
                await update.callback_query.message.reply_photo(photo=anime["images"]["jpg"]["large_image_url"], caption=caption, reply_markup=InlineKeyboardMarkup(buttons), parse_mode="Markdown")

            elif choice == "anilist":
                query_graphql = '''query ($search: String) { Page(perPage: 5) { media(search: $search, type: ANIME) { id title { romaji english } averageScore } } }'''
                res = await client.post('https://graphql.anilist.co', json={'query': query_graphql, 'variables': {"search": query}})

                if res.status_code == 429:
                    await update.callback_query.edit_message_text("⏳ **AniList Rate Limit**\n\n1 minute me zyada search kar liya. Thodi der baad try kar.")
                    return
                if res.status_code!= 200:
                    await update.callback_query.edit_message_text(f"⚠️ **AniList Down**\n\nStatus Code: {res.status_code}\nAniList server down hai. MyAnimeList try kar ya 5 min baad aana.")
                    return

                data = res.json()
                if 'errors' in data:
                    await update.callback_query.edit_message_text(f"😢 **Search Error**\n\n`{data['errors'][0]['message']}`\n\nAnime ka naam sahi likh.")
                    return

                media_list = data['data']['Page']['media']
                if not media_list:
                    await update.callback_query.edit_message_text(f"😢 **No results found**\n\nAniList pe `{query}` nahi mila.\nSpelling check kar ya MyAnimeList try kar.", parse_mode="Markdown")
                    return

                context.user_data["anilist_results"] = media_list
                keyboard = []
                text = f"🎬 **AniList Results for** `{query}`\n━━━━━━━━━━━━━━━━━━━━\n\n"
                for i, anime in enumerate(media_list):
                    title = anime["title"]["english"] or anime["title"]["romaji"]
                    score = anime.get('averageScore', 'N/A')
                    text += f"**{i+1}.** {title} `⭐ {score}/100`\n"
                    keyboard.append([InlineKeyboardButton(f"📺 {title[:25]}", callback_data=f"ani_detail_{i}")])
                keyboard.append([InlineKeyboardButton("🔙 Back", callback_data="back_search")])
                await update.callback_query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

            elif choice.startswith("ani_detail_"):
                index = int(choice.split("_")[2])
                anime = context.user_data["anilist_results"][index]
                query_graphql = '''query ($id: Int) { Media(id: $id, type: ANIME) { title { romaji english } episodes averageScore popularity status season seasonYear format coverImage { large } trailer { site id } genres studios { nodes { name } } } }'''
                res = await client.post('https://graphql.anilist.co', json={'query': query_graphql, 'variables': {"id": anime["id"]}})

                if res.status_code!= 200:
                    await update.callback_query.message.reply_text("⚠️ **AniList Error**\n\nDetail load nahi hua. Dubara try kar.")
                    return

                data = res.json()
                if 'errors' in data:
                    await update.callback_query.message.reply_text("⚠️ **Error**\n\nFailed to load anime details. Try again.")
                    return

                media = data['data']['Media']
                title = media["title"]["english"] or media["title"]["romaji"]
                buttons = []
                if media.get("trailer") and media["trailer"].get("id"):
                    trailer_url = f"https://youtube.com/watch?v={media['trailer']['id']}"
                    buttons.append([InlineKeyboardButton("▶️ Watch Official Trailer", url=trailer_url)])
                buttons.append([InlineKeyboardButton("🔙 Back to Results", callback_data="anilist")])
                buttons.append([InlineKeyboardButton("🏠 Main Menu", callback_data="back_search")])
                genres = ", ".join(media.get('genres', [])[:3])
                studios = ", ".join([s['name'] for s in media.get('studios', {}).get('nodes', [])[:2]])
                season = f"{media.get('season', '')} {media.get('seasonYear', '')}".strip()
                caption = f"""🎌 **{title}**
━━━━━━━━━━━━━━━━━━━━

🦋 **Source:** AniList
⭐ **Score:** `{media.get('averageScore', 'N/A')}/100`
👥 **Popularity:** `{media.get('popularity', 0):,} users`
🎬 **Episodes:** `{media.get('episodes', 'N/A')}`
📡 **Status:** {format_status(media.get('status', 'N/A'))}
📺 **Format:** `{media.get('format', 'N/A')}`
🍂 **Season:** `{season if season else 'N/A'}`

🎭 **Genres:** {genres if genres else 'N/A'}
🎨 **Studios:** {studios if studios else 'N/A'}
━━━━━━━━━━━━━━━━━━━━"""
                await update.callback_query.message.reply_photo(photo=media['coverImage']['large'], caption=caption, reply_markup=InlineKeyboardMarkup(buttons), parse_mode="Markdown")

        except httpx.TimeoutException:
            await update.callback_query.edit_message_text("🐌 **Timeout Error**\n\nServer reply nahi kar raha. Internet slow hai ya API down hai.\n30 sec baad dubara try kar.")
        except Exception as e:
            print(f"Error: {e}")
            await update.callback_query.edit_message_text("⚠️ **Unknown Error**\n\nKuch gadbad ho gayi. Bot ko restart kar ya dusra anime search kar.")

async def post_init(application):
    await application.bot.set_my_commands([BotCommand("start", "🚀 Start the bot"), BotCommand("help", "📖 How to use")])

# ✅ RENDER KE LIYE FIX: main() ko async bana diya
async def main():
    if not BOT_TOKEN:
        print("❌ ERROR: BOT_TOKEN environment variable set nahi hai")
        return

    app = ApplicationBuilder().token(BOT_TOKEN).post_init(post_init).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, search_anime))
    app.add_handler(MessageHandler(filters.COMMAND, search_anime))
    app.add_handler(CallbackQueryHandler(button_handler))
    print("🤖 Anime Bot is running...")
    await app.run_polling(poll_interval=0.5, timeout=10) # ← await add kiya

# ✅ Aur ye bhi change kiya
if __name__ == "__main__":
    asyncio.run(main()) # ← asyncio.run() se chalana hai
