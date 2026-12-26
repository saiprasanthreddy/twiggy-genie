"""Start isolated local services and always release the child process."""

import os
import secrets
import subprocess
import sys
import time
from pathlib import Path

import httpx

Path(".local").mkdir(exist_ok=True)
os.environ.update(
    PORT="8794",
    BASE_URL="http://127.0.0.1:8794",
    TWIGGY_DATABASE_URL="sqlite+aiosqlite:///.local/" + secrets.token_hex(5) + ".db",
    ENV="test",
    GEMINI_API_KEY="",
    GROQ_API_KEY="",
)
with open(".local/browser.log", "w") as log:
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--port", "8794", "--log-level", "info"],
        stdout=log,
        stderr=log,
    )
    try:
        for i in range(120):
            if proc.poll() is not None:
                raise RuntimeError(Path(".local/browser.log").read_text()[-1200:])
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
