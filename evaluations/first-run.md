# Agent contract evaluation
Target http://127.0.0.1:8793 • models ['rules']. Rules means no hosted inference. Cost unavailable. Times include account creation and state checks. Four concurrent cases.

Group | Pass | Rate | Violations | Calls avg | Mean ms | P50 | P95 | Max | Failed calls | Tokens
---|---|---|---|---|---|---|---|---|---|---
Official|36/40|90.0%|0|2.15|2298.9|2312.5|2686|2931|0/86|0
Extra|54/54|100.0%|0|2.00|1948.9|1937.5|2436|2694|0/108|0

## Failures
5 — No matching dish meets all restrictions. Try a different dish or cuisine. []  
20 — No matching dish meets all restrictions. Try a different dish or cuisine. []  
29 — No matching dish meets all restrictions. Try a different dish or cuisine. []  
34 — No matching dish meets all restrictions. Try a different dish or cuisine. []  

Checks cover returned rows, profile constraints, cart state, no automatic placement and expected response type. These are contract checks, not a human judgment of relevance. Repeated official templates count individually. See results.json for traces.