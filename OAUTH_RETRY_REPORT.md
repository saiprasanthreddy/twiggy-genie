# OAuth retry investigation

[Server release 4159278](https://github.com/saiprasanthreddy/twiggy-genie/commit/4159278200ea598280e2f88f1c17c16176ceaf77) · [Render Free](https://twiggy-genie-imdd.onrender.com)

## What caused the loop

A read-only review of the eight most recent ChatGPT grants before the fix found eight unexpired catalogue-only tokens. All lacked cart:read (view_cart and preview_order), cart:write (add_to_cart) and orders:read (track_order). A successful token exchange could repeat the same two scopes. The server challenged every denied call, including a retry with another valid but equally limited token. The client could therefore report success and immediately request authentication again.

Reproduced with one registration, omitted scopes and repeated approval of the default selections. The original client request and exact checkbox choices were unavailable. The grant data cannot distinguish an explicitly restricted registration, a narrow authorization request or a user accepting only the default selections. No personal cart or credentials were changed.

## Changes

- app/access.py aligns the issuer with the authorization server listed in resource metadata and serves identical metadata at the root and /mcp discovery paths. Neither discovery inconsistency alone explains the narrow grants.
- app/main.py passes the verified grant label in request-local context and resets it after each request.
- app/server.py sends the [OpenAI tool challenge](https://developers.openai.com/apps-sdk/build/auth/) once per account, callback host or personal credential category, and missing scope in ten minutes. Unchanged retries fail with an actionable error and no new dialog. A second call for a different missing scope can still prompt. The bounded 4,096-entry hint cache is transient on the single worker. Restarts or eviction may allow another prompt. Hints never confer access.
- app/web.py identifies recently missing permissions and requires a deliberate choice to proceed without them. **Select cart and order tracking** selects cart:read, cart:write and orders:read when offered. Review existing selections before **Allow access**. The shortcut does not select orders:write. If permissions are absent, recreate the connection with a client registration and authorization request that allow them.
- tests/test_mcp_release.py exercises discovery, OAuth retry and MCP reconnection. tests/market.py covers browser approval. tests/test_connections.py adds callback and client identity checks. MCP_AUTHENTICATION.md documents recovery.

## Security boundaries

Delegated OAuth access tokens are opaque random credentials. The server looks up the token digest, owner, grant expiry and account version on every request. There is no JWT signature, issuer or audience field on these tokens. Issuance is local and restricted to the exact /mcp resource at authorization and exchange. Signed registration identifiers use HS256 and the twiggy-registration audience. They cannot be used as access tokens. The existing account JWT flow is separate. Grants persist in the database across MCP sessions. Pending codes and consent tickets remain in worker memory. OAuth grants expire after one hour and require fresh consent. No refresh grant, permission expansion, migration or change to order confirmation rules.

## Verification

- Local isolated database — 111 passed, two SDK deprecation warnings. Ruff, mypy, Chrome consent, storefront, login and SDK checkout smoke tests passed. Tests rejected incorrect redirect, verifier, resource, reused code, invalid registration signature, wrong audience, expired credentials and unapproved scopes.
- Render Free with a temporary Neon simulator identity — both discovery paths, endpoint metadata, public registration, S256 PKCE, callback URI and state, code exchange, limited token challenge and unchanged-scope retry stop passed. After explicit approval, add_to_cart, view_cart, preview_order and track_order worked across new MCP sessions. The old token stayed restricted. Placement without orders:write was denied.
- All eight tools passed on the live endpoint including search_restaurants, get_menu, place_order and cancel_order under separately approved scopes. Cart pricing, budget, concurrent edits, replay protection, high-value approval, dietary restrictions, image responses and revocation passed. The test identity and simulated order were removed and the official catalogue was verified.
- The SDK test parsed the allowlisted ChatGPT callback locally without following it. The actual ChatGPT account still needs a new grant and host-side retry. No test changed that account's permissions.

Reproduce locally in the project virtual environment with Chrome installed.

```powershell
python scripts/check.py "-m pytest -q" tests/smoke.py tests/market.py
```
