import logging
import os
import re
import threading
import requests
from flask import Flask
from telegram import (
    Update, ReplyKeyboardMarkup, KeyboardButton,
    InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardRemove
)
from telegram.ext import (
    Application, CommandHandler, MessageHandler, CallbackQueryHandler,
    ContextTypes, filters
)

# ================== CONFIG ==================
BOT_TOKEN = "9082348417:AAHvX1dmzajclqWNRxnH_mDCNd1jgzCaeVk"          # Revoke/rotate via @BotFather after testing
ADMIN_CHAT_ID = 123456789                  # Your Telegram user ID (get it from @userinfobot)
PAYMENT_ADDRESS = "472sgifME53RL6rhDpfpyWYjG7Zj1uXyb1jdQM4BJkoW"  # Deposit address
PORT = int(os.environ.get("PORT", 8080))

# Replace with your direct image URLs (e.g. https://i.ibb.co/.../banner.jpg)
HERO_PHOTO = "https://placehold.co/800x400/111827/10b981.png?text=Pump.fun+Boost"
BANNERS = {
    "welcome": HERO_PHOTO,
    "trending": HERO_PHOTO,
    "volume": HERO_PHOTO,
    "pump": HERO_PHOTO,
    "verify": HERO_PHOTO,
    "support": HERO_PHOTO,
    "about": HERO_PHOTO,
}

# Volume packages (edit freely)
PACKAGES = {
    "iron":    {"name": "Iron",    "price": 2.9,  "volume": "$40,000"},
    "bronze":  {"name": "Bronze",  "price": 4.0,  "volume": "$92,000"},
    "silver":  {"name": "Silver",  "price": 5.9,  "volume": "$466,000"},
    "gold":    {"name": "Gold",    "price": 7.0,  "volume": "$932,000"},
    "platinum":{"name": "Platinum","price": 8.9,  "volume": "$1,400,000"},
    "diamond": {"name": "Diamond", "price": 10.0, "volume": "$2,400,000"},
}

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# ================== FLASK SERVER (RENDER + UPTIMEROBOT) ==================
flask_app = Flask(__name__)

@flask_app.route("/")
def health():
    return "Bot is alive!", 200

def run_flask():
    flask_app.run(host="0.0.0.0", port=PORT)

# ================== KEYBOARDS ==================
def main_menu():
    keyboard = [
        [KeyboardButton("🚀 Start Trending"), KeyboardButton("📈 Volume Boost")],
        [KeyboardButton("🟢 Start Pump"), KeyboardButton("✅ Verify Token")],
        [KeyboardButton("🛠 Support"), KeyboardButton("ℹ️ About")],
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

def cancel_keyboard():
    return ReplyKeyboardMarkup([[KeyboardButton("❌ Cancel")]], resize_keyboard=True)

# ================== HELPERS ==================
def is_valid_solana_address(addr: str) -> bool:
    # Basic Solana address check (base58, typical length)
    return bool(re.match(r'^[1-9A-HJ-NP-Za-km-z]{32,44}$', addr.strip()))

async def send_card(update: Update, text: str, reply_markup=None, banner_key: str | None = None):
    photo_url = BANNERS.get(banner_key) if banner_key else None
    if photo_url:
        try:
            await update.message.reply_photo(
                photo=photo_url,
                caption=text,
                parse_mode="Markdown",
                reply_markup=reply_markup
            )
            return
        except Exception as e:
            logger.warning(f"Banner photo failed, falling back to text: {e}")

    await update.message.reply_text(
        text,
        parse_mode="Markdown",
        reply_markup=reply_markup
    )

async def notify_admin(context: ContextTypes.DEFAULT_TYPE, text: str):
    try:
        await context.bot.send_message(chat_id=ADMIN_CHAT_ID, text=text, parse_mode="Markdown")
    except Exception as e:
        logger.error(f"Failed to notify admin: {e}")

async def get_token_info(ca: str) -> str:
    """Fetch public token data from DexScreener (free, no API key)"""
    try:
        url = f"https://api.dexscreener.com/tokens/v1/solana/{ca}"
        resp = requests.get(url, timeout=10)
        data = resp.json()

        if not data or not isinstance(data, list) or len(data) == 0:
            return "❌ No trading pairs found for this address on DexScreener.\nIt may be too new or not listed yet."

        # Take the pair with highest liquidity
        pair = max(data, key=lambda x: float(x.get("liquidity", {}).get("usd", 0) or 0))

        base = pair.get("baseToken", {})
        price = pair.get("priceUsd", "N/A")
        liq = pair.get("liquidity", {}).get("usd", 0)
        vol24 = pair.get("volume", {}).get("h24", 0)
        dex = pair.get("dexId", "unknown").title()
        change = pair.get("priceChange", {}).get("h24", 0)
        url_pair = pair.get("url", "")

        text = (
            f"✅ *Token Found*\n\n"
            f"*Name:* {base.get('name', 'N/A')}\n"
            f"*Symbol:* {base.get('symbol', 'N/A')}\n"
            f"*Price:* ${price}\n"
            f"*24h Change:* {change}%\n"
            f"*Liquidity:* ${liq:,.0f}\n"
            f"*24h Volume:* ${vol24:,.0f}\n"
            f"*DEX:* {dex}\n"
            f"*Pair:* [View on DexScreener]({url_pair})"
        )
        return text
    except Exception as e:
        logger.error(e)
        return "⚠️ Could not fetch token data right now. Please try again later."

# ================== HANDLERS ==================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    welcome = (
        "💊 *Welcome to Pump.fun Boost*\n\n"
        "Transparent tools for Solana tokens:\n"
        "• Verify any token (public data only)\n"
        "• Submit for trending / promotion\n"
        "• Volume packages with clear on-chain payment\n\n"
        "⚠️ *We never ask for private keys or seed phrases.*"
    )
    await send_card(update, welcome, reply_markup=main_menu(), banner_key="welcome")

async def about(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (
        "*About Pump.fun Boost*\n\n"
        "This is a legitimate helper bot.\n"
        "• All token data comes from public sources (DexScreener)\n"
        "• Payments go to a transparent wallet address\n"
        "• We never request private keys or seed phrases\n"
        "• Submissions are reviewed manually\n\n"
        "Use the menu below to get started."
    )
    await send_card(update, text, reply_markup=main_menu(), banner_key="about")

async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    user = update.effective_user
    state = context.user_data.get("state")

    # Cancel anywhere
    if text == "❌ Cancel":
        context.user_data.clear()
        await update.message.reply_text("Cancelled.", reply_markup=main_menu())
        return

    # ===== MAIN MENU =====
    if text == "🚀 Start Trending":
        context.user_data["state"] = "trending_ca"
        await send_card(
            update,
            "Send the *token Contract Address* (CA) you want to submit for trending.",
            reply_markup=cancel_keyboard(),
            banner_key="trending"
        )
        return

    if text == "📈 Volume Boost":
        buttons = [
            [InlineKeyboardButton(f"{p['name']} — {p['price']} SOL", callback_data=f"pkg_{k}")]
            for k, p in PACKAGES.items()
        ]
        await send_card(
            update,
            "*Choose a Volume Boost package:*\n\n"
            "After selecting you will receive a clear payment address.\n"
            "We only process after confirmed payment.",
            reply_markup=InlineKeyboardMarkup(buttons),
            banner_key="volume"
        )
        return

    if text == "✅ Verify Token":
        context.user_data["state"] = "verify_ca"
        await send_card(
            update,
            "Paste the token *Contract Address* and I’ll fetch public data.",
            reply_markup=cancel_keyboard(),
            banner_key="verify"
        )
        return

    if text == "🟢 Start Pump":
        context.user_data["state"] = "pump_ca"
        await send_card(
            update,
            "🟢 *Start Pump*\n\n"
            "Send the *token Contract Address* (CA) you want to bump.\n"
            "Fee: *0.2 SOL* per token.",
            reply_markup=cancel_keyboard(),
            banner_key="pump"
        )
        return

    if text == "🛠 Support":
        context.user_data["state"] = "support"
        await send_card(
            update,
            "Write your message and it will be forwarded to the admin.\n"
            "You can also just type your question now.",
            reply_markup=cancel_keyboard(),
            banner_key="support"
        )
        return

    if text == "ℹ️ About":
        await about(update, context)
        return

    # ===== STATES =====
    if state == "pump_ca":
        if not is_valid_solana_address(text):
            await update.message.reply_text("That doesn’t look like a valid Solana address. Try again or tap ❌ Cancel.")
            return
        msg = (
            f"🟢 *New Pump Bump Request*\n\n"
            f"From: [{user.first_name}](tg://user?id={user.id}) (`{user.id}`)\n"
            f"CA: `{text}`"
        )
        await notify_admin(context, msg)
        await update.message.reply_text(
            f"🟢 *Pump Order Created*\n\n"
            f"Token CA: `{text}`\n"
            f"Send *0.2 SOL* to:\n"
            f"`{PAYMENT_ADDRESS}`\n\n"
            f"We process only after confirmed on-chain payment.\n"
            f"⚠️ Never send to any other address.",
            parse_mode="Markdown",
            reply_markup=main_menu()
        )
        context.user_data.clear()
        return

    if state == "trending_ca":
        if not is_valid_solana_address(text):
            await update.message.reply_text("That doesn’t look like a valid Solana address. Try again or tap ❌ Cancel.")
            return
        context.user_data["ca"] = text
        context.user_data["state"] = "trending_socials"
        await update.message.reply_text(
            "Got it. Optionally send Twitter / Telegram / Website links (or type `skip`).",
            reply_markup=cancel_keyboard()
        )
        return

    if state == "trending_socials":
        socials = text if text.lower() != "skip" else "None provided"
        ca = context.user_data.get("ca")
        msg = (
            f"🚀 *New Trending Submission*\n\n"
            f"From: [{user.first_name}](tg://user?id={user.id}) (`{user.id}`)\n"
            f"CA: `{ca}`\n"
            f"Socials: {socials}"
        )
        await notify_admin(context, msg)
        await update.message.reply_text(
            "✅ Submission received!\nWe will review it and get back to you.",
            reply_markup=main_menu()
        )
        context.user_data.clear()
        return

    if state == "verify_ca":
        if not is_valid_solana_address(text):
            await update.message.reply_text("Invalid Solana address. Try again or cancel.")
            return
        await update.message.reply_text("Fetching public data…")
        info = await get_token_info(text)
        await update.message.reply_text(info, parse_mode="Markdown", disable_web_page_preview=False, reply_markup=main_menu())
        context.user_data.clear()
        return

    if state == "support":
        msg = (
            f"🛠 *Support message*\n\n"
            f"From: [{user.first_name}](tg://user?id={user.id}) (`{user.id}`)\n\n"
            f"{text}"
        )
        await notify_admin(context, msg)
        await update.message.reply_text("✅ Message sent to admin. We’ll reply soon.", reply_markup=main_menu())
        context.user_data.clear()
        return

    # Fallback
    await update.message.reply_text("Please use the menu buttons.", reply_markup=main_menu())

async def package_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    pkg_key = query.data.replace("pkg_", "")
    pkg = PACKAGES.get(pkg_key)
    if not pkg:
        await query.edit_message_text("Package not found.")
        return

    text = (
        f"📦 *{pkg['name']} Package*\n\n"
        f"Price: *{pkg['price']} SOL*\n"
        f"Claimed volume: {pkg['volume']}\n\n"
        f"Send exactly *{pkg['price']} SOL* to:\n"
        f"`{PAYMENT_ADDRESS}`\n\n"
        f"After sending, reply here with the *transaction signature* (or contact Support).\n"
        f"We process only after confirmed on-chain payment.\n\n"
        f"⚠️ Never send to any other address."
    )
    if query.message.caption is not None:
        await query.edit_message_caption(caption=text, parse_mode="Markdown")
    else:
        await query.edit_message_text(text, parse_mode="Markdown")

    # Optional: notify admin that someone selected a package
    user = query.from_user
    await notify_admin(
        context,
        f"📦 User selected *{pkg['name']}* ({pkg['price']} SOL)\n"
        f"[{user.first_name}](tg://user?id={user.id}) (`{user.id}`)"
    )

def main():
    threading.Thread(target=run_flask, daemon=True).start()
    logger.info(f"Flask health-check running on port {PORT}")

    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(package_callback, pattern="^pkg_"))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))

    print("Bot is running...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
