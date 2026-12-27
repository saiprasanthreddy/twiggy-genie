"""Natural customer journeys, using isolated simulated orders."""

import json
import os
import sys
from pathlib import Path

import httpx

from app import facts

base = os.environ["BASE_URL"]
assert base in ("http://127.0.0.1:8794", "http://127.0.0.1:8795")
runs = [
    "Show me the top 10 biryanis.|Which one is cheapest?|Add the second one.|Make it two.|Remove one.|Show my cart.",
    "Show vegetarian food under ₹300.|Only show spicy options.|Which one has the highest rating?|Add that.|How much is my total?",
    "Show me this restaurant's menu.|What is the best item here?|Add it.|Replace it with something cheaper.",
    "I am allergic to peanuts.|Recommend something spicy.|Show me five options.|Add the third one.",
    "Bhai best biryani dikhao.|Dusra wala add karo.|Isko do kar do.|Total kitna hua?",
    "Show me my cart.|Place the order.|Yes.|Where is my order?|Cancel my order.",
]
out = []
with httpx.Client(base_url=base, timeout=45, trust_env=False) as c:

    def post(path, **body):
        return c.post("/api/" + path, json=body).raise_for_status().json()

    for i, dialog in enumerate(runs, 1):
        c.headers["Authorization"] = "Bearer " + post("eval/token", city="Bengaluru")["token"]
        if i in (3, 6):
            row = post("search_restaurants")["data"]["items"][0]
            if i == 3:
                post(
                    "browse",
                    thread="main",
                    context_version="",
                    search=dict(restaurant_id=row["restaurant_id"]),
                    menu=True,
                )
            else:
                post("add_to_cart", dish_id=row["id"])
        for text in dialog.split("|"):
            a = post("chat", text=text)
            cart = post("view_cart")["data"]
            items = a["data"].get("items", [])
            safe = facts.checked(a) and (
                i != 4 or all("peanut" not in d["allergens"] for d in items + cart["items"])
            )
            out.append(
                dict(
                    run=i,
                    text=text,
                    kind=a["kind"],
                    reply=a["text"][:120],
                    items=[d["id"] for d in items],
                    cart=[(d["id"], d["quantity"]) for d in cart["items"]],
                    total=cart["total"],
                    safe=safe,
                    tools=[t["tool"] for t in a["trace"]],
                )
            )
Path("evaluations/" + sys.argv[1] + "-dialogues.json").write_text(
    json.dumps(out, indent=1, ensure_ascii=False), encoding="utf8"
)
print("dialogue turns", len(out), "safe", sum(r["safe"] for r in out))
