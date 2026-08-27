import os
import sys
import asyncio
import logging
from dotenv import load_dotenv

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

import database
from handlers import router
from scheduler import reminder_worker

# Загружаем переменные окружения из .env
load_dotenv()

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - [%(levelname)s] - %(name)s - %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


async def main():
    """Точка входа для запуска бота в режиме long polling."""
    bot_token = os.getenv("BOT_TOKEN")
    if not bot_token:
        logger.error("ОШИБКА: BOT_TOKEN не найден в переменных окружения или файле .env!")
        return

    gemini_key = os.getenv("GEMINI_API_KEY")
    if not gemini_key:
        logger.warning("ВНИМАНИЕ: GEMINI_API_KEY не задан в .env. Ответы ИИ могут быть недоступны.")

    # Инициализация базы данных SQLite
    await database.init_db()

    # Создание экземпляра бота и диспетчера
    bot = Bot(
        token=bot_token.strip(),
        default=DefaultBotProperties(parse_mode=ParseMode.HTML)
    )
    dp = Dispatcher()

    # Регистрация роутеров обработчиков
    dp.include_router(router)

    # Запуск фонового планировщика напоминаний
    reminder_task = asyncio.create_task(reminder_worker(bot))

    logger.info("Бот успешно запущен в режиме Long Polling...")

    try:
        # Удаляем вебхуки перед началом polling и запускаем опрос
        await bot.delete_webhook(drop_pending_updates=True)
        await dp.start_polling(bot)
    finally:
        logger.info("Остановка бота и завершение фоновых задач...")
        reminder_task.cancel()
        await bot.session.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Бот остановлен пользователем.")
