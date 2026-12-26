# Deployment runbook

1. Push reviewed changes to [main](https://github.com/saiprasanthreddy/twiggy-genie). Keep .env private.
2. Use a Render Docker web service in Singapore on Free with manual deploys and /health/live. Free services sleep after 15 idle minutes and share the workspace allowance.
3. Set ENV=production, a unique random JWT_SECRET of at least 32 characters, and Neon TWIGGY_DATABASE_URL (pooled) and TWIGGY_DIRECT_URL (direct) with postgresql+asyncpg and ssl=verify-full. Render supplies the hostname. Omit hosted model keys for deterministic mode.
4. Deploy the latest commit from main. Startup runs migrations and seeds missing catalog data. Keep one worker.
5. Verify /health/live, /health/ready and /docs over HTTPS. Set BASE_URL to the HTTPS origin and run python tests/smoke.py against a test database for the order flow. Use a private browser window for chat.
6. Monitor through 31 January 2027. For rollback redeploy a compatible previous build. Keep a database backup.

Local Compose needs .env with a long URL-safe POSTGRES_PASSWORD, ENV=development and a stable JWT_SECRET. Run docker compose up --build. Stop with docker compose down. The named volume persists.