# Remote server

The existing FastMCP instance in app/server.py serves Streamable HTTP at /mcp. It uses the same commerce transaction as REST. Run Python 3.12, install requirements.txt, apply python -m alembic upgrade head and launch python -m uvicorn app.main:app --no-access-log. Use one worker. In production set ENV=production, PUBLIC_HOST to the hostname without a scheme, a stable JWT_SECRET, TWIGGY_DATABASE_URL and TWIGGY_DIRECT_URL for pooled Neon. Never commit credentials.

Run python scripts/check.py tests/smoke.py "-m pytest -q" for isolated checks. See MCP_GUIDE.md for tool arguments. The contract keeps exactly eight names. search_restaurants includes dish discovery and ranking, add_to_cart handles replacement, quantity, removal and clearing, and track_order includes history. No SQL or administrative tool.
