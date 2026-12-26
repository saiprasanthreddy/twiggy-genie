"""Read-only parity check. No migration, seeding or credential output."""

import asyncio

from app.db import engine, verify_catalog


async def main():
    try:
        async with engine.connect() as c:
            if engine.dialect.name == "postgresql":
                await c.exec_driver_sql("SET TRANSACTION READ ONLY")
            await verify_catalog(c)
            print(engine.dialect.name, "official catalogue verified")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
