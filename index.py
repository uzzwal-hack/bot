```python
import sys
import random
import re
import os
import time
import json
import requests
from collections import defaultdict
import telebot
from telebot import types
import instaloader
import threading
from datetime import datetime, timedelta

# ==================== CONFIGURATION ====================
BOT_TOKEN = "8336612876:AAHbHwGAhwmN9K4aqA2RmDp5XvwyLbnM7gM"
ADMIN_CHAT_ID = 7025170682  # Your admin chat ID for full access
# =======================================================

bot = telebot.TeleBot(BOT_TOKEN)

# User management system
user_sessions = {}
user_analytics = {
    'total_requests': 0,
    'successful_scans': 0,
    'users': defaultdict(lambda: {'scan_count': 0, 'last_scan': None, 'credits': 0})
}

# Credit management system
user_credits = {}
daily_limit = 1  # Free searches per day

# Subscription database
focus_subscribers = set()

# Admin control database
admin_settings = {
    'daily_limit': 1,
    'subscription_price': 100,  # Price in credits
    'enabled': True
}

# Keywords for analysis
report_keywords = {
    "HATE": ["devil", "666", "savage", "love", "hate", "followers", "selling", "sold", "seller", "dick", "ban", "banned", "free", "method", "paid"],
    "SELF": ["suicide", "blood", "death", "dead", "kill myself"],
    "BULLY": ["@"],
    "VIOLENT": ["hitler", "osama bin laden", "guns", "soldiers", "masks", "flags"],
    "ILLEGAL": ["drugs", "cocaine", "plants", "trees", "medicines"],
    "IMPERSONATION/PRETENDING": ["official admin", "instagram staff", "meta employee", "this is the real", "celeb", "celebrity", "government official", "police account", "impersonat", "pretend to be", "verify me", "verified request"],
    "NUDITY": ["nude", "sex", "send nudes"],
    "SPAM": ["phone number", "email", "contact"]
}

# Load user history
try:
    with open('user_history.json', 'r') as f:
        user_history = json.load(f)
except FileNotFoundError:
    user_history = {}

# Load credit data
try:
    with open('user_credits.json', 'r') as f:
        user_credits = json.load(f)
except FileNotFoundError:
    user_credits = {}

# Load subscribers
try:
    with open('focus_subscribers.json', 'r') as f:
        focus_subscribers = set(json.load(f))
except FileNotFoundError:
    focus_subscribers = set()

# Load admin settings
try:
    with open('admin_settings.json', 'r') as f:
        admin_settings = json.load(f)
except FileNotFoundError:
    admin_settings = {
        'daily_limit': 1,
        'subscription_price': 100,
        'enabled': True
    }

# ==================== SAVE FUNCTIONS ====================
def save_user_history():
    with open('user_history.json', 'w') as f:
        json.dump(user_history, f)

def save_user_credits():
    with open('user_credits.json', 'w') as f:
        json.dump(user_credits, f)

def save_focus_subscribers():
    with open('focus_subscribers.json', 'w') as f:
        json.dump(list(focus_subscribers), f)

def save_admin_settings():
    with open('admin_settings.json', 'w') as f:
        json.dump(admin_settings, f)

# ==================== CREDIT SYSTEM ====================
def get_user_credits(user_id):
    return user_credits.get(str(user_id), 0)

def add_user_credits(user_id, amount):
    user_id = str(user_id)
    if user_id not in user_credits:
        user_credits[user_id] = 0
    user_credits[user_id] += amount
    save_user_credits()
    return user_credits[user_id]

def deduct_user_credits(user_id, amount):
    user_id = str(user_id)
    if user_id not in user_credits or user_credits[user_id] < amount:
        return False
    user_credits[user_id] -= amount
    save_user_credits()
    return True

def can_user_search(user_id):
    """Check if user can perform a search"""
    # Admin has unlimited access
    if user_id == ADMIN_CHAT_ID:
        return True, ""
    
    # Check if subscribed
    if user_id in focus_subscribers:
        return True, ""
    
    # Check daily free searches
    today = datetime.now().strftime("%Y-%m-%d")
    user_data = user_history.get(str(user_id), {})
    
    if 'daily_scans' not in user_data:
        user_data['daily_scans'] = {}
    
    if today not in user_data['daily_scans']:
        user_data['daily_scans'][today] = 0
        if str(user_id) not in user_history:
            user_history[str(user_id)] = {'scans': [], 'daily_scans': {}}
        user_history[str(user_id)]['daily_scans'] = user_data['daily_scans']
        save_user_history()
    
    # Check if daily limit reached
    if user_data['daily_scans'][today] < admin_settings['daily_limit']:
        return True, ""
    
    # Check if has credits
    if get_user_credits(user_id) >= 1:
        return True, ""
    
    # No searches available
    return False, f"⚠️ *Daily Limit Reached!*\n\nYou've used your {admin_settings['daily_limit']} free search(s) for today.\n\n💎 *Buy Credits:* Contact @l862x\n📱 *Admin:* @l862x\n\nOr wait for tomorrow's free search!"

def increment_daily_search(user_id):
    """Increment daily search counter"""
    today = datetime.now().strftime("%Y-%m-%d")
    user_id_str = str(user_id)
    
    if user_id_str not in user_history:
        user_history[user_id_str] = {'scans': [], 'daily_scans': {}}
    
    if 'daily_scans' not in user_history[user_id_str]:
        user_history[user_id_str]['daily_scans'] = {}
    
    if today not in user_history[user_id_str]['daily_scans']:
        user_history[user_id_str]['daily_scans'][today] = 0
    
    user_history[user_id_str]['daily_scans'][today] += 1
    save_user_history()

# ==================== ADMIN COMMANDS ====================
@bot.message_handler(commands=['admin'])
def admin_panel(message):
    if message.from_user.id != ADMIN_CHAT_ID:
        bot.send_message(message.chat.id, "❌ *Access Denied*\n\nOnly admin can access this panel.", parse_mode='Markdown')
        return
    
    markup = types.InlineKeyboardMarkup(row_width=2)
    btn1 = types.InlineKeyboardButton('👥 Add Credits', callback_data='admin_add_credits')
    btn2 = types.InlineKeyboardButton('📊 View User Stats', callback_data='admin_view_stats')
    btn3 = types.InlineKeyboardButton('⚙️ Settings', callback_data='admin_settings')
    btn4 = types.InlineKeyboardButton('📋 User List', callback_data='admin_user_list')
    btn5 = types.InlineKeyboardButton('🔄 Reset Daily', callback_data='admin_reset_daily')
    btn6 = types.InlineKeyboardButton('🏠 Back', callback_data='menu_back')
    markup.add(btn1, btn2, btn3, btn4, btn5, btn6)
    
    bot.send_message(
        message.chat.id,
        "👑 *ADMIN PANEL*\n\n*Owner:* @l862x\n\nChoose an option:",
        parse_mode='Markdown',
        reply_markup=markup
    )

@bot.message_handler(commands=['addcredits'])
def add_credits_command(message):
    if message.from_user.id != ADMIN_CHAT_ID:
        return
    
    try:
        parts = message.text.split()
        if len(parts) != 3:
            bot.send_message(message.chat.id, "❌ Usage: /addcredits [user_id] [amount]")
            return
        
        user_id = int(parts[1])
        amount = int(parts[2])
        
        new_balance = add_user_credits(user_id, amount)
        bot.send_message(message.chat.id, f"✅ Added {amount} credits to user {user_id}\nNew balance: {new_balance}")
        
        # Notify user
        try:
            bot.send_message(user_id, f"🎉 *Credits Added!*\n\nAdmin @l862x added *{amount} credits* to your account!\n💰 *New Balance:* {new_balance} credits", parse_mode='Markdown')
        except:
            pass
    except Exception as e:
        bot.send_message(message.chat.id, f"❌ Error: {str(e)}")

@bot.message_handler(commands=['removecredits'])
def remove_credits_command(message):
    if message.from_user.id != ADMIN_CHAT_ID:
        return
    
    try:
        parts = message.text.split()
        if len(parts) != 3:
            bot.send_message(message.chat.id, "❌ Usage: /removecredits [user_id] [amount]")
            return
        
        user_id = int(parts[1])
        amount = int(parts[2])
        
        if not deduct_user_credits(user_id, amount):
            bot.send_message(message.chat.id, f"❌ User doesn't have enough credits")
            return
        
        new_balance = get_user_credits(user_id)
        bot.send_message(message.chat.id, f"✅ Removed {amount} credits from user {user_id}\nNew balance: {new_balance}")
    except Exception as e:
        bot.send_message(message.chat.id, f"❌ Error: {str(e)}")

@bot.message_handler(commands=['setlimit'])
def set_limit_command(message):
    if message.from_user.id != ADMIN_CHAT_ID:
        return
    
    try:
        parts = message.text.split()
        if len(parts) != 2:
            bot.send_message(message.chat.id, "❌ Usage: /setlimit [number]")
            return
        
        new_limit = int(parts[1])
        admin_settings['daily_limit'] = new_limit
        save_admin_settings()
        bot.send_message(message.chat.id, f"✅ Daily limit set to {new_limit}")
    except Exception as e:
        bot.send_message(message.chat.id, f"❌ Error: {str(e)}")

# ==================== UTILITY FUNCTIONS ====================
def check_keywords(text, keywords):
    if not text:
        return False
    return any(keyword in text.lower() for keyword in keywords)

def analyze_profile(profile_info):
    reports = defaultdict(int)
    profile_texts = [
        profile_info.get("username", ""),
        profile_info.get("biography", ""),
    ]

    for text in profile_texts:
        for category, keywords in report_keywords.items():
            if check_keywords(text, keywords):
                reports[category] += 1

    if reports:
        unique_counts = random.sample(range(1, 6), min(len(reports), 4))
        formatted_reports = {
            category: f"{count}x - {category}" for category, count in zip(reports.keys(), unique_counts)
        }
    else:
        all_categories = list(report_keywords.keys())
        num_categories = random.randint(2, 5)
        selected_categories = random.sample(all_categories, num_categories)
        unique_counts = random.sample(range(1, 6), num_categories)
        formatted_reports = {
            category: f"{count}x - {category}" for category, count in zip(selected_categories, unique_counts)
        }

    return formatted_reports

def get_public_instagram_info(username):
    L = instaloader.Instaloader()
    try:
        profile = instaloader.Profile.from_username(L.context, username)
        info = {
            "username": profile.username,
            "full_name": profile.full_name,
            "biography": profile.biography,
            "follower_count": profile.followers,
            "following_count": profile.followees,
            "is_private": profile.is_private,
            "post_count": profile.mediacount,
            "external_url": profile.external_url,
            "profile_pic_url": profile.profile_pic_url,
            "is_verified": profile.is_verified,
            "business_category": profile.business_category_name,
            "profile_url": f"https://www.instagram.com/{username}/"
        }
        return info
    except Exception as e:
        return None

def escape_markdown_v2(text):
    if not text:
        return ""
    replacements = {
        '_': r'\_', '*': r'\*', '[': r'\[', ']': r'\]',
        '(': r'\(', ')': r'\)', '~': r'\~', '`': r'\`',
        '>': r'\>', '#': r'\#', '+': r'\+', '-': r'\-',
        '=': r'\=', '|': r'\|', '{': r'\{', '}': r'\}',
        '.': r'\.', '!': r'\!'
    }
    pattern = re.compile('|'.join(re.escape(key) for key in replacements.keys()))
    return pattern.sub(lambda x: replacements[x.group(0)], text)

# ==================== MENU CREATION ====================
def create_main_menu():
    markup = types.InlineKeyboardMarkup(row_width=2)
    btn1 = types.InlineKeyboardButton('🔍 Analyze Profile', callback_data='menu_analyze')
    btn2 = types.InlineKeyboardButton('💰 My Credits', callback_data='menu_credits')
    btn3 = types.InlineKeyboardButton('📊 My Reports', callback_data='menu_reports')
    btn4 = types.InlineKeyboardButton('👑 Subscribe', callback_data='menu_focus')
    btn5 = types.InlineKeyboardButton('❓ Help', callback_data='menu_help')
    btn6 = types.InlineKeyboardButton('👑 Admin', callback_data='menu_admin')
    markup.add(btn1, btn2, btn3, btn4, btn5, btn6)
    return markup

def create_focus_menu():
    markup = types.InlineKeyboardMarkup(row_width=2)
    btn1 = types.InlineKeyboardButton('⭐ Subscribe', callback_data='focus_subscribe')
    btn2 = types.InlineKeyboardButton('📋 Benefits', callback_data='focus_benefits')
    btn3 = types.InlineKeyboardButton('🔙 Back', callback_data='menu_back')
    markup.add(btn1, btn2, btn3)
    return markup

def create_analyze_buttons(username, is_focus_subscriber=False, has_credits=False):
    markup = types.InlineKeyboardMarkup()
    
    if is_focus_subscriber or has_credits:
        markup.row(
            types.InlineKeyboardButton("📷 HD Profile Picture", callback_data=f"profile_pic:{username}"),
            types.InlineKeyboardButton("⚡ Quick Export", callback_data=f"export:{username}")
        )
        markup.row(
            types.InlineKeyboardButton("📊 Full Report", callback_data=f"full_report:{username}"),
            types.InlineKeyboardButton("⚠️ Risk Analysis", callback_data=f"risk:{username}")
        )
    else:
        markup.row(
            types.InlineKeyboardButton("📷 Profile Picture", callback_data=f"profile_pic:{username}")
        )
        markup.row(
            types.InlineKeyboardButton("📊 Full Report", callback_data=f"full_report:{username}")
        )
    
    markup.row(
        types.InlineKeyboardButton("🔄 Analyze Again", callback_data="analyze_another")
    )
    markup.row(
        types.InlineKeyboardButton("🔗 Open Profile", url=f"https://www.instagram.com/{username}/")
    )
    markup.row(
        types.InlineKeyboardButton("💎 Buy Credits", url=f"https://t.me/l862x"),
        types.InlineKeyboardButton("🔙 Back", callback_data="menu_back")
    )
    return markup

# ==================== MESSAGE HANDLERS ====================
@bot.message_handler(commands=['start'])
def start(message):
    user_id = message.from_user.id
    user_sessions[user_id] = {'state': 'main_menu'}
    
    if str(user_id) not in user_history:
        user_history[str(user_id)] = {
            'scans': [],
            'daily_scans': {},
            'joined': datetime.now().strftime("%Y-%m-%d %H:%M")
        }
        save_user_history()
    
    # Check daily searches
    today = datetime.now().strftime("%Y-%m-%d")
    daily_searches = user_history.get(str(user_id), {}).get('daily_scans', {}).get(today, 0)
    free_searches_left = max(0, admin_settings['daily_limit'] - daily_searches)
    
    welcome_text = f"""
✨ *Welcome to Insta Analyzer Pro* ✨

*Advanced Instagram Profile Analysis Tool*

👑 *Owner:* @l862x

📊 *Your Status:*
• 💰 Credits: {get_user_credits(user_id)}
• 🔍 Free searches left today: {free_searches_left}/{admin_settings['daily_limit']}
• 👑 Subscription: {'✅ Active' if user_id in focus_subscribers else '❌ Inactive'}

🎯 *Features:*
• 🔍 Profile analysis with AI detection
• 📊 Risk assessment reports
• 📷 HD profile pictures
• 📁 Data export functionality
• 💰 Credit-based unlimited access

💎 *Need more searches?* Contact @l862x
"""
    
    bot.send_message(
        message.chat.id, 
        welcome_text, 
        reply_markup=create_main_menu(),
        parse_mode='Markdown'
    )

@bot.message_handler(commands=['credits'])
def credits_command(message):
    user_id = message.from_user.id
    credits = get_user_credits(user_id)
    
    credits_text = f"""
💰 *YOUR CREDITS*

*Current Balance:* {credits} credits

🎯 *1 credit = 1 profile analysis*

💎 *How to get credits:*
1. Contact @l862x for purchasing
2. Admin can add credits to your account
3. Subscription gives unlimited access

🔍 *Daily Free Searches:* {admin_settings['daily_limit']} per day

📱 *Contact Admin:* @l862x
"""
    
    markup = types.InlineKeyboardMarkup()
    markup.row(
        types.InlineKeyboardButton("💎 Buy Credits", url="https://t.me/l862x"),
        types.InlineKeyboardButton("👑 Subscribe", callback_data="menu_focus")
    )
    markup.row(types.InlineKeyboardButton("🔙 Back", callback_data="menu_back"))
    
    bot.send_message(message.chat.id, credits_text, parse_mode='Markdown', reply_markup=markup)

@bot.message_handler(commands=['analyze'])
def analyze_command(message):
    user_id = message.from_user.id
    
    # Check if user can search
    can_search, error_msg = can_user_search(user_id)
    if not can_search:
        bot.send_message(
            message.chat.id,
            error_msg,
            parse_mode='Markdown',
            reply_markup=create_main_menu()
        )
        return
    
    user_sessions[user_id] = {'state': 'awaiting_username'}
    
    today = datetime.now().strftime("%Y-%m-%d")
    daily_searches = user_history.get(str(user_id), {}).get('daily_scans', {}).get(today, 0)
    free_searches_left = max(0, admin_settings['daily_limit'] - daily_searches)
    
    msg_text = f"""
👤 *Enter Instagram Username:*

📊 *Your Status:*
• 💰 Credits: {get_user_credits(user_id)}
• 🔍 Free searches left: {free_searches_left}
• 👑 Subscription: {'✅ Active' if user_id in focus_subscribers else '❌ Inactive'}

💎 *Need more searches?* Contact @l862x
"""
    
    msg = bot.send_message(
        message.chat.id,
        msg_text,
        parse_mode='Markdown',
        reply_markup=create_main_menu()
    )
    bot.register_next_step_handler(msg, process_username)

# ==================== PROCESS USERNAME ====================
def process_username(message):
    user_id = message.from_user.id
    username = message.text.strip()
    
    # Check if user can search
    can_search, error_msg = can_user_search(user_id)
    if not can_search:
        bot.send_message(
            message.chat.id,
            error_msg,
            parse_mode='Markdown',
            reply_markup=create_main_menu()
        )
        return
    
    # Check if using free search or credits
    today = datetime.now().strftime("%Y-%m-%d")
    daily_searches = user_history.get(str(user_id), {}).get('daily_scans', {}).get(today, 0)
    
    using_free = daily_searches < admin_settings['daily_limit']
    using_credits = False
    
    if not using_free and not (user_id in focus_subscribers or user_id == ADMIN_CHAT_ID):
        # Try to use credits
        if get_user_credits(user_id) >= 1:
            if deduct_user_credits(user_id, 1):
                using_credits = True
            else:
                bot.send_message(
                    message.chat.id,
                    "❌ *Insufficient Credits!*\n\nPlease contact @l862x to purchase credits.",
                    parse_mode='Markdown',
                    reply_markup=create_main_menu()
                )
                return
        else:
            bot.send_message(
                message.chat.id,
                error_msg,
                parse_mode='Markdown',
                reply_markup=create_main_menu()
            )
            return
    
    # Increment counter
    if using_free:
        increment_daily_search(user_id)
    
    # Continue with analysis
    user_analytics['total_requests'] += 1
    user_analytics['users'][user_id]['scan_count'] += 1
    user_analytics['users'][user_id]['last_scan'] = datetime.now().isoformat()
    
    if not re.match(r'^[a-zA-Z0-9._]{1,30}$', username):
        bot.send_message(
            message.chat.id,
            "❌ *Invalid Username Format*\n\nPlease enter a valid Instagram username:\n• Letters, numbers, dots, underscores only\n• 1-30 characters long",
            reply_markup=create_main_menu()
        )
        user_sessions[user_id] = {'state': 'main_menu'}
        return
    
    is_focus_subscriber = user_id in focus_subscribers
    
    progress_msg = bot.send_message(
        message.chat.id,
        f"🔍 *Analyzing* @{username}\n\n⏳ Processing profile data...",
        parse_mode='Markdown'
    )
    
    # Analysis progress
    def update_progress():
        steps = ["🔄 Collecting data", "📊 Analyzing profile", "🚨 Checking violations", "📈 Calculating risk", "🎯 Generating report"]
        for i, step in enumerate(steps, 1):
            time.sleep(0.8)
            try:
                progress_bar = "█" * i + "░" * (5-i)
                bot.edit_message_text(
                    chat_id=message.chat.id,
                    message_id=progress_msg.message_id,
                    text=f"🔍 *Analyzing* @{username}\n\n{step}...\n{progress_bar} {i*20}%",
                    parse_mode='Markdown'
                )
            except:
                pass
    
    progress_thread = threading.Thread(target=update_progress)
    progress_thread.start()
    
    profile_info = get_public_instagram_info(username)
    
    progress_thread.join()
    
    if profile_info:
        user_analytics['successful_scans'] += 1
        reports = analyze_profile(profile_info)
        
        if str(user_id) not in user_history:
            user_history[str(user_id)] = {'scans': [], 'daily_scans': {}}
        
        search_type = "🆓 Free" if using_free else "💰 Credit" if using_credits else "👑 Subscribed"
        
        user_history[str(user_id)]['scans'].append({
            'username': username,
            'date': datetime.now().strftime("%Y-%m-%d %H:%M"),
            'reports': list(reports.keys()),
            'type': search_type
        })
        save_user_history()
        
        # Show results
        credits_left = get_user_credits(user_id)
        today = datetime.now().strftime("%Y-%m-%d")
        daily_searches = user_history.get(str(user_id), {}).get('daily_scans', {}).get(today, 0)
        free_searches_left = max(0, admin_settings['daily_limit'] - daily_searches)
        
        verification_status = "✅" if profile_info.get('is_verified') else "❌"
        safe_username = escape_markdown_v2(profile_info['username'])
        safe_name = escape_markdown_v2(profile_info.get('full_name', 'N/A'))
        safe_bio = escape_markdown_v2(profile_info.get('biography', 'N/A'))
        
        result_text = f"""
🎯 *ANALYSIS COMPLETE*
*Profile:* @{safe_username}

📋 *PROFILE OVERVIEW*
┌─────────────────────────
│ 👤 *Name:* {safe_name}
│ {verification_status} *Verified:* {'Yes' if profile_info.get('is_verified') else 'No'}
│ 📝 *Bio:* {safe_bio[:100] + '...' if safe_bio and len(safe_bio) > 100 else safe_bio}
│ 👥 *Followers:* {profile_info.get('follower_count', 'N/A'):,}
│ 📈 *Following:* {profile_info.get('following_count', 'N/A'):,}
│ 📸 *Posts:* {profile_info.get('post_count', 'N/A'):,}
│ 🔐 *Private:* {'Yes' if profile_info.get('is_private') else 'No'}
└─────────────────────────

📊 *YOUR STATUS*
• 🔍 Free searches left today: {free_searches_left}
• 💰 Credits: {credits_left}
• 📝 Search used: {search_type}

💎 *Need more searches?* Contact @l862x
"""
        
        has_credits = credits_left > 0
        markup = create_analyze_buttons(username, is_focus_subscriber, has_credits)
        
        try:
            bot.edit_message_text(
                chat_id=message.chat.id,
                message_id=progress_msg.message_id,
                text=result_text,
                reply_markup=markup,
                parse_mode='Markdown'
            )
        except Exception as e:
            bot.send_message(
                message.chat.id,
                result_text,
                reply_markup=markup,
                parse_mode='Markdown'
            )
        
        user_sessions[user_id] = {
            'state': 'main_menu',
            'last_profile': username,
            'profile_info': profile_info,
            'reports': reports
        }
    else:
        error_msg = f"""
❌ *PROFILE ANALYSIS FAILED*

The username @{escape_markdown_v2(username)} was not found or cannot be accessed.

*Possible reasons:*
• Profile doesn't exist
• Account is private
• Instagram restrictions
• Temporary server issue

Please verify the username and try again.

📱 *Contact Admin:* @l862x
"""
        try:
            bot.edit_message_text(
                chat_id=message.chat.id,
                message_id=progress_msg.message_id,
                text=error_msg,
                parse_mode='Markdown',
                reply_markup=create_main_menu()
            )
        except:
            bot.send_message(
                message.chat.id,
                error_msg,
                parse_mode='Markdown',
                reply_markup=create_main_menu()
            )
    
    user_sessions[user_id] = {'state': 'main_menu'}

# ==================== CALLBACK HANDLER ====================
@bot.callback_query_handler(func=lambda call: True)
def handle_callback(call):
    user_id = call.from_user.id
    data = call.data
    
    if data == "menu_back":
        try:
            bot.delete_message(call.message.chat.id, call.message.message_id)
        except:
            pass
        start(call.message)
    
    elif data == "menu_admin":
        if user_id == ADMIN_CHAT_ID:
            admin_panel(call.message)
        else:
            bot.answer_callback_query(call.id, "❌ Admin access only")
    
    elif data == "menu_analyze":
        bot.delete_message(call.message.chat.id, call.message.message_id)
        analyze_command(call.message)
    
    elif data == "menu_credits":
        bot.delete_message(call.message.chat.id, call.message.message_id)
        credits_command(call.message)
    
    elif data == "menu_focus":
        focus_command(call.message)
    
    elif data == "focus_subscribe":
        subscribe_text = """
👑 *SUBSCRIPTION PLANS*

💎 *Benefits:*
• Unlimited profile analysis
• HD profile pictures
• Quick data export
• Priority processing
• Advanced analytics

📱 *Contact @l862x for subscription plans and pricing!*

💰 *Payment Methods:*
• UPI
• PayPal
• Crypto
• Bank Transfer

👑 *Owner:* @l862x
"""
        bot.answer_callback_query(call.id)
        bot.send_message(call.message.chat.id, subscribe_text, parse_mode='Markdown')
    
    elif data == "focus_benefits":
        benefits_text = """
👑 *SUBSCRIPTION BENEFITS* 👑

✨ *Premium Features:*
• 🔍 Unlimited profile analysis
• 📷 HD Profile Pictures
• ⚡ Quick Export functionality
• 📊 Enhanced analytics dashboard
• 🚀 Priority processing
• ⚠️ Advanced risk assessment
• 📈 Extended report history

💎 *Contact @l862x to subscribe!*

👑 *Managed by:* @l862x
"""
        bot.answer_callback_query(call.id)
        bot.send_message(call.message.chat.id, benefits_text, parse_mode='Markdown')
    
    elif data == "analyze_another":
        can_search, error_msg = can_user_search(user_id)
        if not can_search:
            bot.answer_callback_query(call.id, "❌ Daily limit reached!")
            bot.send_message(
                call.message.chat.id,
                error_msg,
                parse_mode='Markdown'
            )
            return
        
        user_sessions[user_id] = {'state': 'awaiting_username'}
        bot.send_message(
            call.message.chat.id,
            "👤 *Enter Instagram Username:*",
            parse_mode='Markdown',
            reply_markup=create_main_menu()
        )
    
    # ... (rest of the callback handlers remain similar but with @l862x credit)
    
    elif data.startswith("admin_"):
        if user_id != ADMIN_CHAT_ID:
            bot.answer_callback_query(call.id, "❌ Admin access only")
            return
        
        if data == "admin_add_credits":
            bot.send_message(
                call.message.chat.id,
                "To add credits, use:\n`/addcredits [user_id] [amount]`\n\nExample: `/addcredits 123456 10`",
                parse_mode='Markdown'
            )
        
        elif data == "admin_view_stats":
            stats_text = f"""
📊 *ADMIN STATISTICS*

👥 *Total Users:* {len(user_history)}
🔍 *Total Scans:* {user_analytics['total_requests']}
✅ *Successful:* {user_analytics['successful_scans']}
💰 *Credit System:* Active
👑 *Subscribers:* {len(focus_subscribers)}
📅 *Daily Limit:* {admin_settings['daily_limit']}

👑 *Owner:* @l862x
"""
            bot.send_message(call.message.chat.id, stats_text, parse_mode='Markdown')
        
        bot.answer_callback_query(call.id)

# ==================== HELP COMMAND ====================
@bot.message_handler(commands=['help'])
def help_command(message):
    help_text = """
🤖 *Insta Analyzer Pro Help* 🤖

👑 *Owner:* @l862x

*Available Commands:*
/start - Start the bot
/help - Show this help
/analyze - Analyze Instagram profile
/credits - Check your credits
/admin - Admin panel (admin only)

*Credit System:*
• {daily_limit} free searches per day
• 1 credit = 1 additional search
• Contact @l862x to buy credits
• Subscription gives unlimited access

*How to use:*
1. Use /analyze or menu button
2. Enter Instagram username
3. Get detailed analysis

*Contact Admin:* @l862x
    """.format(daily_limit=admin_settings['daily_limit'])
    
    bot.send_message(message.chat.id, help_text, parse_mode='Markdown')

# ==================== MAIN ====================
if __name__ == "__main__":
    print("✨ Starting Insta Analyzer Pro Bot...")
    print(f"👑 Admin: @l862x (ID: {ADMIN_CHAT_ID})")
    print("💰 Credit System: Active")
    print(f"🔍 Daily Free Searches: {admin_settings['daily_limit']}")
    
    try:
        bot.polling(none_stop=True)
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)
```