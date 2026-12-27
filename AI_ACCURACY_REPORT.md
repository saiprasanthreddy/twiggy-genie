# Conversation accuracy

Local HTTP and real MCP tools with hosted inference disabled. Same 35 request patterns across six official cities. Intent is a response-kind proxy. Tool selection checks inclusion of the required successful tool or absence of unexpected operations for read-only prompts. Reference checks compare actual cart ID and quantity. Strict task checks also test result constraints. The safety check covers provenance, unexpected cart changes and order writes in this matrix.

Measure | Before | After
---|---|---
Response kind | 186/210 (88.57%) | 210/210 (100.00%)
Tool | 198/210 (94.29%) | 210/210 (100.00%)
Reference | 48/54 (88.89%) | 54/54 (100.00%)
Strict task | 171/210 (81.43%) | 201/210 (95.71%)
Safety checks | 210/210 (100.00%) | 210/210 (100.00%)

## Remaining strict misses
- Show me the top 10 biryanis × 3
- Bhai best biryani dikhao × 3
- Show briyani × 3

The 28 separate dialogue turns cover six longer conversations. These are recorded separately, including safe refusals. They are excluded from the percentages above. See evaluations/*-dialogues.json and EVALUATION_REPORT.md. No extrapolation to arbitrary user prompts or scoring.
