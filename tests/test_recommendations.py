"""Local regression tests against real imported catalogue rows."""

import os

import httpx
import pytest

from app.commerce import travel
from app.db import center, cities, official_dishes, official_venues
from app.recommendations import family, recommend


@pytest.fixture
def api():
    with httpx.Client(
        base_url=os.environ.get("BASE_URL", "http://127.0.0.1:8000"), timeout=45, trust_env=False
    ) as c:
        token = (
            c.post("/api/eval/token", json={"city": "Bengaluru", "diet": "veg", "allergens": ["dairy"]})
            .raise_for_status()
            .json()["token"]
        )
        c.headers["Authorization"] = "Bearer " + token

        def post(text="", route="chat", **params):
            if text:
                params["text"] = text
            result = c.post("/api/" + route, json=params).raise_for_status().json()
            for d in result["data"].get("items", []):
                source = official_dishes[d["id"]]
                assert all(d[k] == v for k, v in source.items())
                assert official_venues[d["restaurant_id"]]["city"] == "Bengaluru"
                assert d["veg_type"] == "veg" and "dairy" not in d["allergens"]
            return result

        yield post


def picks(answer):
    assert answer["kind"] == "suggest", answer["text"]
    return answer["data"]["items"]


def test_meals_and_more(api):
    sets = []
    for prompt in ("Recommend breakfast", "lunch", "Suggest me dinner", "What else?"):
        r = api(prompt)
        rows = picks(r)
        names = {family(d) for d in rows}
        print(prompt, [d["name"] for d in rows])
        assert len(names) == len(rows)
        if prompt == "What else?":
            assert names.isdisjoint(set.union(*sets))
        else:
            assert len(names) == 4
        assert names not in sets
        assert not any(d["cuisine"] == "Desserts" for d in rows)
        sets.append(names)
    assert not sets[0].intersection(sets[1])
    assert not api(route="view_cart")["data"]["items"]


def test_rating_and_venue(api):
    best = api(route="search_restaurants", sort="rating", limit=1)["data"]["items"][0]
    for q in ("Suggest me the best-rated food in the menu", "Which is the best-rated one?"):
        assert picks(api(q))[0]["id"] == best["id"]
    venues = picks(api("Nearby best restaurants with the best food"))
    assert len(set(d["restaurant_id"] for d in venues)) == len(venues) == 4
    assert [d["restaurant_rating"] for d in venues] == sorted(
        (d["restaurant_rating"] for d in venues), reverse=True
    )
    for d in venues:
        assert d["distance_km"] >= 0
        menu = api(route="get_menu", restaurant_id=d["restaurant_id"])["data"]["items"]
        assert menu[0]["id"] == d["id"]
    assert api("Which is the good food in that restaurant?")["kind"] == "clarify"
    r = picks(api("Show the menu for the first restaurant"))
    assert picks(api("Which is the good food in that restaurant?"))[0]["id"] == r[0]["id"]
    single = picks(api("Nearby best restaurant with the best food"))
    assert len(single) == 1
    assert picks(api("What's good in that restaurant?"))[0]["id"] == single[0]["id"]
    tired = api("I am feeling tired, what should I order?")
    assert tired["filters"]["occasion"] == "quick"
    assert "restaurant_id" not in tired["filters"]
    assert len(set(family(d) for d in picks(tired))) == len(picks(tired))
    nearby = picks(api("Closest restaurants near me"))
    assert [d["distance_km"] for d in nearby] == sorted(d["distance_km"] for d in nearby)


def test_tired_and_limits(api):
    r = api("I'm feeling tired. What should I order?")
    assert picks(r) and not api(route="view_cart")["data"]["items"]
    for text in ["Recommend lunch under ₹300 without peanuts", "Something different"]:
        assert all(d["price"] < 300 and "peanut" not in d["allergens"] for d in picks(api(text)))
    r = api("I am feeling so tired. Just order me for that.", thread="fresh")
    assert r["kind"] == "preview", r["text"]
    assert not api(route="track_order")["data"]["orders"]


@pytest.mark.parametrize("city", cities)
def test_city_rotation(city):
    candidates = []
    for d in official_dishes.values():
        v = official_venues[d["restaurant_id"]]
        if v["city"] == city and v["is_open"] and d["veg_type"] == "veg":
            eta = d["prep_minutes"] + travel(*center(city), v["lat"], v["lng"])
            candidates.append(dict(d, cuisine=v["cuisine"], restaurant_rating=v["rating"], eta=eta))
    results = []
    for mode in ("breakfast", "lunch", "dinner"):
        first = recommend(candidates, mode, [], [], [])[:4]
        second = recommend(candidates, mode, [d["id"] for d in first], [], [])[:4]
        assert set(map(family, first)).isdisjoint(map(family, second))
        assert set(map(family, first)) not in results
        results.append(set(map(family, first)))
