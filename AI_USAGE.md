# AI usage
OpenAI Codex read the supplied competition brief, downloaded the official dataset, inspected records, designed and generated source, tests, documentation, deployment files and the original SVG bowl. It ran local tests and revised the implementation from observed failures. The owner should review generated code before publication. No manual authorship by the owner is implied.

At runtime the optional hosted providers translate free text into a proposed search. Original local evaluations ran without credentials using deterministic parsing, LangGraph and the official MCP client. The model receives no database credentials. No live inference, human judging or public deployment is represented by these numbers.
## Live evaluation
Codex ran the supplied intents on Render, investigated failures, updated the planner and added regression tests. The [live report](evaluations/live/README.md) distinguishes model-generated search plans from rule-based decisions. No evaluation expectations were changed.

## Follow-up work
Codex implemented general inventory fallbacks, group ordering, speech controls, streamed rankings and dashboard, started Docker Desktop, verified PostgreSQL and expanded the tests. It added a scripted follow-up when an alternative must be selected. This is simulated user input. Provider tests use controlled substitutes. Live Render checks use real free-tier provider keys, with secrets excluded from source control.

Codex replaced audio upload with live, in-browser Python dictation using the third-party Brython and Vosk runtimes. The synthetic microphone fixture was generated locally for browser tests.
