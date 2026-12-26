# Readiness audit
26 December 2026. No evaluator score assigned. Commands assume the supplied environment and a running local server unless using scripts/check.py.

Area | Max | Files | Verification | Evidence and remaining issues
---|---|---|---|---
Identity and data | 10 | app/db.py, main.py | python -m pytest | Signup, login, isolation and logout pass. SQLite and Docker PostgreSQL 16 verified
Commerce | 15 | app/commerce.py | python -m pytest | Cart, replacement, cancellation and timeline exercised. Single address and restaurant
MCP | 20 | app/server.py | python tests/smoke.py | All eight tools passed over public HTTPS with the MCP SDK. Other assistants untested
Agent | 20 | app/agent.py | python -m evaluations.run | Real graph and MCP. Hosted planning verified in [live checks](evaluations/live/README.md). Rules have limited vocabulary and last-turn memory
Guardrails | 15 | app/commerce.py | python -m pytest tests/test_storage.py | Expiry, closed venue, changed price and injected descriptions checked. Natural language cannot capture every safety constraint
Evaluation | 10 | evaluations/run.py | python -m evaluations.run | Local baseline 39/40 official, 54/54 extra. One verified impossible cap and one scripted follow-up. Automated predicates do not prove all semantic requirements
Engineering | 10 | Dockerfile, render.yaml, .github | python scripts/check.py tests/browser.py | Chrome, Ruff and mypy passed. Docker and PostgreSQL tested. GitHub Actions passed. Continuous availability unverified
Bonus | 30 | app/agent.py, web.py | python -m pytest | Basic Hinglish, context ranking, previous order and status updates. Group cart, voice workflow, streamed ranking and dashboard implemented. Physical microphone unverified. No weather feed

## Phases
- [x] 0 Dataset — Verified locally
- [x] 1 Foundation — Verified locally
- [x] 2 Storage — SQLite and PostgreSQL verified
- [x] 3 Identity — Local tests passed
- [x] 4 Commerce — Core paths passed
- [x] 5 MCP — SDK passed locally and over HTTPS
- [ ] 6 Safety — Negative tests passed, broader review pending
- [x] 7 Agent — Rules and hosted providers verified
- [x] 8 Web — Chrome paths passed
- [ ] 9 Experience — Partial, live tool events and tracking
- [ ] 10 Extras — Group tests passed, live voice pending
- [x] 11 Evaluation — 94 cases measured
- [x] 12 QA — Local suite passed
- [ ] 13 Hardening — Partial, further security review needed
- [x] 14 Release — Docker deployed on Render Free and verified over HTTPS
- [x] 15 Docs — Written
- [ ] 16 Interview — Guide written, rehearsal pending
- [ ] 17 Audit — Local review only

## Release gaps
No uptime guarantee or competition submission. No paid services used. Use DEPLOYMENT.md and SUBMISSION_CHECKLIST.md. Graph responses use Python templates over tool facts. Hosted models are limited to proposing search parameters. There is no full free-form conversation engine. Compare by value streams a model ranking. Core checkout text stays deterministic. Address text does not trigger geocoding. Retention and shared throttling need operational review.
## Render verification, 26 December 2026

[Deployment](https://twiggy-genie-imdd.onrender.com) at 7edc488 passed both health endpoints, catalog counts, authentication enforcement, all eight MCP calls, and a Neon cancellation check. Headless Chrome verified signup, chat, checkout, cancellation, mobile layout, group creation and closure, logout, and local dictation with simulated microphone input. Synthetic test records were removed. After this initial smoke test Gemini and Groq were enabled on Render. Free instances can sleep.
