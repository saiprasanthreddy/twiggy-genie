# Live AI evaluation · 26 December 2026

[Public deployment](https://twiggy-genie-imdd.onrender.com) · [tested revision](https://github.com/saiprasanthreddy/twiggy-genie/tree/4d5aebd) · [JSON traces](official.json) · [CSV](official.csv)

**39/40 fulfilled (97.5%)** using the project's [contract checks](../run.py) on all 40 supplied intents. This is a self-evaluation. No organizer score is implied.

Measure | Observed
---|---
Detected constraint violations | 0
Required previews passing | 7/7
Scripted selections after alternatives | 1
Unprompted placement calls | 0
Tool calls per case | 2.67
Failed tool calls | 0/107
Mean / median latency | 3912 / 3306 ms
P95 / maximum | 6719 / 12226 ms
Reported tokens | 7,123
Estimated inference cost | $0 under the confirmed free plans. Billing was not independently audited.

## First response by planner

- gemini-3.1-flash-lite handled 33 cases.
- rules handled 5 cases.
- openai/gpt-oss-20b handled 2 cases.

## Unfulfilled requests

- 34 — a dessert under 150. No matching dish fits ₹150. The lowest available price across cuisines under your other filters is ₹184. Keep this budget or choose a new one?

Independent inspection of all Hyderabad vegetarian dishes, including closed restaurants, found the cheapest listed price was INR 184. The INR 150 ceiling stayed in force.

Cases requiring a scripted choice were {', '.join(str(r['id']) for r in rows if r['followup']) or 'none'}.

## Method

Four concurrent cases per batch. Each used a temporary isolated evaluation identity, the original profile constraints and request, and the public chat, cart and order APIs. Latency includes state verification. Temporary records were removed. The scoring code and dataset were unchanged. A scripted selection chooses the first offered alternative when a preview is required. See the followup column for affected cases. Passing these checks does not establish exact dish relevance or human approval.

AI was enabled throughout. The app can use rules for deterministic actions or when neither provider returns a usable plan. Counts cover accepted responses and omit discarded provider attempts. JSON turns preserve model attribution across follow-ups. The app dashboard and the original report describe a separate rules-only baseline.

The initial run scored 38/40. One vague request became an invalid name search. In the next run a model invented a specific dish for a general lunch. The planner now distinguishes meal descriptors from names, checks proposed names against user wording and asks for clarification on ungrounded requests. The reported results come from one complete rerun after the planner changes, including a guard against treating dietary labels as restaurant cuisines.
