# Connect an assistant

Server https://twiggy-genie-imdd.onrender.com/mcp

1. Sign in to Twiggy Genie. Open Account → Profile → Settings · AI integrations or Account → AI integrations.
2. Choose minimal access and generate a token. Copy once into a private client secret store. Use Streamable HTTP with the Authorization header set to Bearer followed by a space and the token. Never paste a secret into a chat or a tracked config file.
3. For Python see tests/smoke.py. For MCP Inspector or IDE clients configure a custom header only if supported. Start read-only. To test simulated checkout enable all six permissions.
4. Search with search_restaurants, request get_menu and retain ordered IDs. After user selection call add_to_cart and check view_cart. Show preview_order and wait for explicit consent. Pass the confirmation ID once. Request separate high-value consent if flagged. Track using track_order and call cancel_order only when authorized.
5. Regenerate or revoke under AI integrations. Logging out invalidates current credentials.

OAuth is an alternative only for compatible clients. Use automatic dynamic registration with public client authentication (none), explicit scopes, S256, and the server URL as resource. Review the callback and permissions before approval. A new authorization is required after one hour. No CIMD or refresh grant. ChatGPT and Claude account linking are unverified. Consult [OpenAI authentication](https://developers.openai.com/plugins/build/auth) and [Claude connectors](https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp).
