# Troubleshooting
- On Windows launch Start.cmd from this folder. The bundled virtual environment uses absolute paths. After moving the folder recreate the environment as in README.md.
- If port 8000 is busy, use another port in both PORT and Uvicorn --port. Chat calls the same server over loopback.
- For 401 after restart sign in again. For a rejected preview check owner, expiry, cart revision and second approval.
- Missing dishes can mean a different city, closed venue, diet, allergy, price or ETA. Check the source JSON before changing filters.
- A rules label means no provider response was used. Check local .env and model access. API billing can apply.
- If Docker reports a missing pipe, start Docker Desktop or use the local SQLite path. For a missing table run Alembic first.
- If the UI disconnects after checkout, inspect Orders before retrying. For test errors inspect .local/browser.log privately.