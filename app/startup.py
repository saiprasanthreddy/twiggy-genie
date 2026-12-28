"""Container startup. Queue connections before imports and Neon wake-up."""

import asyncio
import logging
import os
import socket

log = logging.getLogger("uvicorn.error")


async def initialize(operation):
    """Retry only transactional database initialization, never user requests."""
    from asyncpg.exceptions import CannotConnectNowError, PostgresConnectionError
    from sqlalchemy.exc import DBAPIError

    for delay in (1, 3, None):
        try:
            return await operation()
        except (OSError, PostgresConnectionError, CannotConnectNowError, DBAPIError) as exc:
            if delay is None:
                raise
            if isinstance(exc, DBAPIError):
                code = getattr(exc.orig, "sqlstate", "") or ""
                if not (exc.connection_invalidated or code.startswith("08") or code == "57P03"):
                    raise
            log.warning(
                "Database temporarily unavailable (%s), retrying in %ss", type(exc).__name__, delay
            )
            await asyncio.sleep(delay)


def serve():
    port = int(os.getenv("PORT", "8000"))
    # Keep one listening socket through migration and ASGI startup. The kernel
    # queues early connections. Only Uvicorn can answer requests or health probes.
    with socket.create_server(("0.0.0.0", port), backlog=256) as listener:
        print(f"Listener bound on port {port}. Preparing database.", flush=True)
        import uvicorn
        from alembic.config import Config

        from alembic import command

        command.upgrade(Config("alembic.ini"), "head")
        config = uvicorn.Config("app.main:app", host="0.0.0.0", port=port, access_log=False)
        uvicorn.Server(config).run(sockets=[listener])


if __name__ == "__main__":
    serve()
