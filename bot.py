import os
import random
import telebot
from telebot import types

from data import PHILOSOPHERS, TOPICS, QUOTES

TOKEN = os.getenv("BOT_TOKEN", "")
bot = telebot.TeleBot(TOKEN, parse_mode="HTML")


def main_menu():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    # Сверху две кнопки, снизу одна широкая
    markup.row(
        types.KeyboardButton("🏷 Цитата на тему"),
        types.KeyboardButton("🏛 Философы"),
    )
    markup.row(types.KeyboardButton("🎲 Случайная цитата"))
    return markup


def format_quote(index: int, show_explanation: bool = False) -> str:
    q = QUOTES[index]
    author_name = PHILOSOPHERS[q["author"]]["name"]
    topic_name = TOPICS[q["topic"]]

    text = (
        f"<i>«{q['text']}»</i>\n\n"
        f"— <b>{author_name}</b> · <i>{q['year']}</i>\n"
        f"{topic_name}"
    )
    if show_explanation:
        text += f"\n\n💡 <b>Объяснение:</b>\n{q['explanation']}"
    return text


def quote_keyboard(index: int, mode: str, key: str, expanded: bool = False):
    markup = types.InlineKeyboardMarkup()
    if expanded:
        exp_btn = types.InlineKeyboardButton(
            "🔼 Скрыть объяснение", callback_data=f"hide:{index}:{mode}:{key}"
        )
    else:
        exp_btn = types.InlineKeyboardButton(
            "💡 Объяснение", callback_data=f"exp:{index}:{mode}:{key}"
        )

    more_btn = types.InlineKeyboardButton(
        "🔄 Ещё", callback_data=f"next:{mode}:{key}:{index}"
    )
    markup.row(exp_btn, more_btn)
    return markup


def pick_quote_index(mode: str, key: str, exclude_index: int = -1) -> int:
    if mode == "topic":
        pool = [i for i, q in enumerate(QUOTES) if q["topic"] == key]
    elif mode == "author":
        pool = [i for i, q in enumerate(QUOTES) if q["author"] == key]
    else:
        pool = list(range(len(QUOTES)))

    if len(pool) > 1 and exclude_index in pool:
        pool.remove(exclude_index)
    return random.choice(pool)


@bot.message_handler(commands=["start"])
def cmd_start(message):
    bot.send_message(
        message.chat.id,
        "Привет! Здесь собраны <b>72 цитаты</b> великих философов с годами и подробными объяснениями.\n\n"
        "Выбирай режим в меню ниже:",
        reply_markup=main_menu(),
    )


@bot.message_handler(func=lambda m: m.text == "🎲 Случайная цитата")
def handle_random(message):
    idx = pick_quote_index("random", "all")
    bot.send_message(
        message.chat.id,
        format_quote(idx),
        reply_markup=quote_keyboard(idx, "random", "all", expanded=False),
    )


@bot.message_handler(func=lambda m: m.text == "🏷 Цитата на тему")
def handle_topics_menu(message):
    markup = types.InlineKeyboardMarkup(row_width=2)
    buttons = [
        types.InlineKeyboardButton(label, callback_data=f"topic:{key}")
        for key, label in TOPICS.items()
    ]
    markup.add(*buttons)
    bot.send_message(message.chat.id, "Выбери тему:", reply_markup=markup)


@bot.message_handler(func=lambda m: m.text == "🏛 Философы")
def handle_philosophers_menu(message):
    send_philosophers_list(message.chat.id)


def send_philosophers_list(chat_id: int, message_id: int = None):
    markup = types.InlineKeyboardMarkup(row_width=2)
    buttons = [
        types.InlineKeyboardButton(info["name"], callback_data=f"phil:{key}")
        for key, info in PHILOSOPHERS.items()
    ]
    markup.add(*buttons)
    text = "Выбери философа:"
    if message_id:
        bot.send_message(chat_id, text, reply_markup=markup)
    else:
        bot.send_message(chat_id, text, reply_markup=markup)


@bot.callback_query_handler(func=lambda call: True)
def handle_callbacks(call):
    data = call.data.split(":")
    action = data[0]

    # Выбор темы
    if action == "topic":
        topic_key = data[1]
        idx = pick_quote_index("topic", topic_key)
        bot.edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text=format_quote(idx),
            reply_markup=quote_keyboard(idx, "topic", topic_key, expanded=False),
        )
        bot.answer_callback_query(call.id)

    # Карточка философа (с фото, если файл есть в папке photos/)
    elif action == "phil":
        author_key = data[1]
        info = PHILOSOPHERS[author_key]
        caption = f"<b>{info['name']}</b> ({info['years']})\n\n{info['bio']}"

        markup = types.InlineKeyboardMarkup()
        markup.row(
            types.InlineKeyboardButton(
                "📜 Читать цитаты", callback_data=f"author_q:{author_key}"
            )
        )
        markup.row(
            types.InlineKeyboardButton(
                "⬅️ К списку философов", callback_data="back_phils"
            )
        )

        photo_path = info.get("photo")
        if photo_path and os.path.exists(photo_path):
            with open(photo_path, "rb") as photo:
                bot.send_photo(
                    call.message.chat.id,
                    photo,
                    caption=caption,
                    reply_markup=markup,
                )
        else:
            bot.send_message(call.message.chat.id, caption, reply_markup=markup)

        bot.answer_callback_query(call.id)

    elif action == "back_phils":
        send_philosophers_list(call.message.chat.id)
        bot.answer_callback_query(call.id)

    # Первая цитата выбранного философа
    elif action == "author_q":
        author_key = data[1]
        idx = pick_quote_index("author", author_key)
        bot.send_message(
            call.message.chat.id,
            format_quote(idx),
            reply_markup=quote_keyboard(idx, "author", author_key, expanded=False),
        )
        bot.answer_callback_query(call.id)

    # Показать объяснение
    elif action == "exp":
        idx, mode, key = int(data[1]), data[2], data[3]
        bot.edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text=format_quote(idx, show_explanation=True),
            reply_markup=quote_keyboard(idx, mode, key, expanded=True),
        )
        bot.answer_callback_query(call.id)

    # Скрыть объяснение
    elif action == "hide":
        idx, mode, key = int(data[1]), data[2], data[3]
        bot.edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text=format_quote(idx, show_explanation=False),
            reply_markup=quote_keyboard(idx, mode, key, expanded=False),
        )
        bot.answer_callback_query(call.id)

    # Следующая цитата в том же режиме
    elif action == "next":
        mode, key, current_idx = data[1], data[2], int(data[3])
        new_idx = pick_quote_index(mode, key, exclude_index=current_idx)
        bot.edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text=format_quote(new_idx, show_explanation=False),
            reply_markup=quote_keyboard(new_idx, mode, key, expanded=False),
        )
        bot.answer_callback_query(call.id)


if __name__ == "__main__":
    print("Бот запущен! Нажмите Ctrl+C для остановки.")
    bot.infinity_polling(skip_pending=True)
