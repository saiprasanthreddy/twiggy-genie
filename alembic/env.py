import asyncio
import os

from sqlalchemy.engine import make_url

from alembic import context
from app.db import build_engine, engine, meta
from app.startup import initialize

direct = os.getenv("TWIGGY_DIRECT_URL")
host = engine.url.host or ""
if host.endswith(".neon.tech") and "-pooler." in host:
    if (
        not direct
        or make_url(direct).host != host.replace("-pooler.", ".")
        or make_url(direct).database != engine.url.database
    ):
        raise RuntimeError("Configure TWIGGY_DIRECT_URL for this Neon database before migration")
    engine = build_engine(direct)


def migrate(c):
    context.configure(connection=c, target_metadata=meta)
    with context.begin_transaction():
        context.run_migrations()


async def upgrade():
    async with engine.begin() as c:
        await c.run_sync(migrate)


async def run():
    try:
        await initialize(upgrade)
    finally:
        await engine.dispose()


asyncio.run(run())
