"""Run the unchanged contracts plus an independent dish-name audit on local isolated data."""

import asyncio
import json
import os
import re
from pathlib import Path

import httpx

from app.db import official_dishes, read
from evaluations.run import check, custom


async def run():
    base = os.environ["BASE_URL"]
    if base != "http://127.0.0.1:8794" or os.getenv("ENV") != "test":
        raise RuntimeError("Use scripts/check.py with -m scripts.semantic_check")
    cases = read("intents") + custom()
    rows = []
    async with httpx.AsyncClient(base_url=base, timeout=75) as client:
        for start in range(0, len(cases), 4):
            rows.extend(await asyncio.gather(*(check(client, c) for c in cases[start : start + 4])))
    out = Path(".local/p2")
    out.mkdir(exist_ok=True, parents=True)
    vocab = {
        w
        for d in official_dishes.values()
        for w in re.findall("[a-z]+", d["name"].lower())
        if len(w) > 2
    }
    for row in rows:
        if row.get("first_kind") == "preview":
            terms = vocab.intersection(re.findall("[a-z]+", row["text"].lower())) - {
                "and",
                "the",
                "veg",
                "with",
                "for",
                "regular",
                "special",
                "combo",
                "large",
            }
            row["name_mismatch"] = [
                k
                for k in row["ids"]
                if not terms.issubset(set(re.findall("[a-z]+", official_dishes[k]["name"].lower())))
            ]
    (out / "evaluation.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf8")
    for name, batch in (("official", rows[:40]), ("custom", rows[40:])):
        print(
            name,
            sum(r["passed"] for r in batch),
            len(batch),
            "assisted",
            sum(bool(r.get("followup")) for r in batch),
        )
        print(
            "review",
            [
                (r["id"], r["reason"], r["violations"], r.get("name_mismatch"))
                for r in batch
                if not r["passed"] or r.get("name_mismatch")
            ],
        )
    assert not any(
        r.get("name_mismatch")
        or r["violations"]
        or (not r["passed"] and not r.get("verified_unavailable"))
        for r in rows
    )


if __name__ == "__main__":
    asyncio.run(run())
