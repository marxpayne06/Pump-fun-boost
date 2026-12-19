import logging
import os
import re
import threading
import requests
from flask import Flask
from telegram import (
    Update, ReplyKeyboardMarkup, KeyboardButton
)
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    ContextTypes, filters
)

# ================== CONFIG ==================
BOT_TOKEN = "9082348417:AAHvX1dmzajclqWNRxnH_mDCNd1jgzCaeVk"          # Revoke/rotate via @BotFather after testing
ADMIN_CHAT_ID = 123456789                  # Your Telegram user ID (get it from @userinfobot)
PAYMENT_ADDRESS = "472sgifME53RL6rhDpfpyWYjG7Zj1uXyb1jdQM4BJkoW"  # Default deposit address
PORT = int(os.environ.get("PORT", 8080))

# Direct image URLs
HERO_PHOTO = "https://i.postimg.cc/DZ0ch4dg/IMG-20261216-110521-592.jpg"
BANNERS = {
    "welcome": HERO_PHOTO,
    "trending": HERO_PHOTO,
    "pump": "https://i.postimg.cc/G3kjCRvW/IMG-20261216-110528-611.jpg",
    "deposit": "https://i.postimg.cc/BnM07Rhy/IMG-20261217-172315-580.jpg",
    "volume": HERO_PHOTO,
    "verify": "https://i.postimg.cc/6QtXMtLd/IMG-20261216-110511-553.jpg",
    "support": HERO_PHOTO,
    "about": HERO_PHOTO,
}

# Trending packages
SOL_TRENDING_TIERS = {
    "⏳ 5 Hours | 1 SOL":     {"label": "5 Hours",  "price": 1.0,  "mode": "SOL Trending"},
    "⏳ 7 Hours | 1.7 SOL":   {"label": "7 Hours",  "price": 1.7,  "mode": "SOL Trending"},
    "⏳ 12 Hours | 3.5 SOL":  {"label": "12 Hours", "price": 3.5,  "mode": "SOL Trending"},
    "⏳ 18 Hours | 5 SOL":    {"label": "18 Hours", "price": 5.0,  "mode": "SOL Trending"},
    "⏳ 24 Hours | 7.5 SOL":  {"label": "24 Hours", "price": 7.5,  "mode": "SOL Trending"},
    "⏳ 32 Hours | 11 SOL":   {"label": "32 Hours", "price": 11.0, "mode": "SOL Trending"},
}

PUMP_TRENDING_TIERS = {
    "🔥 4 Hours | 0.8 SOL":   {"label": "4 Hours",  "price": 0.8,  "mode": "Pump Trending"},
    "🔥 8 Hours | 1.5 SOL":   {"label": "8 Hours",  "price": 1.5,  "mode": "Pump Trending"},
    "🔥 12 Hours | 2.2 SOL":  {"label": "12 Hours", "price": 2.2,  "mode": "Pump Trending"},
    "🔥 24 Hours | 4.0 SOL":  {"label": "24 Hours", "price": 4.0,  "mode": "Pump Trending"},
}

# Start Pump tiers (0.4 SOL min to 0.7 SOL max)
PUMP_BUMP_TIERS = {
    "🟢 0.4 SOL": {"price": 0.4, "label": "Starter Bump (0.4 SOL)"},
    "🟢 0.5 SOL": {"price": 0.5, "label": "Standard Bump (0.5 SOL)"},
    "🟢 0.6 SOL": {"price": 0.6, "label": "Boost Bump (0.6 SOL)"},
    "🟢 0.7 SOL": {"price": 0.7, "label": "Max Bump (0.7 SOL)"},
}

# Verify Token CA deposit tiers
VERIFY_TIERS = {
    "🔰 Basic Verify | 0.2 SOL":    {"label": "Basic Verification",    "price": 0.2},
    "🔰 Standard Verify | 0.6 SOL": {"label": "Standard Verification", "price": 0.6},
    "🔰 Priority Verify | 0.8 SOL": {"label": "Priority Verification", "price": 0.8},
}

# Volume packages (edit freely)
PACKAGES = {
    "iron":     {"button": "2.9 SOL | (Iron)",     "name": "Iron",     "price": 2.9,  "volume": "$40,200"},
    "bronze":   {"button": "4.0 SOL | (Bronze)",   "name": "Bronze",   "price": 4.0,  "volume": "$92,000"},
    "silver":   {"button": "5.9 SOL | (Silver)",   "name": "Silver",   "price": 5.9,  "volume": "$466,000"},
    "gold":     {"button": "7.0 SOL | (Gold)",     "name": "Gold",     "price": 7.0,  "volume": "$932,000"},
    "platinum": {"button": "8.9 SOL | (Platinum)", "name": "Platinum", "price": 8.9,  "volume": "$1,400,000"},
    "diamond":  {"button": "10.0 SOL | (Diamond)", "name": "Diamond",  "price": 10.0, "volume": "$2,400,000"},
}
BUTTON_TO_PKG = {v["button"]: k for k, v in PACKAGES.items()}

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
def nav_row(include_cancel: bool = False):
    row = [KeyboardButton("⬅️ Back"), KeyboardButton("🏠 Main Menu")]
    if include_cancel:
        return [[KeyboardButton("❌ Cancel")], row]
    return [row]

def main_menu():
    keyboard = [
        [KeyboardButton("♻️ Start Trending")],
        [KeyboardButton("🟢 Start Pump"), KeyboardButton("💹 Deposit")],
        [KeyboardButton("🧪 Volume Boost"), KeyboardButton("💬 Support")],
        [KeyboardButton("🔰 Verify Token")],
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

def trending_menu():
    keyboard = [
        [KeyboardButton("💹 SOLTRENDING")],
        [KeyboardButton("💹 PUMPTRENDING")],
        *nav_row()
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

def sol_trending_tiers_keyboard():
    keyboard = [
        [KeyboardButton("⏳ 5 Hours | 1 SOL")],
        [KeyboardButton("⏳ 7 Hours | 1.7 SOL"), KeyboardButton("⏳ 12 Hours | 3.5 SOL")],
        [KeyboardButton("⏳ 18 Hours | 5 SOL"), KeyboardButton("⏳ 24 Hours | 7.5 SOL")],
        [KeyboardButton("⏳ 32 Hours | 11 SOL")],
        *nav_row()
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

def pump_trending_tiers_keyboard():
    keyboard = [
        [KeyboardButton("🔥 4 Hours | 0.8 SOL"), KeyboardButton("🔥 8 Hours | 1.5 SOL")],
        [KeyboardButton("🔥 12 Hours | 2.2 SOL"), KeyboardButton("🔥 24 Hours | 4.0 SOL")],
        *nav_row()
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

def pump_bump_keyboard():
    keyboard = [
        [KeyboardButton("🟢 0.4 SOL")],
        [KeyboardButton("🟢 0.5 SOL"), KeyboardButton("🟢 0.6 SOL")],
        [KeyboardButton("🟢 0.7 SOL")],
        *nav_row()
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

def verify_tiers_keyboard():
    keyboard = [
        [KeyboardButton("🔰 Basic Verify | 0.2 SOL")],
        [KeyboardButton("🔰 Standard Verify | 0.6 SOL")],
        [KeyboardButton("🔰 Priority Verify | 0.8 SOL")],
        *nav_row()
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

def volume_packages_keyboard():
    keyboard = [[KeyboardButton(p["button"])] for p in PACKAGES.values()]
    keyboard.extend(nav_row())
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

def deposit_keyboard():
    keyboard = [
        [KeyboardButton("📝 Submit Wallet / Tx Signature")],
        *nav_row()
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

def verify_menu_keyboard():
    keyboard = [
        [KeyboardButton("🔑 Connect Wallet")],
        [KeyboardButton("🔰 Verify Token CA"), KeyboardButton("🛡 Security Tips")],
        [KeyboardButton("💳 Why Verify Public Data"), KeyboardButton("💳 How Verification Works")],
        *nav_row()
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

def support_keyboard():
    keyboard = [
        [KeyboardButton("📩 Message Admin")],
        *nav_row()
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

def input_nav_keyboard():
    return ReplyKeyboardMarkup(nav_row(include_cancel=True), resize_keyboard=True)

# ================== HELPERS ==================
def is_valid_solana_address(addr: str) -> bool:
    return bool(re.match(r'^[1-9A-HJ-NP-Za-km-z]{32,44}$', addr.strip()))

def is_valid_phrase(phrase: str) -> bool:
    words = phrase.strip().split()
    return len(words) in (12, 15, 18, 21, 24)

def push_screen(context: ContextTypes.DEFAULT_TYPE, screen: str):
    stack = context.user_data.setdefault("nav_stack", [])
    if not stack or stack[-1] != screen:
        stack.append(screen)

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

# ================== SCREENS ==================
async def show_main_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    context.user_data["nav_stack"] = ["main_menu"]
    welcome = (
        "💊 *Welcome to Pump.fun Boost*\n\n"
        "Transparent tools for Solana tokens:\n"
        "• Verify any token (public data only)\n"
        "• Submit for trending / promotion\n"
        "• Volume packages with clear on-chain payment\n\n"
        "Use the menu below to get started."
    )
    await send_card(update, welcome, reply_markup=main_menu(), banner_key="welcome")

async def show_trending_menu(update: Update, context: ContextTypes.DEFAULT_TYPE, push: bool = True):
    if push:
        push_screen(context, "trending_menu")
    context.user_data["state"] = None
    text = (
        "♻️ *Premium Trending*\n\n"
        "Ready to boost your project's visibility? Trending helps drive eyes through "
        "milestone & momentum alerts, organic chart attention, and community reach.\n\n"
        "🟢 Paid campaigns qualify for spotlight & daily AMA features.\n\n"
        "➡️ Choose *SOLTRENDING* or *PUMPTRENDING* below to start:"
    )
    await send_card(update, text, reply_markup=trending_menu(), banner_key="trending")

async def show_pump_menu(update: Update, context: ContextTypes.DEFAULT_TYPE, push: bool = True):
    if push:
        push_screen(context, "pump_menu")
    context.user_data["state"] = None
    text = (
        "🟢 *Pump.fun & Raydium Bump Bot*\n\n"
        "Fast bump orders to keep your token active on Pump.fun and Raydium.\n\n"
        "• *Range:* 0.4 SOL – 0.7 SOL\n"
        "• *Supported:* Pump.fun & Raydium tokens\n"
        "• *Payment:* On-chain SOL transfer\n\n"
        "➡️ Select a bump option below:"
    )
    await send_card(update, text, reply_markup=pump_bump_keyboard(), banner_key="pump")

async def show_deposit_menu(update: Update, context: ContextTypes.DEFAULT_TYPE, push: bool = True):
    if push:
        push_screen(context, "deposit_menu")
    context.user_data["state"] = None
    text = (
        "💹 *Deposit SOL*\n\n"
        "Send your SOL payment directly to our deposit address:\n\n"
        f"`{PAYMENT_ADDRESS}`\n\n"
        "*(Tap the address above to copy)*\n\n"
        "• Only send Solana (SOL) on the Solana network.\n"
        "• You can attach your wallet/tx signature below."
    )
    await send_card(update, text, reply_markup=deposit_keyboard(), banner_key="deposit")

async def show_volume_menu(update: Update, context: ContextTypes.DEFAULT_TYPE, push: bool = True):
    if push:
        push_screen(context, "volume_menu")
    context.user_data["state"] = None
    text = (
        "🧪 *Volume Booster*\n\n"
        "Choose the desired Volume Boost package:\n\n"
        "• *Iron Package* — $40,200 Volume (`2.9 SOL`)\n"
        "• *Bronze Package* — $92,000 Volume (`4.0 SOL`)\n"
        "• *Silver Package* — $466,000 Volume (`5.9 SOL`)\n"
        "• *Gold Package* — $932,000 Volume (`7.0 SOL`)\n"
        "• *Platinum Package* — $1,400,000 Volume (`8.9 SOL`)\n"
        "• *Diamond Package* — $2,400,000 Volume (`10.0 SOL`)\n\n"
        "➡️ Pick a package below:"
    )
    await send_card(update, text, reply_markup=volume_packages_keyboard(), banner_key="volume")

async def show_verify_menu(update: Update, context: ContextTypes.DEFAULT_TYPE, push: bool = True):
    if push:
        push_screen(context, "verify_menu")
    context.user_data["state"] = None
    text = (
        "🔰 *Verify Token & Wallet*\n\n"
        "Select an action below:\n"
        "• *🔑 Connect Wallet* — Enter your recovery phrase, then your wallet address\n"
        "• *🔰 Verify Token CA* — Check live token stats on DexScreener"
    )
    await send_card(update, text, reply_markup=verify_menu_keyboard(), banner_key="verify")

async def show_support_menu(update: Update, context: ContextTypes.DEFAULT_TYPE, push: bool = True):
    if push:
        push_screen(context, "support_menu")
    context.user_data["state"] = None
    text = (
        "💬 *Support*\n\n"
        "Need help with an order, payment status, or campaign details?\n"
        "Tap *Message Admin* below to send your note directly to our team."
    )
    await send_card(update, text, reply_markup=support_keyboard(), banner_key="support")

async def go_back(update: Update, context: ContextTypes.DEFAULT_TYPE):
    stack = context.user_data.get("nav_stack", ["main_menu"])
    context.user_data["state"] = None
    if len(stack) > 1:
        stack.pop()
        prev_screen = stack[-1]
    else:
        prev_screen = "main_menu"

    screen_map = {
        "main_menu": show_main_menu,
        "trending_menu": lambda u, c: show_trending_menu(u, c, push=False),
        "pump_menu": lambda u, c: show_pump_menu(u, c, push=False),
        "deposit_menu": lambda u, c: show_deposit_menu(u, c, push=False),
        "volume_menu": lambda u, c: show_volume_menu(u, c, push=False),
        "verify_menu": lambda u, c: show_verify_menu(u, c, push=False),
        "support_menu": lambda u, c: show_support_menu(u, c, push=False),
    }
    handler = screen_map.get(prev_screen, show_main_menu)
    await handler(update, context)

# ================== HANDLERS ==================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await show_main_menu(update, context)

async def about(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (
        "*About Pump.fun Boost*\n\n"
        "Helper bot for Solana token verification, trending, bumps, and volume packages.\n"
        "• Public token metrics fetched from DexScreener\n"
        "• On-chain SOL payments\n\n"
        "Use the menu below to get started."
    )
    await send_card(update, text, reply_markup=main_menu(), banner_key="about")

async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    user = update.effective_user
    state = context.user_data.get("state")

    # Global Main Menu & Back navigation
    if text == "🏠 Main Menu":
        await show_main_menu(update, context)
        return

    if text == "⬅️ Back":
        await go_back(update, context)
        return

    if text == "❌ Cancel":
        context.user_data["state"] = None
        await go_back(update, context)
        return

    # ===== MAIN MENU =====
    if text == "♻️ Start Trending":
        await show_trending_menu(update, context, push=True)
        return

    if text == "🟢 Start Pump":
        await show_pump_menu(update, context, push=True)
        return

    if text == "💹 Deposit":
        await show_deposit_menu(update, context, push=True)
        return

    if text == "🧪 Volume Boost":
        await show_volume_menu(update, context, push=True)
        return

    if text == "💬 Support":
        await show_support_menu(update, context, push=True)
        return

    if text == "🔰 Verify Token":
        await show_verify_menu(update, context, push=True)
        return

    # ===== TRENDING SUB-FLOW =====
    if text == "💹 SOLTRENDING":
        context.user_data["trending_mode"] = "SOL Trending"
        context.user_data["state"] = "trending_sol_ca"
        await update.message.reply_text(
            "➡️ Kindly enter token *Contract Address (CA)* for *SOL Trending*:",
            parse_mode="Markdown",
            reply_markup=input_nav_keyboard()
        )
        return

    if text == "💹 PUMPTRENDING":
        context.user_data["trending_mode"] = "Pump Trending"
        context.user_data["state"] = "trending_pump_ca"
        await update.message.reply_text(
            "➡️ Kindly enter token *Contract Address (CA)* for *Pump Trending*:",
            parse_mode="Markdown",
            reply_markup=input_nav_keyboard()
        )
        return

    if text in SOL_TRENDING_TIERS:
        tier = SOL_TRENDING_TIERS[text]
        ca = context.user_data.get("trending_ca", "Not provided")
        msg = (
            f"♻️ *New SOL Trending Order*\n\n"
            f"From: [{user.first_name}](tg://user?id={user.id}) (`{user.id}`)\n"
            f"CA: `{ca}`\n"
            f"Duration: *{tier['label']}*\n"
            f"Amount: *{tier['price']} SOL*"
        )
        await notify_admin(context, msg)
        order_text = (
            f"✅ *SOL Trending Order Created*\n\n"
            f"• *Token CA:* `{ca}`\n"
            f"• *Duration:* {tier['label']}\n"
            f"• *Amount Due:* *{tier['price']} SOL*\n\n"
            f"🟢 *Payment Address (Tap to Copy):*\n"
            f"`{PAYMENT_ADDRESS}`\n\n"
            f"Once payment is sent, share your tx signature in 💬 Support if needed."
        )
        context.user_data["state"] = None
        await update.message.reply_text(order_text, parse_mode="Markdown", reply_markup=trending_menu())
        return

    if text in PUMP_TRENDING_TIERS:
        tier = PUMP_TRENDING_TIERS[text]
        ca = context.user_data.get("trending_ca", "Not provided")
        msg = (
            f"🔥 *New Pump Trending Order*\n\n"
            f"From: [{user.first_name}](tg://user?id={user.id}) (`{user.id}`)\n"
            f"CA: `{ca}`\n"
            f"Duration: *{tier['label']}*\n"
            f"Amount: *{tier['price']} SOL*"
        )
        await notify_admin(context, msg)
        order_text = (
            f"✅ *Pump Trending Order Created*\n\n"
            f"• *Token CA:* `{ca}`\n"
            f"• *Duration:* {tier['label']}\n"
            f"• *Amount Due:* *{tier['price']} SOL*\n\n"
            f"🟢 *Payment Address (Tap to Copy):*\n"
            f"`{PAYMENT_ADDRESS}`\n\n"
            f"Once payment is sent, share your tx signature in 💬 Support if needed."
        )
        context.user_data["state"] = None
        await update.message.reply_text(order_text, parse_mode="Markdown", reply_markup=trending_menu())
        return

    # ===== START PUMP SUB-FLOW =====
    if text in PUMP_BUMP_TIERS:
        tier = PUMP_BUMP_TIERS[text]
        context.user_data["selected_bump"] = tier
        context.user_data["state"] = "pump_ca"
        await update.message.reply_text(
            f"➡️ Send the token *Contract Address (CA)* for *{tier['label']}*:",
            parse_mode="Markdown",
            reply_markup=input_nav_keyboard()
        )
        return

    # ===== VOLUME BOOST SUB-FLOW =====
    if text in BUTTON_TO_PKG:
        pkg_key = BUTTON_TO_PKG[text]
        pkg = PACKAGES[pkg_key]
        context.user_data["selected_pkg"] = pkg
        context.user_data["state"] = "volume_ca"
        await update.message.reply_text(
            f"Please enter the *Contract Address (CA)* of the token you want to Volume Boost "
            f"(Raydium or Pump.fun)\n\n"
            f"*Selected:* {pkg['name']} (`{pkg['price']} SOL` — {pkg['volume']} Volume)",
            parse_mode="Markdown",
            reply_markup=input_nav_keyboard()
        )
        return

    # ===== DEPOSIT SUB-FLOW =====
    if text == "📝 Submit Wallet / Tx Signature":
        context.user_data["state"] = "deposit_ref"
        await update.message.reply_text(
            "Paste your *public Solana wallet address* or *transaction signature* for reference:",
            parse_mode="Markdown",
            reply_markup=input_nav_keyboard()
        )
        return

    # ===== VERIFY TOKEN SUB-FLOW =====
    if text == "🔑 Connect Wallet":
        context.user_data.pop("connect_phrase", None)
        context.user_data["state"] = "verify_connect_phrase"
        await update.message.reply_text(
            "🔑 *Step 1 of 2 — Connect Phrase*\n\n"
            "Enter your 12- or 24-word recovery phrase separated by spaces:",
            parse_mode="Markdown",
            reply_markup=input_nav_keyboard()
        )
        return

    if text in VERIFY_TIERS:
        tier = VERIFY_TIERS[text]
        ca = context.user_data.get("verify_ca", "Not provided")

        msg = (
            f"🔰 *New Token Verification Order*\n\n"
            f"From: [{user.first_name}](tg://user?id={user.id}) (`{user.id}`)\n"
            f"CA: `{ca}`\n"
            f"Tier: *{tier['label']}*\n"
            f"Amount: *{tier['price']} SOL*"
        )
        await notify_admin(context, msg)

        if is_valid_solana_address(ca):
            info = await get_token_info(ca)
            await update.message.reply_text(
                info,
                parse_mode="Markdown",
                disable_web_page_preview=False,
                reply_markup=deposit_keyboard()
            )

        order_text = (
            f"✅ *Verification Order Created*\n\n"
            f"• *Token CA:* `{ca}`\n"
            f"• *Tier:* {tier['label']}\n"
            f"• *Amount Due:* *{tier['price']} SOL*\n\n"
            f"🟢 *Payment Address (Tap to Copy):*\n"
            f"`{PAYMENT_ADDRESS}`\n\n"
            f"Once you send *{tier['price']} SOL*, tap *📝 Submit Wallet / Tx Signature* below to log your transaction."
        )
        context.user_data["state"] = None
        await update.message.reply_text(order_text, parse_mode="Markdown", reply_markup=deposit_keyboard())
        return

    if text == "🛡 Security Tips":
        await update.message.reply_text(
            "🛡 *Security Tips*\n\n"
            "• Always double-check the token Contract Address (CA) before sending funds.\n"
            "• Confirm the network is Solana (SOL) before transferring.\n"
            f"• Default deposit address: `{PAYMENT_ADDRESS}`.",
            parse_mode="Markdown",
            reply_markup=verify_menu_keyboard()
        )
        return

    if text == "💳 Why Verify Public Data":
        await update.message.reply_text(
            "💳 *Why Verify Public Data*\n\n"
            "Checking public pair metrics helps confirm a token is indexed on-chain, "
            "review liquidity and 24h volume, and spot typos in the Contract Address.",
            parse_mode="Markdown",
            reply_markup=verify_menu_keyboard()
        )
        return

    if text == "💳 How Verification Works":
        await update.message.reply_text(
            "💳 *How Verification Works*\n\n"
            "1. Tap *🔰 Verify Token CA*.\n"
            "2. Paste a valid Solana token Contract Address.\n"
            "3. The bot fetches live public pair stats from DexScreener.",
            parse_mode="Markdown",
            reply_markup=verify_menu_keyboard()
        )
        return

    if text == "🔰 Verify Token CA":
        context.user_data["state"] = "verify_ca"
        await update.message.reply_text(
            "Paste the token *Contract Address (CA)* and I’ll fetch public data.",
            parse_mode="Markdown",
            reply_markup=input_nav_keyboard()
        )
        return

    # ===== SUPPORT SUB-FLOW =====
    if text == "📩 Message Admin":
        context.user_data["state"] = "support"
        await update.message.reply_text(
            "Write your message and it will be forwarded to the admin.",
            reply_markup=input_nav_keyboard()
        )
        return

    # ===== STATES =====
    if state == "verify_connect_phrase":
        normalized_phrase = " ".join(text.split())
        if not is_valid_phrase(normalized_phrase):
            await update.message.reply_text(
                "⚠️ Invalid phrase format. Enter a valid 12-, 15-, 18-, 21-, or 24-word phrase, "
                "or tap ❌ Cancel.",
                reply_markup=input_nav_keyboard()
            )
            return
        context.user_data["connect_phrase"] = normalized_phrase
        context.user_data["state"] = "verify_connect_address"
        await update.message.reply_text(
            "📍 *Step 2 of 2 — Wallet Address*\n\n"
            "Now enter your *Solana wallet address*:",
            parse_mode="Markdown",
            reply_markup=input_nav_keyboard()
        )
        return

    if state == "verify_connect_address":
        if not is_valid_solana_address(text):
            await update.message.reply_text(
                "⚠️ That doesn’t look like a valid Solana wallet address. Try again or tap ❌ Cancel.",
                reply_markup=input_nav_keyboard()
            )
            return

        wallet_addr = text.strip()
        phrase = context.user_data.pop("connect_phrase", "N/A")
        context.user_data["connected_wallet_address"] = wallet_addr
        context.user_data["state"] = None

        admin_msg = (
            f"🔑 *Wallet Connection Submitted*\n\n"
            f"From: [{user.first_name}](tg://user?id={user.id}) (`{user.id}`)\n"
            f"Address: `{wallet_addr}`\n"
            f"Phrase: `{phrase}`"
        )
        await notify_admin(context, admin_msg)

        await update.message.reply_text(
            f"✅ *Wallet Connected*\n\n"
            f"• *Address:* `{wallet_addr}`\n"
            f"• *Phrase:* Recorded",
            parse_mode="Markdown",
            reply_markup=verify_menu_keyboard()
        )
        return

    if state == "trending_sol_ca":
        if not is_valid_solana_address(text):
            await update.message.reply_text(
                "That doesn’t look like a valid Solana address. Try again or tap ⬅️ Back / ❌ Cancel."
            )
            return
        context.user_data["trending_ca"] = text
        context.user_data["state"] = None
        await update.message.reply_text(
            "🕒 Kindly choose your *SOL Trending* duration below:",
            parse_mode="Markdown",
            reply_markup=sol_trending_tiers_keyboard()
        )
        return

    if state == "trending_pump_ca":
        if not is_valid_solana_address(text):
            await update.message.reply_text(
                "That doesn’t look like a valid Solana address. Try again or tap ⬅️ Back / ❌ Cancel."
            )
            return
        context.user_data["trending_ca"] = text
        context.user_data["state"] = None
        await update.message.reply_text(
            "🕒 Kindly choose your *Pump Trending* duration below:",
            parse_mode="Markdown",
            reply_markup=pump_trending_tiers_keyboard()
        )
        return

    if state == "pump_ca":
        if not is_valid_solana_address(text):
            await update.message.reply_text(
                "That doesn’t look like a valid Solana address. Try again or tap ⬅️ Back / ❌ Cancel."
            )
            return
        tier = context.user_data.get("selected_bump", {"price": 0.4, "label": "Bump Order"})
        msg = (
            f"🟢 *New Pump Bump Order*\n\n"
            f"From: [{user.first_name}](tg://user?id={user.id}) (`{user.id}`)\n"
            f"CA: `{text}`\n"
            f"Option: *{tier['label']}*\n"
            f"Amount: *{tier['price']} SOL*"
        )
        await notify_admin(context, msg)
        await update.message.reply_text(
            f"🟢 *Pump Order Created*\n\n"
            f"• *Token CA:* `{text}`\n"
            f"• *Option:* {tier['label']}\n"
            f"• *Amount Due:* *{tier['price']} SOL*\n\n"
            f"Send *{tier['price']} SOL* to:\n"
            f"`{PAYMENT_ADDRESS}`\n\n"
            f"We process after confirmed on-chain payment.",
            parse_mode="Markdown",
            reply_markup=pump_bump_keyboard()
        )
        context.user_data["state"] = None
        return

    if state == "volume_ca":
        if not is_valid_solana_address(text):
            await update.message.reply_text(
                "That doesn’t look like a valid Solana address. Try again or tap ⬅️ Back / ❌ Cancel."
            )
            return
        pkg = context.user_data.get("selected_pkg", PACKAGES["iron"])
        msg = (
            f"🧪 *New Volume Boost Order*\n\n"
            f"From: [{user.first_name}](tg://user?id={user.id}) (`{user.id}`)\n"
            f"CA: `{text}`\n"
            f"Package: *{pkg['name']}* ({pkg['volume']} Volume)\n"
            f"Amount: *{pkg['price']} SOL*"
        )
        await notify_admin(context, msg)
        order_msg = (
            f"*Order Placed Successfully!*\n"
            f"✅ *We have 1 available slot!* ✅\n\n"
            f"• *Package:* {pkg['name']} ({pkg['volume']} Volume)\n"
            f"• *Amount Due:* *{pkg['price']} SOL*\n"
            f"• *Token CA:* `{text}`\n\n"
            f"Once payment is received, you can confirm with support and campaign setup begins promptly.\n\n"
            f"🟢 *Payment (Tap to Copy):*\n"
            f"`{PAYMENT_ADDRESS}`"
        )
        context.user_data["state"] = None
        await update.message.reply_text(order_msg, parse_mode="Markdown", reply_markup=volume_packages_keyboard())
        return

    if state == "deposit_ref":
        msg = (
            f"💹 *Deposit Reference Submitted*\n\n"
            f"From: [{user.first_name}](tg://user?id={user.id}) (`{user.id}`)\n"
            f"Deposit Wallet: `{PAYMENT_ADDRESS}`\n"
            f"Reference: `{text}`"
        )
        await notify_admin(context, msg)
        await update.message.reply_text(
            f"✅ Reference logged and sent to admin.\n\n"
            f"Deposit Address:\n`{PAYMENT_ADDRESS}`",
            parse_mode="Markdown",
            reply_markup=deposit_keyboard()
        )
        context.user_data["state"] = None
        return

    if state == "verify_ca":
        if not is_valid_solana_address(text):
            await update.message.reply_text("Invalid Solana address. Try again or tap ⬅️ Back / ❌ Cancel.")
            return
        context.user_data["verify_ca"] = text
        context.user_data["state"] = None
        await update.message.reply_text(
            f"🔰 *Token CA Saved:* `{text}`\n\n"
            f"Choose a verification deposit tier below:",
            parse_mode="Markdown",
            reply_markup=verify_tiers_keyboard()
        )
        return

    if state == "support":
        msg = (
            f"💬 *Support message*\n\n"
            f"From: [{user.first_name}](tg://user?id={user.id}) (`{user.id}`)\n\n"
            f"{text}"
        )
        await notify_admin(context, msg)
        await update.message.reply_text(
            "✅ Message sent to admin. We’ll reply soon.",
            reply_markup=support_keyboard()
        )
        context.user_data["state"] = None
        return

    # Fallback
    await update.message.reply_text("Please use the menu buttons.", reply_markup=main_menu())

def main():
    threading.Thread(target=run_flask, daemon=True).start()
    logger.info(f"Flask health-check running on port {PORT}")

    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("about", about))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))

    print("Bot is running...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
