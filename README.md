# Twiggy Genie

[Release audit](DEPLOYMENT_READINESS.md) · [Live traces](evaluations/live/marketplace.json) · [Marketplace](https://twiggy-genie-imdd.onrender.com/genie) · [Full chat](https://twiggy-genie-imdd.onrender.com/chat) · [Connect MCP](MCP_CONNECTION_GUIDE.md) · [AI results](AI_ACCURACY_REPORT.md) · [QA evidence](QA_TEST_REPORT.md) · [Artwork](IMAGE_COVERAGE.md)

![Marketplace](docs/market.png)

Signup has two steps. Confirm delivery and safety preferences before browsing. Set persistent allergies in Profile. The catalogue uses original representative illustrations. Open Genie while browsing or choose Ask Genie for full chat. The server migration is now 005. Run python scripts/check.py tests/market.py tests/browser.py tests/dictation.py for local browser checks.

[Open the demo](https://twiggy-genie-imdd.onrender.com) · [API docs](https://twiggy-genie-imdd.onrender.com/docs) · [Readiness](https://twiggy-genie-imdd.onrender.com/health/ready) · [CI](https://github.com/saiprasanthreddy/twiggy-genie/actions)

Render Free may take a minute to wake up. Gemini proposes search filters, with Groq and rule-based fallbacks. Checkout uses deterministic tools. English dictation runs locally. Sent searches can go to hosted providers. Use fictional details.

**Try the public app** — Choose Start ordering, create a unique test account with a sample address and a new password of at least eight characters, and ask for a dish. No shared login is needed.

**Remote MCP** — POST a profile to `https://twiggy-genie-imdd.onrender.com/api/eval/token` and use that bearer token with Streamable HTTP at `https://twiggy-genie-imdd.onrender.com/mcp`. For the PowerShell example below, set `$base` to `https://twiggy-genie-imdd.onrender.com`.

A Python food-ordering simulator for six Indian cities. Ask for a meal in chat, browse menus, review the final price and track an order. An external assistant can use the same commerce service over MCP. No real deliveries or payments.

[Live evaluation report · 39/40, 2 simulated follow-ups, 0 detected violations](evaluations/live/README.md) · [All 40 traces](evaluations/live/official.json) · [CSV](evaluations/live/official.csv)

![Landing](docs/welcome.png)

## Neon configuration
This Desktop installation uses Neon production for both the running app and Start.cmd. Docker and Start.cmd use the same port, so run only one. The ignored .env contains TWIGGY_DATABASE_URL (pooled), TWIGGY_DIRECT_URL (direct for Alembic) and TWIGGY_COMPOSE_URL (Compose override). Never share those values. For a clean checkout the example still defaults to local storage.

Start the configured Neon web service with `docker compose -p twiggygenie up -d --no-deps --wait web`. Visit /health/ready to check the database. Close active chat tabs when idle to stop order polling. Use scripts/check.py for isolated tests. Running integration tests against the live address writes production data.

## Run on this Windows computer
The verified Docker setup runs at http://127.0.0.1:8000. Restart it with `docker compose -p twiggygenie up -d --build --wait`. To use the native Python launcher, first stop Docker services with `docker compose -p twiggygenie stop`, then double-click **Start.cmd** inside this folder. Wait for startup and visit http://127.0.0.1:8000. The prepared environment is local to this folder. Choose Start ordering and create a test account with a sample address, a new password of at least eight characters, Bengaluru, veg and peanut. Use Sign in on later visits. No shared password is required. Press Ctrl+C to stop the service.

Try “Order something spicy under ₹300 within 30 minutes. I am vegetarian and allergic to peanuts.” Inspect the preview, then use Confirm order or reply yes. Try “Find vegetarian dosa”, then “Make it two”. A higher total may be blocked. Check Orders for cancellation before preparation.

![Ordering screen](docs/chat.png)
[Order tracking](docs/orders.png) · [Mobile explorer](docs/mobile.png)

## Voice input
Click the microphone, allow access and wait for Listening. Speak in English. Click Stop, edit the text and send manually. The speech model runs on your device. See [voice instructions](FEATURES.md).

## Clean installation
Python 3.12, pip, current Chrome for browser tests. Windows PowerShell from the repository root on a fresh checkout

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python -m alembic upgrade head
python -m app.db
python -m uvicorn app.main:app --port 8000
```

Linux

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
python -m alembic upgrade head
python -m app.db
python -m uvicorn app.main:app --port 8000
```

Default development storage is SQLite. Production requires PostgreSQL. Set TWIGGY_DATABASE_URL before migration. For local Docker set POSTGRES_PASSWORD and JWT_SECRET in .env and run docker compose up --build. See [deployment](DEPLOYMENT.md). Set GEMINI_API_KEY and a supported GEMINI_MODEL for hosted planning. Optional GROQ_API_KEY enables fallback. Without credentials the LangGraph workflow uses deterministic parsing. Model use can incur charges. Never commit secrets.

## Evaluation access
POST /api/eval/token creates a new isolated profile each time. No login or evaluator secret. The response is {"token":"generated_bearer_token"}. In PowerShell

```powershell
$base = 'http://127.0.0.1:8000'
$body = '{"diet":"veg","allergens":["peanuts"],"city":"Bengaluru","budget":500}'
$session = Invoke-RestMethod -Method Post -Uri "$base/api/eval/token" -ContentType application/json -Body $body
$headers = @{Authorization="Bearer $($session.token)"}
Invoke-RestMethod -Method Post -Uri "$base/api/search_restaurants" -Headers $headers -ContentType application/json -Body '{"max_minutes":30,"min_spice":3}'
```

Set the assistant transport to Streamable HTTP at http://127.0.0.1:8000/mcp and send that Bearer token. Tools are search_restaurants, get_menu, add_to_cart, view_cart, preview_order, place_order, track_order and cancel_order. See [MCP](MCP_GUIDE.md), [API](API_REFERENCE.md) and /docs.

## How it works
NiceGUI → LangGraph → Python MCP SDK → FastMCP → SQLAlchemy. FastAPI uses the same rules. One restaurant per cart, integer rupees and no added fees. ETA uses maximum prep plus straight-line travel at 22 km/h by default. An address without coordinates uses the restaurant centroid for the city. Availability follows is_open. No cross-contact guarantees. Replacing a profile clears the cart. Confirmation expires in five minutes. Above ₹2,000 a second approval is required.

app/ contains the service, agent and UI. alembic/ holds migrations. datasets/twiggy_genie_v1/ contains the official files. tests/ covers HTTP, SDK and browser flows. scripts/check.py runs an isolated demo. evaluations/ contains scenarios and measured exports. The universal lock in requirements.txt was compiled from requirements.in.

## Verification and limits
[Evaluation report](EVALUATION_REPORT.md) — local rules and real MCP, 39/40 official and 54/54 additional contract checks, including alternative suggestions and one simulated follow-up. One request is infeasible. See [group ordering, speech and evaluation details](FEATURES.md) and [credential setup](CREDENTIALS.md). Those local numbers exclude hosted inference. See [testing](TESTING.md), [status and audit](PROJECT_STATUS.md), [architecture](ARCHITECTURE.md), [security](SECURITY.md), [AI usage](AI_USAGE.md) and [interview guide](INTERVIEW_PREPARATION.md).
