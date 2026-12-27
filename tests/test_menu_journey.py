"""Replay the marketplace conversation against isolated simulator users."""

import os
import secrets

import httpx

from app import facts

questions = [
    "What's in the menu?",
    "Which is the best-rated item in the menu?",
    "I need the best thali for my meal.",
    "Which is the best option for my dinner?",
    "Add the first item into the cart, and then the second item into the cart from the menu.",
    "Remove one item from the cart.",
    "Order the item which is present in the cart. Place the order.",
]


def replay(c, marker):
    def api(path, **args):
        return c.post("/api/" + path, json=args).raise_for_status().json()

    c.headers["Authorization"] = (
        "Bearer " + api("eval/token", name=marker, city="Bengaluru", diet="veg")["token"]
    )

    def say(q):
        a = api("chat", text=q)
        assert facts.checked(a)
        rows = a["data"].get("items", [])
        cart = api("view_cart")["data"]
        print(
            q,
            a["kind"],
            a["text"][:195],
            [(d["name"], d["price"]) for d in rows[:4]],
            cart["total"],
            flush=True,
        )
        return a, rows, cart

    a, menu, _ = say(questions[0])
    assert len(menu) >= 2 and a["kind"] == "suggest"
    a, best, _ = say(questions[1])
    assert best[0]["id"] == api("search_restaurants", sort="rating", limit=1)["data"]["items"][0]["id"]
    a, other, _ = say(questions[2])
    assert not api("search_restaurants", query="thali", scope="dish")["data"]["count"]
    assert a["data"]["alternative"] and other and not {d["id"] for d in other} & {d["id"] for d in best}
    a, dinner, _ = say(questions[3])
    assert a["filters"].get("occasion") == "dinner" and len(dinner) >= 2
    assert len({d["restaurant_id"] for d in dinner}) == 1 and dinner[0]["id"] != best[0]["id"]
    a, _, cart = say(questions[4])
    assert a["kind"] == "preview" and [i["id"] for i in cart["items"]] == [i["id"] for i in dinner[:2]]
    assert cart["total"] == sum(i["price"] for i in dinner[:2])
    a, _, unchanged = say(questions[5])
    assert a["kind"] == "clarify" and cart == unchanged
    a, _, remaining = say("The second one")
    assert remaining["items"] == cart["items"][:1]
    a, _, same = say(questions[6])
    assert a["kind"] == "preview" and same == remaining
    assert not api("track_order")["data"]["orders"]
    a, _, empty = say("Yes")
    assert a["kind"] == "order" and not empty["items"]
    assert len(api("track_order")["data"]["orders"]) == 1
    assert api("cancel_order", order_id=a["data"]["order_id"])["ok"]
    print("PASS simulated order and cancellation")


def test_menu_journey():
    with httpx.Client(base_url=os.environ["BASE_URL"], timeout=55, trust_env=False) as c:
        replay(c, "test-" + secrets.token_hex(16))


def test_pending_and_venue_boundaries():
    with httpx.Client(base_url=os.environ["BASE_URL"], trust_env=False, timeout=55) as c:

        def post(path, **body):
            return c.post("/api/" + path, json=body).raise_for_status().json()

        c.headers["Authorization"] = "Bearer " + post("eval/token", city="Chennai", diet="veg")["token"]

        def say(text):
            return post("chat", text=text)

        exact = say("Which is the best thali for my meal?")
        assert (
            all("thali" in d["name"].lower() for d in exact["data"]["items"]) and exact["data"]["items"]
        )
        mixed = say("Nearby best restaurants with the best food")["data"]["items"]
        assert len({d["restaurant_id"] for d in mixed}) > 1
        assert say("Add the first and second")["kind"] == "clarify"
        assert not post("view_cart")["data"]["items"]
        menu = say("Show the menu for the first restaurant")["data"]["items"]
        assert all(d["restaurant_id"] == mixed[0]["restaurant_id"] for d in menu)
        assert say("Add the first and second")["kind"] == "preview"
        assert say("Remove one item")["kind"] == "clarify"
        changed = post("add_to_cart", operation="remove", dish_id=menu[0]["id"])["data"]
        assert say("The first one")["kind"] == "clarify"
        assert post("view_cart")["data"] == changed
        assert say("Remove one item from the cart")["kind"] == "cart"
        assert not post("view_cart")["data"]["items"]
