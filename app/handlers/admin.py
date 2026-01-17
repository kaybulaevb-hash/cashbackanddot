from __future__ import annotations

import logging

from aiogram import Bot, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models import Product, Session, SessionStatus, User

logger = logging.getLogger(__name__)
router = Router()


def _is_admin(message: Message) -> bool:
    return message.chat.id == settings.admin_chat_id


@router.message(Command("stock"))
async def stock(message: Message, db: AsyncSession) -> None:
    if not _is_admin(message):
        return
    products = (await db.execute(select(Product))).scalars().all()
    if not products:
        await message.answer("Товары не настроены.")
        return
    lines = [
        f"{item.key} ({item.name}) [{item.platform.value}]: {item.stock} | paused={item.paused}"
        for item in products
    ]
    await message.answer("\n".join(lines))


@router.message(Command("setstock"))
async def set_stock(message: Message, db: AsyncSession) -> None:
    if not _is_admin(message):
        return
    parts = message.text.split()
    if len(parts) != 3:
        await message.answer("Использование: /setstock <key> <n>")
        return
    key, qty = parts[1], parts[2]
    try:
        qty_value = int(qty)
    except ValueError:
        await message.answer("Количество должно быть числом.")
        return
    product = (await db.execute(select(Product).where(Product.key == key))).scalar_one_or_none()
    if not product:
        await message.answer("Товар не найден.")
        return
    product.stock = qty_value
    await db.commit()
    await message.answer("Остаток обновлен.")


@router.message(Command("pause"))
async def pause_product(message: Message, db: AsyncSession) -> None:
    if not _is_admin(message):
        return
    parts = message.text.split()
    if len(parts) != 2:
        await message.answer("Использование: /pause <key>")
        return
    key = parts[1]
    product = (await db.execute(select(Product).where(Product.key == key))).scalar_one_or_none()
    if not product:
        await message.answer("Товар не найден.")
        return
    product.paused = True
    await db.commit()
    await message.answer("Товар на паузе.")


@router.message(Command("resume"))
async def resume_product(message: Message, db: AsyncSession) -> None:
    if not _is_admin(message):
        return
    parts = message.text.split()
    if len(parts) != 2:
        await message.answer("Использование: /resume <key>")
        return
    key = parts[1]
    product = (await db.execute(select(Product).where(Product.key == key))).scalar_one_or_none()
    if not product:
        await message.answer("Товар не найден.")
        return
    product.paused = False
    await db.commit()
    await message.answer("Товар активен.")


@router.message(Command("users"))
async def list_users(message: Message, db: AsyncSession) -> None:
    if not _is_admin(message):
        return
    users = (await db.execute(select(User))).scalars().all()
    if not users:
        await message.answer("Пользователи отсутствуют.")
        return
    lines = [f"{item.tg_id} @{item.username} banned={item.is_banned}" for item in users]
    await message.answer("\n".join(lines))


@router.message(Command("ban"))
async def ban_user(message: Message, db: AsyncSession) -> None:
    if not _is_admin(message):
        return
    parts = message.text.split()
    if len(parts) != 2:
        await message.answer("Использование: /ban <tg_id>")
        return
    try:
        tg_id = int(parts[1])
    except ValueError:
        await message.answer("ID должен быть числом.")
        return
    user = (await db.execute(select(User).where(User.tg_id == tg_id))).scalar_one_or_none()
    if not user:
        await message.answer("Пользователь не найден.")
        return
    user.is_banned = True
    await db.commit()
    await message.answer("Пользователь заблокирован.")


@router.callback_query(lambda call: call.data and call.data.startswith("admin:"))
async def admin_action(call: CallbackQuery, db: AsyncSession, bot: Bot) -> None:
    if call.message.chat.id != settings.admin_chat_id:
        await call.answer("Недостаточно прав", show_alert=True)
        return
    _, action, session_id = call.data.split(":", 2)
    session_obj = await db.get(Session, int(session_id))
    if not session_obj:
        await call.answer("Заявка не найдена", show_alert=True)
        return
    if action == "approve":
        session_obj.status = SessionStatus.completed
        user_message = "Ваша заявка одобрена ✅"
    elif action == "reject":
        session_obj.status = SessionStatus.rejected
        user_message = "Ваша заявка отклонена ❌"
    else:
        session_obj.status = SessionStatus.need_more
        user_message = "Нужны дополнительные скриншоты. Продолжите отправку."
    await db.commit()
    user = await db.get(User, session_obj.user_id)
    if user:
        await bot.send_message(user.tg_id, user_message)
    await call.message.reply(f"Статус заявки {session_id}: {session_obj.status.value}")
    await call.answer()
