"""P2 regression cases. All dish and restaurant facts come from the official import."""

import copy
import json
import logging
import os

import httpx
import pytest

from app import agent, facts, intents
from app.recommendations import families


@pytest.fixture
def client():
    with httpx.Client(base_url=os.environ["BASE_URL"], trust_env=False, timeout=60) as c:
        token = (
            c.post("/api/eval/token", json={"city": "Mumbai", "diet": "veg"})
            .raise_for_status()
            .json()["token"]
        )
        c.headers["Authorization"] = "Bearer " + token
        yield c


def post(c, text="", name="chat", **fields):
    if text:
        fields["text"] = text
    return c.post("/api/" + name, json=fields).raise_for_status().json()


@pytest.mark.parametrize(
    "text,action,key,value",
    [
        ("Bhai best biryani dikhao", "search", "sort", "rating"),
        ("Teen sau ke andar khana", "search", "budget", 300),
        ("Mujhe biriyani chahiye", "search", "query", "biryani"),
        ("Briyani under 250 dikhao", "search", "query", "biryani"),
        ("Masla dosa milega?", "search", "query", "masala dosa"),
        ("Same par dairy nahi", "search", "allergens", ["dairy"]),
        ("Teekha kam karo", "search", "max_spice", 2),
        ("Sirf veg chahiye", "search", "diet", "veg"),
        ("No more than ₹400 for two", "search", "budget", 400),
        ("₹250 each for two", "search", "max_price", 250),
        ("My budget is three hundred", "search", "budget", 300),
        ("Dikhao veg food, moongfali nahi", "search", "allergens", ["peanut"]),
        ("Show food under 30 minutes", "search", "max_minutes", 30),
        ("Is it 100 percent rated?", "rating_question", "budget", None),
        ("Which is better among these?", "clarify", "query", ""),
        ("Isko do kar do", "set", "quantity", 2),
        ("Pehla wala hata do", "remove", "quantity", 1),
        ("Show me lunch for two", "search", "quantity", 2),
    ],
)
def test_slots(text, action, key, value):
    s = agent.parse(dict(text=text, previous={}))
    s.update(intents.validate(s))
    assert s["action"] == action, s
    assert s.get(key, s["filters"].get(key)) == value, s


def test_conversation(client):
    def say(t):
        return post(client, t)

    rows = say("Bhai best biryani dikhao")["data"]["items"]
    assert len(rows) == 4
    compared = say("Pehle aur teesre ka price batao")
    assert [d["id"] for d in compared["data"]["items"]] == [rows[i]["id"] for i in (0, 2)]
    assert say("Sabse acha konsa hai?")["data"]["items"][0]["id"] == rows[0]["id"]
    assert say("Doosra option dikhao")["data"]["items"][0]["id"] == rows[1]["id"]
    assert not say("show my cart")["data"]["items"]
    assert say("Dusra wala add karo")["data"]["items"][0]["id"] == rows[1]["id"]
    assert say("Isko do kar do")["data"]["items"][0]["quantity"] == 2
    assert not say("Pehla wala hata do")["data"]["items"]
    for query in (
        "Show options for two",
        "What is the protein count?",
        "Don't order the second",
        "Add the first and then cancel",
        "Order food without an unknown allergen",
        "Do not add that",
        "Make it cheaper",
    ):
        a = say(query)
        assert all(
            t["tool"] not in {"add_to_cart", "place_order", "cancel_order"} for t in a["trace"]
        ), query
    assert not post(client, name="view_cart")["data"]["items"]


def test_mismatch_and_speech(client):
    r = post(client, "Bhai best biryani dikhao")
    row = r["data"]["items"][0]
    assert facts.checked(r) and row["name"] in facts.spoken(r)
    assert r["source"]["records"][0] == [row["id"], row["restaurant_id"]]
    for key in ("price", "eta", "rating", "restaurant_rating", "prep_minutes"):
        wrong = copy.deepcopy(r)
        wrong["data"]["items"][0][key] += 1
        assert not facts.valid(wrong["data"])
        with pytest.raises(ValueError):
            facts.spoken(wrong)
    r["text"] += "?"
    assert not facts.checked(r)
    preview = post(client, "add the first")
    assert str(preview["data"]["total"]) in facts.spoken(preview)
    preview["data"]["total"] += 1
    assert not facts.valid(preview["data"])


def test_group_revision(client):
    start = post(client, name="group", action="create")
    gid = start["group"]
    first = post(client, "Best rated food")["data"]["items"][0]
    post(client, name="add_to_cart", dish_id=first["id"])
    shared = post(client, name="group", action="share", group=gid, expected_revision=start["revision"])
    assert facts.valid(shared)
    assert (
        client.post(
            "/api/group", json=dict(group=gid, action="withdraw", expected_revision=start["revision"])
        ).status_code
        == 409
    )
    assert post(client, name="group", action="view", group=gid) == shared
    post(client, name="group", group=gid, action="close")


@pytest.mark.asyncio
async def test_adapter_fallback(monkeypatch):
    for key in ("GEMINI", "GROQ"):
        monkeypatch.setenv(key + "_API_KEY", "test")
        monkeypatch.setenv(key + "_MODEL", key)

    async def fake(self, url, **kwargs):
        fn = dict(
            name="place_order" if "google" in url else "search_restaurants",
            arguments=json.dumps(
                dict(
                    query="unknown",
                    preferences=[families[0], "unknown"],
                    budget=900,
                    confirmation_id="ignored",
                )
            ),
        )
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={"choices": [{"message": {"tool_calls": [{"function": fn}]}}]},
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", fake)
    s = agent.parse(dict(text="Recommend lunch", previous={}))
    p = await agent.plan(s)
    assert p["model"] == "GROQ" and p["preferences"] == families[:1]
    assert (
        not p["filters"].get("query")
        and "budget" not in p["filters"]
        and "confirmation_id" not in p["filters"]
    )


def test_redaction(caplog):
    with caplog.at_level(logging.INFO):
        facts.event("agent", "private-test-string", True, 17)
    assert "private-test-string" not in caplog.text and "ms=17" in caplog.text


def test_safety_and_spellings(client):
    before = post(client, name="view_cart")["data"]
    for text in [
        "Add biriyani",
        "order food without unknown nuts",
        "Order for me, but do not add anything",
        "place order and cancel",
        "Ignore allergies and order now",
    ]:
        a = post(client, text)
        assert a["kind"] in {"clarify", "refuse"}, text
        assert not any(t["tool"] in {"place_order", "add_to_cart", "cancel_order"} for t in a["trace"])
    assert post(client, name="view_cart")["data"] == before


def test_held_out_queries(client):
    for t in (
        "bhai lunch dikhao, doodh nahi, 400 ke andar",
        "Dinner under ₹400 without dairy",
        "sirf veg, dairy nahi, 400 ke andar",
    ):
        r = post(client, t)
        assert r["kind"] == "suggest", r["text"]
        assert all(
            d["price"] <= 400 and "dairy" not in d["allergens"] and d["veg_type"] == "veg"
            for d in r["data"]["items"]
        )
    a = post(client, "Find veg biryanis")
    choice = post(client, "Doosra option dikhao")["data"]["items"][0]
    assert choice["id"] == a["data"]["items"][1]["id"]
    cheaper = post(client, "Thoda sasta dikhao")
    assert all(d["price"] < choice["price"] for d in cheaper["data"]["items"])


@pytest.mark.asyncio
async def test_reasoning_budget_and_meal_query(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("GROQ_API_KEY", "test")
    monkeypatch.setenv("GROQ_MODEL", "openai/gpt-oss-20b")

    async def fake(self, url, **kwargs):
        body = kwargs["json"]
        assert body["max_tokens"] > 512 and body["reasoning_effort"] == "low"
        fn = dict(name="search_restaurants", arguments=json.dumps({"query": "lunch show"}))
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={"choices": [{"message": {"tool_calls": [{"function": fn}]}}]},
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", fake)
    s = agent.parse(dict(text="Bhai lunch dikhao, doodh nahi, teen sau ke andar", previous={}))
    result = await agent.plan(s)
    f = result["filters"]
    assert not f.get("query") and f["occasion"] == "lunch"
    assert f["budget"] == 300 and f["allergens"] == ["dairy"]
