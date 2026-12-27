"""Start isolated local services and always release the child process."""

import os
import secrets
import subprocess
import sys
import time
from pathlib import Path

import httpx

Path(".local").mkdir(exist_ok=True)
port = str(int(os.getenv("TEST_PORT", "8794")))
os.environ.update(
    PORT=port,
    BASE_URL=f"http://127.0.0.1:{port}",
    TWIGGY_DATABASE_URL="sqlite+aiosqlite:///.local/" + secrets.token_hex(5) + ".db",
    ENV="test",
    JWT_SECRET=secrets.token_urlsafe(48),
    PYTHON_DOTENV_DISABLED="1",
    GEMINI_API_KEY="",
    GROQ_API_KEY="",
)
with open(f".local/browser{port}.log", "w") as log:
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--port", port, "--log-level", "info"],
        stdout=log,
        stderr=log,
    )
    try:
        for i in range(120):
            if proc.poll() is not None:
                raise RuntimeError(Path(f".local/browser{port}.log").read_text()[-1200:])
            try:
                if httpx.get(os.environ["BASE_URL"] + "/health/ready").is_success:
                    break
            except httpx.HTTPError:
                pass
            time.sleep(0.25)
        else:
            raise TimeoutError()
        for task in sys.argv[1:] or ["tests/smoke.py"]:
            subprocess.run([sys.executable, *task.split()], check=True)
    finally:
        proc.terminate()
        proc.wait()
