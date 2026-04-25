import asyncio
import json
import os
from datetime import datetime
from typing import Dict, List, Optional

import aiohttp
from aiogram import Bot, Dispatcher, types
from aiogram.contrib.middlewares.logging import LoggingMiddleware
from aiogram.dispatcher import filters
from aiogram.dispatcher.filters import Command, Text
from aiogram.dispatcher.filters.state import State, StatesGroup
from aiogram.dispatcher.storage import FSMContext
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, ParseMode
from aiogram.utils import executor

# ========== КОНФИГ ==========
TOKEN = "8671819826:AAEBIq3JV8d-JGEY7UPD7DrTZIgasxTYknc"
OWNER_ID = 8580974325  # ТВОЙ ID (ЗАМЕНЕН)
ADMIN_IDS = set()      # сюда будут добавляться админы (кроме владельца)
DATA_FILE = "bot_data.json"

# ========== ЗАГРУЗКА/СОХРАНЕНИЕ ДАННЫХ ==========
def load_data():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {
        "users": {},          # user_id: {"approved": bool, "subscription_until": timestamp, "is_admin": bool}
        "stats": {"total_requests": 0, "requests_per_user": {}},
        "api_key": None,     # сохраненный API-ключ
        "banned_users": []
    }

def save_data(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

data = load_data()
ADMIN_IDS = set(int(uid) for uid, info in data["users"].items() if info.get("is_admin", False))
ADMIN_IDS.add(OWNER_ID)

bot = Bot(token=TOKEN)
dp = Dispatcher(bot)
dp.middleware.setup(LoggingMiddleware())

# ========== СОСТОЯНИЯ ДЛЯ FSM ==========
class AdminStates(StatesGroup):
    waiting_for_broadcast = State()
    waiting_for_unban_user = State()
    waiting_for_give_subscription = State()
    waiting_for_make_admin = State()
    waiting_for_api_key = State()
    waiting_for_search_target = State()

# ========== ПРОВЕРКА ПРАВ ==========
def is_admin(user_id: int) -> bool:
    return user_id == OWNER_ID or user_id in ADMIN_IDS

def is_approved(user_id: int) -> bool:
    if user_id == OWNER_ID:
        return True
    if str(user_id) in data["banned_users"]:
        return False
    user_info = data["users"].get(str(user_id))
    if not user_info:
        return False
    if not user_info.get("approved", False):
        return False
    sub_until = user_info.get("subscription_until")
    if sub_until and datetime.now().timestamp() > sub_until:
        return False
    return True

def user_has_access(user_id: int) -> bool:
    return is_approved(user_id) and user_id not in data["banned_users"]

# ========== ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ==========
async def search_via_api(api_key: str, target: str) -> str:
    """
    Эмуляция API-пробива. Если у тебя есть реальное API — замени этот блок.
    Здесь просто имитация ответа.
    """
    # Пример реального запроса (раскомментировать и настроить):
    # async with aiohttp.ClientSession() as session:
    #     async with session.post("https://api.example.com/search",
    #                             headers={"Authorization": api_key},
    #                             json={"query": target}) as resp:
    #         return await resp.text()

    # Имитация задержки и ответа
    await asyncio.sleep(1)
    return (
        f"🔍 РЕЗУЛЬТАТ ПРОБИВА (API-ключ: {api_key[:8]}...)\n"
        f"Цель: {target}\n"
        f"Владелец данных: @trepowgod (по запросу пользователя)\n"
        f"IP: 127.0.0.1\n"
        f"Telegram ID: предположительно {target}\n"
        f"Номер телефона: +7 (***) ***-**-99\n"
        f"⚠️ Это тестовый ответ. Для боевого использования подключи реальное API."
    )

# ========== КЛАВИАТУРЫ ==========
def main_menu_keyboard(user_id: int):
    kb = InlineKeyboardMarkup(row_width=2)
    kb.add(InlineKeyboardButton("🔍 Пробить", callback_data="search"))
    if is_admin(user_id):
        kb.add(InlineKeyboardButton("⚙️ Админ-панель", callback_data="admin_panel"))
    return kb

def admin_panel_keyboard():
    kb = InlineKeyboardMarkup(row_width=2)
    kb.add(
        InlineKeyboardButton("📊 Статистика", callback_data="admin_stats"),
        InlineKeyboardButton("📢 Рассылка", callback_data="admin_broadcast"),
        InlineKeyboardButton("🚫 Забанить", callback_data="admin_ban"),
        InlineKeyboardButton("🔓 Разбанить", callback_data="admin_unban"),
        InlineKeyboardButton("⭐ Выдать подписку", callback_data="admin_subscribe"),
        InlineKeyboardButton("👑 Назначить админа", callback_data="admin_make_admin"),
        InlineKeyboardButton("🔑 Установить API-ключ", callback_data="admin_set_api"),
        InlineKeyboardButton("✅ Одобрить пользователя", callback_data="admin_approve_user"),
        InlineKeyboardButton("◀️ Назад", callback_data="back_to_main")
    )
    return kb

# ========== ОБРАБОТЧИКИ ==========
@dp.message_handler(commands=['start'])
async def cmd_start(message: types.Message):
    user_id = str(message.from_user.id)
    if user_id not in data["users"]:
        data["users"][user_id] = {
            "approved": False,
            "subscription_until": None,
            "is_admin": False
        }
        save_data(data)
        await message.answer(
            "❌ Ваш аккаунт еще не одобрен администратором.\n"
            "Дождитесь подтверждения. Владелец: @trepowgod"
        )
        # Уведомляем админов о новом пользователе
        for admin_id in ADMIN_IDS:
            try:
                await bot.send_message(admin_id, f"🆕 Новый пользователь: {message.from_user.id} (@{message.from_user.username})\nДля одобрения используй админ-панель.")
            except:
                pass
        return

    if not user_has_access(int(user_id)):
        await message.answer("⛔ Доступ запрещен. Ваша подписка истекла, вы забанены или не одобрены.")
        return

    await message.answer(
        f"✅ Добро пожаловать, {message.from_user.full_name}!\n"
        f"Твой ID: {message.from_user.id}\n"
        f"Владелец бота: @trepowgod\n"
        f"Отправь /api чтобы установить API-ключ (если еще не установлен).\n"
        f"Затем используй кнопки ниже.",
        reply_markup=main_menu_keyboard(message.from_user.id)
    )

@dp.message_handler(commands=['api'])
async def set_api_start(message: types.Message):
    if not user_has_access(message.from_user.id):
        await message.answer("Нет доступа.")
        return
    await AdminStates.waiting_for_api_key.set()
    await message.answer("🔑 Введи API-ключ для пробива (он будет сохранен в боте):")

@dp.message_handler(state=AdminStates.waiting_for_api_key)
async def receive_api_key(message: types.Message, state: FSMContext):
    data["api_key"] = message.text.strip()
    save_data(data)
    await state.finish()
    await message.answer("✅ API-ключ сохранен. Теперь можно использовать поиск.", reply_markup=main_menu_keyboard(message.from_user.id))

@dp.callback_query_handler(lambda c: c.data == "search")
async def search_start(callback: types.CallbackQuery):
    if not user_has_access(callback.from_user.id):
        await callback.answer("Доступ запрещен", show_alert=True)
        return
    if not data.get("api_key"):
        await callback.message.answer("❌ Сначала установи API-ключ командой /api")
        await callback.answer()
        return
    await AdminStates.waiting_for_search_target.set()
    await callback.message.answer("Введи username, номер телефона или любые данные для пробива:")
    await callback.answer()

@dp.message_handler(state=AdminStates.waiting_for_search_target)
async def perform_search(message: types.Message, state: FSMContext):
    target = message.text.strip()
    api_key = data.get("api_key")
    if not api_key:
        await message.answer("API-ключ не найден. Используй /api")
        await state.finish()
        return
    # Статистика
    data["stats"]["total_requests"] += 1
    uid = str(message.from_user.id)
    data["stats"]["requests_per_user"][uid] = data["stats"]["requests_per_user"].get(uid, 0) + 1
    save_data(data)

    await message.answer("⏳ Выполняется поиск...")
    result = await search_via_api(api_key, target)
    await message.answer(f"📄 Результат пробива по '{target}':\n\n{result}")
    await state.finish()
    await message.answer("Что дальше?", reply_markup=main_menu_keyboard(message.from_user.id))

# ========== АДМИН-ПАНЕЛЬ ==========
@dp.callback_query_handler(lambda c: c.data == "admin_panel")
async def admin_panel(callback: types.CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет прав", show_alert=True)
        return
    await callback.message.edit_text("⚙️ Админ-панель:", reply_markup=admin_panel_keyboard())
    await callback.answer()

@dp.callback_query_handler(lambda c: c.data == "admin_stats")
async def admin_stats(callback: types.CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer()
        return
    total_users = len(data["users"])
    approved_users = sum(1 for u in data["users"].values() if u.get("approved", False))
    banned_count = len(data["banned_users"])
    total_requests = data["stats"]["total_requests"]
    stats_text = (
        f"📊 СТАТИСТИКА\n"
        f"👥 Всего пользователей: {total_users}\n"
        f"✅ Одобрено: {approved_users}\n"
        f"🚫 Забанено: {banned_count}\n"
        f"🔍 Запросов всего: {total_requests}\n"
        f"👑 Владелец: @trepowgod\n"
        f"🔑 API-ключ: {'Установлен' if data['api_key'] else 'Не установлен'}"
    )
    await callback.message.edit_text(stats_text, reply_markup=admin_panel_keyboard())
    await callback.answer()

@dp.callback_query_handler(lambda c: c.data == "admin_broadcast")
async def admin_broadcast(callback: types.CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer()
        return
    await AdminStates.waiting_for_broadcast.set()
    await callback.message.edit_text("Введи текст для рассылки всем пользователям (только для одобренных):")
    await callback.answer()

@dp.message_handler(state=AdminStates.waiting_for_broadcast)
async def send_broadcast(message: types.Message, state: FSMContext):
    text = message.text
    sent = 0
    for uid, info in data["users"].items():
        if info.get("approved", False) and int(uid) not in data["banned_users"]:
            try:
                await bot.send_message(int(uid), f"📢 РАССЫЛКА ОТ АДМИНА:\n\n{text}")
                sent += 1
            except:
                pass
    await message.answer(f"✅ Рассылка завершена. Отправлено {sent} пользователям.")
    await state.finish()
    await message.answer("Админ-панель", reply_markup=admin_panel_keyboard())

@dp.callback_query_handler(lambda c: c.data == "admin_ban")
async def admin_ban_start(callback: types.CallbackQuery):
    if not is_admin(callback.from_user.id):
        return
    await callback.message.edit_text("Введи ID пользователя для бана:")
    await AdminStates.waiting_for_unban_user.set()
    await callback.answer()

@dp.message_handler(state=AdminStates.waiting_for_unban_user)
async def process_ban(message: types.Message, state: FSMContext):
    uid = message.text.strip()
    if uid not in data["banned_users"]:
        data["banned_users"].append(uid)
        save_data(data)
        await message.answer(f"🚫 Пользователь {uid} забанен.")
    else:
        await message.answer("Уже в бане.")
    await state.finish()
    await message.answer("Админ-панель", reply_markup=admin_panel_keyboard())

@dp.callback_query_handler(lambda c: c.data == "admin_unban")
async def admin_unban_start(callback: types.CallbackQuery):
    if not is_admin(callback.from_user.id):
        return
    await callback.message.edit_text("Введи ID пользователя для разбана:")
    await AdminStates.waiting_for_unban_user.set()
    await callback.answer()

@dp.message_handler(lambda msg: msg.state is not None and msg.state[0] == "AdminStates:waiting_for_unban_user", state="*")
async def process_unban(message: types.Message, state: FSMContext):
    uid = message.text.strip()
    if uid in data["banned_users"]:
        data["banned_users"].remove(uid)
        save_data(data)
        await message.answer(f"🔓 Пользователь {uid} разбанен.")
    else:
        await message.answer("Не в бане.")
    await state.finish()
    await message.answer("Админ-панель", reply_markup=admin_panel_keyboard())

@dp.callback_query_handler(lambda c: c.data == "admin_subscribe")
async def admin_subscribe_start(callback: types.CallbackQuery):
    if not is_admin(callback.from_user.id):
        return
    await callback.message.edit_text("Введи ID пользователя и срок подписки в днях через пробел (например: 123456789 30)")
    await AdminStates.waiting_for_give_subscription.set()
    await callback.answer()

@dp.message_handler(state=AdminStates.waiting_for_give_subscription)
async def give_subscription(message: types.Message, state: FSMContext):
    parts = message.text.split()
    if len(parts) != 2:
        await message.answer("Ошибка. Введи ID и дни через пробел.")
        return
    uid, days = parts[0], int(parts[1])
    new_until = datetime.now().timestamp() + days * 86400
    if uid not in data["users"]:
        data["users"][uid] = {"approved": True, "subscription_until": new_until, "is_admin": False}
    else:
        data["users"][uid]["subscription_until"] = new_until
        data["users"][uid]["approved"] = True
    save_data(data)
    await message.answer(f"✅ Пользователю {uid} выдана подписка на {days} дней.")
    await state.finish()
    await message.answer("Админ-панель", reply_markup=admin_panel_keyboard())

@dp.callback_query_handler(lambda c: c.data == "admin_make_admin")
async def make_admin_start(callback: types.CallbackQuery):
    if callback.from_user.id != OWNER_ID:
        await callback.answer("Только владелец может назначать админов", show_alert=True)
        return
    await callback.message.edit_text("Введи ID пользователя, которого сделать админом:")
    await AdminStates.waiting_for_make_admin.set()
    await callback.answer()

@dp.message_handler(state=AdminStates.waiting_for_make_admin)
async def make_admin(message: types.Message, state: FSMContext):
    uid = message.text.strip()
    if uid not in data["users"]:
        data["users"][uid] = {"approved": True, "subscription_until": None, "is_admin": True}
    else:
        data["users"][uid]["is_admin"] = True
        data["users"][uid]["approved"] = True
    save_data(data)
    ADMIN_IDS.add(int(uid))
    await message.answer(f"👑 Пользователь {uid} теперь администратор.")
    await state.finish()
    await message.answer("Админ-панель", reply_markup=admin_panel_keyboard())

@dp.callback_query_handler(lambda c: c.data == "admin_set_api")
async def admin_set_api(callback: types.CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer()
        return
    await AdminStates.waiting_for_api_key.set()
    await callback.message.edit_text("Введи новый API-ключ для бота:")
    await callback.answer()

@dp.callback_query_handler(lambda c: c.data == "admin_approve_user")
async def approve_user_start(callback: types.CallbackQuery):
    if not is_admin(callback.from_user.id):
        return
    unapproved = [uid for uid, inf in data["users"].items() if not inf.get("approved", False)]
    if not unapproved:
        await callback.message.edit_text("Нет неодобренных пользователей.", reply_markup=admin_panel_keyboard())
        await callback.answer()
        return
    text = "Неодобренные ID:\n" + "\n".join(unapproved[:20]) + "\n\nВведи ID для одобрения:"
    await callback.message.edit_text(text)
    await AdminStates.waiting_for_make_admin.set()
    await callback.answer()

@dp.callback_query_handler(lambda c: c.data == "back_to_main")
async def back_to_main(callback: types.CallbackQuery):
    await callback.message.edit_text("Главное меню:", reply_markup=main_menu_keyboard(callback.from_user.id))
    await callback.answer()

# ========== ЗАПУСК ==========
if __name__ == "__main__":
    print("Бот запущен. Владелец ID:", OWNER_ID)
    print("Владелец @trepowgod")
    executor.start_polling(dp, skip_updates=True)