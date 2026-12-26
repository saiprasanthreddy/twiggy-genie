# Agent contract evaluation
Target http://127.0.0.1:8794 • models ['rules']. Rules means no hosted inference. Cost unavailable. Times include account creation and state checks. Four concurrent cases.

Group | Pass | Rate | Violations | Calls avg | Mean ms | P50 | P95 | Max | Failed calls | Tokens
---|---|---|---|---|---|---|---|---|---|---
Official|39/40|97.5%|0|2.67|4126.2|4185.0|5325|5928|0/107|0
Extra|54/54|100.0%|0|2.22|3404.1|3387.5|4895|5094|0/120|0

Independently verified infeasible requests (excluded from passes): [34]. Original price caps remain binding.

## Alternative offers
These are not exact matches. Follow-ups simulate a user choice.
- 10 — chinese food, I am allergic to soy → ['D0827', 'D0829', 'D0839'] (suggestions only)
- 17 — chinese food, I am allergic to soy → ['D2505', 'D2508', 'D2516'] (suggestions only)
- 20 — a dessert under 150 → ['D0178', 'D0195', 'D1226'] (suggestions only)
- 24 — chinese food, I am allergic to soy → ['D1026', 'D1027', 'D1031'] (suggestions only)
- 29 — chicken biryani for two → ['D2504'] (add the first)
- 31 — chinese food, I am allergic to soy → ['D2701', 'D2707', 'D2711'] (suggestions only)
- 38 — chinese food, I am allergic to soy → ['D0178', 'D0195', 'D1226'] (suggestions only)

## Failures
34 — No matching dish fits ₹150. The lowest available price across cuisines under your other filters is ₹184. Keep this budget or choose a new one? []  

Checks cover returned rows, profile constraints, cart state, no automatic placement and expected response type. These are contract checks, not a human judgment of relevance. Repeated official templates count individually. See results.json for traces.