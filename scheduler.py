import asyncio
import logging
from datetime import datetime
from aiogram import Bot
from database import get_pending_reminders, mark_task_completed

logger = logging.getLogger(__name__)


async def reminder_worker(bot: Bot, check_interval_seconds: int = 15):
    """
    Фоновый воркер, который периодически проверяет базу данных
    на наличие задач, время напоминания которых наступило.
    """
    logger.info("Фоновый планировщик напоминаний запущен.")
    while True:
        try:
            now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            pending_tasks = await get_pending_reminders(now_str)

            for task in pending_tasks:
                task_id = task["id"]
                user_id = task["user_id"]
                task_text = task["task_text"]

                message_text = (
                    f"⏰ <b>Напоминание о задаче!</b>\n\n"
                    f"📝 <b>Дело:</b> {task_text}\n\n"
                    f"Желаю отличного настроения и продуктивности! ✨😊"
                )

                try:
                    await bot.send_message(chat_id=user_id, text=message_text, parse_mode="HTML")
                    logger.info(f"Напоминание отправлено пользователю {user_id} по задаче #{task_id}")
                except Exception as send_err:
                    logger.error(f"Не удалось отправить напоминание пользователю {user_id}: {send_err}")
                finally:
                    # В любом случае отмечаем задачу как обработанную, чтобы избежать спама
                    await mark_task_completed(task_id)

        except asyncio.CancelledError:
            logger.info("Планировщик напоминаний остановлен.")
            break
        except Exception as e:
            logger.error(f"Ошибка в цикле планировщика: {e}")

        await asyncio.sleep(check_interval_seconds)
