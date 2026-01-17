from __future__ import annotations

import io
import logging
from datetime import datetime

from aiogram import Bot, F, Router
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Document, Message, PhotoSize
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.fsm import UserFlow
from app.models import Platform, Product, Session, SessionStatus, Step
from app.services.reservations import ensure_user, expire_sessions, reserve_product
from app.services.storage import StorageService
from app.utils.rate_limit import RateLimiter

logger = logging.getLogger(__name__)
router = Router()
rate_limiter = RateLimiter(min_interval=settings.rate_limit_per_second)
storage = StorageService()


async def _get_active_session(db: AsyncSession, user_id: int) -> Session | None:
    result = await db.execute(
        select(Session).where(
            Session.user_id == user_id,
            Session.status.in_([SessionStatus.active, SessionStatus.need_more]),
        )
    )
    return result.scalar_one_or_none()


@router.message(CommandStart())
async def start(message: Message, state: FSMContext) -> None:
    await state.clear()
    keyboard = InlineKeyboardBuilder()
    keyboard.button(text="WB", callback_data="platform:WB")
    keyboard.button(text="Ozon", callback_data="platform:Ozon")
    await message.answer(
        "Выберите площадку:",
        reply_markup=keyboard.as_markup(),
    )
    await state.set_state(UserFlow.choose_platform)


@router.callback_query(F.data.startswith("platform:"))
async def choose_platform(
    query: CallbackQuery, state: FSMContext, db: AsyncSession
) -> None:
    platform_value = query.data.split(":", 1)[1]
    platform = Platform(platform_value)
    await state.update_data(platform=platform.value)

    await expire_sessions(db)
    await db.commit()

    products = (
        await db.execute(
            select(Product)
            .where(Product.platform == platform)
            .where(Product.paused.is_(False))
            .where(Product.stock > 0)
        )
    ).scalars().all()

    if not products:
        await query.message.answer("Нет доступных товаров на этой площадке.")
        await query.answer()
        return

    keyboard = InlineKeyboardBuilder()
    for product in products:
        keyboard.button(text=product.name, callback_data=f"product:{product.id}")
    keyboard.adjust(1)
    await query.message.answer("Выберите товар:", reply_markup=keyboard.as_markup())
    await state.set_state(UserFlow.choose_product)
    await query.answer()


@router.callback_query(F.data.startswith("product:"))
async def choose_product(
    query: CallbackQuery, state: FSMContext, db: AsyncSession
) -> None:
    product_id = int(query.data.split(":", 1)[1])
    user = await ensure_user(db, query.from_user.id, query.from_user.username)
    if user.is_banned:
        await query.message.answer("Вы заблокированы.")
        await query.answer()
        return

    active_session = await _get_active_session(db, user.id)
    if active_session:
        await query.message.answer("У вас уже есть активная заявка.")
        await query.answer()
        return

    product = await db.get(Product, product_id)
    if not product or product.paused or product.stock <= 0:
        await query.message.answer("Товар недоступен.")
        await query.answer()
        return

    session = await reserve_product(db, user, product)
    await db.commit()

    await state.update_data(session_id=session.id)
    await send_step_instruction(query.message, db, session)
    await state.set_state(UserFlow.upload_step)
    await query.answer()


async def send_step_instruction(message: Message, db: AsyncSession, session: Session) -> None:
    step = (
        await db.execute(
            select(Step)
            .where(Step.product_id == session.product_id)
            .where(Step.step_order == session.current_step)
        )
    ).scalar_one_or_none()
    if not step:
        await message.answer("Шаги не настроены. Обратитесь к администратору.")
        return
    text = f"Шаг {step.step_order}: {step.title}\n\n{step.instruction}"
    await message.answer(text)


async def _handle_upload(message: Message, db: AsyncSession, bot: Bot) -> None:
    if not rate_limiter.allow(message.from_user.id):
        await message.answer("Слишком часто. Подождите секунду.")
        return

    user = await ensure_user(db, message.from_user.id, message.from_user.username)
    if user.is_banned:
        await message.answer("Вы заблокированы.")
        return

    session_obj = await _get_active_session(db, user.id)
    if not session_obj:
        await message.answer("Нет активной заявки. Нажмите /start.")
        return

    if session_obj.reserved_until < datetime.utcnow():
        session_obj.status = SessionStatus.expired
        product = await db.get(Product, session_obj.product_id)
        if product:
            product.stock += 1
        await db.commit()
        await message.answer("Резерв истек. Начните снова: /start")
        return

    step = (
        await db.execute(
            select(Step)
            .where(Step.product_id == session_obj.product_id)
            .where(Step.step_order == session_obj.current_step)
        )
    ).scalar_one_or_none()

    if not step:
        await message.answer("Шаг не найден. Обратитесь к администратору.")
        return

    if message.photo:
        file = message.photo[-1]
        file_type = "photo"
    elif message.document:
        file = message.document
        file_type = "document"
    else:
        await message.answer("Пришлите скриншот фото или файлом.")
        return

    file_info = await bot.get_file(file.file_id)
    buffer = io.BytesIO()
    await bot.download(file_info, buffer)
    buffer.seek(0)

    filename = f"step_{step.step_order}_{file.file_unique_id}"
    path = await storage.save_file(session_obj.id, filename, buffer)

    from app.models import Submission

    submission = Submission(
        session_id=session_obj.id,
        step_id=step.id,
        file_id=file.file_id,
        file_unique_id=file.file_unique_id,
        file_path=path,
        file_type=file_type,
    )
    db.add(submission)

    session_obj.current_step += 1
    await db.commit()

    await notify_admin(bot, session_obj.id, step.step_order, message, file)

    next_step = (
        await db.execute(
            select(Step)
            .where(Step.product_id == session_obj.product_id)
            .where(Step.step_order == session_obj.current_step)
        )
    ).scalar_one_or_none()

    if not next_step:
        session_obj.status = SessionStatus.completed
        await db.commit()
        await message.answer("Спасибо! Заявка отправлена на проверку.")
        return

    await message.answer(
        f"Шаг {next_step.step_order}: {next_step.title}\n\n{next_step.instruction}"
    )


async def notify_admin(
    bot: Bot,
    session_id: int,
    step_order: int,
    message: Message,
    file: PhotoSize | Document,
) -> None:
    keyboard = InlineKeyboardBuilder()
    keyboard.button(text="Approve", callback_data=f"admin:approve:{session_id}")
    keyboard.button(text="Reject", callback_data=f"admin:reject:{session_id}")
    keyboard.button(text="Need more", callback_data=f"admin:need_more:{session_id}")
    keyboard.adjust(3)

    caption = (
        "Новая заявка\n"
        f"Session: {session_id}\n"
        f"User: {message.from_user.id} (@{message.from_user.username})\n"
        f"Step: {step_order}"
    )

    if isinstance(file, PhotoSize):
        await bot.send_photo(
            settings.admin_chat_id,
            photo=file.file_id,
            caption=caption,
            reply_markup=keyboard.as_markup(),
        )
    else:
        await bot.send_document(
            settings.admin_chat_id,
            document=file.file_id,
            caption=caption,
            reply_markup=keyboard.as_markup(),
        )


@router.message(F.photo)
async def handle_photo(message: Message, db: AsyncSession, bot: Bot) -> None:
    await _handle_upload(message, db, bot)


@router.message(F.document)
async def handle_document(message: Message, db: AsyncSession, bot: Bot) -> None:
    await _handle_upload(message, db, bot)
