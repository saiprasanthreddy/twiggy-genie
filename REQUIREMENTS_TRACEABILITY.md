# Twiggy Genie verification matrix
Each phase depends on the preceding core work. Optional enhancements can ship independently. Outputs are the files listed. See PROJECT_STATUS.md for current verification.

Phase | Objective and tasks | Files | Acceptance test | Initial status
---|---|---|---|---
0 Dataset|Validate IDs, types, injections and expected outcomes|datasets|audit counts and joins|Inspected
1 Foundation|Pin packages and configure runtime|requirements.txt, app/main.py|import and health|Planned
2 Storage|Migrate and seed catalogue twice|app/db.py, alembic|120 venues and 3000 items|Planned
3 Identity|Hash passwords, issue and revoke JWTs|app/main.py|signup, token and isolation tests|Planned
4 Commerce|Filter, price and simulate lifecycle|app/commerce.py|cart and status tests|Planned
5 MCP|Expose eight authenticated tools|app/server.py|SDK round trip|Planned
6 Safety|Recheck constraints and bind previews|app/commerce.py|negative and replay tests|Planned
7 Agent|Parse intent and call MCP via graph|app/agent.py|multi-turn tests|Planned
8 Web|Render ordering and account flows|app/web.py|browser walkthrough|Planned
9 Experience|Add memory and live events|app/web.py|check history and tracking|Planned
10 Extras|Support mixed language, context, voice and groups|app|exercise bonus paths|Planned
11 Evaluation|Measure isolated requests|evaluations|40 official and 50 additional cases|Planned
12 QA|Automate regressions|tests|pytest and Playwright|Planned
13 Hardening|Check races and secrets|tests, app|review logs and concurrency|Planned
14 Release|Package containers and CI|Dockerfile, .github|build and HTTPS smoke|Planned
15 Docs|Write operator guides|README.md|review commands|Planned
16 Interview|Prepare explanations and demo|INTERVIEW_PREPARATION.md|40 questions|Planned
17 Audit|Map rubric to evidence|PROJECT_STATUS.md|flag unverified items|Planned

25 Dec — data through web. 26 Dec — evaluations, security and packaging. 27 Dec — live verification and walkthrough before 23:59 IST.

NiceGUI → LangGraph → authenticated Streamable HTTP → FastMCP → shared commerce ← FastAPI. SQLAlchemy transactions → PostgreSQL.

Rubric mapping by phase — identity 2–3, commerce 4, MCP 5, safety 6, agent 7–9, extras 10, evaluations 11, engineering 12–17.