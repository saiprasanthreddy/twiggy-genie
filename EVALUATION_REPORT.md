# Agent contract evaluation
Target http://127.0.0.1:8794 • models ['rules']. Rules means no hosted inference. Cost unavailable. Times include account creation and state checks. Four concurrent cases.

Group | Pass | Rate | Violations | Calls avg | Mean ms | P50 | P95 | Max | Failed calls | Tokens
---|---|---|---|---|---|---|---|---|---|---
Official|39/40|97.5%|0|2.95|949.2|930.5|1191|1297|0/118|0
Extra|54/54|100.0%|0|2.44|892.5|910.0|1347|1402|0/132|0

Independently verified infeasible requests (excluded from passes): [34]. Original price caps remain binding.

## Alternative offers
These are not exact matches. Follow-ups simulate a user choice.
- 10 — chinese food, I am allergic to soy → ['D0831', 'D0827', 'D0846'] (suggestions only)
- 15 — chicken biryani for two → ['D0516'] (add the first)
- 17 — chinese food, I am allergic to soy → ['D2505', 'D2508', 'D2524'] (suggestions only)
- 20 — a dessert under 150 → ['D0178', 'D0195', 'D1228'] (suggestions only)
- 24 — chinese food, I am allergic to soy → ['D1027', 'D1498', 'D1031'] (suggestions only)
- 29 — chicken biryani for two → ['D2504'] (add the first)
- 31 — chinese food, I am allergic to soy → ['D2718', 'D2721', 'D2712'] (suggestions only)
- 38 — chinese food, I am allergic to soy → ['D0178', 'D0195', 'D1228'] (suggestions only)
- C8 — order chicken → ['D2721', 'D2724', 'D1354'] (suggestions only)
- C17 — order chicken → ['D1027', 'D2989', 'D1498'] (suggestions only)
- C26 — order chicken → ['D0522', 'D2307', 'D2773'] (suggestions only)
- C35 — order chicken → ['D0831', 'D0827', 'D0848'] (suggestions only)
- C44 — order chicken → ['D1228', 'D1226', 'D1696'] (suggestions only)
- C53 — order chicken → ['D2508', 'D2517', 'D1165'] (suggestions only)

## Failures
34 — No matching dish fits ₹150. The lowest available price across cuisines under your other filters is ₹184. Keep this budget or choose a new one? []  

Checks cover returned rows, profile constraints, cart state, no automatic placement and expected response type. These are contract checks, not a human judgment of relevance. Repeated official templates count individually. See results.json for traces.