# Technical walkthrough

## 30 seconds
Twiggy Genie lets a customer describe a meal and review a simulated order. Both the web assistant and external assistants use the same eight authenticated tools. The commerce service decides which dishes fit and whether a checkout is valid. The first thing I would demonstrate is why a changed cart cannot use an old approval.

## Two minutes
Start with the spicy vegetarian request in README.md. Identify diet, time, budget and peanut avoidance. Follow the SDK call from agent.py into server.py and commerce.py. Show the item classification and estimated minutes. Explain that the model only proposes search inputs. Show how an earlier yes has no authority without a pending preview. Change quantity and explain revision invalidation. Finish with tracking and the measured evaluation limits.

## Five-minute code tour
Spend one minute each on db.py seed and users, main.py authenticate and evaluation, server.py register and tools, agent.py parse/plan/act, then commerce.py summary/run/timeline. Open web.py review and tests/test_contract.py for the client and race demonstration. Read ARCHITECTURE.md alongside the code.

## Ten-minute demo
0–2 create an account in Bengaluru, choose veg and peanut. 2–4 submit the README prompt and inspect matching facts. 4–6 edit quantity, check the cap and request a fresh preview. 6–7 confirm, track and cancel before preparation. 7–9 run tests/smoke.py against the same server. 9–10 compare evaluations/first-run.md with EVALUATION_REPORT.md. Demonstrate the inventory limitation honestly.

## Twenty-minute mock
Use four minutes each on authentication, tool discovery, safety, evaluation and operations. Pick two questions per topic and answer from the implementation before reading the key. Explain what Codex generated and what you personally verified.

1. **Why Python?** The brief requires Python throughout. The browser views, graph, API and SDK use the same language.

2. **Why FastAPI?** It validates requests, generates OpenAPI and shares an ASGI event loop with MCP.

3. **Why NiceGUI?** Python callbacks drive reactive views over WebSockets without custom application JavaScript.

4. **Why PostgreSQL?** Row locks and unique constraints serialize conflicting checkout attempts.

5. **Why SQLite too?** It supports offline demos without a running database service. Its writes are more restrictive.

6. **Why LangGraph?** Explicit parse, plan and act nodes let us test the decision path independently.

7. **What is MCP?** A protocol for discovering and invoking typed capabilities from an assistant.

8. **How does discovery work?** Initialize a ClientSession and call list_tools. tests/smoke.py checks all eight output schemas.

9. **How is that different from REST?** MCP standardizes tool discovery and calls. REST clients follow our documented routes.

10. **Why Streamable HTTP?** It allows authenticated remote clients to use a normal HTTPS origin.

11. **Where does identity originate?** The server verifies JWT signature, expiration and stored session version.

12. **How do MCP handlers get the owner?** Middleware sets a request-scoped ContextVar and resets it after the request.

13. **How is logout enforced?** Increment users.version. Tokens with older versions fail.

14. **How are passwords protected?** Argon2 hashes them off the event loop. A database row contains only the resulting hash.

15. **How are schemas shared?** The MCP wrapper publishes a signature from a Pydantic model. REST consumes the same model as JSON.

16. **What does the model control?** It can propose search parameters. Deterministic Python dispatches cart and order operations.

17. **When does Genie ask?** It asks when input lacks a useful criterion, a reference has no prior selection or a budget blocks an order.

18. **How does memory work?** The most recent owner and thread answer supplies context. Order history supports reorder and ranking.

19. **How are results ranked?** City limits the join first. Profile and request filters run before rating, ETA or price sorting.

20. **What does nonveg mean?** An unrestricted diet, still subject to allergies. Jain requires both veg and the Jain flag.

21. **What about eggs?** Eggetarian accepts egg and vegetarian classifications. Egg allergy rejects egg classification too.

22. **What if allergen data is missing?** Unknown or malformed metadata is rejected. Empty lists describe listed information only.

23. **How do you resist injection?** Do not expose venue descriptions to the planner. A model cannot call checkout directly.

24. **Where is budget enforced?** The minimum saved and supplied cap applies to the cart total after every edit.

25. **Why integer prices?** The source uses whole rupees. Multiplication and addition avoid floating point drift.

26. **How does ETA work?** Maximum preparation time plus rounded-up Haversine travel minutes at SPEED_KMH.

27. **Why a backend confirmation ID?** A generated sentence cannot prove what the customer reviewed. The server binds a random ID to exact persisted facts.

28. **What invalidates approval?** Expiry, prior use, wrong owner, new revision or a different recalculated snapshot.

29. **Can changing the cart back revive a preview?** No. Every successful edit advances revision.

30. **What happens above ₹2,000?** The UI requests separate approval. The service refuses without a true extra flag.

31. **Why can two requests not order twice?** A row lock serializes them. The first consumes the preview and clears the cart. Confirmation is unique on orders.

32. **What if an exception interrupts commit?** The transaction rolls back. Read order history before retrying an uncertain response.

33. **How does tracking survive restarts?** Placement time and ETA define milestones. Reads persist changes even if intermediate polls were missed.

34. **When is cancellation allowed?** Only PLACED and ACCEPTED. Later or repeated attempts are refused.

35. **How is the graph bounded?** A turn has a 45 second timeout and at most twelve tool invocations.

36. **What happens during provider failure?** A second configured provider may supply search parameters. Otherwise the rules continue.

37. **What does the evaluation measure?** Fresh tokens, actual graph and SDK calls, expected response class, returned dishes, cart and absence of unauthorized orders.

38. **What does p95 mean?** Sort end-to-end case durations and select the nearest rank at 95 percent.

39. **How is cost calculated?** With verified tariffs multiply input and output counts by their rates. The report says unavailable because there are no verified rates.

40. **Describe a genuine failure.** The first run scored 36 of 40. A bulk request with no inventory gave a generic refusal. The new response shows per-person budget and the second-approval rule. It still never orders unavailable food.

41. **What remains unresolved?** Three exact combinations were unavailable. Two receive alternatives and one has a verified price floor. Live providers, hosting and external assistants still need validation.

42. **How would you scale?** Move more filtering to SQL, paginate histories, share rate limits and session state, and retain database locks.

43. **How do you deploy?** Run migrations, seed the catalogue, start one Uvicorn process behind HTTPS and check readiness and SDK discovery.

44. **What would you verify before submission?** Use a fresh browser and evaluator token on the public URL. Inspect actual model traces, privacy, order history and service uptime.