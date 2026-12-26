# HTTP API
Use JSON. Interactive schemas are at /docs. Amounts are rupees, durations minutes, timeline timestamps Unix seconds.

| Route | Body and result |
|---|---|
| GET /health/live and /health/ready | Process and catalogue readiness |
| POST /api/signup | email, password of 8–128 characters and profile → token |
| POST /api/login | email and password → token |
| POST /api/eval/token | profile → fresh token |
| GET or PUT /api/profile | read or replace profile. A write clears the cart |
| POST /api/logout | revoke all sessions for this account |
| POST /api/chat | text and optional thread → kind, text, data, trace, model, usage |
| GET /api/messages | last 50 turns for this account |
| POST /api/{tool_name} | same JSON inputs as MCP_GUIDE.md |

All commerce, chat, profile and logout routes require Authorization Bearer. Use {} for empty inputs. Profiles require city. Optional name, address, lat and lng together, diet, allergens, budget and max_minutes. Diet defaults to nonveg, allowing all three food classifications. Validation failures use 422, invalid credentials 401, duplicates 409 and throttling 429. A valid commerce request can return HTTP 200 with ok=false and a business reason. Check ok before data.
## Group endpoints
POST /api/group with a Bearer token and action create returns group and invitation. Send group and invitation with join. Other actions take group and one of view, share, withdraw, remove (member), revoke, invite, preview, confirm (confirmation_id, confirm_high_value) and close. Only the host may issue invites, remove members, review, confirm or close. See FEATURES.md.
