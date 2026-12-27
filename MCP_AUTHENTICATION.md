# Authentication boundaries

POST /api/eval/token remains the competition entry point for a fresh isolated simulator account. Login and evaluator JWTs expire after 24 hours and are version-checked. They provide the original full account contract.

Personal access uses opaque, revocable, MCP-only bearer tokens with a 24-hour lifetime. The database retains only token digests. OAuth uses public dynamic registration with allowlisted callbacks, resource binding, S256 PKCE, 5-minute consent requests, single-use 90-second authorization codes and 1-hour MCP tokens. Discovery starts at /.well-known/oauth-protected-resource/mcp. No third-party password collection. Pending authorization state lives on the single worker and resets on restart. Revoke through the website. See [MCP authorization](https://modelcontextprotocol.io/specification/2025-11-25/basic/authorization).

restaurants:read permits search with dish details. menu:read permits menu retrieval. cart:read includes delivery address and preview. cart:write can alter the cart and see its result. orders:read includes order history. orders:write permits confirmation and cancellation. Grant write permissions only to trusted clients. External clients are responsible for obtaining human consent. The service enforces owner, expiry, cart matching, single use, high-value flag and commerce rules. Tool history contains tool, status and timing. Do not enable request body or credential logging.

## Ordering entirely from ChatGPT

Connect or reconnect Twiggy Genie at https://twiggy-genie-imdd.onrender.com/mcp and choose **Allow full ordering access**. Only approve your own request. The server asks for the six ordering permissions at connection and when a scope is missing. This explicit choice grants all eight commerce tools for one hour on your own account. There is no need to open the website to select dishes, edit the cart, review checkout, confirm, track or cancel during that grant.

Full access includes the delivery address and order history. It does not change saved allergies or grant account administration. Always review the current preview in chat and confirm placement. Above INR 2,000 confirm twice. Cancel an eligible order only on explicit request. The simulator does not take payment or arrange real deliveries.

If the button is missing, check the permissions the client requested. A client restricted to catalogue access must request the full list or be registered again. Disconnecting and reconnecting may reuse an old registration. For clients that support custom headers, **Select all ordering permissions** in Account → AI integrations before generating a personal credential. Never paste tokens into chat.

## Choosing permissions

Reconnect the app and check the permissions in the Twiggy consent screen. A client registering without a scope can request all six permissions. If authorization also omits scopes, only the two catalogue permissions start checked. Explicit registration and authorization lists remain upper bounds. Approval can narrow them. No existing token gains access. Restricted clients may need fresh registration. For personal tokens use Account → AI integrations to regenerate with selected access.

The first missing scope produces a tool error with an OAuth challenge. For ten minutes after that challenge, a retry lacking the same scope returns a permission error without reopening authentication. The consent page flags recently blocked permissions. Use Select cart and order tracking, review the checkboxes and choose Allow access. Placement and cancellation still need orders:write and explicit confirmation. Invalid credentials receive HTTP 401. Clients may require manual reconnection. Use Account → Profile → Save preferences to change personal settings. MCP credentials cannot edit that profile. Review allergens separately.

See the [MCP release report](MCP_RELEASE_REPORT.md).
