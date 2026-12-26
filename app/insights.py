import json
from pathlib import Path

from nicegui import ui


def dashboard():
    path = Path(__file__).resolve().parents[1] / "evaluations/results/results.json"
    ui.label("Evaluation results").classes("title")
    if not path.exists():
        ui.label("No local report yet.")
        return
    rows = json.loads(path.read_text(encoding="utf8"))
    for label, subset in [
        ("Official", [r for r in rows if isinstance(r["id"], int)]),
        ("Additional", [r for r in rows if isinstance(r["id"], str)]),
    ]:
        if not subset:
            continue
        passed = sum(r["passed"] for r in subset)
        with ui.card().classes("w-full"):
            ui.label(f"{label} · {passed}/{len(subset)}").classes("font-bold text-lg")
            ui.linear_progress(value=passed / len(subset), show_value=False)
            ui.label(
                f"{sum(len(r['violations']) for r in subset)} violations · {sum(r['ms'] for r in subset) / len(subset):.0f} ms average"
            )
            ui.label(
                f"{sum(bool(r.get('followup')) for r in subset)} scripted selections · {sum(bool(r.get('verified_unavailable')) for r in subset)} verified unavailable"
            )
            ui.label("Providers — " + ", ".join(sorted({r["model"] for r in subset})))
    ui.label(
        "Contract checks on sample requests. Rules means no hosted model. An alternative is not an exact match."
    )
