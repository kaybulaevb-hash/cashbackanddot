from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

from app.config import settings
from app.handlers import admin, user
from app.logging_config import setup_logging
from app.middlewares.db import DbSessionMiddleware


async def main() -> None:
    setup_logging()
    logger = logging.getLogger(__name__)

    bot = Bot(token=settings.bot_token)
    dp = Dispatcher(storage=MemoryStorage())
    dp.message.middleware(DbSessionMiddleware())
    dp.callback_query.middleware(DbSessionMiddleware())

    dp.include_router(user.router)
    dp.include_router(admin.router)

    logger.info("bot_started")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
