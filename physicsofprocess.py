import telebot
from telebot import types
from datetime import datetime
from dotenv import load_dotenv
import os


# === Токен ===
load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")
bot = telebot.TeleBot(TOKEN)

# === СБП ===
SPB_PHONE = "+79224524188(Сбер)"  # номер для перевода
SPB_QR = "https://ibb.co/TBPrsjBQ"  # ссылка на QR-код (или можешь заменить на реальное изображение QR)

# === Админ ===
ADMIN_ID = 5314523287

# === Каталог ===
catalog = [
    {"id": 1,
     "name": "Costa Rica La Pastora\nРегион: Зона Лос-Сантоса\nРазновидность: Катурра, Катуаи\nОбработка: Мытая\nОбжарка: Средняя\nВо вкусе: Цитрус, Карамельные леденцы, Сухоцветы\nQ: 84.5\nОптовая цена за пачку: 2.000₽",
     "photo": "https://ibb.co/qMCYzcxf", "price": 2000},
    {"id": 2,
     "name": "Fruto De Lobo 3.0\nРегион: Уила, Нориньо, Толима\nОбработка: Мытая\nОбжарка: Средняя\nАрабика: 40%, Робуста: 60%\nВо вкусе: Шоколад, Карамель, Изюм\nОптовая цена: 1.400₽",
     "photo": "https://ibb.co/21WRxVm5", "price": 1400},
    {"id": 3,
     "name": "Colombia Excelso\nРегион: Антиокия\nРазновидность: Местная\nОбработка: Мытая\nОбжарка: Средняя\nВо вкусе: Цитрусы, Карамель, Красные ягоды\nQ: 84.5\nОптовая цена: 2.000₽",
     "photo": "https://ibb.co/bnJFgMY", "price": 2000},
    {"id": 4,
     "name": "Brazil Santos\nРегион: Сантос\nРазновидность: Various\nОбработка: Натуральная\nОбжарка: Средняя\nВо вкусе: Орехи, Карамель, Шоколад\nQ: 83\nОптовая цена: 1.800₽",
     "photo": "https://ibb.co/fGGbQnWh", "price": 1800},
]

# === Хранилища ===
carts = {}  # chat_id → список товаров
user_positions = {}  # chat_id → индекс в каталоге
user_steps = {}  # chat_id → этап ("address", "phone")
user_temp_data = {}  # chat_id → {address, phone}


# === Вспомогательные функции ===
def get_greeting():
    hour = datetime.now().hour
    if 0 <= hour < 6:
        return "Доброй ночи!"
    elif 6 <= hour < 12:
        return "Доброе утро!"
    elif 12 <= hour < 18:
        return "Добрый день!"
    else:
        return "Добрый вечер!"


def main_menu():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.add("Каталог", "Корзина")
    markup.add("Оформить заказ")
    return markup


# === /start ===
@bot.message_handler(commands=['start'])
def handle_start(message):
    chat_id = message.chat.id
    user_positions[chat_id] = 0
    bot.send_message(chat_id, f"{get_greeting()} Чтобы заказать кофе, воспользуйтесь меню ниже",
                     reply_markup=main_menu())


# === Каталог ===
@bot.message_handler(func=lambda m: m.text == "Каталог")
def show_catalog(message):
    chat_id = message.chat.id
    user_positions[chat_id] = 0
    send_catalog_item(chat_id, 0)


def send_catalog_item(chat_id, index):
    if index < 0 or index >= len(catalog):
        bot.send_message(chat_id, "Нет такого товара.")
        return

    item = catalog[index]
    markup = types.InlineKeyboardMarkup()
    if index > 0:
        markup.add(types.InlineKeyboardButton("<<< Пред", callback_data=f"prev_{index}"))
    markup.add(types.InlineKeyboardButton("Добавить в корзину", callback_data=f"add_{index}"))
    if index < len(catalog) - 1:
        markup.add(types.InlineKeyboardButton("След >>>", callback_data=f"next_{index}"))

    bot.send_photo(chat_id, item["photo"], caption=item["name"], reply_markup=markup)


@bot.callback_query_handler(func=lambda call: True)
def handle_callback(call):
    chat_id = call.message.chat.id
    data = call.data

    if data.startswith("prev_"):
        idx = int(data.split("_")[1]) - 1
        send_catalog_item(chat_id, idx)

    elif data.startswith("next_"):
        idx = int(data.split("_")[1]) + 1
        send_catalog_item(chat_id, idx)

    elif data.startswith("add_"):
        idx = int(data.split("_")[1])
        item = catalog[idx]
        bot.send_message(chat_id, f"Укажите количество для «{item['name'].splitlines()[0]}»:")
        bot.register_next_step_handler_by_chat_id(chat_id, process_quantity, item_id=item["id"])

    bot.answer_callback_query(call.id)


def process_quantity(message, item_id):
    chat_id = message.chat.id
    text = message.text.strip()

    if not text.isdigit():
        bot.send_message(chat_id, "Введите целое число.")
        bot.register_next_step_handler_by_chat_id(chat_id, process_quantity, item_id=item_id)
        return

    qty = int(text)
    item = next((i for i in catalog if i["id"] == item_id), None)
    if not item:
        bot.send_message(chat_id, "Ошибка: товар не найден.")
        return

    total = item["price"] * qty
    carts.setdefault(chat_id, []).append({"item_id": item_id, "qty": qty, "total": total})

    bot.send_message(chat_id,
                     f"Добавлено в корзину: {item['name'].splitlines()[0]} × {qty} = {total:,}₽".replace(",", " "),
                     reply_markup=main_menu())


# === Корзина ===
@bot.message_handler(func=lambda m: m.text == "Корзина")
def handle_cart(message):
    chat_id = message.chat.id
    cart = carts.get(chat_id, [])
    if not cart:
        bot.send_message(chat_id, "Корзина пуста")
        return

    text = "🛍 *Ваша корзина:*\n\n"
    total_sum = 0
    for entry in cart:
        item = next((i for i in catalog if i["id"] == entry["item_id"]), None)
        if item:
            total_sum += entry["total"]
            text += f"{item['name'].splitlines()[0]} — {entry['qty']} шт. × {item['price']}₽ = {entry['total']:,}₽\n"
    text += f"\n*Итого:* {total_sum:,}₽".replace(",", " ")
    bot.send_message(chat_id, text, parse_mode="Markdown")


# === Оформление заказа ===
@bot.message_handler(func=lambda m: m.text == "Оформить заказ")
def start_order(message):
    chat_id = message.chat.id
    cart = carts.get(chat_id, [])
    if not cart:
        bot.send_message(chat_id, "Корзина пуста.")
        return

    total_sum = sum(entry["total"] for entry in cart)
    total_items = sum(entry["qty"] for entry in cart)

    bot.send_message(chat_id,
                     f"В корзине *{total_items}* товаров на сумму *{total_sum:,}₽*.\n\nВведите город и адрес доставки:",
                     parse_mode="Markdown")
    user_steps[chat_id] = "address"


@bot.message_handler(func=lambda m: user_steps.get(m.chat.id) == "address")
def get_address(message):
    chat_id = message.chat.id
    user_temp_data.setdefault(chat_id, {})
    user_temp_data[chat_id]["address"] = message.text
    user_steps[chat_id] = "phone"
    bot.send_message(chat_id, "Введите номер телефона:")


@bot.message_handler(func=lambda m: user_steps.get(m.chat.id) == "phone")
def get_phone(message):
    chat_id = message.chat.id
    user_temp_data[chat_id]["phone"] = message.text
    user_steps.pop(chat_id, None)

    cart = carts.get(chat_id, [])
    total_sum = sum(entry["total"] for entry in cart)
    address = user_temp_data[chat_id]["address"]
    phone = user_temp_data[chat_id]["phone"]

    # Оплата через СБП
    text = (
        f"Для оплаты переведите *{total_sum:,}₽* через СБП:\n\n"
        f"Номер: `{SPB_PHONE}`\n"
        f"или отсканируйте QR-код ниже"
    )
    bot.send_photo(chat_id, SPB_QR, caption=text, parse_mode="Markdown")

    bot.send_message(chat_id, "После оплаты пришлите сюда скриншот или чек перевода.")
    bot.send_message(ADMIN_ID,
                     f"Новый заказ от {chat_id}\nСумма: {total_sum:,}₽ (ожидает оплату)",
                     parse_mode="Markdown")

    # Отправляем администратору состав заказа
    user = message.from_user
    admin_text = (
        f"*Новый заказ!*\n\n"
        f"Пользователь: {user.first_name or '—'} @{user.username or '—'} (ID: `{user.id}`)\n"
        f"Адрес: {address}\n"
        f"Телефон: {phone}\n"
        f"Сумма: *{total_sum}₽*\n\nСостав заказа:\n"
    )
    for entry in cart:
        item = next(i for i in catalog if i["id"] == entry["item_id"])
        admin_text += f"• {item['name'].splitlines()[0]} × {entry['qty']} = {entry['total']}₽\n"
    bot.send_message(ADMIN_ID, admin_text, parse_mode="Markdown")

    # Очистка корзины
    carts[chat_id] = []
    user_temp_data.pop(chat_id, None)


# === Приём чеков / подтверждение оплаты ===
@bot.message_handler(content_types=['photo'])
def handle_payment_proof(message):
    chat_id = message.chat.id
    if chat_id != ADMIN_ID:
        bot.forward_message(ADMIN_ID, chat_id, message.message_id)
        bot.send_message(chat_id, "✅ Чек отправлен. Мы проверим оплату и подтвердим заказ.")


@bot.message_handler(func=lambda m: m.chat.id == ADMIN_ID and m.reply_to_message)
def admin_confirm(message):
    """Админ отвечает на пересланное фото чека с ✅ для подтверждения"""
    if "✅" in message.text or "Подтверждаю" in message.text:
        if message.reply_to_message.forward_from:
            buyer = message.reply_to_message.forward_from
            bot.send_message(buyer.id, "✅ Оплата получена! Ваш заказ принят в обработку. Спасибо за покупку!")


# === Запуск ===
if __name__ == "__main__":
    bot.infinity_polling()

