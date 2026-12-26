# Agent contract evaluation
Target http://127.0.0.1:8794 • models ['rules']. Rules means no hosted inference. Cost unavailable. Times include account creation and state checks. Four concurrent cases.

Group | Pass | Rate | Violations | Calls avg | Mean ms | P50 | P95 | Max | Failed calls | Tokens
---|---|---|---|---|---|---|---|---|---|---
Official|37/40|92.5%|0|2.27|2255.9|2200.0|2725|2773|0/91|0
Extra|54/54|100.0%|0|2.11|2104.7|2115.0|2551|2728|0/114|0

## Failures
20 — No matching dish meets all restrictions. Would you like a different dish or cuisine? []  
29 — No matching dish meets all restrictions. Would you like a different dish or cuisine? []  
34 — No matching dish meets all restrictions. Would you like a different dish or cuisine? []  

Checks cover returned rows, profile constraints, cart state, no automatic placement and expected response type. These are contract checks, not a human judgment of relevance. Repeated official templates count individually. See results.json for traces.