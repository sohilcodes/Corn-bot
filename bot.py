import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
import json
import os
import segno
import threading
from flask import Flask
import time

# ================== 🌐 RENDER PORT FIX (VERY IMPORTANT) ==================
app = Flask(__name__)

@app.route('/')
def home():
    return "Funnel Bot Running 24/7!"

def run_web():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)

threading.Thread(target=run_web, daemon=True).start()

# ================== 🔑 SETTINGS ==================
BOT_TOKEN = os.getenv("BOT_TOKEN") or "PUT_YOUR_BOT_TOKEN_HERE"
ADMIN_IDS = [6411315434, 7565335801]

bot = telebot.TeleBot(BOT_TOKEN, parse_mode="HTML")

USERS_FILE = "users.json"
CONFIG_FILE = "config.json"
PENDING_FILE = "pending.json"
ADMIN_STATE = {}

# ================== ⚙️ DEFAULT CONFIG ==================
DEFAULT_CONFIG = {
    "start_channel": "@yourchannel",
    "start_post_id": 1,
    "start_caption": "<b>Welcome to Premium Access Bot</b>",
    "upi_id": "upi@id",
    "demo_link": "https://t.me/",
    "howto_link": "https://t.me/",
    "private_message": "🎉 Payment Approved! Here is your Premium Access Link.",
    "price_main": 99,
    "price_offer": 59
}

# ================== 🛠 FILE SAFETY ==================
def ensure_files():
    if not os.path.exists(USERS_FILE):
        json.dump([], open(USERS_FILE, "w"), indent=4)

    if not os.path.exists(PENDING_FILE):
        json.dump({}, open(PENDING_FILE, "w"), indent=4)

    if not os.path.exists(CONFIG_FILE):
        json.dump(DEFAULT_CONFIG, open(CONFIG_FILE, "w"), indent=4)

ensure_files()

# ================== LOAD/SAVE ==================
def load_users():
    try:
        return json.load(open(USERS_FILE))
    except:
        return []

def save_users(data):
    json.dump(data, open(USERS_FILE, "w"), indent=4)

def load_pending():
    try:
        return json.load(open(PENDING_FILE))
    except:
        return {}

def save_pending(data):
    json.dump(data, open(PENDING_FILE, "w"), indent=4)

def load_config():
    try:
        return json.load(open(CONFIG_FILE))
    except:
        return DEFAULT_CONFIG

def save_config(cfg):
    json.dump(cfg, open(CONFIG_FILE, "w"), indent=4)

# ================== USER REGISTER ==================
def register_user(user):
    users = load_users()
    if user.id not in users:
        users.append(user.id)
        save_users(users)
        for admin in ADMIN_IDS:
            try:
                bot.send_message(
                    admin,
                    f"🆕 New User\n👤 {user.first_name}\n🆔 {user.id}\n📊 Total: {len(users)}"
                )
            except:
                pass

# ================== START ==================
@bot.message_handler(commands=['start'])
def start(m):
    cfg = load_config()
    register_user(m.from_user)

    kb = InlineKeyboardMarkup(row_width=1)
    kb.add(InlineKeyboardButton("💎 Get Premium", callback_data="buy"))
    kb.add(InlineKeyboardButton("🎥 Premium Demo", url=cfg["demo_link"]))
    kb.add(InlineKeyboardButton("📘 How to Get Premium", url=cfg["howto_link"]))

    try:
        bot.copy_message(
            m.chat.id,
            cfg["start_channel"],
            cfg["start_post_id"],
            caption=cfg["start_caption"],
            reply_markup=kb
        )
    except:
        bot.send_message(m.chat.id, cfg["start_caption"], reply_markup=kb)

# ================== QR GENERATOR ==================
def make_qr(upi, amt, uid):
    link = f"upi://pay?pa={upi}&pn=VIP&am={amt}&cu=INR"
    file = f"qr_{uid}.png"
    segno.make(link).save(file, scale=6)
    return file

# ================== BUY ==================
@bot.callback_query_handler(func=lambda c: c.data == "buy")
def buy(c):
    cfg = load_config()
    qr = make_qr(cfg["upi_id"], cfg["price_main"], c.from_user.id)

    kb = InlineKeyboardMarkup(row_width=1)
    kb.add(InlineKeyboardButton("📸 I HAVE PAID", callback_data="ss"))
    kb.add(InlineKeyboardButton("❌ Cancel", callback_data="cancel"))

    bot.send_photo(
        c.message.chat.id,
        open(qr, "rb"),
        caption=f"💎 Price: ₹{cfg['price_main']}\nUPI: {cfg['upi_id']}",
        reply_markup=kb
    )

# ================== SCREENSHOT ==================
@bot.callback_query_handler(func=lambda c: c.data == "ss")
def ask_ss(c):
    p = load_pending()
    p[str(c.from_user.id)] = True
    save_pending(p)
    bot.send_message(c.message.chat.id, "Send payment screenshot.")

@bot.message_handler(content_types=['photo'])
def ss(m):
    p = load_pending()
    uid = str(m.from_user.id)
    if uid not in p:
        return

    kb = InlineKeyboardMarkup()
    kb.add(
        InlineKeyboardButton("✅ APPROVE", callback_data=f"ap_{uid}"),
        InlineKeyboardButton("❌ REJECT", callback_data=f"rj_{uid}")
    )

    for admin in ADMIN_IDS:
        bot.send_photo(admin, m.photo[-1].file_id, caption=f"Payment SS\nUser: {uid}", reply_markup=kb)

    bot.send_message(m.chat.id, "Waiting for admin approval...")

# ================== ADMIN APPROVE/REJECT ==================
@bot.callback_query_handler(func=lambda c: c.data.startswith("ap_") or c.data.startswith("rj_"))
def decision(c):
    if c.from_user.id not in ADMIN_IDS:
        return
    uid = c.data.split("_")[1]
    cfg = load_config()
    p = load_pending()

    if uid in p:
        if c.data.startswith("ap_"):
            bot.send_message(int(uid), cfg["private_message"])
        else:
            bot.send_message(int(uid), "Payment Rejected.")
        del p[uid]
        save_pending(p)

# ================== ADMIN PANEL ==================
@bot.message_handler(commands=['admin'])
def admin(m):
    if m.from_user.id not in ADMIN_IDS:
        return

    kb = InlineKeyboardMarkup(row_width=2)
    kb.add(
        InlineKeyboardButton("📢 Broadcast", callback_data="admin_broadcast"),
        InlineKeyboardButton("💳 Set UPI", callback_data="admin_upi")
    )
    bot.send_message(m.chat.id, "👑 ADMIN PANEL", reply_markup=kb)

@bot.callback_query_handler(func=lambda c: c.data.startswith("admin_"))
def admin_actions(c):
    if c.from_user.id not in ADMIN_IDS:
        return
    ADMIN_STATE[c.from_user.id] = c.data
    bot.send_message(c.message.chat.id, "Send new value:")

@bot.message_handler(func=lambda m: m.from_user.id in ADMIN_STATE)
def admin_input(m):
    state = ADMIN_STATE[m.from_user.id]
    cfg = load_config()

    if state == "admin_upi":
        cfg["upi_id"] = m.text

    elif state == "admin_broadcast":
        users = load_users()
        sent = 0
        for u in users:
            try:
                bot.send_message(u, m.text)
                sent += 1
            except:
                pass
        bot.send_message(m.chat.id, f"Broadcast sent to {sent} users")
        del ADMIN_STATE[m.from_user.id]
        return

    save_config(cfg)
    del ADMIN_STATE[m.from_user.id]
    bot.send_message(m.chat.id, "Updated Successfully ✅")

# ================== STABLE POLLING (NO CRASH LOOP) ==================
print("🔥 RENDER FUNNEL BOT RUNNING 24/7...")

while True:
    try:
        bot.remove_webhook()
        bot.infinity_polling(skip_pending=True, none_stop=True)
    except Exception as e:
        print("Error:", e)
        time.sleep(5)
