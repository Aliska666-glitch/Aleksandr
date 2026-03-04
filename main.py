import telebot
import sqlite3
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
import traceback
import os
from openpyxl import Workbook
from dotenv import load_dotenv

load_dotenv()

ADMIN_1 = int(os.getenv("ADMIN_1"))
ADMIN_2 = int(os.getenv("ADMIN_2"))

ADMINS = [ADMIN_1, ADMIN_2]

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ENV_PATH = os.path.join(BASE_DIR, ".env")

load_dotenv(ENV_PATH)

BOT_TOKEN = os.getenv("BOT_TOKEN")


bot = telebot.TeleBot(BOT_TOKEN, threaded=False)

# ---------- БАЗА ДАННЫХ ----------

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "users.db")

conn = sqlite3.connect(DB_PATH, check_same_thread=False)
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    role TEXT,
    nickname TEXT,
    welcome_completed INTEGER DEFAULT 0,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
)
""")
conn.commit()
def save_role(user_id, role):
    cursor.execute(
        "UPDATE users SET role=? WHERE user_id=?",
        (role, user_id)
    )
    conn.commit()
def save_nickname(user_id, nickname):
    cursor.execute(
        "UPDATE users SET nickname=? WHERE user_id=?",
        (nickname, user_id)
    )
    conn.commit()
def user_exists(user_id):
    cursor.execute("SELECT 1 FROM users WHERE user_id=?", (user_id,))
    return cursor.fetchone() is not None

def add_user(user_id):
    cursor.execute(
        "INSERT OR IGNORE INTO users (user_id) VALUES (?)",
        (user_id,)
    )
    conn.commit()

def onboarding_completed(user_id):
    cursor.execute(
        "UPDATE users SET welcome_completed=1 WHERE user_id=?",
        (user_id,)
    )
    conn.commit()

def is_welcome_completed(user_id):
    cursor.execute(
        "SELECT welcome_completed FROM users WHERE user_id=?",
        (user_id,)
    )
    row = cursor.fetchone()
    return row and row[0] == 1


def export_to_excel():
    cursor.execute("""
        SELECT user_id, role, nickname, welcome_completed, created_at
        FROM users
    """)
    rows = cursor.fetchall()

    wb = Workbook()
    ws = wb.active
    ws.title = "Users"

    # Заголовки
    ws.append([
    "ID пользователя",
    "Роль",
    "Никнейм",
    "Прошёл старт",
    "Дата регистрации"
    ])

    # Данные
    for row in rows:
        ws.append(row)

    file_name = "users.xlsx"
    wb.save(file_name)

    return file_name
# ---------- КНОПКИ ----------
def welcome_kb():
    kb = InlineKeyboardMarkup()
    kb.add(InlineKeyboardButton("Продолжить", callback_data="go_role"))
    return kb

def role_kb():
    kb = InlineKeyboardMarkup()
    kb.add(InlineKeyboardButton("Я инвестор — ищу проекты", callback_data="role_investor"))
    kb.add(InlineKeyboardButton("Я брокер / посредник", callback_data="role_broker"))
    kb.add(InlineKeyboardButton("Сделок пока не планирую", callback_data="role_observer"))
    return kb

def nick_kb():
    kb = InlineKeyboardMarkup()
    kb.add(InlineKeyboardButton("Указать ник", callback_data="nick_yes"))
    kb.add(InlineKeyboardButton("Продолжить без указания", callback_data="nick_no"))
    return kb

def main_kb():
    kb = InlineKeyboardMarkup()
    kb.add(InlineKeyboardButton("Перейти в канал и подписаться", url="https://t.me/renta_x"))
    kb.add(InlineKeyboardButton("Быстрый старт для новичков", url="https://t.me/renta_x/164"))
    kb.add(InlineKeyboardButton("Задать вопрос автору", url="https://t.me/dmitriig27"))
    return kb

# ---------- ЭКРАН 3 (С ФОТО) ----------
def show_screen_3(chat_id):
    text = (
        "Дмитрий Гриднев — автор канала РЕНТАБЕЛЬНЫЙ ВЫБОР | АРХИТЕКТОР ГАБ\n\n"
        "Вы можете сразу перейти в канал и подписаться, "
        "зайти на «Быстрый старт» либо написать автору свой вопрос или оставить заявку."
    )

    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    PHOTO_PATH = os.path.join(BASE_DIR, "author.jpg")

    with open(PHOTO_PATH, "rb") as photo:
        bot.send_photo(
            chat_id=chat_id,
            photo=photo,
            caption=text,
            reply_markup=main_kb()
        )

# ---------- /start ----------
@bot.message_handler(commands=["start"])
def start(message):
    user_id = message.from_user.id

    if not user_exists(user_id):
        add_user(user_id)

    # Экран 4 — повторные входы
    if is_welcome_completed(user_id):
        bot.send_message(
            message.chat.id,
            "Александр — бот-проводник канала РЕНТАБЕЛЬНЫЙ ВЫБОР | АРХИТЕКТОР ГАБ",
            reply_markup=main_kb()
        )
        return

    # Экран 1 — Welcome
    bot.send_message(
        message.chat.id,
        "Я — Александр — бот-проводник канала\n"
        "РЕНТАБЕЛЬНЫЙ ВЫБОР | АРХИТЕКТОР ГАБ.\n\n"
        "На следующем шаге помогу вам быстро сориентироваться.\n"
        "Сейчас просьба ответить на два коротких вопроса, "
        "чтобы дальше информация была для вас максимально полезной.",
        reply_markup=welcome_kb()
    )

# ---------- ЭКРАН 2 — РОЛЬ ----------
@bot.callback_query_handler(func=lambda c: c.data == "go_role")
def choose_role(call):
    bot.answer_callback_query(call.id)
    bot.edit_message_text(
        "Укажите, пожалуйста, ваше отношение к инвестициям в коммерческую недвижимость",
        call.message.chat.id,
        call.message.message_id,
        reply_markup=role_kb()
    )

# ---------- ЭКРАН 2 — НИК ----------
@bot.callback_query_handler(func=lambda c: c.data.startswith("role_"))
def ask_nick(call):
    bot.answer_callback_query(call.id)

    role_map = {
        "role_investor": "Инвестор",
        "role_broker": "Брокер / посредник",
        "role_observer": "Наблюдатель"
    }

    save_role(call.from_user.id, role_map.get(call.data))

    bot.edit_message_text(
        "Если вы укажете свой ник (в Telegram), это позволит в будущем "
        "формировать для вас более индивидуальные предложения "
        "и не потерять контакт при технических сбоях.",
        call.message.chat.id,
        call.message.message_id,
        reply_markup=nick_kb()
    )

# ---------- ПРОПУСТИТЬ НИК ----------
@bot.callback_query_handler(func=lambda c: c.data == "nick_no")
def skip_nick(call):
    bot.answer_callback_query(call.id)
    onboarding_completed(call.from_user.id)
    show_screen_3(call.message.chat.id)

# ---------- УКАЗАТЬ НИК ----------
@bot.callback_query_handler(func=lambda c: c.data == "nick_yes")
def write_nick(call):
    bot.answer_callback_query(call.id)
    bot.send_message(call.message.chat.id, "Напишите ваш ник (@username)")


@bot.message_handler(func=lambda m: m.text and m.text.startswith("@"))
def save_nick(message):
    save_nickname(message.from_user.id, message.text)
    onboarding_completed(message.from_user.id)
    show_screen_3(message.chat.id)

@bot.message_handler(commands=["export"])
def export_users(message):
    if message.from_user.id not in ADMINS:
        bot.send_message(message.chat.id, "Нет доступа.")
        return

    file_path = export_to_excel()

    with open(file_path, "rb") as f:
        bot.send_document(
            chat_id=message.chat.id,
            document=f,
            caption="Выгрузка пользователей"
        )
# ---------- ЗАПУСК ----------
while True:
    try:
        bot.infinity_polling(skip_pending=True)
    except Exception:
        print("POLLING CRASH:\n", traceback.format_exc())