import asyncio
import logging
import os
from datetime import datetime, timedelta

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fpx import FunPayTools
from vkbottle.bot import Bot as VKBot, Message

# --- КОНФИГУРАЦИЯ ---
VK_TOKEN = os.environ.get("VK_TOKEN")
FUNPAY_GOLDEN_KEY = os.environ.get("FUNPAY_GOLDEN_KEY")
ADMIN_ID = os.environ.get("ADMIN_ID")

if not VK_TOKEN:
    raise ValueError("Не задана переменная VK_TOKEN")
if not FUNPAY_GOLDEN_KEY:
    raise ValueError("Не задана переменная FUNPAY_GOLDEN_KEY")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Инициализация FunPayTools с вашим golden_key
fp = FunPayTools(FUNPAY_GOLDEN_KEY)
vk_bot = VKBot(token=VK_TOKEN)

async def raise_all_lots():
    """Реальное поднятие всех лотов на FunPay."""
    logger.info(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Запуск поднятия лотов...")
    try:
        # Вот он — реальный вызов!
        await fp.account.lot.raise_lots()
        logger.info("✅ Все лоты успешно подняты.")
    except Exception as e:
        logger.error(f"❌ Ошибка при поднятии лотов: {e}")

@vk_bot.on.message(text=["поднять лоты", "raise", "Поднять лоты", "Поднять"])
async def manual_raise_handler(message: Message):
    if ADMIN_ID and str(message.from_id) != str(ADMIN_ID):
        await message.answer("⛔ У вас нет прав на управление этим ботом.")
        return
    await message.answer("🚀 Запускаю процесс поднятия лотов...")
    await raise_all_lots()
    await message.answer("✅ Процесс завершён. Проверьте логи.")

async def main():
    scheduler = AsyncIOScheduler()
    scheduler.add_job(
        raise_all_lots,
        'interval',
        hours=2,
        next_run_time=datetime.now() + timedelta(seconds=10)
    )
    scheduler.start()
    logger.info("⏰ Планировщик запущен. Автоподнятие каждые 2 часа.")
    logger.info("🤖 Запуск VK-бота...")
    await vk_bot.run_polling()

if __name__ == "__main__":
    asyncio.run(main())
