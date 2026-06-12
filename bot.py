# -*- coding: utf-8 -*-
import asyncio
import json
from datetime import datetime, timedelta
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.types import FSInputFile, InlineKeyboardMarkup, InlineKeyboardButton
from urllib.parse import quote

# 🔑 ТОКЕН
TOKEN = "8796142072:AAFUHs4LeT-EIe-32G3YTWEhMBpD42ZWC7w"

# 👑 ID АДМИНИСТРАТОРОВ
ADMIN_IDS = [8271598321, 8560651915]  # Два админа

bot = Bot(token=TOKEN)
dp = Dispatcher()

# --- База данных подписок ---
DB_FILE = "subscriptions.json"

def load_users():
    try:
        with open(DB_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except:
        return {}

def save_users(users):
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(users, f, ensure_ascii=False, indent=2)

def get_user_subscription(user_id):
    users = load_users()
    user_id_str = str(user_id)
    if user_id_str in users:
        sub = users[user_id_str].get("subscription")
        if sub:
            expiry = datetime.fromisoformat(sub["expiry"])
            if expiry > datetime.now():
                return sub
    return None

def activate_user(user_id, username, months, price):
    users = load_users()
    user_id_str = str(user_id)
    expiry = datetime.now() + timedelta(days=30 * months)
    
    if user_id_str not in users:
        users[user_id_str] = {}
    
    users[user_id_str]["username"] = username
    users[user_id_str]["subscription"] = {
        "activated_at": datetime.now().isoformat(),
        "expiry": expiry.isoformat(),
        "months": months,
        "price": price,
        "notified_24h": False
    }
    save_users(users)
    return expiry

def disable_user(user_id):
    users = load_users()
    user_id_str = str(user_id)
    if user_id_str in users:
        users[user_id_str]["subscription"] = None
        save_users(users)
        return True
    return False

# --- Сохранение/обновление пользователя (только текстовые сообщения, НЕ команды) ---
@dp.message(lambda message: not message.text.startswith('/') if message.text else False)
async def update_user_info(message: types.Message):
    user_id = message.from_user.id
    username = message.from_user.username
    
    if username:
        display_name = f"@{username}"
    else:
        display_name = f"user_{user_id}"
    
    users = load_users()
    user_id_str = str(user_id)
    
    if user_id_str not in users:
        users[user_id_str] = {
            "username": display_name,
            "first_name": message.from_user.first_name,
            "last_seen": datetime.now().isoformat(),
            "subscription": None
        }
        save_users(users)
        print(f"📝 Новый пользователь: {display_name} (ID: {user_id})")
    else:
        old_name = users[user_id_str].get("username", "")
        if old_name != display_name:
            users[user_id_str]["username"] = display_name
            users[user_id_str]["last_username_update"] = datetime.now().isoformat()
            save_users(users)
            print(f"🔄 Username обновлён: {old_name} -> {display_name} (ID: {user_id})")
        
        users[user_id_str]["last_seen"] = datetime.now().isoformat()
        save_users(users)

# --- Фоновая проверка подписок ---
async def check_expired_subscriptions():
    while True:
        try:
            users = load_users()
            now = datetime.now()
            
            for user_id_str, user_data in users.items():
                sub = user_data.get("subscription")
                if not sub:
                    continue
                
                expiry = datetime.fromisoformat(sub["expiry"])
                time_left = expiry - now
                hours_left = time_left.total_seconds() / 3600
                
                if 20 <= hours_left <= 24 and not sub.get("notified_24h", False):
                    try:
                        await bot.send_message(
                            int(user_id_str),
                            f"⏰ *Напоминание!*\n\n"
                            f"Ваша подписка закончится через 24 часа.\n"
                            f"📅 {expiry.strftime('%d.%m.%Y %H:%M')}\n\n"
                            f"Чтобы продлить, нажмите /start",
                            parse_mode="Markdown"
                        )
                        users[user_id_str]["subscription"]["notified_24h"] = True
                        save_users(users)
                    except:
                        pass
                
                if time_left.total_seconds() <= 0:
                    try:
                        await bot.send_message(
                            int(user_id_str),
                            f"⚠️ *Ваша подписка истекла!*\n\n"
                            f"Доступ к VPN закрыт.\n\n"
                            f"Чтобы продлить, нажмите /start и выберите 'Подключиться'",
                            parse_mode="Markdown"
                        )
                    except:
                        pass
                    
                    disable_user(int(user_id_str))
            
            await asyncio.sleep(21600)
        except Exception as e:
            print(f"Ошибка: {e}")
            await asyncio.sleep(3600)

# --- Главное меню ---
def get_main_keyboard(user_id=None):
    subscription = get_user_subscription(user_id) if user_id else None
    if subscription:
        buttons = [
            [InlineKeyboardButton(text="🌐 Получить конфиг", callback_data="get_config")],
            [InlineKeyboardButton(text="📊 Моя подписка", callback_data="my_subscription")],
            [InlineKeyboardButton(text="🔰 Поддержка", callback_data="support")]
        ]
    else:
        buttons = [
            [InlineKeyboardButton(text="🚀 Подключиться", callback_data="connect")],
            [InlineKeyboardButton(text="📲 Скачать приложение", callback_data="download")],
            [InlineKeyboardButton(text="🔰 Поддержка", callback_data="support")]
        ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)

# --- Клавиатура с тарифами ---
def get_tariff_keyboard():
    text1 = quote("Здравствуйте! Хочу купить тариф 1 месяц за 300 руб")
    text3 = quote("Здравствуйте! Хочу купить тариф 3 месяца за 750 руб")
    text6 = quote("Здравствуйте! Хочу купить тариф 6 месяцев за 1450 руб")
    text12 = quote("Здравствуйте! Хочу купить тариф 12 месяцев за 2500 руб")
    
    buttons = [
        [InlineKeyboardButton(text="1 месяц - 300 ₽", url=f"https://t.me/shadowwallpay?text={text1}")],
        [InlineKeyboardButton(text="3 месяца - 750 ₽", url=f"https://t.me/shadowwallpay?text={text3}")],
        [InlineKeyboardButton(text="6 месяцев - 1450 ₽", url=f"https://t.me/shadowwallpay?text={text6}")],
        [InlineKeyboardButton(text="12 месяцев - 2500 ₽", url=f"https://t.me/shadowwallpay?text={text12}")],
        [InlineKeyboardButton(text="↩️ Назад", callback_data="back_to_main")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)

# --- Клавиатура "Скачать приложение" ---
def get_download_keyboard():
    buttons = [
        [InlineKeyboardButton(text="IOS", url="https://apps.apple.com/ru/app/incy/id6756943388")],
        [InlineKeyboardButton(text="Android", url="https://play.google.com/store/apps/details?id=llc.itdev.incy&hl=ru")],
        [InlineKeyboardButton(text="↩️ Назад", callback_data="back_to_main")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def get_back_keyboard():
    buttons = [[InlineKeyboardButton(text="↩️ Назад", callback_data="back_to_main")]]
    return InlineKeyboardMarkup(inline_keyboard=buttons)

# --- Команда /start ---
@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    # Сохраняем пользователя
    user_id = message.from_user.id
    username = message.from_user.username
    display_name = f"@{username}" if username else f"user_{user_id}"
    
    users = load_users()
    user_id_str = str(user_id)
    if user_id_str not in users:
        users[user_id_str] = {
            "username": display_name,
            "first_name": message.from_user.first_name,
            "last_seen": datetime.now().isoformat(),
            "subscription": None
        }
        save_users(users)
    
    photo = FSInputFile("Приветствие.png")
    caption = (
        "🦅 *Добро пожаловать в ShadowWall VPN!*\n\n"
        "🚀 Быстрый и стабильный доступ без ограничений\n"
        "🔒 Полная анонимность и защита данных\n"
        "🏴‍☠️ Обход белых списков"
    )
    await message.answer_photo(photo=photo, caption=caption, parse_mode="Markdown", reply_markup=get_main_keyboard(message.from_user.id))

# --- Подключиться ---
@dp.callback_query(lambda c: c.data == "connect")
async def connect(callback: types.CallbackQuery):
    photo = FSInputFile("тариф.png")
    text = (
        "❗*Важно*\n"
        "1 конфигурация предназначена для использования только на одном устройстве!\n"
        "🔒 Если вы попытаетесь использовать её на нескольких устройствах одновременно:\n"
        "- Доступ может быть автоматически заблокирован\n"
        "- В таком случае подписка не подлежит восстановлению\n"
        "- Повторное подключение возможно только через покупку новой конфигурации\n\n"
        "💎 *Тарифные планы ShadowWall VPN:*\n\n"
        "🚀 *300 ₽ / месяц*\n"
        "• 1 устройство\n"
        "(Android/iPhone)\n"
        "• Приоритетные сервера\n"
        "• Работа через защищённое приложение\n\n"
        "🔥 *750 ₽ / 3 месяца*\n"
        "• 2 устройства\n"
        "(Windows/Mac) одновременно\n"
        "• Приоритетные сервера\n"
        "• Работа через защищённое приложение\n\n"
        "💎 *1450 ₽ / 6 месяцев*\n"
        "• 4 устройства\n"
        "(Android/iPhone/Windows/Mac) одновременно\n"
        "• Приоритетные сервера\n"
        "• Работа через защищённое приложение\n\n"
        "👑 *2500 ₽ / 12 месяцев*\n"
        "• Безлимитное количество устройств\n"
        "(Android/iPhone/iPad/Windows/Mac/Linux) одновременно\n"
        "• Приоритетные сервера\n"
        "• Работа через защищённое приложение"
    )
    await callback.message.delete()
    await callback.message.answer_photo(photo=photo, caption=text, parse_mode="Markdown", reply_markup=get_tariff_keyboard())
    await callback.answer()

# --- Скачать приложение ---
@dp.callback_query(lambda c: c.data == "download")
async def download(callback: types.CallbackQuery):
    photo = FSInputFile("скачать.png")
    caption = "📲 *Скачать приложение*\n\nВыбери свою платформу:"
    await callback.message.delete()
    await callback.message.answer_photo(photo=photo, caption=caption, parse_mode="Markdown", reply_markup=get_download_keyboard())
    await callback.answer()

# --- Поддержка ---
@dp.callback_query(lambda c: c.data == "support")
async def support(callback: types.CallbackQuery):
    text = "Есть вопросы или предложения? Пишите, мы всегда на связи - @shadowwallpay"
    await callback.message.delete()
    await callback.message.answer(text=text, reply_markup=get_back_keyboard())
    await callback.answer()

# --- Получить конфиг ---
@dp.callback_query(lambda c: c.data == "get_config")
async def get_config(callback: types.CallbackQuery):
    subscription = get_user_subscription(callback.from_user.id)
    
    if not subscription:
        await callback.message.edit_caption(
            caption="❌ *Нет активной подписки*\n\nНажмите 'Подключиться', чтобы приобрести доступ.",
            parse_mode="Markdown",
            reply_markup=get_back_keyboard()
        )
        await callback.answer()
        return
    
    expiry = datetime.fromisoformat(subscription["expiry"])
    days_left = (expiry - datetime.now()).days
    
    await callback.message.edit_caption(
        caption=f"🔐 *Ваш VPN-конфиг*\n\n"
                f"📅 Действует до: {expiry.strftime('%d.%m.%Y')}\n"
                f"⏱ Осталось дней: {days_left}\n\n"
                f"📌 VLESS-ссылка будет отправлена после оплаты оператором.",
        parse_mode="Markdown",
        reply_markup=get_back_keyboard()
    )
    await callback.answer()

# --- Моя подписка ---
@dp.callback_query(lambda c: c.data == "my_subscription")
async def my_subscription(callback: types.CallbackQuery):
    subscription = get_user_subscription(callback.from_user.id)
    if not subscription:
        await callback.message.edit_caption(
            caption="❌ Нет активной подписки",
            reply_markup=get_back_keyboard()
        )
        await callback.answer()
        return
    
    expiry = datetime.fromisoformat(subscription["expiry"])
    days_left = (expiry - datetime.now()).days
    
    await callback.message.edit_caption(
        caption=f"📊 *Ваша подписка*\n\n"
                f"📅 Действует до: {expiry.strftime('%d.%m.%Y')}\n"
                f"⏱ Осталось дней: {days_left}\n"
                f"💰 Тариф: {subscription['price']}₽",
        parse_mode="Markdown",
        reply_markup=get_back_keyboard()
    )
    await callback.answer()

# --- Назад в главное меню ---
@dp.callback_query(lambda c: c.data == "back_to_main")
async def back_to_main(callback: types.CallbackQuery):
    photo = FSInputFile("Приветствие.png")
    caption = (
        "🦅 *Добро пожаловать в ShadowWall VPN!*\n\n"
        "🚀 Быстрый и стабильный доступ без ограничений\n"
        "🔒 Полная анонимность и защита данных\n"
        "🏴‍☠️ Обход белых списков"
    )
    await callback.message.delete()
    await callback.message.answer_photo(photo=photo, caption=caption, parse_mode="Markdown", reply_markup=get_main_keyboard(callback.from_user.id))
    await callback.answer()

# --- Админ команды (доступны обоим админам) ---
@dp.message(Command("activate"))
async def activate_subscription(message: types.Message):
    if message.from_user.id not in ADMIN_IDS:
        await message.answer("❌ Нет прав")
        return
    
    args = message.text.split()
    if len(args) < 4:
        await message.answer("❌ Используйте: /activate @username months price\nПример: /activate @user 1 300")
        return
    
    username = args[1].replace("@", "")
    months = int(args[2])
    price = int(args[3])
    
    users = load_users()
    found_user_id = None
    found_username = None
    
    for user_id, user_data in users.items():
        stored_username = user_data.get("username", "")
        clean_username = stored_username.replace("@", "")
        if clean_username == username or stored_username == f"@{username}":
            found_user_id = int(user_id)
            found_username = user_data.get("username")
            break
    
    if not found_user_id:
        await message.answer(f"❌ Пользователь @{username} не найден. Попросите его написать /start")
        return
    
    expiry = activate_user(found_user_id, found_username, months, price)
    await message.answer(f"✅ Подписка активирована для @{username} до {expiry.strftime('%d.%m.%Y')} на {months} мес. ({price}₽)")
    
    photo = FSInputFile("Приветствие.png")
    caption = (
        f"✅ *Подписка активирована!*\n\n"
        f"📅 Действует до: {expiry.strftime('%d.%m.%Y')}\n"
        f"📊 Тариф: {months} месяц(ев)\n"
        f"💰 Оплачено: {price}₽"
    )
    
    try:
        await bot.send_photo(
            found_user_id,
            photo=photo,
            caption=caption,
            parse_mode="Markdown"
        )
    except:
        pass

@dp.message(Command("disable"))
async def disable_subscription(message: types.Message):
    if message.from_user.id not in ADMIN_IDS:
        await message.answer("❌ Нет прав")
        return
    
    args = message.text.split()
    if len(args) < 2:
        await message.answer("❌ Используйте: /disable @username")
        return
    
    username = args[1].replace("@", "")
    
    users = load_users()
    found_user_id = None
    found_username = None
    
    for user_id, user_data in users.items():
        stored_username = user_data.get("username", "")
        clean_username = stored_username.replace("@", "")
        if clean_username == username or stored_username == f"@{username}":
            found_user_id = int(user_id)
            found_username = user_data.get("username")
            break
    
    if not found_user_id:
        await message.answer(f"❌ Пользователь @{username} не найден")
        return
    
    disable_user(found_user_id)
    await message.answer(f"✅ Подписка отключена у @{username}")
    
    try:
        await bot.send_message(
            found_user_id,
            f"⚠️ *Ваша подписка отключена администратором*",
            parse_mode="Markdown"
        )
    except:
        pass

@dp.message(Command("users"))
async def list_users(message: types.Message):
    if message.from_user.id not in ADMIN_IDS:
        await message.answer("❌ Нет прав")
        return
    
    users = load_users()
    if not users:
        await message.answer("📋 Нет пользователей")
        return
    
    text = "📋 *Список пользователей:*\n\n"
    for user_id, data in users.items():
        username = data.get("username", "без username")
        sub = data.get("subscription")
        
        if sub:
            expiry = datetime.fromisoformat(sub["expiry"])
            status = f"✅ до {expiry.strftime('%d.%m.%Y')} ({sub['price']}₽)"
        else:
            status = "❌ без подписки"
        text += f"• {username} (`{user_id}`) - {status}\n"
    
    await message.answer(text, parse_mode="Markdown")

@dp.message(Command("admin"))
async def show_admins(message: types.Message):
    if message.from_user.id not in ADMIN_IDS:
        await message.answer("❌ Нет прав")
        return
    
    text = "👑 *Список администраторов:*\n\n"
    for admin_id in ADMIN_IDS:
        text += f"• `{admin_id}`\n"
    
    await message.answer(text, parse_mode="Markdown")

# --- Запуск ---
async def main():
    print("✅ Бот запущен!")
    print(f"👑 Администраторы: {ADMIN_IDS}")
    print("📝 Система отслеживания username включена")
    print("⏰ Фоновая проверка подписок запущена")
    
    asyncio.create_task(check_expired_subscriptions())
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())