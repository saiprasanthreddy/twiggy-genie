"""Owner-scoped chat state. The displayed order is immutable until the next display."""

import asyncio
import secrets
import time
from weakref import WeakValueDictionary

from sqlalchemy import select

from . import facts
from .commerce import allowed, catalog, combine
from .db import conversations, engine, messages, snapshots, users

# The app runs a single ASGI worker. Never hold a DB transaction over MCP calls.
_locks: WeakValueDictionary[str, asyncio.Lock] = WeakValueDictionary()


def guard(uid):
    return _locks.setdefault(uid, asyncio.Lock())


def scope(table, uid, thread):
    return (table.c.owner == uid) & (table.c.thread == thread)


async def head(c, uid, thread):
    return (await c.execute(select(conversations).where(scope(conversations, uid, thread)))).first()


async def load(uid, thread, p):
    async with engine.connect() as c:
        h = await head(c, uid, thread)
        if not h:
            return "", {}, {}
        last = await c.scalar(
            select(messages.c.answer)
            .where(scope(messages, uid, thread))
            .order_by(messages.c.id.desc())
            .limit(1)
        )
        if not h.snapshot:
            return h.version, last or {}, {}
        snap = (
            await c.execute(
                select(snapshots).where(scope(snapshots, uid, thread), snapshots.c.version == h.snapshot)
            )
        ).one()
        if snap.expires < time.time():
            return h.version, last or {}, {}
        history = await c.scalars(
            select(snapshots.c.ids)
            .where(scope(snapshots, uid, thread), snapshots.c.expires >= int(time.time()))
            .order_by(snapshots.c.created_at.desc(), snapshots.c.version.desc())
            .limit(5)
        )
        recent = list(dict.fromkeys(snap.ids + [key for batch in history for key in batch]))[:100]
        rule = combine(p, snap.filters)
        rows = {
            d["id"]: d
            async for d in catalog(c, p, snap.ids)
            if d["is_open"]
            and allowed(d, rule)
            and d["eta"] <= (rule["max_minutes"] or 99999)
            and d["price"] * snap.quantity <= (rule["budget"] or 10000000)
        }
        if set(rows) != set(snap.ids):
            return h.version, last or {}, {}
        return (
            h.version,
            last or {},
            dict(
                kind="suggest",
                filters=snap.filters,
                recent=recent,
                data=dict(items=[rows[k] for k in snap.ids], quantity=snap.quantity, focus=h.focus),
            ),
        )


async def record(uid, thread, text, answer):
    version = secrets.token_hex(16)
    if not facts.valid(answer["data"]):
        answer = dict(
            kind="refuse",
            text="I couldn’t verify this result. Refresh your cart and orders.",
            data={},
            filters={},
            model="rules",
            usage={},
            trace=[],
        )
    answer["source"] = facts.provenance(answer)
    answer["context_version"] = version
    data = answer["data"]
    async with engine.begin() as c:
        h = await head(c, uid, thread)
        values: dict = dict(version=version)
        if data.get("recommendation"):
            values.update(focus=data["items"][0]["id"])
        elif answer["kind"] == "suggest" or data.get("alternative") or data.get("candidates"):
            rows = data.get("candidates") or data.get("items", [])
            ids = [d["id"] for d in rows]
            values.update(
                snapshot=version,
                focus=ids[0] if len(ids) == 1 else None,
            )
            await c.execute(
                snapshots.insert().values(
                    owner=uid,
                    thread=thread,
                    version=version,
                    ids=ids,
                    filters=answer["filters"],
                    quantity=data.get("quantity", 1),
                    expires=int(time.time()) + 3600,
                )
            )
        elif answer["kind"] in ("refuse", "order", "cart") and not data.get("read_only"):
            values.update(snapshot=None, focus=None)
        if h:
            await c.execute(
                conversations.update().where(scope(conversations, uid, thread)).values(**values)
            )
        else:
            await c.execute(conversations.insert().values(owner=uid, thread=thread, **values))
        await c.execute(messages.insert().values(owner=uid, thread=thread, question=text, answer=answer))
    return answer


async def invalidate(c, uid):
    await c.execute(conversations.delete().where(conversations.c.owner == uid))
    await c.execute(snapshots.delete().where(snapshots.c.owner == uid))


async def current_profile(uid):
    async with engine.connect() as c:
        return await c.scalar(select(users.c.profile).where(users.c.id == uid))
