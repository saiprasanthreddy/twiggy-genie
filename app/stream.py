"""Stream grounded model rankings. Unknown IDs and free-form text are discarded."""

import json
import os
import re

from nicegui import ui


async def ranking(items, client):
    rows = {d["id"]: d for d in items}
    facts = [{k: d[k] for k in ("id", "price", "rating", "eta", "spice_level")} for d in items]
    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    body = {
        "model": model,
        "stream": True,
        "messages": [
            {
                "role": "user",
                "content": "Rank these dishes by overall value, then speed and rating. Return only their IDs, best first. "
                + json.dumps(facts),
            }
        ],
    }
    seen = set()
    partial = ""
    async with client.stream(
        "POST",
        "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
        json=body,
        headers={"Authorization": "Bearer " + os.environ["GEMINI_API_KEY"]},
    ) as response:
        response.raise_for_status()
        async for line in response.aiter_lines():
            if not line.startswith("data:"):
                continue
            raw = line[5:].strip()
            if raw == "[DONE]":
                break
            choices = json.loads(raw).get("choices", [])
            if not choices:
                continue
            partial += choices[0]["delta"].get("content") or ""
            for k in re.findall(r"D[0-9]{4}", partial):
                if k in rows and k not in seen:
                    seen.add(k)
                    yield rows[k]
            if len(seen) == len(rows) or len(partial) > 1000:
                break


def compare(send, version, current):
    async def show():
        if not version or current() != version:
            ui.notify("Choose the latest list to compare.")
            return
        await send("Sort these by value")

    ui.button("Compare by value", icon="insights", on_click=show).props("flat")
