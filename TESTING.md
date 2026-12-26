# Reproduce the checks
From PowerShell in this folder with no services on port 8794

```powershell
.\.venv\Scripts\Activate.ps1
python -m ruff check app tests evaluations scripts
python -m mypy app
python scripts/check.py "-m pytest -q --tb=short" tests/smoke.py tests/browser.py "-m evaluations.run"
```

Chrome is required for tests/browser.py. The harness starts an isolated SQLite file, blanks model keys, runs a child Uvicorn server and stops it afterwards. It writes private diagnostics in .local/. Browser images and evaluation reports are regenerated. For a running service set BASE_URL and run the individual Python commands directly. A hosted run can incur provider costs. Use a dedicated test database.

Observed on Windows with Python 3.12.16 — 18 pytest checks passed, including three simultaneous confirmation attempts, one successful placement, invalidated previews and deterministic timeline reconstruction. The official SDK discovered all eight schemas, ordered, tracked and cancelled. Headless Chrome in a new context registered a user, requested a constrained meal, reviewed, placed, cancelled, opened Explore and checked body width at 390px. Ruff and mypy passed. Browser tests do not validate every button or a physical mobile device.

The evaluation runner measured 94 fresh identities through HTTP chat and the SDK. It tests the outcome and reads the real cart and order history. First run 36/40, then 37/40 after adding an explicit quantity-budget clarification. The three misses are cases 20, 29 and 34. Case 5 checks the warning, not an actual high-value purchase. The separate concurrency test exercises the additional approval flag. R007 really contains an injection, but the sample request names a different restaurant. tests/test_storage.py checks R007 directly. See evaluations/results/results.json for individual evidence.

## Latest regression
The Docker Compose service and PostgreSQL 16 passed readiness with revision 002. Windows pytest against the local Docker service passed 22 tests, including provider mocks, a group test and the SQLite in-memory guard test. The SDK checkout and cancellation passed. A separate Chrome run exercised signup, chat, checkout, cancellation, mobile width, group creation, invitation visibility, group closure, Results, the voice setup dialog and logout. The first group browser run exposed a dialog being cleared on redraw. Moving it to a sibling container fixed the rerun. Ruff and mypy passed.

The 94-case run used isolated SQLite, rules and real HTTP MCP. See EVALUATION_REPORT.md. Mumbai received other foods within the cap. The Pune test selected an alternative through an explicit simulated follow-up and checked a two-portion preview. Hyderabad has no eligible vegetarian dish at or below the cap. The raw inventory check independently verified that refusal. The aggregate is 39/40 and 54/54. No case IDs are used by the planner. Physical mic capture, provider access and public HTTPS remain unverified.

## Live microphone regression
Run `python scripts/check.py tests/dictation.py` with Chrome installed. Playwright feeds synthesized English speech (Windows System.Speech, tests/dictation.wav) through Chromium's fake microphone device. The actual browser recognizer runs, with no mocked transcript. Checks cover changing partial text, existing text, editing before submission, HTTP requests and WebSocket frames before Send, explicit submission, restart, Escape and denied permission. This test never opens the user's physical microphone.
