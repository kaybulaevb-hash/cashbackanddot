from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models import Product, Session, SessionStatus, User


async def ensure_user(session: AsyncSession, tg_id: int, username: str | None) -> User:
    result = await session.execute(select(User).where(User.tg_id == tg_id))
    user = result.scalar_one_or_none()
    if user:
        user.username = username
        return user
    user = User(tg_id=tg_id, username=username)
    session.add(user)
    await session.flush()
    return user


async def expire_sessions(session: AsyncSession) -> int:
    now = datetime.utcnow()
    result = await session.execute(
        select(Session).where(
            Session.status == SessionStatus.active,
            Session.reserved_until < now,
        )
    )
    expired = result.scalars().all()
    for item in expired:
        item.status = SessionStatus.expired
        product = await session.get(Product, item.product_id)
        if product:
            product.stock += 1
    return len(expired)


async def reserve_product(session: AsyncSession, user: User, product: Product) -> Session:
    expires_at = datetime.utcnow() + timedelta(minutes=settings.reservation_minutes)
    product.stock -= 1
    new_session = Session(
        user_id=user.id,
        product_id=product.id,
        reserved_until=expires_at,
        current_step=1,
        status=SessionStatus.active,
    )
    session.add(new_session)
    await session.flush()
    return new_session
