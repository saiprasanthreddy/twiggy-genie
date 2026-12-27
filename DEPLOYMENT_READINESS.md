# Competition readiness · 27 December 2026

The simulator runs at https://twiggy-genie-imdd.onrender.com on the existing Render Free service. The startup migration reached 005 on Neon. Health checks and the full catalogue integrity check succeeded. No plan change was requested. Free services can sleep or exhaust quotas.

| Criterion | Maximum | Evidence |
|---|---:|---|
| Authentication and data | 10 | Registration, login, reload, logout and all 120 menus checked. Official ID relationships and 3,000 image mappings checked. |
| Commerce | 15 | Real database cart, quantity, filters, previews and simulated orders tested. No payments. |
| MCP | 20 | All eight tools passed over HTTPS with scoped authentication and REST cart parity. OAuth exchange tested locally only. |
| Agent | 20 | 201/210 strict city cases. 54/54 reference checks. These measure defined checks, not arbitrary prompt accuracy. |
| Safety | 15 | Replay prevention, cross-user checks, budget, allergy, high-value approval and revocation tests. Profile is authoritative across channels. |
| Evaluations | 10 | 39/40 on the deployed backend. Cases 15 and 29 include explicit selection. Case 34 lacks inventory. No violations detected by the evaluator. |
| Engineering | 10 | Local Ruff, mypy, migration, Python SDK and Chrome checks. 104 pytest checks. No independent GitHub Actions conclusion available. |
| Bonus | 30 | English dictation with simulated microphone, Hinglish, group flows, comparison, assistant and personalized discovery. |

No marks are predicted. See [live traces](evaluations/live/marketplace.json) for backend release 4f9fd09. Gemini handled 28 turns, Groq 7, and deterministic logic 7. All temporary production accounts from that run were removed. The three cities without matching biryani had nine strict misses across three request patterns. Alternatives are identified explicitly.

## Remaining checks and limitations

- Physical microphone and third-party ChatGPT or Claude account linking need human verification. The OAuth profile is constrained to public DCR, S256, an explicit resource and allowlisted callbacks. No automatic refresh.
- The UI uses representative illustrations. There is no sales popularity field. Registration collects delivery and safety details in a second step before account creation. No password reset provider is configured.
- Browser coverage is sampled. Only verified content is rendered. Tool progress and ordered cards can update incrementally. There is no free-form model token stream.
- The portal submission is a separate user action. Confirm any required video, repository access and competition-specific forms.
