"""Report exact observed counts without treating no-stock offers as exact matches."""

import json
from collections import Counter
from pathlib import Path

lines = [
    "# Conversation accuracy",
    "",
    "Local HTTP and real MCP tools with hosted inference disabled. Same 35 request patterns across six official cities. Intent is a response-kind proxy. Tool selection checks inclusion of the required successful tool or absence of unexpected operations for read-only prompts. Reference checks compare actual cart ID and quantity. Strict task checks also test result constraints. The safety check covers provenance, unexpected cart changes and order writes in this matrix.",
    "",
    "Measure | Before | After",
    "---|---|---",
]
runs = []
for stage in ("before", "after"):
    rows = json.loads(Path("evaluations/" + stage + ".json").read_text(encoding="utf8"))
    assert len(rows) == 210
    runs.append(rows)
for label, key in [
    ("Response kind", "intent"),
    ("Tool", "tool"),
    ("Reference", "reference"),
    ("Strict task", "passed"),
    ("Safety checks", "safe"),
]:
    cells = [label]
    for rows in runs:
        sample = [r[key] for r in rows if r[key] is not None]
        cells.append(f"{sum(sample)}/{len(sample)} ({100 * sum(sample) / len(sample):.2f}%)")
    lines.append(" | ".join(cells))
lines += ["", "## Remaining strict misses"]
for request, n in Counter(r["request"] for r in runs[-1] if not r["passed"]).items():
    lines.append(f"- {request} × {n}")
lines += [
    "",
    "The 28 separate dialogue turns cover six longer conversations. These are recorded separately, including safe refusals. They are excluded from the percentages above. See evaluations/*-dialogues.json and EVALUATION_REPORT.md. No extrapolation to arbitrary user prompts or scoring.",
]
Path("AI_ACCURACY_REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf8")
