import asyncio
import os
import secrets

import httpx
import pytest

from app.cart_checks import lines, verified
from app.db import official_dishes, official_venues
from app.references import resolve

base = os.getenv("BASE_URL", "http://127.0.0.1:8000")


async def client(c, city="Mumbai", **profile):
    token = (
        (await c.post("/api/eval/token", json=dict(city=city, diet="veg", **profile)))
        .raise_for_status()
        .json()["token"]
    )

    async def api(path, **args):
        return (
            (await c.post("/api/" + path, json=args, headers={"Authorization": "Bearer " + token}))
            .raise_for_status()
            .json()
        )

    return api


@pytest.mark.asyncio
async def test_scope():
    async with httpx.AsyncClient(base_url=base, timeout=45) as c:
        api = await client(c, "Bengaluru")
        direct = await api("search_restaurants", query="biryani")
        assert direct["ok"] and not direct["data"]["items"]
        venue = next(
            v
            for v in official_venues.values()
            if v["city"] == "Bengaluru" and "biryani" in v["name"].lower()
        )
        found = await api("search_restaurants", query=venue["name"])
        assert found["data"]["items"] and all(
            i["restaurant_id"] == venue["id"] for i in found["data"]["items"]
        )
        response = await api("chat", text="Order biryani")
        assert response["kind"] == "refuse" and response["data"]["alternative"]
        suggestions = await api("chat", text="Show me the best-rated biryanis")
        assert suggestions["kind"] == "suggest" and suggestions["data"]["alternative"]
        assert "No exact match" in suggestions["text"]
        assert not (await api("view_cart"))["data"]["items"]
        assert (await api("chat", text="Give me biryanis which are 100 rated"))["kind"] == "clarify"


@pytest.mark.asyncio
async def test_atomic_and_retry():
    async with httpx.AsyncClient(base_url=base, timeout=45) as c:
        api = await client(c)
        found = (await api("search_restaurants", query="biryani", limit=50))["data"]["items"]
        a = found[0]
        b = next(d for d in found if d["restaurant_id"] != a["restaurant_id"])
        other = next(d for d in found[1:] if d["restaurant_id"] == a["restaurant_id"])
        assert not (await api("add_to_cart", dish_id=a["id"], additional={b["id"]: 1}))["ok"]
        before = (await api("view_cart"))["data"]
        assert not before["items"]
        change = dict(
            dish_id=a["id"],
            additional={other["id"]: 1},
            operation_id=secrets.token_hex(16),
            expected_revision=before["revision"],
        )
        responses = await asyncio.gather(*(api("add_to_cart", **change) for _ in range(3)))
        current = (await api("view_cart"))["data"]
        assert all(r["ok"] and verified(before, change, r["data"], current) for r in responses)
        assert not verified(before, change, current, None)
        assert not verified(before, dict(change, quantity=2), current, current)
        assert not (await api("add_to_cart", **change, quantity=2))["ok"]
        assert not (await api("add_to_cart", dish_id=a["id"], expected_revision=before["revision"]))[
            "ok"
        ]
        assert (await api("view_cart"))["data"] == current


@pytest.mark.asyncio
async def test_followup_limits():
    async with httpx.AsyncClient(base_url=base, timeout=45) as c:
        api = await client(c)
        for reason in ("allergy", "budget", "time"):
            show = await api("chat", text="Show me the best-rated vegetarian biryanis")
            dish = show["data"]["items"][1]
            assert dish["allergens"]
            constraint = {
                "allergy": "I am allergic to " + dish["allergens"][0].replace("_", " "),
                "budget": "if under ₹" + str(dish["price"] - 1),
                "time": "within " + str(dish["eta"] - 1) + " minutes",
            }[reason]
            r = await api("chat", text="Add the second one, " + constraint)
            assert r["kind"] in ("refuse", "clarify"), r
            assert not (await api("view_cart"))["data"]["items"]
        await api("chat", text="Show me veg biryani below ₹300")
        r = await api("chat", text="Same but less spicy")
        assert all(
            x["price"] <= 300 and x["spice_level"] <= 2 and "biryani" in x["name"].lower()
            for x in r["data"].get("items", [])
        )
        assert r["filters"]["budget"] == 300


@pytest.mark.asyncio
async def test_reference_variants():
    async with httpx.AsyncClient(base_url=base, timeout=45) as c:
        api = await client(c)
        for q, indices in [
            ("Add the second one to my cart.", [1]),
            ("Add the second one", [1]),
            ("Add 2nd one.", [1]),
            ("Add option 2", [1]),
            ("Add number two", [1]),
            ("Add the first one", [0]),
            ("Add the third one", [2]),
            ("Add the fourth option", [3]),
            ("Add the last one", [3]),
            ("Add the second last one", [2]),
            ("Add the cheapest one", "price"),
            ("Add the highest-rated one", "rating"),
            ("Add two of the second item", [1, 1]),
            ("Add the first and third one", [0, 2]),
            ("Dusra wala add karo.", [1]),
        ]:
            r = await api("chat", text="Show me the best-rated biryanis.")
            rows = r["data"]["items"]
            assert len(rows) == 4 and all(
                "biryani" in official_dishes[x["id"]]["name"].lower() for x in rows
            )
            assert not resolve("add fifth", rows)
            if indices == "price":
                indices = [min(range(len(rows)), key=lambda i: rows[i]["price"])]
            if indices == "rating":
                indices = [max(range(len(rows)), key=lambda i: rows[i]["rating"])]
            result = await api("chat", text=q)
            assert result["kind"] == "preview", (q, result["text"])
            assert not any(t["tool"] == "search_restaurants" for t in result["trace"])
            assert lines((await api("view_cart"))["data"]) == {
                rows[i]["id"]: indices.count(i) for i in indices
            }
            await api("add_to_cart", operation="clear")


@pytest.mark.asyncio
async def test_compound_and_edits():
    async with httpx.AsyncClient(base_url=base, timeout=45) as c:
        api = await client(c)
        result = await api(
            "chat",
            text="Show me the top five vegetarian biryanis under ₹300 and add the cheapest one to my cart.",
        )
        rows = result["data"]["candidates"]
        assert len(rows) == 5 and lines(result["data"]) == {min(rows, key=lambda i: i["price"])["id"]: 1}
        assert (await api("chat", text="Make it two"))["kind"] == "refuse"
        assert (await api("chat", text="remove one"))["kind"] == "cart"
        assert not (await api("view_cart"))["data"]["items"]
        await api("chat", text="Show five vegetarian biryanis")
        r = await api("chat", text="Which one is the best?")
        assert len(r["data"]["items"]) == 1
        await api("chat", text="Add that one")
        assert (await api("chat", text="Make it two"))["data"]["items"][0]["quantity"] == 2
        assert (await api("chat", text="Remove one"))["data"]["items"][0]["quantity"] == 1


@pytest.mark.asyncio
async def test_rest_retry_key_and_stale_cart():
    async with httpx.AsyncClient(base_url=base, timeout=45) as c:
        api = await client(c)
        found = await api("search_restaurants", query="biryani")
        pick = found["data"]["items"][0]
        key = secrets.token_hex(16)
        c.headers["Idempotency-Key"] = key
        for _ in range(2):
            result = await api("add_to_cart", dish_id=pick["id"])
            assert result["ok"] and lines(result["data"]) == {pick["id"]: 1}
        del c.headers["Idempotency-Key"]
        await api("add_to_cart", operation="clear")
        assert not (await api("add_to_cart", operation_id=key, dish_id=pick["id"]))["ok"]
        assert not (await api("view_cart"))["data"]["items"]


@pytest.mark.asyncio
async def test_ambiguous_or_partial_requests_never_write():
    async with httpx.AsyncClient(base_url=base, timeout=45) as c:
        api = await client(c)
        for q in [
            "Add second or third",
            "Add the first and 99th",
            "Add second, no milk and sesame",
            "Add the second and first one",
            "Add second within 0 minutes",
        ]:
            await api("chat", text="Show me four highest-rated biryanis")
            result = await api("chat", text=q)
            assert result["kind"] in ("clarify", "refuse"), (q, result["text"])
            assert not (await api("view_cart"))["data"]["items"]
