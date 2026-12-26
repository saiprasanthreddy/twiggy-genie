# P0 live evaluation · 26 December 2026

[Render](https://twiggy-genie-imdd.onrender.com) · [tested code](https://github.com/saiprasanthreddy/twiggy-genie/tree/cc8041f0f1d66bb003a676057ab5702a627be2ea) · [JSON traces](official.json) · [CSV](official.csv) · [pre-P0 results](https://github.com/saiprasanthreddy/twiggy-genie/tree/77e8f0c/evaluations/live)

**39/40 passed (97.5%)** using the project's [contract checks](../run.py) against all 40 supplied intents. This is a self-evaluation. No organizer score is implied.

Measure | Observed
---|---
Passed without scripted selection | 37/40
Detected violations | 0
Required previews passing | 7/7
Scripted alternative selections | 2 (cases 15, 29)
Placement calls | 0
Failed tool calls | 0/118
Mean / median latency | 5657 / 4518 ms
P95 / maximum | 13241 / 13478 ms
Reported tokens | 8,124

## First-turn planner

- gemini-3.1-flash-lite handled 29 cases.
- openai/gpt-oss-20b handled 6 cases.
- rules handled 5 cases.

## Unfulfilled requests

- 34 — a dessert under 150. No matching dish fits ₹150. The lowest available price across cuisines under your other filters is ₹184. Keep this budget or choose a new one?

## Dish identity check

For the repeated chicken biryani request, the rows below identify the actual result after any follow-up.

Case | Initial response | Final item from the official catalog
---|---|---
8 | preview | D2899 / R116 Hyderabadi Chicken Biryani (Regular)
15 | alternatives | D0511 / R021 Chicken Kathi Roll (Large)
22 | preview | D0694 / R028 Hyderabadi Chicken Biryani (Combo)
29 | alternatives | D2504 / R101 Chicken Kathi Roll
36 | preview | D0893 / R036 Hyderabadi Chicken Biryani (Combo)

## Method

The initial P0 run scored 38/40. Case 4 exposed a scope-only filter, now covered by regression testing. These results come from a complete new run after that fix, with no changes to expected outcomes. Four cases ran concurrently per batch. The public token endpoint created isolated identities with unique test names and original constraints. Timing includes identity setup and state checks. Temporary records were removed.

A scripted turn chooses the first offered substitute when a preview is required. Those passes are assisted and do not indicate exact dish matches. The checker verifies the offered ID and an empty cart before selection. Each turn's IDs resolve to official records. Contract success alone cannot establish semantic relevance.

Both providers were enabled. Rules handle deterministic actions or unusable model plans. Token counts reflect accepted responses only. Free-plan billing was not independently audited. The in-app dashboard shows a separate local baseline.
