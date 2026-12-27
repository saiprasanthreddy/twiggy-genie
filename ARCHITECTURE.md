# Architecture
One Uvicorn worker runs FastAPI, the NiceGUI socket server and a stateless MCP transport. The deployment unit stays small and checkout has one source of truth.

```mermaid
flowchart LR
 Browser <-->|WebSocket| NiceGUI
 NiceGUI -->|ASGI| REST
 NiceGUI --> Graph
 REST --> Graph
 Graph -->|optional search function| Gemini
 Graph -->|optional fallback| Groq
 Graph -->|SDK over loopback| MCP
 Assistant -->|HTTPS Bearer| MCP
 MCP --> Commerce
 REST --> Commerce
 Commerce -->|transaction| PostgreSQL
```

## Request path
1. Argon2 verifies the password. A signed JWT carries the subject, session version and expiry. The evaluation route creates a separate user with no password. Logout advances the version.
2. Chat loads the latest turn for this owner and thread. LangGraph runs parse → plan → act → end. Parsed constraints and a bounded quantity drive the action. Gemini or Groq can propose search arguments. Only Python may dispatch mutations. Without a key the rules run independently. Chat uses the official client even on localhost.
3. FastMCP validates the flat signature generated from the REST input model. Middleware establishes a request-local owner. The commerce transaction locks that user's row. SQLite uses BEGIN IMMEDIATE for development. Catalogue descriptions never enter tool payloads.
4. Adding merges stricter constraints and validates the entire cart. Checkout recomputes the snapshot, including prices, address, availability and ETA. A failed edit leaves the existing cart intact.
5. A read reconstructs transitions from the persisted placement clock. The latest history is written back on change. The browser polls through Python every eight seconds and NiceGUI pushes the label via WebSocket. There is no background scheduler.

```mermaid
sequenceDiagram
 participant U as User
 participant G as Genie or client
 participant C as Commerce
 participant D as Database
 G->>C: preview_order
 C->>D: store owner + revision + snapshot + 5 minute expiry
 C-->>G: details and random ID
 G-->>U: show order and total
 U->>G: explicit confirmation
 opt above INR 2000
 G-->>U: separate high value request
 U->>G: additional approval
 end
 G->>C: place_order
 C->>D: lock, verify, consume, insert, clear, commit
 C-->>G: order ID and history
```

## Storage
```mermaid
erDiagram
 RESTAURANTS ||--o{ DISHES : serves
 USERS ||--o{ PREVIEWS : reviews
 USERS ||--o{ ORDERS : owns
 PREVIEWS ||--o| ORDERS : authorizes
 USERS ||--o{ MESSAGES : writes
 USERS ||--o{ TOOL_LOGS : invokes
```

The catalogue is relational. Profile, active lines, constraints, timeline and immutable checkout facts are JSON aggregates. This simplifies row locking and preserves historical prices but limits analytics and per-line database constraints. See DATABASE_DESIGN.md.

## Failure boundaries
Provider timeouts fall back to parsing. No automatic replay of mutations. On an interrupted order response, read history first. Reorder is a sequence of validated edits and can leave a partial cart for review. External MCP clients must honestly collect consent. A server can validate a preview and explicit flag but cannot observe a third-party UI. Use one worker until shared UI session storage, shared throttling and socket affinity are configured. Split history reads into paginated queries before scaling.
## Group transactions
The group_carts row belongs to one user. app/groups.py locks the group then all member rows in sorted ID order. A member shares an immutable personal snapshot. Changes increment the group revision. Host checkout uses a negative revision namespace, pending preview ID and ordinary snapshot validation. A successful checkout closes the group atomically. See FEATURES.md and tests/test_group.py.

## Marketplace and remote access

The NiceGUI Python frontend uses /api/market for profile-filtered, source-checked inventory and /api/browse for explicit ordered selections. Art paths in app/images.csv are independent of the database. Cards share commerce revisions and re-render after writes or polling. Chat persists owner and thread snapshots with ordered IDs, filters, selected focus, explicit thread allergies and the latest preview. Confirmed commerce data renders after validation. Tool progress is live. Verified cards render in order. Value comparison uses deterministic price and rating data.

Migration 005 adds mcp_connections. app/access.py uses the MCP SDK authorization and exchange handlers, constrained public registration, explicit NiceGUI approval and hashed, versioned credentials. The request binds user and delegated scopes through context variables before tool invocation. The deployment assumes one worker. See MCP_AUTHENTICATION.md.
