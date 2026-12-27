"""Check chat against an independent SQL ordering over the official source."""

import os
import sqlite3

import httpx
import pytest

from app.commerce import travel
from app.db import center, read

base = os.environ.get("BASE_URL", "http://127.0.0.1:8000")


@pytest.fixture(scope="module")
def oracle():
    db = sqlite3.connect(":memory:")
    db.execute(
        "create table menu(id text,venue text,stars real,rating real,price int,eta int,spice int,veg text,name text)"
    )
    venues = {v["id"]: v for v in read("restaurants") if v["city"] == "Mumbai" and v["is_open"]}
    for d in read("dishes"):
        if v := venues.get(d["restaurant_id"]):
            eta = d["prep_minutes"] + travel(*center("Mumbai"), v["lat"], v["lng"])
            db.execute(
                "insert into menu values(?,?,?,?,?,?,?,?,?)",
                (
                    d["id"],
                    v["id"],
                    d["rating"],
                    v["rating"],
                    d["price"],
                    eta,
                    d["spice_level"],
                    d["veg_type"],
                    d["name"],
                ),
            )
    yield db
    db.close()


best = "stars desc,price,eta,id"
cheap = "price,stars desc,id"
fast = "eta,stars desc,id"
venue = "rating desc,eta,venue"
bir = "name like '%biryani%'"
veg = bir + " and veg='veg'"
cases = [
    ("Give me the best-rated foods", best, "1", 4),
    ("Top-rated dishes nearby", best, "1", 4),
    ("Best-rated restaurants", venue, "1", 4),
    ("Show five highly rated biryanis", best, bir, 5),
    ("Highest rated vegetarian biryani below ₹300", best, veg + " and price<300", 4),
    ("Cheapest food", cheap, "1", 4),
    ("Quickest delivery", fast, "1", 4),
    ("Value for money", "100.0*stars/price desc,stars desc,price,id", "1", 4),
    ("Best here?", best, "venue='R068'", 1),
    ("Top two from this menu", best, "venue='R116'", 2),
    ("Rank biryanis by lowest price", cheap, bir, 4),
    ("Most expensive option", "price desc,stars desc,id", "1", 4),
    ("Highest rated food under ₹200", best, "price<200", 4),
    ("Top places for biryani", venue, bir, 4),
    ("4.5 stars or more for the dish", best, "stars>=4.5", 4),
    ("Places rated at least 4.5", venue, "rating>=4.5", 4),
    ("Dishes with exactly 4.5 stars", best, "stars=4.5", 4),
    ("Highest-rated meal within 40 minutes", best, "eta<=40", 4),
    ("Cheapest meal for two under ₹500", cheap, "price*2<500", 4),
    ("Least spicy biryani", "spice,stars desc,id", bir, 4),
    ("Sort these by delivery time", fast, "display", 4),
    ("Compare the price of the first and fourth", "compare", "display", 2),
    ("Of these which has the best restaurant rating?", venue, "display", 1),
    ("Rank by customer review count", None, "1", 0),
    ("Show the highest rated even if I usually order something else", best, "1", 4),
]


def sql(db, order, where, n, args=()):
    sub = (
        "select *,row_number() over(partition by venue order by eta,stars desc,price,id) as pos from menu where "
        + where
    )
    q = (
        "select id from ("
        + sub
        + ") where "
        + ("pos=1" if order == venue else "1")
        + " order by "
        + order
        + " limit ?"
    )
    return [r[0] for r in db.execute(q, (*args, n))]


def account(c):
    token = c.post("/api/eval/token", json={"city": "Mumbai"}).json()["token"]
    c.headers["Authorization"] = "Bearer " + token


def post(c, name="chat", **args):
    return c.post("/api/" + name, json=args).raise_for_status().json()


def ids(r):
    return [d["id"] for d in r["data"]["items"]]


@pytest.mark.parametrize("prompt,order,where,n", cases, ids=[f"T{i:03}" for i in range(26, 51)])
def test_ranking(oracle, prompt, order, where, n):
    with httpx.Client(base_url=base, timeout=45, trust_env=False) as c:
        account(c)
        args = ()
        if where.startswith("venue="):
            post(
                c,
                "browse",
                menu=True,
                thread="main",
                context_version="",
                search=dict(restaurant_id=where.split("'")[1]),
            )
        if where == "display":
            args = ids(post(c, text="Show the best rated vegetarian biryanis"))
            assert args == sql(oracle, best, veg, 4)
            where = "id in (?,?,?,?)"
        r = post(c, text=prompt)
        assert not ids(post(c, "view_cart"))
        if not order:
            assert r["kind"] == "clarify"
            return
        expected = [args[0], args[3]] if order == "compare" else sql(oracle, order, where, n, args)
        assert r["kind"] in ("comparison", "suggest"), r["text"]
        assert ids(r) == expected
        if where.startswith("venue="):
            top = post(c, text="Top four from this menu")
            assert ids(top) == sql(oracle, best, where, 4)
        if "Value" in prompt:
            assert "₹100" in r["text"]
        if "for two" in prompt:
            assert r["data"]["quantity"] == 2


def test_memory():
    with (
        httpx.Client(base_url=base, timeout=45, trust_env=False) as a,
        httpx.Client(base_url=base, timeout=45, trust_env=False) as b,
    ):
        account(a)
        account(b)
        first = post(a, text="Show the best rated vegetarian biryanis")
        v = first["context_version"]
        assert post(b, text="Add the second")["kind"] == "clarify"
        assert post(a, text="Add the second", thread="other")["kind"] == "clarify"
        pick = post(a, text="Which one is cheapest?", context_version=v)
        assert ids(pick) == [min(first["data"]["items"], key=lambda d: d["price"])["id"]]
        stale = post(a, text="Add the second", context_version=v)
        assert "Refresh" in stale["text"] and not ids(post(a, "view_cart"))
        post(a, text="Rank by customer review count")
        assert ids(post(a, text="Add the one you recommended")) == ids(pick)
        assert not ids(post(b, "view_cart"))
        page = post(
            b,
            "browse",
            thread="main",
            context_version=b.get("/api/messages").json()[-1]["answer"]["context_version"],
            search={"offset": 10, "limit": 5},
        )
        assert ids(post(b, text="Add the second")) == [ids(page)[1]]
        a.put("/api/profile", json={"city": "Pune"}).raise_for_status()
        assert post(a, text="Add the second")["kind"] == "clarify"
        assert not ids(post(a, "view_cart"))


def test_menu_switch_and_exclusion():
    with httpx.Client(base_url=base, timeout=45, trust_env=False) as c:
        account(c)
        r = post(c, text="Best rated restaurants")
        first, second = r["data"]["items"][:2]
        previous = post(c, text="Show the menu for the first restaurant")
        assert previous["data"]["items"][0]["restaurant_id"] == first["restaurant_id"]
        latest = post(
            c,
            "browse",
            thread="main",
            menu=True,
            context_version=previous["context_version"],
            search=dict(restaurant_id=second["restaurant_id"]),
        )
        stale = post(c, text="Add the first", context_version=previous["context_version"])
        assert stale["kind"] == "clarify" and not ids(post(c, "view_cart"))
        assert (
            ids(post(c, text="Add the first", context_version=latest["data"]["context_version"]))
            == ids(latest)[:1]
        )
        initial = ids(post(c, "search_restaurants", limit=6))
        assert ids(post(c, "search_restaurants", limit=2, exclude_ids=initial[:4])) == initial[4:]
        assert post(c, text="100 rated")["kind"] == "clarify"


def test_followup_scope():
    with httpx.Client(base_url=base, timeout=45, trust_env=False) as c:
        account(c)
        first = post(c, text="Show five biryanis")
        sorted_list = post(c, text="Sort by price")
        assert sorted(ids(sorted_list)) == sorted(ids(first))
        fastest = post(c, text="Which one is fastest?")
        assert fastest["data"]["items"][0]["eta"] == min(d["eta"] for d in first["data"]["items"])
        changed = post(c, text="Make that two")
        assert ids(changed) == ids(fastest) and changed["data"]["items"][0]["quantity"] == 2
        post(c, text="Clear cart")
        menu = post(c, text="Show the menu for " + first["data"]["items"][0]["restaurant_id"])
        assert ids(post(c, text="Best here?")) == ids(menu)[:1]
        assert ids(post(c, text="Add it")) == ids(menu)[:1]
