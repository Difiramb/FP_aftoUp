import asyncio
import logging
import os
from datetime import datetime, timedelta

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from playwright.async_api import async_playwright
from vkbottle.bot import Bot as VKBot, Message

# ==========================================
# 1. КОНФИГУРАЦИЯ (читается из переменных окружения Bothost)
# ==========================================
VK_TOKEN = os.environ.get("VK_TOKEN")
ADMIN_ID = os.environ.get("ADMIN_ID")

# Данные для входа на FunPay (НЕ VK!)
FUNPAY_LOGIN = os.environ.get("FUNPAY_LOGIN")
FUNPAY_PASSWORD = os.environ.get("FUNPAY_PASSWORD")

if not all([VK_TOKEN, FUNPAY_LOGIN, FUNPAY_PASSWORD]):
    raise ValueError("Не заданы обязательные переменные: VK_TOKEN, FUNPAY_LOGIN, FUNPAY_PASSWORD")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

vk_bot = VKBot(token=VK_TOKEN)

# Файл для сохранения сессии (cookies), чтобы не логиниться каждый раз
COOKIES_FILE = "funpay_cookies.json"

# ==========================================
# 2. ФУНКЦИЯ ПОДНЯТИЯ ЛОТОВ ЧЕРЕЗ HEADLESS-БРАУЗЕР
# ==========================================
async def raise_lots_via_browser():
    """Запускает headless-браузер, логинится (если нужно) и поднимает лоты."""
    logger.info("🚀 Запуск headless-браузера для поднятия лотов...")
    async with async_playwright() as p:
        # Запускаем Chromium в headless-режиме
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            viewport={"width": 1920, "height": 1080},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
        page = await context.new_page()

        try:
            # Пытаемся загрузить сохранённые cookies
            if os.path.exists(COOKIES_FILE):
                await context.add_cookies(__import__('json').load(open(COOKIES_FILE)))
                logger.info("🍪 Загружены сохранённые cookies.")

            # Переходим на FunPay
            await page.goto("https://funpay.com/", wait_until="networkidle")

            # Проверяем, авторизованы ли мы
            # Если на странице есть кнопка "Войти" или поле логина — значит, сессия не активна
            login_button = page.locator('a[href*="/account/login"]')
            if await login_button.count() > 0:
                logger.info("🔐 Требуется авторизация. Входим по логину и паролю...")
                await page.goto("https://funpay.com/account/login")
                await page.fill('input[name="login"]', FUNPAY_LOGIN)
                await page.fill('input[name="password"]', FUNPAY_PASSWORD)
                # Нажимаем кнопку входа (селектор может отличаться, но обычно это submit)
                await page.click('button[type="submit"]')
                await page.wait_for_load_state("networkidle")
                logger.info("✅ Авторизация выполнена.")

                # Сохраняем cookies для будущих запусков
                cookies = await context.cookies()
                with open(COOKIES_FILE, "w") as f:
                    __import__('json').dump(cookies, f)
                logger.info("💾 Cookies сохранены.")
            else:
                logger.info("✅ Сессия активна, авторизация не требуется.")

            # Переходим на страницу лотов (замените URL на вашу категорию, если нужно)
            # По умолчанию используется общая страница лотов, но лучше указать конкретную.
            # Пример: https://funpay.com/lots/1120/trade
            lots_url = os.environ.get("FUNPAY_LOTS_URL", "https://funpay.com/lots/")
            await page.goto(lots_url, wait_until="networkidle")
            logger.info(f"📄 Открыта страница лотов: {lots_url}")

            # Ищем кнопку поднятия. Селектор зависит от вёрстки.
            # В funpay-automation-tool используется поиск кнопки с текстом "Поднять предложения".
            # Мы попробуем найти её по тексту.
            raise_button = page.locator('button:has-text("Поднять предложения"), a:has-text("Поднять предложения")')
            if await raise_button.count() > 0:
                await raise_button.first.click()
                logger.info("🔼 Нажата кнопка поднятия.")
                # Ждём обработки запроса
                await page.wait_for_timeout(3000)
                # Если появилось модальное окно выбора категорий — отмечаем все и подтверждаем
                # (упрощённая логика, как в funpay-automation-tool)
                modal = page.locator('.modal-content')
                if await modal.count() > 0:
                    checkboxes = modal.locator('input[type="checkbox"]')
                    for i in range(await checkboxes.count()):
                        await checkboxes.nth(i).check()
                    confirm_btn = modal.locator('button:has-text("Подтвердить"), button:has-text("Поднять")')
                    if await confirm_btn.count() > 0:
                        await confirm_btn.first.click()
                        await page.wait_for_timeout(2000)
                logger.info("✅ Лоты успешно подняты.")
            else:
                logger.warning("⚠️ Кнопка поднятия не найдена. Возможно, лоты уже подняты или вёрстка изменилась.")

        except Exception as e:
            logger.error(f"❌ Ошибка в браузере: {e}")
        finally:
            await browser.close()
            logger.info("🔒 Браузер закрыт.")


# ==========================================
# 3. ОБРАБОТЧИК КОМАНД В VK
# ==========================================
@vk_bot.on.message(text=["поднять лоты", "поднимай", "raise", "Поднять лоты", "Поднимай"])
async def manual_raise_handler(message: Message):
    if ADMIN_ID and str(message.from_id) != str(ADMIN_ID):
        await message.answer("⛔ У вас нет прав на управление этим ботом.")
        return
    await message.answer("🚀 Принято! Запускаю headless-браузер и поднимаю лоты...")
    await raise_lots_via_browser()
    await message.answer("✅ Задача выполнена. Проверьте логи на Bothost.")

# ==========================================
# 4. ЗАПУСК
# ==========================================
async def main():
    scheduler = AsyncIOScheduler()
    # Автоматическое поднятие раз в 4 часа (кулдаун FunPay)
    scheduler.add_job(
        raise_lots_via_browser,
        'interval',
        hours=4,
        next_run_time=datetime.now() + timedelta(seconds=30)
    )
    scheduler.start()
    logger.info("⏰ Планировщик запущен. Автоподнятие каждые 4 часа.")
    logger.info("🤖 Запуск VK-бота...")
    await vk_bot.run_polling()

if __name__ == "__main__":
    asyncio.run(main())