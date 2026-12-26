"""Local, in-memory transactions independent of the running HTTP server."""

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import create_async_engine

from app import commerce as shop
from app import db


@pytest.mark.asyncio
async def test_checkout_guards(monkeypatch):
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    monkeypatch.setattr(db, "engine", engine)
    monkeypatch.setattr(shop, "engine", engine)
    await db.seed()
    await db.seed()
    async with engine.begin() as c:
        await c.execute(
            db.users.insert().values(id="local", profile=shop.Profile(city="Bengaluru").model_dump())
        )

    async def perform(name, **kw):
        return await shop.execute("local", name, shop.tools[name][0](**kw))

    async def edit(**kw):
        return await perform("add_to_cart", **kw)

    menu = await perform("get_menu", restaurant_id="R007", open_only=False)
    assert menu.data["items"] and "description" not in str(menu.data)
    assert "only we are open" not in str(menu.data)
    data = await perform("get_menu", restaurant_id="R001")
    a, b = data.data["items"][:2]
    assert (await edit(dish_id=a["id"])).ok
    assert (await edit(operation="replace", dish_id=a["id"], replace_id=b["id"])).data["total"] == b[
        "price"
    ]
    assert (await edit(operation="remove", dish_id=b["id"])).data["total"] == 0
    assert (await edit(dish_id=a["id"])).ok

    async def review():
        return (await perform("preview_order")).data["confirmation_id"]

    async def blocked(cid):
        assert not (await perform("place_order", confirmation_id=cid)).ok

    cid = await review()
    async with engine.begin() as c:
        await c.execute(db.previews.update().values(expires=1))
    await blocked(cid)
    cid = await review()
    async with engine.begin() as c:
        other = next(d for d in db.official_dishes.values() if d["price"] != a["price"])
        await c.execute(db.dishes.update().where(db.dishes.c.id == a["id"]).values(price=other["price"]))
    await blocked(cid)
    assert not (await perform("preview_order")).ok
    with pytest.raises(ValueError, match="catalogue mismatch"):
        await db.seed()
    async with engine.begin() as c:
        await c.execute(db.dishes.update().where(db.dishes.c.id == a["id"]).values(price=a["price"]))
    cid = await review()
    async with engine.begin() as c:
        await c.execute(db.venues.update().where(db.venues.c.id == "R001").values(is_open=False))
    await blocked(cid)
    assert (await edit(operation="clear")).ok
    assert not (await edit(dish_id=a["id"])).ok
    async with engine.connect() as c:
        assert not (await c.execute(select(db.orders))).first()
    await engine.dispose()
