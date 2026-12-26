# Engineering decisions
- A modular Python service keeps cart safety identical across API and MCP. The web graph calls the real HTTP transport.
- Use official IDs and is_open. Avoid interpreting venue text. The dataset has no separate stock or dish description field.
- Keep prices in whole INR and add no invented fees. One restaurant per cart makes travel and ETA unambiguous. Explicit coordinates are preferable to the approximate city centroid.
- Use strict saved constraints. Clearing the cart resets extra cart limits, while changing the profile invalidates all existing previews.
- Use TWIGGY_DATABASE_URL to avoid inheriting unrelated database configuration. An initial attempt with a generic URL failed before connecting because of an unsupported schema parameter.
- An SDK signature originally exposed a default factory placeholder. A Pydantic list default corrected optional allergens. The browser now uses in-process ASGI for REST and actual Streamable HTTP for MCP.
- Use the official SDK reference at https://github.com/modelcontextprotocol/python-sdk and provider compatibility reference at https://ai.google.dev/gemini-api/docs/openai. The pinned local packages were exercised together. Provider behavior remains unverified.