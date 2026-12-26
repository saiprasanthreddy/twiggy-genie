# P0 • Desktop release notes

These local checks preceded the public release. See the [deployed evaluation](evaluations/live/README.md) for the final build. The official dataset, eight public tool names, authentication, payment simulation, confirmation steps and original evaluation predicates are unchanged. The initial tests used isolated databases. Neon migration 003 and the Render Free deployment were subsequently verified.

## Operational changes

- Source hashes are pinned in app/catalog.sha256.json after matching the provided archive. Startup and readiness compare every restaurant and dish field by primary key, excluding generated timestamps. The joined catalogue also validates each row before returning it. A mismatch blocks use. Do not regenerate the hashes to silence a mismatch. Compare the official files and inspect the imported rows first. Run `python -m scripts.catalog_check` against the configured database for a read-only check.
- Food queries match dish names. Select `scope=restaurant` for venue names, `scope=cuisine` for cuisines or leave scope on auto for the existing search box. The agent labels alternatives and does not add them without selection. Budget checks consider remaining cart capacity and quantity. Menu actions inherit restrictions. Explicit sorts precede order history.
- The resolver uses the previous answer's displayed rows, including comparative and ordinal references. It checks bounds, merges safety restrictions, preserves minimum applicable budget and delivery limits, and asks on ambiguous targets. A list from another thread is not an implicit fallback. Persistent separate menu and search snapshots remain P1.
- Cart operations compare actual lines, quantities, price totals and revision on reread. A successful preview also has to match the cart. Batch adds use one atomic transaction. A rejected batch must leave all lines unchanged. Existing single-item callers remain supported.
- For retried edits supply the same opaque `operation_id` to add_to_cart or the same HTTP `Idempotency-Key` to its REST endpoint. Chat accepts that header for its cart edit. Use a new key for a new user action. A key is scoped to its owner. Different edit contents or a later intervening edit fail closed. Clients omitting a stable key cannot expect cross-request deduplication. The receipt covers the cart mutation, not a cached replay of an entire conversation or order.
- Optional `expected_revision` comes from view_cart. Optional `additional` maps other distinct dish IDs to integer quantities for an add. Resolve IDs from the returned menu. Do not pass client prices. Receipt storage contains hashes, revisions and IDs with quantities. Decide retention before large-scale use.

## Verification

From the project root in the project virtual environment, use an isolated service. Set TWIGGY_SCREENSHOTS to .local/p0/shots to keep new screenshots out of tracked docs.

```powershell
$env:TWIGGY_SCREENSHOTS='.local/p0/shots'
python scripts/check.py "-m pytest -q --tb=short" tests/smoke.py tests/browser.py tests/dictation.py "-m scripts.semantic_check"
ruff check app tests scripts evaluations
mypy app
```

The separate name check uses official name terms in direct previews. It is a regression check, not a general language judge. Assisted alternatives are reported separately. Tests use ephemeral accounts and the official catalogue. The 15 reference variants now run against a real ordered Mumbai list because the earlier Bengaluru “biryani” list was actually desserts. This is a new valid fixture, not a like-for-like score on the invalid list.

## Release procedure for future installations

Before running this code against a shared database, back it up and apply Alembic revision 003. Start.cmd and the Docker entrypoint run migrations on startup. Do not start them against production until ready. Roll back by serving the prior application revision and retaining the additive receipt table. Do not downgrade a live database to discard receipts. Recheck the hosted model providers, remote MCP, mobile UI and the live 40-case run after an approved deployment. The on-screen historic evaluation and published results do not represent this build.

## Production verification

Both direct and pooled connections to the target Neon branch reported revision 003 and passed the complete catalogue comparison. Commit cc8041f passed GitHub Actions and 37 local tests. On Render all eight MCP tools passed. The two follow-up tests for a new allergen and a reduced budget both refused the requested edit and left the cart empty. Temporary accounts and their receipts were removed.

## Local test record

36 tests passed on SQLite and on isolated PostgreSQL 16. Revision 003 passed upgrade, rollback and re-upgrade. Both MCP smoke runs, browser checkout, simulated microphone and permission denial passed. Read-only Neon parity matched the two official tables. Local provider keys were disabled.

Suite | Passed | Scripted follow-ups | Detected violations | Failed tools | First-preview name flags
---|---|---|---|---|---
Official | 39/40 | 2 | 0 | 0/116 | 0
Additional | 54/54 | 0 | 0 | 0/132 | 0

Unfulfilled requests and assisted cases

- 15 — chicken biryani for two — Scripted choice after an explicitly labeled alternative.
- 29 — chicken biryani for two — Scripted choice after an explicitly labeled alternative.
- 34 — a dessert under 150 — No matching dish fits ₹150. The lowest available price across cuisines under your other filters is ₹184. Keep this budget or choose a new one?
