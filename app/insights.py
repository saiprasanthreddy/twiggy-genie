import hashlib
import json
from pathlib import Path

from nicegui import ui


def dashboard():
    path = Path(__file__).resolve().parents[1] / "evaluations/results/results.json"
    ui.label("Evaluation results").classes("title")
    if not path.exists():
        ui.label("No local report yet.")
        return
    raw = path.read_bytes()
    try:
        rows = json.loads(raw)
        if (
            not isinstance(rows, list)
            or not rows
            or not all(
                isinstance(r, dict) and {"id", "passed", "violations", "ms", "model"} <= r.keys()
                for r in rows
            )
        ):
            raise ValueError
    except ValueError:
        ui.label("Saved evaluation report unavailable.")
        return
    ui.label(f"Saved evaluation snapshot · {len(rows)} cases · evaluations/results/results.json")
    ui.label(f"Report SHA-256 {hashlib.sha256(raw).hexdigest()[:16]} · Live performance may differ.")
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
            assisted = sum(bool(r.get("followup")) and r["passed"] for r in subset)
            ui.label(f"{passed - assisted} direct passes · {assisted} assisted passes")
            ui.label("Providers — " + ", ".join(sorted({r["model"] for r in subset})))
    ui.label(
        "Contract checks on sample requests. Rules means no hosted model. An alternative is not an exact match."
    )
