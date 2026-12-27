# MCP verification

The local Python MCP SDK initialized, negotiated the protocol and discovered eight typed tools. tests/smoke.py ran all eight through a simulated checkout, tracking and cancellation. tests/test_connections.py verified personal-token scope denial, wrong owner, invalid credentials, expiry, revocation, OAuth metadata, disallowed redirects, consent, PKCE failure, resource mismatch, one-time exchange and actual MCP reads with the issued token. Chrome exercised personal credential rotation. No claim of third-party account linking.
