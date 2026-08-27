from aiogram.types import (
    ReplyKeyboardMarkup,
    KeyboardButton,
    InlineKeyboardMarkup,
    InlineKeyboardButton
)

# Главное меню с удобными постоянными кнопками
main_reply_keyboard = ReplyKeyboardMarkup(
    keyboard=[
        [
            KeyboardButton(text="📋 Посмотреть все задачи"),
            KeyboardButton(text="📅 Задачи на сегодня")
        ],
        [
            KeyboardButton(text="🗑 Удалить задачу"),
            KeyboardButton(text="ℹ️ Помощь")
        ]
    ],
    resize_keyboard=True,
    is_persistent=True,
    input_field_placeholder="Напиши задачу или нажми кнопку..."
)


def create_delete_tasks_keyboard(tasks: list[dict]) -> InlineKeyboardMarkup:
    """Создает инлайн-клавиатуру со списком задач для удаления."""
    buttons = []
    for task in tasks:
        # Форматируем текст кнопки: краткое время и обрезка текста если слишком длинный
        remind_time = task["remind_at"][5:16] if len(task["remind_at"]) >= 16 else task["remind_at"]
        title = task["task_text"]
        if len(title) > 25:
            title = title[:22] + "..."
        btn_text = f"❌ [{remind_time}] {title}"
        buttons.append([InlineKeyboardButton(text=btn_text, callback_data=f"del:{task['id']}")])
    
    # Кнопка отмены/закрытия
    buttons.append([InlineKeyboardButton(text="✨ Готово / Закрыть", callback_data="close_delete_menu")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)
