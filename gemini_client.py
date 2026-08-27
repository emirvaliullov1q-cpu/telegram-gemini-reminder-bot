import os
import json
import logging
import re
from datetime import datetime
from google import genai
from google.genai import types
from google.genai.errors import APIError

from prompts import SYSTEM_PROMPT

logger = logging.getLogger(__name__)

PRIMARY_MODEL = "gemini-flash-latest"
FALLBACK_MODEL = "gemini-3.5-flash"


def clean_json_response(raw_text: str) -> dict:
    """Очищает ответ модели от markdown-тегов и преобразует в словарь."""
    text = raw_text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)
    
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        text = match.group(0)
        
    return json.loads(text)


async def generate_with_model(client: genai.Client, model_name: str, prompt_text: str) -> str:
    """Отправляет асинхронный запрос к указанной модели Gemini."""
    config = types.GenerateContentConfig(
        system_instruction=SYSTEM_PROMPT,
        temperature=0.3,
        response_mime_type="application/json"
    )
    response = await client.aio.models.generate_content(
        model=model_name,
        contents=prompt_text,
        config=config
    )
    return response.text or ""


async def parse_user_message_with_gemini(user_message: str, current_dt: datetime) -> dict:
    """
    Анализирует сообщение пользователя через Google Gemini.
    Основная модель: gemini-flash-latest.
    При ошибке 503 (Service Unavailable) повторяет запрос с моделью gemini-3.5-flash.
    """
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        logger.error("GEMINI_API_KEY не установлен в .env")
        return {
            "is_task": False,
            "task_text": None,
            "remind_at": None,
            "friendly_reply": "Ой, кажется, у меня не настроен ключ Gemini API. Пожалуйста, проверь файл .env! 🌸"
        }

    formatted_dt = current_dt.strftime("%Y-%m-%d %H:%M:%S (%A)")
    full_prompt = f"CURRENT_DATETIME: {formatted_dt}\nUSER_MESSAGE: {user_message}"

    client = genai.Client(api_key=api_key)
    current_model = PRIMARY_MODEL
    logger.info(f"Запрос к Gemini (модель: {current_model})...")

    raw_response = ""
    try:
        raw_response = await generate_with_model(client, current_model, full_prompt)
    except APIError as api_err:
        # Проверяем ошибку 503 или Service Unavailable
        if api_err.code == 503 or "503" in str(api_err) or "UNAVAILABLE" in str(api_err):
            logger.warning(f"Ошибка 503 от {PRIMARY_MODEL}. Повторяю запрос с {FALLBACK_MODEL}...")
            current_model = FALLBACK_MODEL
            try:
                raw_response = await generate_with_model(client, current_model, full_prompt)
            except Exception as fallback_err:
                logger.error(f"Ошибка при обращении к {FALLBACK_MODEL}: {fallback_err}")
                return {
                    "is_task": False,
                    "task_text": None,
                    "remind_at": None,
                    "friendly_reply": "Сервер Gemini временно перегружен (503). Попробуй повторить через минутку! ✨"
                }
        else:
            logger.error(f"APIError от Gemini: {api_err}")
            return {
                "is_task": False,
                "task_text": None,
                "remind_at": None,
                "friendly_reply": "Произошла ошибка при обращении к Gemini. Попробуй чуть позже! 😊"
            }
    except Exception as e:
        logger.warning(f"Исключение при вызове {PRIMARY_MODEL}: {e}. Попытка переключения на {FALLBACK_MODEL}...")
        current_model = FALLBACK_MODEL
        try:
            raw_response = await generate_with_model(client, current_model, full_prompt)
        except Exception as fallback_err:
            logger.error(f"Ошибка при вызове {FALLBACK_MODEL}: {fallback_err}")
            return {
                "is_task": False,
                "task_text": None,
                "remind_at": None,
                "friendly_reply": "Ой, что-то пошло не так при обработке сообщения. Попробуй еще разок! 🌸"
            }

    try:
        data = clean_json_response(raw_response)
        return {
            "is_task": bool(data.get("is_task", False)),
            "task_text": data.get("task_text"),
            "remind_at": data.get("remind_at"),
            "friendly_reply": data.get("friendly_reply", "Задача принята! ✨")
        }
    except Exception as parse_err:
        logger.error(f"Ошибка парсинга JSON ответа ({raw_response}): {parse_err}")
        return {
            "is_task": False,
            "task_text": None,
            "remind_at": None,
            "friendly_reply": raw_response if len(raw_response) < 300 else "Я услышал тебя, но не смог выделить точное время. Уточни, пожалуйста, дату и час! 🌸"
        }
