FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8000
WORKDIR /srv
COPY requirements.txt .
# Keep the locked runtime versions without shipping test and lint executables.
RUN grep -Ev '^(playwright|pytest|pytest-asyncio|ruff|mypy)==' requirements.txt > /tmp/runtime.txt \
    && pip install --no-cache-dir -r /tmp/runtime.txt \
    && pip check \
    && useradd -m twiggy && chown twiggy /srv
COPY --chown=twiggy . .
USER twiggy
RUN python -m compileall -q app alembic
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=6s --start-period=60s CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:'+os.environ['PORT']+'/health/ready',timeout=5)"
CMD ["python", "-m", "app.startup"]
