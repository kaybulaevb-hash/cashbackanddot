from __future__ import annotations

import asyncio

from sqlalchemy import select

from app.db import SessionLocal
from app.models import Platform, Product, Step


async def seed() -> None:
    async with SessionLocal() as session:
        exists = (await session.execute(select(Product))).scalars().first()
        if exists:
            print("Products already exist")
            return

        products = [
            Product(key="wb_hedgehog", name="Ежовик", platform=Platform.wb, stock=10),
            Product(key="wb_chlorophyll", name="Хлорофилл", platform=Platform.wb, stock=10),
            Product(key="ozon_omega", name="Омега", platform=Platform.ozon, stock=10),
        ]
        session.add_all(products)
        await session.flush()

        steps = [
            Step(
                product_id=products[0].id,
                step_order=1,
                title="Открыть карточку товара",
                instruction="Перейдите на карточку товара и сделайте скриншот.",
            ),
            Step(
                product_id=products[0].id,
                step_order=2,
                title="Добавить в корзину",
                instruction="Добавьте товар в корзину и пришлите скрин.",
            ),
        ]
        session.add_all(steps)
        await session.commit()
        print("Seeded example data")


if __name__ == "__main__":
    asyncio.run(seed())
