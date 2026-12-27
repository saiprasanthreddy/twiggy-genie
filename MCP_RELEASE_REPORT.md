# Twiggy Genie MCP verification

## Diagnosis and fixes

The connected app could search but view_cart and track_order reported missing scopes. The tool map was correct. Registration without a scope capped clients at catalogue access, authorization without scopes defaulted to the same two permissions and the approval page had no controls. Ordinary error text gave clients no structured reauthorization signal. The old client's original registration and consent request were unavailable, so the exact step that limited that grant is unknown.

New registrations with omitted scope can request any supported permission. Explicit client limits and explicit authorization requests still constrain approval. Omitted authorization scope starts with catalogue access checked where allowed. The user chooses the approved subset. Existing tokens keep their grants. Invalid tokens get HTTP 401. Missing permissions return an MCP tool error with a scope challenge. Tools advertise their individual requirements and mutation hints.

The filters came from the effective account policy. A tool can tighten restrictions but cannot relax them. Account → Profile → Save preferences already requires the owner session. It resets cart and preview state. No profile write scope was added. The original account and allergy settings were left alone.

Images previously came from a UI-only manifest. Both listing tools now include absolute image_url and image_type values. These are shared representative illustrations, not restaurant photographs. The server validates IDs, names, asset paths and full manifest coverage and specifies the WebP media type on Windows.

## Local verification

109 pytest cases passed on isolated SQLite. Two older SDK calls emitted deprecation warnings. Ruff and mypy passed. Separate SDK smoke and Chrome runs passed storefront, authentication, personal token rotation and revocation, menu, Hinglish, multi-tab cart and checkout checks. AI providers were disabled locally.

| MCP tool | Required permission | Successful test coverage |
| --- | --- | --- |
| search_restaurants | restaurants:read | Official results, diet and allergen enforcement, image fetch |
| get_menu | menu:read | Menu retrieval and image fetch. REST coverage of 120 menus, 3,000 mappings and 46 assets |
| add_to_cart | cart:write | Add, set quantity, replace, remove, clear, over-budget rejection, duplicate operation replay, conflicting payload rejection |
| view_cart | cart:read | REST parity, totals from official unit prices times quantities, empty cart after checkout |
| preview_order | cart:read | Total, 300-second lifetime and high-value status |
| place_order | orders:write | Expired preview rejected using an isolated test timestamp, changed cart rejected, extra approval above INR 2,000, single-use replay rejected |
| track_order | orders:read | History, specific order total and cross-account denial |
| cancel_order | orders:write | Eligible order cancelled, unauthorized token and other account denied |

Two simultaneous clients submitted the same revision. Exactly one edit succeeded. The simulator charges no separate delivery fee or tax, so total equals subtotal. No fee or pricing rule was introduced. The existing client must obtain explicit human confirmation for placement and cancellation. A write token alone is not evidence of a human decision. The server checks the preview and high-value flag for placement and ownership and eligible status for cancellation.

OAuth tests covered public registration, PKCE exchange, default and selected scopes, refusal of unrequested escalation, discovery metadata, limited and full access. A delegated credential could not change preferences. An owner changed diet and budget while dairy and egg exclusions persisted.

## Files and reproduction

- app/access.py and app/web.py handle consent and scope limits.
- app/server.py and app/main.py expose tool permissions, authorization errors and media type handling.
- app/artwork.py and app/commerce.py share and validate artwork and return image URLs.
- tests/test_mcp_release.py, tests/test_final.py and tests/market.py cover OAuth, SDK checkout, assets and browser consent.
- MCP_AUTHENTICATION.md and this report document the release. No database migration.

Run in the project virtual environment with Chrome installed.

```powershell
python scripts/check.py "-m pytest -q" tests/smoke.py tests/market.py tests/browser.py
```

## Deployment verification

[Release c9049f0](https://github.com/saiprasanthreddy/twiggy-genie/commit/c9049f0fe39662afd2494086f4dabdaef0b6ca13) is live on the existing [Render Free service](https://twiggy-genie-imdd.onrender.com). No service or plan change was needed.

- Chrome completed a local authorization redirect and PKCE exchange. Starting from two checked catalogue boxes, adding cart:read issued exactly those three permissions.
- All eight tools passed through the live HTTPS MCP endpoint using temporary personal grants on a new simulator identity. A restricted grant returned the cart scope challenge. Owner-only profile editing, dietary restrictions, both image downloads, cart and pricing checks, concurrent writes, preview, changed-cart rejection, high-value approval, replay denial, tracking and cancellation passed. Both revoked grants returned HTTP 401.
- The temporary account and simulated transaction were removed. Official catalogue verification passed afterward. No customer transaction was submitted.
- The connected ChatGPT app independently returned HTTPS illustration URLs in both search and menu results. Its existing grant was not changed. Browser consent, controlled token expiry and cross-owner order denial were tested locally. Live ChatGPT reauthorization and subsequent cart and order access remain unverified until the owner reconnects.

## Remaining user action

Reconnect ChatGPT and approve cart:read, cart:write and orders:read as needed alongside the two catalogue scopes. Select orders:write only for confirmed placement and cancellation. A client pinned to a previous narrow registration may need to register again. Client prompts depend on the host. See [OpenAI authentication](https://developers.openai.com/plugins/build/auth) and [MCP authorization](https://modelcontextprotocol.io/specification/2025-11-25/basic/authorization).
