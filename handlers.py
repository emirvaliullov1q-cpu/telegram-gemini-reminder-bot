import logging
from datetime import datetime
from aiogram import Router, F, Bot
from aiogram.enums import ChatAction
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, CallbackQuery
from aiogram.utils.chat_action import ChatActionSender

import database
from gemini_client import parse_user_message_with_gemini
from keyboards import main_reply_keyboard, create_delete_tasks_keyboard

logger = logging.getLogger(__name__)
router = Router()


@router.message(CommandStart())
async def handle_start(message: Message):
    """Приветственное сообщение при команде /start."""
    user_name = message.from_user.first_name if message.from_user else "друг"
    welcome_text = (
        f"Привет, {user_name}! Рад знакомству! ✨😊\n\n"
        f"Я твой дружелюбный умный помощник для управления задачами и напоминаниями.\n\n"
        f"💡 <b>Как мной пользоваться:</b>\n"
        f"Просто напиши мне задачу обычным языком, например:\n"
        f"• <i>«Напомни завтра в 15:00 сходить к врачу»</i>\n"
        f"• <i>«Купить продукты сегодня в 19:30»</i>\n"
        f"• <i>«Через 45 минут выключить духовку»</i>\n"
        f"• <i>«В понедельник в 10:00 важная планерка»</i>\n\n"
        f"Я всё пойму, сохраню и пришлю тебе напоминание точно в срок! ⏰\n\n"
        f"Используй кнопки внизу, чтобы управлять делами в любой момент 👇"
    )
    await message.answer(welcome_text, reply_markup=main_reply_keyboard, parse_mode="HTML")


@router.message(Command("help"))
@router.message(F.text == "ℹ️ Помощь")
async def handle_help(message: Message):
    """Справка по возможностям бота."""
    help_text = (
        "🌸 <b>Как я могу тебе помочь:</b>\n\n"
        "1. <b>Создание напоминания:</b>\n"
        "Напиши сообщение в свободной форме с датой или временем:\n"
        "• <i>«Завтра в 14:00 созвон по проекту»</i>\n"
        "• <i>«Через 2 часа выпить воды»</i>\n"
        "• <i>«28 августа в 11:30 поздравить коллегу»</i>\n\n"
        "2. <b>Кнопки управления:</b>\n"
        "• 📋 <b>Все задачи</b> — полный список твоих активных дел.\n"
        "• 📅 <b>Задачи на сегодня</b> — список дел, запланированных на текущий день.\n"
        "• 🗑 <b>Удалить задачу</b> — интерактивный список, где можно удалить любое дело в один клик.\n\n"
        "Если у тебя есть вопрос или хочется поболтать — просто напиши мне! 😊"
    )
    await message.answer(help_text, reply_markup=main_reply_keyboard, parse_mode="HTML")


@router.message(F.text == "📋 Посмотреть все задачи")
async def handle_view_all_tasks(message: Message):
    """Показывает все активные задачи пользователя."""
    tasks = await database.get_active_tasks(message.from_user.id)
    if not tasks:
        await message.answer(
            "Твой список задач пуст! ✨\nНапиши мне любое дело со временем, и я его сохраню 😊",
            reply_markup=main_reply_keyboard
        )
        return

    text = "📋 <b>Твои активные задачи:</b>\n\n"
    for i, task in enumerate(tasks, start=1):
        text += f"{i}. ⏰ <b>{task['remind_at']}</b> — {task['task_text']}\n"
    
    text += "\nВсего задач: " + str(len(tasks)) + " 📝"
    await message.answer(text, reply_markup=main_reply_keyboard, parse_mode="HTML")


@router.message(F.text == "📅 Задачи на сегодня")
async def handle_view_today_tasks(message: Message):
    """Показывает задачи на сегодня."""
    today_str = datetime.now().strftime("%Y-%m-%d")
    tasks = await database.get_today_tasks(message.from_user.id, today_str)

    if not tasks:
        await message.answer(
            "На сегодня активных задач нет! ☀️\nОтличный день для отдыха или новых свершений 😊",
            reply_markup=main_reply_keyboard
        )
        return

    text = f"📅 <b>Планы на сегодня ({datetime.now().strftime('%d.%m.%Y')}):</b>\n\n"
    for i, task in enumerate(tasks, start=1):
        time_part = task['remind_at'].split(" ")[1][:5] if " " in task['remind_at'] else task['remind_at']
        text += f"{i}. ⏰ <b>{time_part}</b> — {task['task_text']}\n"

    await message.answer(text, reply_markup=main_reply_keyboard, parse_mode="HTML")


@router.message(F.text == "🗑 Удалить задачу")
async def handle_delete_tasks_menu(message: Message):
    """Отправляет клавиатуру со списком задач для удаления."""
    tasks = await database.get_active_tasks(message.from_user.id)
    if not tasks:
        await message.answer(
            "Список задач пуст, удалять пока нечего! 😊",
            reply_markup=main_reply_keyboard
        )
        return

    keyboard = create_delete_tasks_keyboard(tasks)
    await message.answer(
        "Выбери задачу, которую хочешь удалить, нажав на кнопку ниже: 🗑",
        reply_markup=keyboard
    )


@router.callback_query(F.data.startswith("del:"))
async def handle_delete_task_callback(callback: CallbackQuery):
    """Обрабатывает удаление конкретной задачи по кнопке."""
    task_id = int(callback.data.split(":")[1])
    success = await database.delete_task(task_id, callback.from_user.id)

    if success:
        await callback.answer("Задача успешно удалена! ✨", show_alert=False)
    else:
        await callback.answer("Задача уже была удалена или не найдена.", show_alert=False)

    # Обновляем список задач
    tasks = await database.get_active_tasks(callback.from_user.id)
    if tasks:
        new_keyboard = create_delete_tasks_keyboard(tasks)
        try:
            await callback.message.edit_reply_markup(reply_markup=new_keyboard)
        except Exception:
            pass
    else:
        try:
            await callback.message.edit_text("Все задачи удалены! Список пуст 🌸", reply_markup=None)
        except Exception:
            pass


@router.callback_query(F.data == "close_delete_menu")
async def handle_close_delete_menu(callback: CallbackQuery):
    """Закрывает меню удаления задач."""
    await callback.answer()
    try:
        await callback.message.delete()
    except Exception:
        await callback.message.edit_text("Меню закрыто ✨")


@router.message(F.text)
async def handle_natural_language_message(message: Message, bot: Bot):
    """Обрабатывает естественный язык пользователя через Gemini."""
    # Показываем статус "печатает..." в чате
    async with ChatActionSender(bot=bot, chat_id=message.chat.id, action=ChatAction.TYPING):
        current_dt = datetime.now()
        ai_result = await parse_user_message_with_gemini(message.text, current_dt)

    is_task = ai_result.get("is_task", False)
    task_text = ai_result.get("task_text")
    remind_at = ai_result.get("remind_at")
    friendly_reply = ai_result.get("friendly_reply", "")

    if is_task and task_text and remind_at:
        # Сохраняем задачу в базу данных
        task_id = await database.add_task(
            user_id=message.from_user.id,
            task_text=task_text,
            remind_at=remind_at
        )
        logger.info(f"Добавлена задача #{task_id} для пользователя {message.from_user.id}: {task_text} на {remind_at}")
        
        reply_message = (
            f"{friendly_reply}\n\n"
            f"📌 <b>Дело:</b> {task_text}\n"
            f"⏰ <b>Время напоминания:</b> {remind_at}"
        )
        await message.answer(reply_message, reply_markup=main_reply_keyboard, parse_mode="HTML")
    else:
        # Обычный дружелюбный ответ или пояснение
        await message.answer(friendly_reply, reply_markup=main_reply_keyboard)
