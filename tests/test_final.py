"""Cross-check full official inventory and actual multi-turn actions."""

import csv
import os
from pathlib import Path

import httpx

from app import facts
from app.db import cities, official_dishes, official_venues


def account(c, city):
    token = c.post("/api/eval/token", json={"city": city}).raise_for_status().json()["token"]
    c.headers["Authorization"] = "Bearer " + token


def test_all_menus_and_art():
    with Path("app/images.csv").open(encoding="utf8") as f:
        rows = list(csv.DictReader(f))
    mapping = {r["id"]: r for r in rows}
    assert len(rows) == len(mapping) == 3000
    with httpx.Client(base_url=os.environ["BASE_URL"], timeout=45, trust_env=False) as c:
        for path in {r["path"] for r in rows}:
            response = c.get(path).raise_for_status()
            assert response.headers["content-type"] == "image/webp"
            assert response.content[8:12] == b"WEBP" and "max-age" in response.headers["cache-control"]
        seen = set()
        for city in cities:
            account(c, city)
            data = c.get("/api/market").raise_for_status().json()
            assert facts.valid(data)
            for k, r in official_venues.items():
                if r["city"] != city:
                    continue
                menu = (
                    c.post("/api/get_menu", json={"restaurant_id": k, "open_only": False})
                    .raise_for_status()
                    .json()["data"]
                )
                assert facts.valid(menu) and len(menu["items"]) == 25
                for d in menu["items"]:
                    assert d["restaurant_id"] == k and mapping[d["id"]]["name"] == d["name"]
                    assert mapping[d["id"]]["cuisine"] == r["cuisine"]
                    assert d["image_url"] == os.environ["BASE_URL"] + mapping[d["id"]]["path"]
                    seen.add(d["id"])
        assert seen == official_dishes.keys()


def test_context_and_safety():
    with httpx.Client(base_url=os.environ["BASE_URL"], timeout=45, trust_env=False) as c:
        account(c, cities[0])

        def say(q):
            a = c.post("/api/chat", json={"text": q}).raise_for_status().json()
            assert facts.checked(a)
            return a["data"].get("items", [])

        say("I am allergic to peanuts")
        for q in ["Recommend something spicy", "Show me five options", "Add the third one"]:
            rows = say(q)
            assert rows and all("peanut" not in r["allergens"] for r in rows)
        say("Clear cart")
        r = c.post("/api/search_restaurants", json={}).json()["data"]["items"][0]
        rows = say("Show menu for " + r["restaurant_id"])
        assert len(rows) >= 5
        selected = say("Add the first and third")
        assert {d["id"] for d in selected} == {rows[0]["id"], rows[2]["id"]}
        say("Clear cart")
        rows = say("Show menu for " + r["restaurant_id"])
        assert say("Add the first one")[0]["id"] == rows[0]["id"]
        assert say("Replace it with the fourth one")[0]["id"] == rows[3]["id"]
        assert say("Give me the same item again")[0]["quantity"] == 2
        assert say("Make it three")[0]["quantity"] == 3
        assert not say("Remove that")
        assert not c.post("/api/view_cart", json={}).json()["data"]["items"]
