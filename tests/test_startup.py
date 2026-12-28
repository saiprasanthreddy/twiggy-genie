"""Check recovery and the exact Docker entry point on disposable local SQLite."""

import os
import secrets
import socket
import subprocess
import sys
from unittest.mock import AsyncMock, patch

import httpx
import pytest
from sqlalchemy.exc import IntegrityError

from app.startup import initialize


@pytest.mark.asyncio
async def test_database_retry():
    with patch("app.startup.asyncio.sleep", new_callable=AsyncMock) as sleep:
        transient = AsyncMock(side_effect=[ConnectionRefusedError(), TimeoutError(), "ready"])
        assert await initialize(transient) == "ready"
        assert sleep.await_count == 2
        broken = AsyncMock(side_effect=TimeoutError())
        with pytest.raises(TimeoutError):
            await initialize(broken)
        assert broken.await_count == 3
        for error in [ValueError("catalogue mismatch"), IntegrityError("", {}, Exception())]:
            fatal = AsyncMock(side_effect=error)
            with pytest.raises(type(error)):
                await initialize(fatal)
            assert fatal.await_count == 1


def test_early_request_and_restart(tmp_path):
    db = tmp_path / "boot.db"
    for _ in range(2):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        env = dict(
            os.environ,
            ENV="test",
            PORT=str(port),
            PYTHON_DOTENV_DISABLED="1",
            TWIGGY_DATABASE_URL="sqlite+aiosqlite:///" + db.as_posix(),
            TWIGGY_DIRECT_URL="",
            JWT_SECRET=secrets.token_urlsafe(48),
            GEMINI_API_KEY="",
            GROQ_API_KEY="",
        )
        proc = subprocess.Popen(
            [sys.executable, "-u", "-m", "app.startup"], env=env, stdout=subprocess.PIPE
        )
        try:
            assert proc.stdout is not None
            assert b"Listener bound" in proc.stdout.readline()
            with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=60, trust_env=False) as c:
                assert "Twiggy Genie" in c.get("/").raise_for_status().text
                assert c.get("/health/live").json() == {"live": True}
                assert c.get("/health/ready").json() == {"ready": True}
                assert c.post("/mcp").status_code == 401
        finally:
            proc.terminate()
            proc.wait(timeout=10)
