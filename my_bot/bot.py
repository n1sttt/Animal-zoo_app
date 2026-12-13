
import os
import random
import sqlite3
import requests
from urllib.parse import quote
from datetime import date

import telebot
from telebot import types
from dotenv import load_dotenv


# Налаштування бота
load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")

if not TOKEN:
    raise ValueError("Токен не знайдено у файлі .env")

bot = telebot.TeleBot(TOKEN)


# База даних
db = sqlite3.connect("zoo.db", check_same_thread=False)
cursor = db.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS favorites (
    user_id INTEGER,
    animal TEXT,
    UNIQUE(user_id, animal)
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS collection (
    user_id INTEGER,
    animal TEXT,
    UNIQUE(user_id, animal)
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS records (
    user_id INTEGER PRIMARY KEY,
    score INTEGER DEFAULT 0
)
""")

db.commit()


# Дані про тварин
animals = [
    {
        "name": "Аксолотль",
        "habitat": "Прісні водойми Мексики",
        "food": "Черв'яки, комахи та дрібні водні тварини",
        "favorite": "Черв'яки",
        "lifespan": "10–15 років",
        "fact": "Може відновлювати втрачені кінцівки.",
        "hints": [
            "Ця тварина живе у воді.",
            "Вона має зовнішні зябра.",
            "Її часто називають водяним драконом."
        ]
    },
    {
        "name": "Кролик",
        "habitat": "Луки, ліси та степи",
        "food": "Трава, сіно та листя",
        "favorite": "Свіжа зелень",
        "lifespan": "8–12 років",
        "fact": "Може повертати вуха в різні боки.",
        "hints": [
            "Ця тварина має довгі вуха.",
            "Вона любить сіно та зелень.",
            "Її часто зображують із морквою."
        ]
    },
    {
        "name": "Пінгвін",
        "habitat": "Південна півкуля",
        "food": "Риба, криль та кальмари",
        "favorite": "Риба та криль",
        "lifespan": "15–20 років",
        "fact": "Не вміє літати, але чудово плаває.",
        "hints": [
            "Ця тварина чудово плаває.",
            "Вона має чорно-біле забарвлення.",
            "Її часто можна побачити серед льоду."
        ]
    },
    {
        "name": "Лев",
        "habitat": "Африканські савани",
        "food": "М'ясо",
        "favorite": "М'ясо копитних тварин",
        "lifespan": "10–15 років у дикій природі",
        "fact": "Леви живуть групами, які називаються прайдами.",
        "hints": [
            "Ця тварина є хижаком.",
            "Вона живе в Африці.",
            "Самці мають велику гриву."
        ]
    },
    {
        "name": "Коала",
        "habitat": "Евкаліптові ліси Австралії",
        "food": "Листя евкаліпта",
        "favorite": "Листя евкаліпта",
        "lifespan": "10–15 років у дикій природі",
        "fact": "Може спати до 18–20 годин на добу.",
        "hints": [
            "Ця тварина живе в Австралії.",
            "Вона харчується листям.",
            "Її улюблена їжа — евкаліпт."
        ]
    }
]


# Тимчасові дані користувачів
compare_waiting = {}
guess_games = {}
challenge_games = {}


# Допоміжні функції
def get_animal(name):
    name = name.strip().casefold()

    for animal in animals:
        if animal["name"].casefold() == name:
            return animal

    return None


def add_to_collection(user_id, animal_name):
    cursor.execute(
        "INSERT OR IGNORE INTO collection VALUES (?, ?)",
        (user_id, animal_name)
    )
    db.commit()


def get_collection(user_id):
    cursor.execute(
        "SELECT animal FROM collection WHERE user_id = ?",
        (user_id,)
    )
    return [row[0] for row in cursor.fetchall()]


# Інформація з Wikipedia API
def get_wikipedia_info(animal_name):
    wiki_titles = {
        "аксолотль": "Аксолотль",
        "кролик": "Кролик",
        "пінгвін": "Пінгвіни",
        "лев": "Лев",
        "коала": "Коала"
    }

    title = wiki_titles.get(animal_name.casefold())

    if not title:
        return None

    url = (
        "https://uk.wikipedia.org/api/rest_v1/page/summary/"
        + quote(title)
    )

    try:
        response = requests.get(
            url,
            headers={"User-Agent": "ZooHelper/1.0"},
            timeout=10
        )

        if response.status_code != 200:
            return None

        data = response.json()

        return {
            "title": data.get("title", animal_name),
            "description": data.get("extract", "Опис відсутній."),
            "link": data.get("content_urls", {})
                       .get("desktop", {})
                       .get("page", "")
        }

    except requests.RequestException:
        return None


# Показ інформації про тварину
def show_animal(message, animal):
    user_id = message.from_user.id
    add_to_collection(user_id, animal["name"])

    text = (
        f"🐾 {animal['name']}\n\n"
        f"🌍 Середовище: {animal['habitat']}\n"
        f"🍃 Харчування: {animal['food']}\n"
        f"❤️ Улюблена їжа: {animal['favorite']}\n"
        f"⏳ Тривалість життя: {animal['lifespan']}\n"
        f"💡 Цікавий факт: {animal['fact']}"
    )

    bot.send_message(message.chat.id, text)

# Головне меню
def main_menu(message):
    keyboard = types.ReplyKeyboardMarkup(resize_keyboard=True)

    keyboard.row("🐾 Випадкова тварина", "📖 Усі тварини")
    keyboard.row("⚖️ Порівняти", "❤️ Улюблені")
    keyboard.row("🔎 Вгадай тварину", "🦁 Колекція")
    keyboard.row("🌟 Тварина дня", "🧠 Вікторина")
    keyboard.row("🌐 Дізнатися більше")
    keyboard.row("🏆 Мій рекорд", "ℹ️ Про проєкт")

    bot.send_message(
        message.chat.id,
        "Вітаю у ZooHelper! 🐾\n\nОбирай, що хочеш зробити:",
        reply_markup=keyboard
    )


@bot.message_handler(commands=["start"])
def start(message):
    main_menu(message)


# Допомога
@bot.message_handler(commands=["help"])
def help_command(message):
    bot.send_message(
        message.chat.id,
        "📚 Команди ZooHelper:\n\n"
        "/start — головне меню\n"
        "/help — список команд\n"
        "/animal — випадкова тварина\n"
        "/animals — усі тварини\n"
        "/compare — порівняти тварин\n"
        "/favorite — додати до улюблених\n"
        "/myfavorites — мої улюблені\n"
        "/guess — вгадай тварину\n"
        "/collection — моя колекція\n"
        "/daily — тварина дня\n"
        "/quiz — коротка вікторина\n"
        "/challenge — вікторина з 5 питань\n"
        "/record — мій рекорд\n"
        "/about — про проєкт\n"
        "/more — інформація з Wikipedia"
    )


# Випадкова тварина
@bot.message_handler(commands=["animal"])
def animal_command(message):
    animal = random.choice(animals)
    show_animal(message, animal)


# Усі тварини
@bot.message_handler(commands=["animals"])
def animals_command(message):
    text = "🐾 Тварини нашого зоопарку:\n\n"

    for i, animal in enumerate(animals, start=1):
        text += f"{i}. {animal['name']}\n"

    bot.send_message(message.chat.id, text)


# Порівняння тварин
def compare_start(message):
    compare_waiting[message.from_user.id] = True

    bot.send_message(
        message.chat.id,
        "⚖️ Напиши назви двох тварин через кому.\n\n"
        "Наприклад: Лев, Коала"
    )


@bot.message_handler(commands=["compare"])
def compare_command(message):
    parts = message.text.split(maxsplit=1)

    if len(parts) == 1:
        compare_start(message)
        return

    names = parts[1].split(",")

    if len(names) != 2:
        bot.send_message(
            message.chat.id,
            "Напиши дві назви через кому.\n"
            "Наприклад: /compare Лев, Коала"
        )
        return

    compare_animals(message, names[0], names[1])


def compare_animals(message, name1, name2):
    a1 = get_animal(name1)
    a2 = get_animal(name2)

    if not a1 or not a2:
        bot.send_message(
            message.chat.id,
            "Не вдалося знайти одну або обидві тварини."
        )
        return

    if a1["name"] == a2["name"]:
        bot.send_message(
            message.chat.id,
            "Обери двох різних тварин."
        )
        return

    text = (
        f"⚖️ Порівняння: {a1['name']} та {a2['name']}\n\n"
        f"🌍 Середовище:\n"
        f"{a1['name']} — {a1['habitat']}\n"
        f"{a2['name']} — {a2['habitat']}\n\n"
        f"🍃 Харчування:\n"
        f"{a1['name']} — {a1['food']}\n"
        f"{a2['name']} — {a2['food']}\n\n"
        f"⏳ Тривалість життя:\n"
        f"{a1['name']} — {a1['lifespan']}\n"
        f"{a2['name']} — {a2['lifespan']}"
    )

    bot.send_message(message.chat.id, text)


# Улюблені тварини
@bot.message_handler(commands=["favorite"])
def favorite_command(message):
    keyboard = types.InlineKeyboardMarkup()

    for i, animal in enumerate(animals):
        keyboard.add(
            types.InlineKeyboardButton(
                text=animal["name"],
                callback_data=f"fav:{i}"
            )
        )

    bot.send_message(
        message.chat.id,
        "❤️ Обери тварину, яку хочеш додати до улюблених:",
        reply_markup=keyboard
    )


@bot.callback_query_handler(func=lambda call: call.data.startswith("fav:"))
def favorite_callback(call):
    index = int(call.data.split(":")[1])
    animal = animals[index]
    user_id = call.from_user.id

    cursor.execute(
        "SELECT animal FROM favorites WHERE user_id = ? AND animal = ?",
        (user_id, animal["name"])
    )

    exists = cursor.fetchone()

    if exists:
        cursor.execute(
            "DELETE FROM favorites WHERE user_id = ? AND animal = ?",
            (user_id, animal["name"])
        )
        text = f"❌ {animal['name']} видалено з улюблених."
    else:
        cursor.execute(
            "INSERT OR IGNORE INTO favorites VALUES (?, ?)",
            (user_id, animal["name"])
        )
        text = f"❤️ {animal['name']} додано до улюблених!"

    db.commit()
    bot.answer_callback_query(call.id, text)


# Перегляд улюблених
@bot.message_handler(commands=["myfavorites"])
def myfavorites_command(message):
    cursor.execute(
        "SELECT animal FROM favorites WHERE user_id = ?",
        (message.from_user.id,)
    )

    favorites = [row[0] for row in cursor.fetchall()]

    if not favorites:
        bot.send_message(
            message.chat.id,
            "У тебе поки немає улюблених тварин.\n"
            "Скористайся командою /favorite."
        )
        return

    text = "❤️ Твої улюблені тварини:\n\n"

    for animal in favorites:
        text += f"🐾 {animal}\n"

    bot.send_message(message.chat.id, text)

# Гра «Вгадай тварину»
def start_guess(message):
    user_id = message.from_user.id
    animal_index = random.randrange(len(animals))

    guess_games[user_id] = animal_index
    animal = animals[animal_index]

    text = (
        "🔎 Вгадай тварину за трьома підказками!\n\n"
        f"1️⃣ {animal['hints'][0]}\n"
        f"2️⃣ {animal['hints'][1]}\n"
        f"3️⃣ {animal['hints'][2]}\n\n"
        "Обери правильну відповідь:"
    )

    options = list(range(len(animals)))
    random.shuffle(options)

    keyboard = types.InlineKeyboardMarkup(row_width=2)

    for i in options:
        keyboard.add(
            types.InlineKeyboardButton(
                text=animals[i]["name"],
                callback_data=f"guess:{user_id}:{animal_index}:{i}"
            )
        )

    bot.send_message(
        message.chat.id,
        text,
        reply_markup=keyboard
    )


@bot.message_handler(commands=["guess"])
def guess_command(message):
    start_guess(message)


@bot.callback_query_handler(func=lambda call: call.data.startswith("guess:"))
def guess_callback(call):
    data = call.data.split(":")
    user_id = int(data[1])
    correct_index = int(data[2])
    answer_index = int(data[3])

    if call.from_user.id != user_id:
        bot.answer_callback_query(
            call.id,
            "Це не твоя гра!",
            show_alert=True
        )
        return

    if guess_games.get(user_id) != correct_index:
        bot.answer_callback_query(
            call.id,
            "Ця гра вже завершена.",
            show_alert=True
        )
        return

    del guess_games[user_id]

    if correct_index == answer_index:
        animal = animals[correct_index]
        add_to_collection(user_id, animal["name"])

        text = (
            f"🎉 Правильно! Це {animal['name']}!\n\n"
            "Тварину додано до колекції."
        )
    else:
        text = (
            "❌ Неправильно!\n"
            f"Правильна відповідь: {animals[correct_index]['name']}."
        )

    bot.answer_callback_query(call.id)

    bot.edit_message_reply_markup(
        call.message.chat.id,
        call.message.message_id,
        reply_markup=None
    )

    bot.send_message(call.message.chat.id, text)


# Колекція тварин
@bot.message_handler(commands=["collection"])
def collection_command(message):
    collected = get_collection(message.from_user.id)

    if not collected:
        bot.send_message(
            message.chat.id,
            "🦁 Твоя колекція поки порожня!\n\n"
            "Дізнавайся про тварин або відгадуй їх у грі, "
            "щоб відкривати нових."
        )
        return

    text = "🦁 Твоя колекція:\n\n"

    for animal in animals:
        if animal["name"] in collected:
            text += f"✅ {animal['name']}\n"
        else:
            text += "🔒 ???\n"

    text += f"\nВідкрито: {len(collected)} з {len(animals)}"

    bot.send_message(message.chat.id, text)


# Тварина дня
@bot.message_handler(commands=["daily"])
def daily_command(message):
    today = date.today().toordinal()
    index = today % len(animals)

    animal = animals[index]
    add_to_collection(message.from_user.id, animal["name"])

    bot.send_message(
        message.chat.id,
        f"🌟 Тварина дня — {animal['name']}!\n\n"
        f"🌍 Середовище: {animal['habitat']}\n"
        f"🍃 Харчування: {animal['food']}\n"
        f"💡 Цікавий факт: {animal['fact']}\n\n"
        "Цю тварину додано до твоєї колекції!"
    )


# Коротка вікторина
@bot.message_handler(commands=["quiz"])
def quiz_command(message):
    animal_index = random.randrange(len(animals))

    options = [
        i for i in range(len(animals))
        if i != animal_index
    ]

    options = random.sample(options, 2)
    options.append(animal_index)
    random.shuffle(options)

    keyboard = types.InlineKeyboardMarkup()

    for i in options:
        keyboard.add(
            types.InlineKeyboardButton(
                text=animals[i]["habitat"],
                callback_data=f"quiz:{animal_index}:{i}"
            )
        )

    bot.send_message(
        message.chat.id,
        f"🧠 Де живе тварина: {animals[animal_index]['name']}?",
        reply_markup=keyboard
    )


@bot.callback_query_handler(func=lambda call: call.data.startswith("quiz:"))
def quiz_callback(call):
    data = call.data.split(":")
    correct_index = int(data[1])
    answer_index = int(data[2])

    if correct_index == answer_index:
        text = "🎉 Правильно! Чудова робота!"
    else:
        text = (
            "❌ Неправильно!\n"
            f"Правильна відповідь: {animals[correct_index]['habitat']}"
        )

    bot.answer_callback_query(call.id)

    bot.edit_message_reply_markup(
        call.message.chat.id,
        call.message.message_id,
        reply_markup=None
    )

    bot.send_message(call.message.chat.id, text)


# Вікторина з п'яти питань
def start_challenge(message):
    user_id = message.from_user.id

    questions = random.sample(range(len(animals)), len(animals))

    challenge_games[user_id] = {
        "questions": questions,
        "step": 0,
        "score": 0
    }

    bot.send_message(
        message.chat.id,
        "🏆 Випробування починається!\n\n"
        "На тебе чекає 5 запитань. "
        "За кожну правильну відповідь — 1 бал."
    )

    send_challenge_question(message.chat.id, user_id)


@bot.message_handler(commands=["challenge"])
def challenge_command(message):
    start_challenge(message)


def send_challenge_question(chat_id, user_id):
    game = challenge_games[user_id]

    step = game["step"]
    animal_index = game["questions"][step]
    animal = animals[animal_index]

    options = [
        i for i in range(len(animals))
        if i != animal_index
    ]

    options = random.sample(options, 2)
    options.append(animal_index)
    random.shuffle(options)

    keyboard = types.InlineKeyboardMarkup()

    for i in options:
        keyboard.add(
            types.InlineKeyboardButton(
                text=animals[i]["habitat"],
                callback_data=f"ch:{user_id}:{step}:{i}"
            )
        )

    bot.send_message(
        chat_id,
        f"🏆 Питання {step + 1}/5\n\n"
        f"Де живе тварина: {animal['name']}?",
        reply_markup=keyboard
    )
    
# Обробка відповідей у вікторині
@bot.callback_query_handler(func=lambda call: call.data.startswith("ch:"))
def challenge_callback(call):
    data = call.data.split(":")

    user_id = int(data[1])
    step = int(data[2])
    answer_index = int(data[3])

    if call.from_user.id != user_id:
        bot.answer_callback_query(
            call.id,
            "Це не твоя вікторина!",
            show_alert=True
        )
        return

    game = challenge_games.get(user_id)

    if game is None or game["step"] != step:
        bot.answer_callback_query(
            call.id,
            "Це питання вже завершене.",
            show_alert=True
        )
        return

    correct_index = game["questions"][step]

    if answer_index == correct_index:
        game["score"] += 1
        result = "✅ Правильно!"
    else:
        result = (
            "❌ Неправильно.\n"
            f"Правильна відповідь: {animals[correct_index]['habitat']}"
        )

    bot.answer_callback_query(call.id)

    bot.edit_message_reply_markup(
        call.message.chat.id,
        call.message.message_id,
        reply_markup=None
    )

    game["step"] += 1

    if game["step"] < 5:
        bot.send_message(call.message.chat.id, result)
        send_challenge_question(call.message.chat.id, user_id)

    else:
        score = game["score"]

        cursor.execute(
            "SELECT score FROM records WHERE user_id = ?",
            (user_id,)
        )

        old_record = cursor.fetchone()

        if old_record is None:
            cursor.execute(
                "INSERT INTO records VALUES (?, ?)",
                (user_id, score)
            )
            new_record = True

        elif score > old_record[0]:
            cursor.execute(
                "UPDATE records SET score = ? WHERE user_id = ?",
                (score, user_id)
            )
            new_record = True

        else:
            new_record = False

        db.commit()
        del challenge_games[user_id]

        text = (
            f"{result}\n\n"
            "🏆 Випробування завершено!\n"
            f"Твій результат: {score}/5"
        )

        if new_record:
            text += "\n\n🎉 Новий особистий рекорд!"

        bot.send_message(call.message.chat.id, text)


# Перегляд рекорду
@bot.message_handler(commands=["record"])
def record_command(message):
    cursor.execute(
        "SELECT score FROM records WHERE user_id = ?",
        (message.from_user.id,)
    )

    result = cursor.fetchone()

    if result is None:
        bot.send_message(
            message.chat.id,
            "🏆 Ти ще не проходила випробування.\n"
            "Спробуй команду /challenge!"
        )
    else:
        bot.send_message(
            message.chat.id,
            f"🏆 Твій найкращий результат: {result[0]}/5"
        )


# Про проєкт
@bot.message_handler(commands=["about"])
def about_command(message):
    bot.send_message(
        message.chat.id,
        "🦁 ZooHelper — інформаційний Telegram-бот "
        "для проєкту «Віртуальний зоопарк».\n\n"
        "За допомогою бота можна дізнаватися про тварин, "
        "порівнювати їх, створювати власну колекцію, "
        "зберігати улюблених та проходити вікторини."
    )


# Додаткова інформація з Wikipedia
@bot.message_handler(commands=["more"])
def more_command(message):
    keyboard = types.InlineKeyboardMarkup()

    for i, animal in enumerate(animals):
        keyboard.add(
            types.InlineKeyboardButton(
                text=animal["name"],
                callback_data=f"wiki:{i}"
            )
        )

    bot.send_message(
        message.chat.id,
        "🌐 Обери тварину, про яку хочеш дізнатися більше:",
        reply_markup=keyboard
    )


@bot.callback_query_handler(
    func=lambda call: call.data.startswith("wiki:")
)
def wiki_callback(call):
    index = int(call.data.split(":")[1])
    animal = animals[index]

    bot.answer_callback_query(call.id)

    bot.send_message(
        call.message.chat.id,
        f"🔎 Шукаю інформацію про {animal['name']}..."
    )

    info = get_wikipedia_info(animal["name"])

    if info is None:
        bot.send_message(
            call.message.chat.id,
            "Не вдалося отримати інформацію. Спробуй пізніше."
        )
        return

    text = (
        f"🌐 {info['title']}\n\n"
        f"{info['description']}\n\n"
    )

    if info["link"]:
        text += f"📖 Джерело: {info['link']}"

    bot.send_message(
        call.message.chat.id,
        text,
        disable_web_page_preview=True
    )


# Обробка кнопок головного меню
@bot.message_handler(func=lambda message: True)
def menu_handler(message):
    user_id = message.from_user.id
    text = message.text

    if not text:
        return

    # Очікування назв для порівняння
    if user_id in compare_waiting:
        del compare_waiting[user_id]

        names = text.split(",")

        if len(names) == 2:
            compare_animals(message, names[0], names[1])
        else:
            bot.send_message(
                message.chat.id,
                "Потрібно написати дві назви через кому.\n"
                "Наприклад: Лев, Коала"
            )
        return

    # Кнопки меню
    if text == "🐾 Випадкова тварина":
        animal_command(message)

    elif text == "📖 Усі тварини":
        animals_command(message)

    elif text == "⚖️ Порівняти":
        compare_start(message)

    elif text == "❤️ Улюблені":
        favorite_command(message)

    elif text == "🔎 Вгадай тварину":
        start_guess(message)

    elif text == "🦁 Колекція":
        collection_command(message)

    elif text == "🌟 Тварина дня":
        daily_command(message)

    elif text == "🧠 Вікторина":
        start_challenge(message)

    elif text == "🏆 Мій рекорд":
        record_command(message)

    elif text == "ℹ️ Про проєкт":
        about_command(message)

    elif text == "🌐 Дізнатися більше":
        more_command(message)

    else:
        bot.send_message(
            message.chat.id,
            "Не зрозуміла команду. Натисни /start, щоб відкрити меню."
        )


# Запуск бота
print("ZooHelper запущено!")
bot.infinity_polling()
