# How Twiggy Genie works

[Live demo](https://twiggy-genie-imdd.onrender.com/) · [Setup and evaluator guide](README.md) · [API schemas](https://twiggy-genie-imdd.onrender.com/docs)

**The most important design choice is where the assistant stops.** It can interpret “the second one” and propose search filters. Only the commerce service can change a cart or create an order. The browser, REST clients and external assistants all reach those same checks.

## 1. System map

```mermaid
flowchart TB
    U["Diner in a browser"] <--> UI["NiceGUI storefront and chat"]
    UI --> API["FastAPI routes"]
    R["REST evaluator"] --> API
    API -->|"Chat turn"| G["LangGraph workflow"]
    G -.->|"Optional search plan"| AI["Gemini or Groq"]
    G -->|"Python MCP client over loopback"| M["FastMCP /mcp"]
    E["External assistant"] -->|"Streamable HTTP with bearer"| M
    API -->|"Direct commerce request"| C["Shared commerce service"]
    M -->|"Validated tool input"| C
    API --> H["Group checkout"]
    H -->|"Shared validation"| C
    C --> DB[("PostgreSQL on Neon")]
    G -->|"Thread context"| DB
    D["Official restaurant and dish files"] -->|"Seed and verify"| DB
```

One Uvicorn worker hosts the web UI, API and MCP transport. The diagram shows logical boundaries inside that process. SQLite replaces PostgreSQL for local development. The in-app assistant uses the official MCP Python client, so the eight tools exercised by judges also handle the chat workflow.

## 2. Follow a conversation

Consider three turns in the same thread.

| Turn | What the user sees | What the server remembers or checks |
| --- | --- | --- |
| “Show three vegetarian meals under ₹500.” | Ranked cards with names and prices | Eligible dish IDs in the order displayed, filters, quantity and a result version |
| “Add the second one.” | A cart line for the dish from card two | Resolve the position against that display, reload the official record and validate the whole cart |
| “Place my order.” | A summary to review | Save the current cart revision, checkout details and expiry. Placement requires a later confirmation. |

A fresh search can change rankings. Resolving an ordinal by repeating the query could select a different dish. [Thread memory](app/context.py) therefore records the actual displayed order. User and thread keys separate conversations. If a supplied conversation version is stale or the profile changed, the service requests a refresh.

### LangGraph workflow

```mermaid
flowchart LR
    S([Start]) --> P[Parse]
    P -->|"Search or add without an explicit sort"| L[Plan]
    P -->|"Other requests"| V[Validate]
    L --> V
    V --> A[Act]
    A --> F([Return response])
```

1. **Parse** — [The agent](app/agent.py) combines user text, saved preferences and recent context. [Normalization](app/normalization.py) and [reference resolution](app/references.py) support conversational wording.
2. **Plan** — Gemini can propose arguments for `search_restaurants`. Groq is the optional fallback. Missing keys, timeouts or unusable plans leave a deterministic path. A model response cannot supply an order total or authorize a write.
3. **Validate** — [Intent validation](app/intents.py) checks the proposed action and structured fields. Ambiguity can lead to a question instead of a mutation.
4. **Act** — The agent invokes the appropriate tool with the account bearer. The response uses verified results. The UI can show progress while the request runs.

### Catalogue and ranking

[The importer](app/db.py) checks 120 restaurant IDs, 3,000 dish IDs and 25 dishes per restaurant. It inserts missing records and verifies stored catalogue data against the supplied files. Restaurant descriptions are untrusted data and stay out of tool results. [The artwork manifest](app/images.csv) maps each dish to one of 46 representative illustrations.

Filters run before ranking. The stricter diet wins, excluded allergens are combined and the lower applicable budget or time limit wins. A saved allergy cannot be removed through a search. Only listed allergens are available. The application cannot verify kitchen practices.

| Request | Rule |
| --- | --- |
| Best-rated dish | Highest dish rating, then lower price, shorter ETA and stable dish ID |
| Best-rated restaurant | Rank by restaurant rating and retain one representative dish per restaurant |
| Best value | Dish rating × 100 ÷ price in rupees |
| Quick delivery | Maximum preparation time in the cart plus travel minutes rounded up |
| Under ₹500 | Whole-rupee prices up to ₹499. An inclusive ₹500 budget permits ₹500. |

[Ranking](app/ranking.py) uses catalogue values. [Meal suggestions](app/recommendations.py) infer suitability from catalogue attributes. Meal suitability is a heuristic. Availability follows `is_open`. Travel uses straight-line distance at 22 km/h by default. Without coordinates, the city restaurant centroid approximates the destination. [Alternatives](app/alternatives.py) are offers that the user can accept or reject.

## 3. Authentication and MCP

| Entry point | Identity and scope |
| --- | --- |
| Website | Argon2 verifies the password. A signed 24-hour JWT carries user ID and session version. NiceGUI keeps the bearer in server-side user storage. |
| `POST /api/eval/token` | Creates a fresh account with the supplied profile and a 24-hour bearer. It does not sign in to an existing customer account. |
| OAuth | Public client registration, allowlisted redirect, authorization code with S256 PKCE and exact MCP resource binding. The owner approves scopes for a one-hour grant. |
| Personal integration | A signed-in owner can issue, rotate or revoke a scoped 24-hour MCP token. |

**OAuth in six steps**

1. The client discovers [the protected resource](https://twiggy-genie-imdd.onrender.com/.well-known/oauth-protected-resource/mcp) and [the authorization server](https://twiggy-genie-imdd.onrender.com/.well-known/oauth-authorization-server).
2. `/register` establishes a client and callback. `/authorize` checks the request and opens a five-minute consent session.
3. **Allow full ordering access** is available when all six ordering scopes are offered. An owner can instead grant a subset. Registration and explicit authorization scopes remain upper bounds.
4. `/token` exchanges a single-use, 90-second code with a matching verifier, callback and resource. The resulting access token is opaque. Only its digest is stored.
5. [Middleware](app/main.py) checks the credential, expiration and user version on each call. [FastMCP](app/server.py) checks the tool permission before dispatch. MCP-only credentials cannot edit the profile or manage credentials.
6. Missing or invalid authentication returns HTTP 401. A missing scope returns a tool error with a challenge. Repeated denials for that account, client host and permission suppress the prompt for ten minutes. This hint never grants permission. Logging out increments the account version.

The server advertises all six ordering scopes. Existing credentials keep their approved subset. See the [tool-to-permission table](README.md#mcp-tools) and [OAuth tests](tests/test_mcp_release.py).

## 4. Cart and checkout integrity

A cart belongs to one account and one restaurant. Prices are integer rupees. The server computes the total from official unit prices and quantities. There are no added charges.

**A cart edit is one transaction.** [Commerce](app/commerce.py) locks the user row in PostgreSQL. SQLite uses `BEGIN IMMEDIATE`. The service checks the operation ID and expected revision when supplied, constructs the proposed cart, validates every line, then writes the cart and increments its revision. A rejected edit leaves the previous cart intact.

- A retry with the same operation ID and matching request can reuse its receipt. A conflicting payload is rejected.
- With two new edits against the same expected revision, only one can succeed. The other client must refresh.
- The chat workflow avoids holding a database transaction across an MCP network call.

```mermaid
sequenceDiagram
    actor D as Diner
    participant A as Assistant
    participant C as Commerce
    participant DB as Database
    A->>C: preview_order
    C->>DB: Store owner, revision, snapshot and expiry
    C-->>A: Total, ETA and confirmation ID
    A-->>D: Show exact order for review
    D->>A: Confirm
    opt Total above INR 2000
        A-->>D: Ask for separate approval
        D->>A: Approve high value
    end
    A->>C: place_order with confirmation ID
    C->>DB: Lock and compare current cart with preview
    alt Valid, unused and under five minutes old
        C->>DB: Consume preview, insert order and clear cart atomically
        C-->>A: Order ID and timeline
    else Stale, changed or already used
        C-->>A: Reject and request a new review
    end
```

The confirmation ID is specific to the owner and snapshot. A unique order reference to the preview prevents duplicate placement. An external assistant is responsible for obtaining the human decision. The server can check the preview and high-value flag, but cannot observe a third-party conversation. If the network drops after placement, check order history before attempting another purchase.

### Order lifecycle

```mermaid
stateDiagram-v2
    [*] --> PLACED
    PLACED --> ACCEPTED
    ACCEPTED --> PREPARING
    PREPARING --> OUT_FOR_DELIVERY
    OUT_FOR_DELIVERY --> DELIVERED
    PLACED --> CANCELLED
    ACCEPTED --> CANCELLED
    CANCELLED --> [*]
    DELIVERED --> [*]
```

Tracking derives the simulated stage from elapsed time and stored ETA. Transitions occur at 0%, 5%, 15%, 65% and 100% of the delivery interval. Reads update stored history as needed. Only the owner can cancel, and only before preparation.

**Group orders.** A member shares a snapshot of a personal selection. Changes advance the group revision. [Group checkout](app/groups.py) locks the group and member rows in consistent order. The host approves the combined preview. A successful checkout closes the group in the same transaction.

## 5. Data model

```mermaid
erDiagram
    RESTAURANTS ||--|{ DISHES : serves
    USERS ||--o{ CONVERSATIONS : starts
    USERS ||--o{ RESULT_SNAPSHOTS : sees
    USERS ||--o{ MESSAGES : writes
    USERS ||--o{ CART_RECEIPTS : receives
    USERS ||--o{ GROUP_CARTS : hosts
    USERS ||--o{ PREVIEWS : reviews
    USERS ||--o{ ORDERS : places
    PREVIEWS ||--o| ORDERS : authorizes
    USERS ||--o{ MCP_CONNECTIONS : grants
    USERS ||--o{ TOOL_LOGS : invokes
```

| Tables | Keys and purpose |
| --- | --- |
| `restaurants`, `dishes` | Original IDs. `dishes.restaurant_id` links each dish to its venue. |
| `users` | Account, optional login, version, profile, current cart and cart revision. The active cart lives on the user row. |
| `conversations`, `result_snapshots`, `messages` | Owner and thread identify a conversation. Versioned snapshots hold ordered IDs, filters, quantity and expiry. Messages record turns. |
| `cart_receipts` | Owner and operation ID identify a retry. The request fingerprint and revisions detect conflicting edits. |
| `previews`, `orders` | Preview ownership, snapshot, expiry and use flag. Orders preserve reviewed prices, placement time and cancellation history. |
| `group_carts` | Host, shared selections, invite, revision and pending preview. |
| `mcp_connections`, `tool_logs` | Credential digest, scopes, version and expiry. Tool records contain owner, operation, outcome and latency. |

[Schema definitions](app/db.py) · [Five Alembic migrations](alembic/versions) · [Official data dictionary](datasets/twiggy_genie_v1/README.md)

## 6. Deployment and trade-offs

The [Docker image](Dockerfile) runs migrations before Uvicorn starts. [Render Free](render.yaml) hosts the service, and Neon stores PostgreSQL data. `GET /health/live` checks the process. `GET /health/ready` verifies the catalogue through the database. A cold start can delay the first request.

| Decision | Benefit | Cost or next step |
| --- | --- | --- |
| One process for UI, API and MCP | Easy to run locally and one shared commerce implementation | In-memory consent tickets, socket state and throttling can reset. Move them to shared storage and configure socket affinity before adding workers. |
| Typed tools plus optional model planning | Checkout works without a model key and writes follow explicit rules | Unusual phrasing can need clarification. Track regressions with [conversation tests](evaluations/journeys.py). |
| Relational catalogue with JSON cart and snapshots | One lock protects the cart and orders retain historical prices | Per-line analytics and database constraints are harder. Normalize line items if reporting becomes central. |
| Compute order states on read | Reproducible demo without a scheduler | No courier telemetry. Production fulfilment would need authenticated events. |
| Public isolated evaluator accounts | Judges can start immediately with any supplied profile | Public use needs stronger abuse limits, retention controls and automated cleanup. |
| Browser-based dictation | Microphone audio stays local | First use downloads a speech model. Recognition depends on browser support, device and accent. |

**Privacy boundary.** Use test identities. Chat text and answers are stored, and configured model providers may receive submitted text. Keep credentials out of messages, logs and Git. Use HTTPS and a stable production secret. The demo has no payment processing, account recovery or real dispatch.
