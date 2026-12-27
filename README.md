<div align="center">

# Twiggy Genie

**From “What can I eat?” to a confirmed order, in one conversation.**

AccioJob India AI Open 2026 · Round 2 · AI Engineer

[**Try the live app**](https://twiggy-genie-imdd.onrender.com/) · [Architecture](ARCHITECTURE.md) · [Interactive API](https://twiggy-genie-imdd.onrender.com/docs) · [Evaluation results](#evaluation-results)

</div>

> “Find me a vegetarian dinner under ₹500. No peanuts. Which option has the best rating?”

A diner should be able to ask that once, compare dishes, then say “add the second one” without repeating the constraints. Twiggy Genie keeps the displayed results, checks the selected dish against the official catalogue and shows the total before asking for confirmation.

![Twiggy Genie marketplace with meal shortcuts, cuisine filters and recommendations](docs/market.png)

| 6 cities | 120 restaurants | 3,000 dishes | 8 MCP tools |
| --- | --- | --- | --- |
| Bengaluru, Chennai, Delhi, Hyderabad, Mumbai and Pune | Original restaurant IDs and availability | 25 dishes per restaurant | One ordering workflow for the website and external assistants |

**Simulation only.** No money changes hands and no food is dispatched. Images are representative illustrations. Dietary filters use listed allergens and cannot establish cross-contact safety.

[Try it](#try-it-in-two-minutes) · [Feature status](#feature-status) · [Local setup](#local-setup) · [Evaluator access](#evaluator-access) · [MCP tools](#mcp-tools) · [Tests](#tests) · [AI usage log](#ai-usage-log)

## Try it in two minutes

1. Open the [live demo](https://twiggy-genie-imdd.onrender.com/) and choose **Start ordering**. Render Free can take a minute to wake up. [Check readiness](https://twiggy-genie-imdd.onrender.com/health/ready) if needed.
2. **Test login** — Create a new account with a unique test email, a new password of at least eight characters and a fictional delivery address. Choose Bengaluru and finish signup. Sign in again with the same credentials. Each reviewer gets an independent cart. No shared password is required.
3. Open **Ask Genie** and try the conversation below. Use **Account → Profile** for persistent restrictions. Saving a new profile clears the current cart.

| Say this | What to look for |
| --- | --- |
| “Show my top three vegetarian dishes under ₹500, no peanuts.” | Eligible dishes ranked by dish rating, with prices and restaurant names. |
| “Add the second one.” | If two or more results appeared, compare the cart entry with the second card. |
| “Show my cart.” | Quantity, total in rupees and estimated delivery time. |
| “Place my order.” | Review the preview. The order needs your explicit confirmation. |
| “Track my order.” | After confirmation, follow the simulated timeline in chat or **Orders**. |

**Try a failure case.** Request an item below the cheapest eligible price. Check that the assistant asks before changing the budget. To test stale confirmation, edit the cart after previewing and request checkout again.

| Browse a menu | Ask Genie while browsing |
| --- | --- |
| ![Menu and dish filters](docs/menu.png) | ![Genie alongside the marketplace](docs/assistant.png) |

## Feature status

| Area | Status | Behaviour and boundaries |
| --- | --- | --- |
| Search and comparison | Available | Meal suggestions, restaurant and dish ratings, price, value, spice and ETA. City and profile constraints apply. |
| Conversation | Available | English and common Hinglish requests, follow-up references and alternatives. Ambiguous wording can require clarification. |
| Voice | Available in supported browsers | Allow microphone access, speak English, stop, review and send. Vosk runs locally after the model loads. Optional Gemini speech playback requires a key. |
| Cart and checkout | Available | One restaurant per cart. Add, replace, change quantity, remove or clear. A preview lasts five minutes. Above ₹2,000 a second approval is required. |
| Orders and groups | Available | Track orders and cancel before preparation. Group members share selections and the host reviews checkout. |
| External assistants | Available | Streamable HTTP with bearer or OAuth access. Permissions are per account. |
| Payment and delivery | Simulated | Total equals the sum of unit prices × quantities. No tax, delivery charge, payment gateway or courier integration. |

## How it works

The Python interface sends a request to a LangGraph workflow. A model can propose search filters. Python validates them, queries the catalogue and decides whether a cart change is permitted. FastAPI and FastMCP use the same checkout code. [Follow one request through the system →](ARCHITECTURE.md)

| Where to look | Responsibility |
| --- | --- |
| [app/web.py](app/web.py) · [app/main.py](app/main.py) | NiceGUI storefront, FastAPI routes and sessions |
| [app/agent.py](app/agent.py) · [app/context.py](app/context.py) | LangGraph, search planning and conversation memory |
| [app/server.py](app/server.py) · [app/access.py](app/access.py) | MCP tools, OAuth and permission checks |
| [app/commerce.py](app/commerce.py) · [app/groups.py](app/groups.py) | Catalogue rules, cart transactions, orders and group checkout |
| [app/db.py](app/db.py) · [alembic/versions](alembic/versions) | SQLAlchemy schema, catalogue verification and migrations |
| [Official dataset](datasets/twiggy_genie_v1/) · [Tests](tests/) · [Evaluations](evaluations/) | Source records, automated checks and reproducible measurements |

## Local setup

Use **Python 3.12**, Git and pip. Run commands from a fresh clone. SQLite works without Neon or AI credentials. Chrome is needed only for browser tests. For an existing installation, keep your current `.env`.

```bash
git clone https://github.com/saiprasanthreddy/twiggy-genie.git
cd twiggy-genie
```

**Windows PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

**Linux or macOS**

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

**On either platform**, apply migrations, seed and verify the official records, then start the application.

```bash
python -m alembic upgrade head
python -m app.db
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open [the storefront](http://127.0.0.1:8000/) or [Swagger UI](http://127.0.0.1:8000/docs). [Readiness](http://127.0.0.1:8000/health/ready) should return `{"ready":true}`. On repeat runs, zero new rows is expected.

### Configuration

Edit the root `.env` copied from [`.env.example`](.env.example). Never commit it. Restart after changes.

| Variable | When to set it |
| --- | --- |
| `ENV`, `PORT`, `PUBLIC_HOST` | Keep development defaults locally. Match the Uvicorn port. In production set `ENV=production` and the public hostname without a scheme. Render can supply the hostname. |
| `JWT_SECRET` | Use a stable random secret of at least 32 characters in production. A blank local value invalidates sessions on restart. |
| `TWIGGY_DATABASE_URL` | Defaults to `sqlite+aiosqlite:///twiggy.db`. Use the pooled PostgreSQL URL for Neon. |
| `TWIGGY_DIRECT_URL` | Matching direct PostgreSQL connection for migrations. Leave empty for SQLite. |
| `POSTGRES_PASSWORD`, `TWIGGY_COMPOSE_URL` | The password is required by Compose. Leave the optional URL unset to use its local PostgreSQL service. |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | Optional primary planner. `GEMINI_TTS_MODEL` controls optional voice playback. |
| `GROQ_API_KEY`, `GROQ_MODEL` | Optional fallback planner. With neither key, local rules still work. Hosted requests may incur provider charges. |
| `SPEED_KMH` | Estimated travel speed, default 22. |

<details>
<summary><strong>Docker and Render deployment</strong></summary>

For local PostgreSQL, install Docker with Compose, copy the example environment file and set distinct random values for `POSTGRES_PASSWORD` and `JWT_SECRET`. Use URL-safe values. Leave port 8000 free.

```bash
docker compose up --build -d --wait
docker compose logs web
docker compose down
```

The [Compose file](docker-compose.yml) uses PostgreSQL 16 and a persistent volume. The [Dockerfile](Dockerfile) runs Alembic before the server starts. Startup seeds missing catalogue rows and verifies integrity.

For a separate Render deployment, connect your fork using [render.yaml](render.yaml), configure the two matching Neon URLs as secrets and optionally add model keys. Use one worker. Deploy the desired commit manually and check `/health/live` and `/health/ready`. The supplied blueprint disables automatic deployment.

</details>

## Evaluator access

**No signup or private key is needed.** Each `POST /api/eval/token` creates a fresh simulator account with the supplied profile. Reuse the returned bearer for every step of the same session. The following PowerShell example works against the live app. For a local run, change `$base` to `http://127.0.0.1:8000`.

```powershell
$base = 'https://twiggy-genie-imdd.onrender.com'
$profile = '{"diet":"veg","allergens":["peanuts"],"city":"Bengaluru","budget":500}'
$session = Invoke-RestMethod -Method Post -Uri "$base/api/eval/token" -ContentType 'application/json' -Body $profile
$headers = @{Authorization = "Bearer $($session.token)"}
$result = Invoke-RestMethod -Method Post -Uri "$base/api/search_restaurants" -Headers $headers -ContentType 'application/json' -Body '{"sort":"rating","limit":3}'
$result.data.items
```

The token response has the shape `{"token":"<bearer>"}`. Treat the token like a password. Use `POST /api/chat` with `{"text":"Show my cart"}` for a conversational turn. [Interactive API reference](https://twiggy-genie-imdd.onrender.com/docs) lists the request schemas.

## MCP tools

**Server** · `https://twiggy-genie-imdd.onrender.com/mcp` · Streamable HTTP

In an OAuth client, connect to the server, sign in and choose **Allow full ordering access** or select individual permissions. An older catalogue-only connection may need fresh registration. For an SDK evaluator, use `Authorization: Bearer <token>` with the token above. Each tool also has an equivalent `POST /api/{tool_name}` route.

| Exact tool name | OAuth permission | What it does |
| --- | --- | --- |
| `search_restaurants` | `restaurants:read` | Search and rank eligible dishes with restaurant details |
| `get_menu` | `menu:read` | Browse a restaurant by its original `restaurant_id` |
| `add_to_cart` | `cart:write` | Add, set quantity, replace, remove or clear |
| `view_cart` | `cart:read` | Inspect lines, revision, total and delivery details |
| `preview_order` | `cart:read` | Return a short-lived `confirmation_id` and exact checkout summary |
| `place_order` | `orders:write` | Consume the preview after explicit approval |
| `track_order` | `orders:read` | Retrieve an order by ID or list history |
| `cancel_order` | `orders:write` | Cancel an eligible order on explicit request |

## Evaluation results

| Evidence | Result | What was measured |
| --- | --- | --- |
| [Supplied intents](datasets/twiggy_genie_v1/intents.json) | **39/40** | Local run on 27 December 2026 with hosted models disabled. All 40 attempted, zero detected contract violations. |
| [Additional scenarios](evaluations/run.py) | **54/54** | Separate checks for constraints, responses and cart behaviour. |
| [Recorded live run](evaluations/live/README.md) | **39/40** | Earlier Render run with Gemini, Groq and rules. 37 passed without scripted choices. Cases 15 and 29 used a simulated alternative selection. |
| [Automated suite](tests/) | **111 passed** | Local regression suite, including account isolation, scope enforcement and checkout replay. |
| [MCP integration](tests/test_mcp_release.py) | **8/8 tools** | Live isolated simulator account, including placement and cancellation. |

**Why case 34 failed.** The request capped dessert at ₹150. The cheapest eligible option cost ₹184. Genie kept the cap and asked whether to change it. The checker counted the request as unfulfilled. These are project self-evaluations, not organizer scores. They measure specific contracts and do not establish accuracy for every possible prompt.

## Tests

Run from the activated environment. Each command starts an isolated SQLite service with model keys disabled. The evaluation writes new local reports and result files.

```bash
python scripts/check.py "-m pytest -q" tests/smoke.py
python scripts/check.py "-m evaluations.run"
python scripts/check.py tests/market.py tests/browser.py
```

The last command needs Chrome. [Recorded live JSON](evaluations/live/official.json) and [CSV](evaluations/live/official.csv) remain separate from local results.

## AI usage log

| Stage | AI involvement | How the work was checked |
| --- | --- | --- |
| Design and implementation | OpenAI Codex interpreted the brief, designed the architecture and generated substantial portions of the Python code, tests, UI, illustrations and deployment configuration. | Checked against the official dataset, REST schemas and eight MCP tool names. |
| Debugging and release | Codex investigated recommendation variety, conversation references, cart conflicts and OAuth retries. It revised code, ran tests, assisted deployment and prepared these documents. | Browser journeys, simulated orders, rejected requests and recorded evaluation traces. |
| During use | Gemini and Groq can propose search filters. Optional Gemini playback synthesizes speech. Local rules handle requests without keys. | Python validates tool inputs, prices, profile limits and checkout state. English microphone audio stays in the browser. Sent text may reach configured providers. |

Use fictional test details. Third-party dictation components and their licenses are listed in [the voice asset notice](app/voice_assets/NOTICE.txt).
