"""Relational store and validated catalogue import."""

import asyncio
import hashlib
import json
import os
import secrets
from collections import Counter
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    MetaData,
    String,
    Table,
    event,
    func,
    select,
)
from sqlalchemy import Column as C
from sqlalchemy.ext.asyncio import create_async_engine

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
if os.getenv("RENDER_EXTERNAL_HOSTNAME") and not os.getenv("PUBLIC_HOST"):
    os.environ["PUBLIC_HOST"] = os.environ["RENDER_EXTERNAL_HOSTNAME"]
url = os.getenv("TWIGGY_DATABASE_URL", "sqlite+aiosqlite:///twiggy.db").replace(
    "postgresql://", "postgresql+asyncpg://"
)
secret = os.getenv("JWT_SECRET") or secrets.token_urlsafe(48)
production = os.getenv("ENV") == "production"
if production and (
    len(os.getenv("JWT_SECRET", "")) < 32
    or not url.startswith("postgresql+asyncpg")
    or not os.getenv("PUBLIC_HOST")
):
    raise RuntimeError("Configure PostgreSQL, PUBLIC_HOST and a strong JWT_SECRET")


def build_engine(database_url: str):
    from sqlalchemy.engine import make_url

    parsed = make_url(database_url)
    if (parsed.host or "").endswith(".neon.tech"):
        import ssl

        import certifi

        tls = ssl.create_default_context(cafile=certifi.where())
        parsed = parsed.difference_update_query(["ssl", "sslmode", "channel_binding"])
        return create_async_engine(
            parsed,
            connect_args={"ssl": tls, "timeout": 30},
            pool_pre_ping=True,
            pool_recycle=240,
            hide_parameters=True,
        )
    return create_async_engine(database_url, pool_pre_ping=True)


engine = build_engine(url)
if engine.dialect.name == "sqlite":

    @event.listens_for(engine.sync_engine, "connect")
    def enable_fk(db, record):
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA busy_timeout=15000")


meta = MetaData()


def pk():
    return C("id", String, primary_key=True)


def owner():
    return C("owner", ForeignKey("users.id"), index=True, nullable=False)


def table(name, *cols):
    return Table(
        name,
        meta,
        *cols,
        C("created_at", DateTime, server_default=func.now()),
        C("updated_at", DateTime, server_default=func.now(), onupdate=func.now()),
    )


users = table(
    "users",
    pk(),
    C("email", String, unique=True),
    C("password", String),
    C("version", Integer, default=0),
    C("profile", JSON, nullable=False),
    C("cart", JSON, default=dict),
    C("revision", Integer, default=0),
)


def thread_keys():
    return (
        C("owner", ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        C("thread", String(80), primary_key=True),
    )


conversations = table(
    "conversations",
    *thread_keys(),
    C("version", String(32), nullable=False),
    C("snapshot", String(32)),
    C("focus", String),
)
snapshots = table(
    "result_snapshots",
    *thread_keys(),
    C("version", String(32), primary_key=True),
    C("ids", JSON, nullable=False),
    C("filters", JSON, nullable=False),
    C("quantity", Integer, nullable=False),
    C("expires", Integer, nullable=False),
)
receipts = table(
    "cart_receipts",
    C("owner", ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
    C("operation_id", String(128), primary_key=True),
    C("payload", String(64), nullable=False),
    C("before_revision", Integer, nullable=False),
    C("after_revision", Integer, nullable=False),
    C("lines", JSON, nullable=False),
)
groups = table(
    "group_carts",
    pk(),
    owner(),
    C("members", JSON, nullable=False),
    C("invite", String),
    C("expires", Float),
    C("revision", Integer),
    C("pending", String),
)
venues = table(
    "restaurants",
    pk(),
    C("city", String, index=True),
    C("name", String),
    C("cuisine", String, index=True),
    C("description", String),
    C("lat", Float),
    C("lng", Float),
    C("rating", Float),
    C("open_hours", String),
    C("is_open", Boolean),
    C("price_band", Integer),
)
dishes = table(
    "dishes",
    pk(),
    C("restaurant_id", ForeignKey("restaurants.id"), index=True),
    C("name", String, index=True),
    C("price", Integer, nullable=False),
    C("veg_type", String),
    C("jain_friendly", Boolean),
    C("spice_level", Integer),
    C("allergens", JSON),
    C("prep_minutes", Integer),
    C("rating", Float),
    CheckConstraint("price > 0 AND spice_level BETWEEN 0 AND 5"),
)
previews = table(
    "previews",
    pk(),
    owner(),
    C("revision", Integer),
    C("snapshot", JSON),
    C("expires", Float),
    C("used", Boolean, default=False),
)
orders = table(
    "orders",
    pk(),
    owner(),
    C("confirmation", ForeignKey("previews.id"), unique=True),
    C("snapshot", JSON),
    C("placed", Float),
    C("cancelled", Float),
    C("history", JSON),
)
messages = table(
    "messages",
    C("id", Integer, primary_key=True),
    owner(),
    C("thread", String, index=True),
    C("question", String),
    C("answer", JSON),
)
connections = table(
    "mcp_connections",
    pk(),
    C("owner", ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False),
    C("label", String(120), nullable=False),
    C("digest", String(64), unique=True, nullable=False),
    C("scopes", JSON, nullable=False),
    C("expires", Integer, nullable=False),
    C("version", Integer, nullable=False),
)
logs = table(
    "tool_logs",
    C("id", Integer, primary_key=True),
    owner(),
    C("tool", String),
    C("ok", Boolean),
    C("ms", Integer),
)
source = Path(__file__).resolve().parents[1] / "datasets/twiggy_genie_v1"


manifest = json.loads(Path(__file__).with_name("catalog.sha256.json").read_bytes())


def read(name):
    raw = (source / (name + ".json")).read_bytes().replace(b"\r\n", b"\n")
    if name in manifest and hashlib.sha256(raw).hexdigest() != manifest[name]:
        raise ValueError(f"Unverified source: {name}")
    return json.loads(raw)


restaurants = read("restaurants")
official_venues = {r["id"]: r for r in restaurants}
official_dishes = {r["id"]: r for r in read("dishes")}


async def verify_catalog(c):
    for table, expected in [(venues, official_venues), (dishes, official_dishes)]:
        fields = list(next(iter(expected.values())))
        rows = (await c.execute(select(*(table.c[k] for k in fields)))).mappings().all()
        if len(rows) != len(expected) or any(dict(r) != expected.get(r["id"]) for r in rows):
            raise ValueError(f"Official catalogue mismatch: {table.name}")


cities = sorted({r["city"] for r in restaurants})


def center(city):
    rows = [r for r in restaurants if r["city"] == city]
    return tuple(sum(r[k] for r in rows) / len(rows) for k in ("lat", "lng"))


async def seed():
    data = read("dishes")
    counts = Counter(x["restaurant_id"] for x in data)
    if len(counts) != 120 or len(data) != 3000 or any(counts[r["id"]] != 25 for r in restaurants):
        raise ValueError("Broken catalogue joins")
    async with engine.begin() as c:
        if engine.dialect.name == "sqlite":
            await c.run_sync(meta.create_all)
        for t, rows, n in [(venues, restaurants, 120), (dishes, data, 3000)]:
            seen = set((await c.execute(select(t.c.id))).scalars())
            if len(rows) != n or len({r["id"] for r in rows}) != n:
                raise ValueError(t.name)
            for r in rows:
                if any(v is None for v in r.values()) or set(r) != set(t.c.keys()) - {
                    "created_at",
                    "updated_at",
                }:
                    raise ValueError(r["id"])
            missing = [r for r in rows if r["id"] not in seen]
            if missing:
                await c.execute(t.insert(), missing)
            if await c.scalar(select(func.count()).select_from(t)) != n:
                raise ValueError("Unexpected " + t.name + " count")
            print(t.name, n, "inserted", len(missing))
        await verify_catalog(c)


if __name__ == "__main__":
    asyncio.run(seed())
